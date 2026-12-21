# Security Policy

## Reporting a Vulnerability

If you discover a genuine security vulnerability in this repository, please report it privately using **GitHub Private Vulnerability Reporting** (under the repository's **Security** tab -> **Advisories** -> **Report a vulnerability**) rather than opening a public issue.

Please include:
- A clear description of the vulnerability and realistic impact.
- Minimal reproduction steps or a proof-of-concept test case.
- Affected file(s) and line number(s).

## Scope & Bounty Policy

- **No Paid Bug Bounty Program:** This is an open-source repository maintained in good faith. We do **not** offer monetary bounties, payments, or financial rewards for vulnerability reports. Unsolicited demands for payment will be ignored and reported.
- **Out of Scope:**
  - Automated scanner output (Bandit/Ruff/Semgrep/etc.) without a working exploit or real impact.
  - Intentional local developer-tool behavior (e.g., running user-supplied local commands in a task runner, CLI, or test harness).
  - Theoretical issues requiring local code execution, compromised host environments, or non-default unsafe configurations.
- **Disclaimer:** This software is provided "AS IS", without warranty of any kind, as stated in the repository license. Valid fixes are credited via `Reported-by` in the commit history when requested.
