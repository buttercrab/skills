"""The outcome codes of docs/exit-codes.md, the one exit-code table every program follows."""
from __future__ import annotations

from pathlib import Path
import re

TABLE = Path(__file__).resolve().parents[1] / "docs" / "exit-codes.md"
CODES = {
    outcome: int(code)
    for code, outcome in re.findall(r"^\| (\d+) \| `([a-z]+)` \|", TABLE.read_text(encoding="utf-8"), re.MULTILINE)
}
if set(CODES) != {"passed", "failed", "incomplete"} or len(set(CODES.values())) != len(CODES):
    raise ValueError(f"{TABLE} must give passed, failed and incomplete one distinct code each: {CODES}")
PASSED, FAILED, INCOMPLETE = CODES["passed"], CODES["failed"], CODES["incomplete"]
