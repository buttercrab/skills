"""The exit-code table of docs/exit-codes.md, shared by the installer and tools/validation."""

from enum import IntEnum


class Outcome(IntEnum):
    PASSED = 0
    FAILED = 1
    INCOMPLETE = 2
