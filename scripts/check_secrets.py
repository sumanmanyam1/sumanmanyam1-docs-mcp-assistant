"""Scan repository files for accidental secrets or hard-coded AWS model/region IDs."""

from __future__ import annotations

import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

SKIP_DIRS = frozenset({".venv", ".git", "__pycache__", ".pytest_cache"})

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("AWS Access Key ID", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("Private Key Header", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    (
        "Bearer Token Literal",
        re.compile(r"Bearer\s+eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    ),
)

CODE_DIRS = ("common", "server", "assistant")
HARDCODED_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Hard-coded Claude model id", re.compile(r"(?:anthropic|us\.anthropic|apac\.anthropic)\.claude")),
    ("Hard-coded AWS region", re.compile(r"\b(?:ap-south-1|us-east-1|us-west-2|eu-west-1)\b")),
)


def scan_repository(root: Path = PROJECT_ROOT) -> list[str]:
    """Return list of human-readable finding strings (empty means clean)."""
    findings: list[str] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path == Path(__file__).resolve():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue

        rel = path.relative_to(root)
        for label, pattern in SECRET_PATTERNS:
            if pattern.search(text):
                findings.append(f"{rel}: matched {label}")

        if path.suffix == ".py" and path.parts and rel.parts[0] in CODE_DIRS:
            for label, pattern in HARDCODED_PATTERNS:
                if pattern.search(text):
                    findings.append(f"{rel}: matched {label}")
    return findings


def main() -> int:
    findings = scan_repository()
    if findings:
        for item in findings:
            print(f"FINDING: {item}", file=sys.stderr)
        return 1
    print("Secrets and hard-coded config scan: CLEAN")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
