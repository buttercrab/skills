from __future__ import annotations

from outcome import Outcome


class InstallError(RuntimeError):
    """A failure the installer reports; INCOMPLETE when it could not read its input or arguments."""

    def __init__(self, message: str, outcome: Outcome = Outcome.FAILED) -> None:
        super().__init__(message)
        self.outcome = outcome
