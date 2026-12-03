from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Stage(Enum):
    AFTER_LOCK = "after-lock"
    AFTER_JOURNAL = "after-journal"
    AFTER_TARGET_DIR = "after-target-dir"
    AFTER_BACKUP_DIR = "after-backup-dir"
    AFTER_BACKUP = "after-backup"
    AFTER_LINK = "after-link"
    BEFORE_CLEANUP = "before-cleanup"
    BEFORE_ROLLBACK = "before-rollback"

    @property
    def indexed(self) -> bool:
        """Whether a run reaches this stage once per directory or operation rather than once."""
        return self in INDEXED_STAGES


INDEXED_STAGES = frozenset({
    Stage.AFTER_TARGET_DIR, Stage.AFTER_BACKUP_DIR, Stage.AFTER_BACKUP, Stage.AFTER_LINK, Stage.BEFORE_ROLLBACK,
})


@dataclass(frozen=True)
class Boundary:
    """A point a run reaches: its stage and, for an indexed stage, which directory or operation, from 1."""

    stage: Stage
    index: int | None = None

    def __post_init__(self) -> None:
        if self.stage.indexed != (self.index is not None) or (self.index is not None and self.index < 1):
            raise ValueError(f"{self.stage.value} takes {'an index from 1' if self.stage.indexed else 'no index'}")

    def __str__(self) -> str:
        return self.stage.value if self.index is None else f"{self.stage.value}:{self.index}"


class Hooks:
    """The boundaries of a run, as tests see them.

    The installer runs with this base class, which does nothing at a boundary. Tests pass a subclass
    to main() to fail, crash, interrupt or record the run at a boundary.
    """

    def at(self, boundary: Boundary) -> None:
        pass
