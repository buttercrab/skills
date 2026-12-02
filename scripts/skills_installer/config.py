from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import NamedTuple
import uuid

from .errors import InstallError
from .paths import canonical_absolute, inspect_directory_chain


class Target(NamedTuple):
    env_var: str
    home_path: str
    label: str


TARGETS = (
    Target("AGENT_SKILLS_DIR", ".agents/skills", "Agent skill directory"),
    Target("CODEX_SKILLS_DIR", ".codex/skills", "Codex skill directory"),
    Target("CLAUDE_SKILLS_DIR", ".claude/skills", "Claude skill directory"),
)


class InstallConfig(NamedTuple):
    target_dirs: tuple[Path, ...]
    state_dir: Path
    transaction_id: str

    @classmethod
    def from_env(cls, environ: Mapping[str, str]) -> InstallConfig:
        home = canonical_absolute(environ.get("HOME", str(Path.home())), "HOME")
        target_dirs = tuple(
            canonical_absolute(environ.get(target.env_var, str(home / target.home_path)), target.label)
            for target in TARGETS
        )
        for index, directory in enumerate(target_dirs):
            for other in target_dirs[:index]:
                if directory == other:
                    raise InstallError("Skill directories must be distinct")
                if directory in other.parents or other in directory.parents:
                    raise InstallError("Skill directories must not overlap")
            inspect_directory_chain(directory, "Skill directory")
        state_dir = canonical_absolute(
            environ.get("SKILLS_INSTALL_STATE_DIR", str(home / ".skills-install-state")),
            "installer state directory",
        )
        return cls(target_dirs, state_dir, environ.get("SKILLS_INSTALL_TXID", str(uuid.uuid4())))
