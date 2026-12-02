from __future__ import annotations

from collections.abc import Mapping
import os
import sys
import time
from typing import NamedTuple

from .errors import InstallError


class FaultHooks(NamedTuple):
    crash_at: str | None
    fail_at: str | None
    hold_at: str | None
    hold_seconds: float
    hold_lock_seconds: str | None
    fail_rollback_at: str | None

    @classmethod
    def from_env(cls, environ: Mapping[str, str]) -> FaultHooks:
        return cls(
            crash_at=environ.get("SKILLS_INSTALL_CRASH_AT"),
            fail_at=environ.get("SKILLS_INSTALL_FAIL_AT"),
            hold_at=environ.get("SKILLS_INSTALL_HOLD_AT"),
            hold_seconds=float(environ.get("SKILLS_INSTALL_HOLD_SECONDS", "10")),
            hold_lock_seconds=environ.get("SKILLS_INSTALL_HOLD_LOCK_SECONDS"),
            fail_rollback_at=environ.get("SKILLS_INSTALL_FAIL_ROLLBACK_AT"),
        )

    @classmethod
    def none(cls) -> FaultHooks:
        return cls(None, None, None, 0.0, None, None)

    def at(self, boundary: str) -> None:
        if self.crash_at == boundary:
            os._exit(97)
        if self.fail_at == boundary:
            raise InstallError(f"injected installer failure at {boundary}")
        if self.hold_at == boundary:
            time.sleep(self.hold_seconds)

    def hold_lock(self) -> None:
        if self.hold_lock_seconds:
            print("installer lock held", file=sys.stderr, flush=True)
            time.sleep(float(self.hold_lock_seconds))

    def before_rollback_step(self, index: int) -> None:
        if self.fail_rollback_at == str(index):
            raise InstallError(f"injected rollback failure at operation {index}")
