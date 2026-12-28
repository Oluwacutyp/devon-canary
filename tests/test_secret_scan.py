"""No secret-shaped literals in tracked files (owner alarm 2026-12-28).

Fixtures must construct fake tokens dynamically so scanners and humans
never see a credential-shaped string in the public repo. The scan
reports file + pattern name only, never the matched value.
"""
import os
import re
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PATTERNS = {
    "telegram_token_shape": re.compile(rb"\b\d{5,10}:[A-Za-z0-9_-]{25,}\b"),
    "groq_key_shape": re.compile(rb"\bgsk_[A-Za-z0-9]{20,}\b"),
    "github_token_shape": re.compile(rb"\b(ghp|gho|github_pat)_[A-Za-z0-9_]{20,}\b"),
    "openai_key_shape": re.compile(rb"\bsk-[A-Za-z0-9_-]{20,}\b"),
    "devon_api_key_shape": re.compile(rb"\bdvk_[A-Za-z0-9_-]{16,}\b"),
    "aws_key_shape": re.compile(rb"\bAKIA[A-Z0-9]{16}\b"),
    "private_key_block": re.compile(rb"BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY"),
}


def _tracked():
    out = subprocess.check_output(["git", "-C", ROOT, "ls-files"], text=True)
    return [f for f in out.splitlines() if f != "tests/test_secret_scan.py"]


def test_no_secret_shaped_literals_in_tracked_files():
    hits = []
    for rel in _tracked():
        with open(os.path.join(ROOT, rel), "rb") as fh:
            data = fh.read()
        for name, pat in PATTERNS.items():
            if pat.search(data):
                hits.append(f"{rel}: {name}")
    assert not hits, "secret-shaped literals: " + "; ".join(hits)


def test_gitignore_covers_secret_files():
    text = open(os.path.join(ROOT, ".gitignore")).read()
    for needle in (".env", "*.key", "*secret*", "owner-key"):
        assert needle in text, f".gitignore missing {needle}"
