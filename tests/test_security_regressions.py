import hashlib

from fastapi.testclient import TestClient

from py_file_stream_uploader.app import create_app


def test_rejects_bad_filename_non_hex_sha_and_truncates_oversize(tmp_path):
    client = TestClient(create_app(upload_dir=tmp_path))
    valid_sha = hashlib.sha256(b"hello").hexdigest()
    assert (
        client.post(
            "/uploads", json={"filename": "../evil.txt", "size": 5, "sha256": valid_sha}
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/uploads", json={"filename": "ok.txt", "size": 5, "sha256": "z" * 64}
        ).status_code
        == 400
    )
    created = client.post(
        "/uploads", json={"filename": "ok.txt", "size": 5, "sha256": valid_sha}
    ).json()
    uid = created["upload_id"]
    assert client.put(f"/uploads/{uid}/chunks", content=b"123456").status_code == 413
    assert (tmp_path / f"{uid}.bin").stat().st_size == 0
