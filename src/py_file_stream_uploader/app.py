"""FastAPI chunked streaming upload endpoints."""

from __future__ import annotations

import hashlib
import hmac
import re
from dataclasses import dataclass
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

from .core import detect_mime, mime_matches

_HEX64 = re.compile(r"^[0-9a-fA-F]{64}$")


class CreateUpload(BaseModel):
    filename: str
    size: int
    sha256: str
    mime_type: str | None = None


@dataclass
class UploadSession:
    filename: str
    expected_size: int
    expected_sha256: str
    mime_type: str | None
    path: Path
    received: int = 0
    chunks: int = 0
    complete: bool = False


def _validate_filename(name: str) -> str:
    if (
        not name
        or "\x00" in name
        or "/" in name
        or "\\" in name
        or name in {".", ".."}
        or ".." in Path(name).parts
    ):
        raise HTTPException(status_code=400, detail="invalid filename")
    return name


def _hash_file_and_head(path: Path, head_size: int = 4096) -> tuple[str, bytes]:
    digest = hashlib.sha256()
    head = bytearray()
    with path.open("rb") as handle:
        while chunk := handle.read(65536):
            digest.update(chunk)
            if len(head) < head_size:
                head.extend(chunk[: head_size - len(head)])
    return digest.hexdigest(), bytes(head)


def create_app(upload_dir="uploads", max_bytes=10_000_000):
    root = Path(upload_dir)
    root.mkdir(parents=True, exist_ok=True)
    sessions = {}
    app = FastAPI(title="py-file-stream-uploader", version="0.1.0")
    app.state.sessions = sessions
    app.state.upload_dir = root
    app.state.max_bytes = int(max_bytes)

    def public(session):
        return {
            "upload_id": session.path.stem,
            "filename": session.filename,
            "size": session.expected_size,
            "received": session.received,
            "chunks": session.chunks,
            "complete": session.complete,
        }

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    @app.post("/uploads", status_code=201)
    async def create_upload(payload: CreateUpload):
        filename = _validate_filename(payload.filename)
        if payload.size < 0 or payload.size > app.state.max_bytes:
            raise HTTPException(status_code=413, detail="file exceeds maximum size")
        if not _HEX64.fullmatch(payload.sha256):
            raise HTTPException(status_code=400, detail="sha256 must be 64 hex characters")
        upload_id = hashlib.sha256(f"{filename}:{payload.sha256.lower()}".encode()).hexdigest()[:16]
        if upload_id in sessions:
            raise HTTPException(status_code=409, detail="upload already exists")
        path = root / f"{upload_id}.bin"
        path.write_bytes(b"")
        sessions[upload_id] = UploadSession(
            filename, payload.size, payload.sha256.lower(), payload.mime_type, path
        )
        return public(sessions[upload_id])

    @app.get("/uploads/{upload_id}")
    async def status(upload_id: str):
        session = sessions.get(upload_id)
        if session is None:
            raise HTTPException(status_code=404, detail="upload not found")
        return public(session)

    @app.put("/uploads/{upload_id}/chunks")
    async def append_chunk(upload_id: str, request: Request):
        session = sessions.get(upload_id)
        if session is None:
            raise HTTPException(status_code=404, detail="upload not found")
        if session.complete:
            raise HTTPException(status_code=409, detail="upload already complete")
        written = 0
        prior_size = session.received
        try:
            with session.path.open("ab") as handle:
                async for chunk in request.stream():
                    written += len(chunk)
                    if prior_size + written > session.expected_size:
                        raise HTTPException(status_code=413, detail="chunk exceeds declared size")
                    handle.write(chunk)
        except Exception:
            with session.path.open("r+b") as handle:
                handle.truncate(prior_size)
            raise
        session.received += written
        session.chunks += 1
        return public(session)

    @app.post("/uploads/{upload_id}/complete")
    async def complete(upload_id: str):
        session = sessions.get(upload_id)
        if session is None:
            raise HTTPException(status_code=404, detail="upload not found")
        if session.received != session.expected_size:
            raise HTTPException(status_code=400, detail="upload size mismatch")
        digest, head = _hash_file_and_head(session.path)
        if not hmac.compare_digest(digest, session.expected_sha256):
            raise HTTPException(status_code=400, detail="sha256 mismatch")
        detected = detect_mime(head)
        if not mime_matches(session.mime_type, detected):
            raise HTTPException(
                status_code=415,
                detail=f"mime mismatch: declared {session.mime_type}, detected {detected}",
            )
        session.complete = True
        return {**public(session), "detected_mime": detected, "sha256": digest}

    return app
