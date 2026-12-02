"""Credential-like content that agent-history must never write or publish."""
from __future__ import annotations

import re

SECRET_RE = re.compile(
    r"(?:-----BEGIN [A-Z ]*PRIVATE KEY-----|github_pat_[A-Za-z0-9_]{16,}|"
    r"(?:sk|ghp|xox[baprs])[-_][A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}|"
    r"(?:token|password|secret|api[_-]?key)\s*[:=]\s*[^\s,}]{8,})",
    re.I,
)
