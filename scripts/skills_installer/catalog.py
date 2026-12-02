from __future__ import annotations

import os
from pathlib import Path
import re

from .errors import InstallError


RETIRED_NAMES = frozenset({
    "align-work", "execute-goal-loop", "mine-history-tool-landscapes", "agent-mail",
    "brief-linked-evidence", "map-technical-landscapes", "front-agent-orchestration",
    "responsive-coordinator",
})
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


def skill_source(repo: Path, name: str) -> str:
    return str(repo / "skills" / name)


def discover_catalog(repo: Path) -> list[str]:
    skills = repo / "skills"
    if skills.is_symlink() or not skills.is_dir():
        raise InstallError(f"unsafe repository skill directory: {skills}")
    result: list[str] = []
    for child in sorted(skills.iterdir(), key=lambda item: os.fsencode(item.name)):
        if NAME_RE.fullmatch(child.name) is None:
            continue
        if child.is_symlink() or not child.is_dir():
            continue
        entry = child / "SKILL.md"
        if entry.is_symlink() or not entry.is_file():
            continue
        result.append(child.name)
    if not result:
        raise InstallError("repository contains no installable skills")
    return result


def parse_names(values: list[str], option: str, catalog: set[str]) -> set[str]:
    result: set[str] = set()
    for value in values:
        for name in value.split(","):
            if not name or NAME_RE.fullmatch(name) is None:
                raise InstallError(f"{option} contains an invalid skill name: {name!r}")
            if name not in catalog:
                raise InstallError(f"{option} names an unknown skill: {name}")
            result.add(name)
    return result
