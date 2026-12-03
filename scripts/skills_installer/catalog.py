from __future__ import annotations

from collections import deque
import os
from pathlib import Path
import re

from outcome import Outcome

from .errors import InstallError


NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
FRONTMATTER_RE = re.compile(r"\A---\n(.*?\n)---\n", re.DOTALL)
TOP_LEVEL_KEY_RE = re.compile(r"[^\s#][^:]*:")
METADATA_ENTRY_RE = re.compile(r"  ([A-Za-z0-9_-]+): (\S.*)")
DEPENDENCY_SEPARATOR = ", "

Catalog = dict[str, tuple[str, ...]]
"""Each installable skill, in name order, mapped to the skills it depends on, in declared order."""


def skill_source(repo: Path, name: str) -> str:
    return str(repo / "skills" / name)


def skill_entries(repo: Path) -> dict[str, Path]:
    """Each installable skill's name, in byte order, mapped to its SKILL.md."""
    skills = repo / "skills"
    if skills.is_symlink() or not skills.is_dir():
        raise InstallError(f"unsafe repository skill directory: {skills}")
    try:
        children = sorted(skills.iterdir(), key=lambda item: os.fsencode(item.name))
    except OSError as exc:
        raise InstallError(f"cannot read repository skill directory: {exc}", Outcome.INCOMPLETE) from exc
    entries: dict[str, Path] = {}
    for child in children:
        if NAME_RE.fullmatch(child.name) is None:
            continue
        if child.is_symlink() or not child.is_dir():
            continue
        entry = child / "SKILL.md"
        if entry.is_symlink() or not entry.is_file():
            continue
        entries[child.name] = entry
    if not entries:
        raise InstallError("repository contains no installable skills")
    return entries


def declared_dependencies(text: str) -> tuple[str, ...]:
    """Decode `metadata.dependencies` from a SKILL.md, accepting exactly one form.

    The frontmatter holds at most one top-level `metadata:` line, followed by two-space
    `key: value` lines up to the next top-level key. The `dependencies` value lists skill names
    separated by ", ". Any other line inside the block, blank and comment lines included, any other
    shape of metadata, a repeated key, or an item that is not a bare skill name is refused.
    """
    frontmatter = FRONTMATTER_RE.match(text)
    if frontmatter is None:
        raise InstallError("SKILL.md has no frontmatter")
    seen_metadata = False
    in_metadata = False
    declared: str | None = None
    for line in frontmatter.group(1).splitlines():
        if TOP_LEVEL_KEY_RE.match(line):
            in_metadata = False
            if line.split(":", 1)[0].strip().strip("\"'") == "metadata":
                if line != "metadata:" or seen_metadata:
                    raise InstallError(f"unsupported metadata line: {line!r}")
                seen_metadata = in_metadata = True
            continue
        if not in_metadata:
            continue
        entry = METADATA_ENTRY_RE.fullmatch(line)
        if entry is None:
            raise InstallError(f"unsupported metadata line: {line!r}")
        if entry.group(1) == "dependencies":
            if declared is not None:
                raise InstallError("metadata declares dependencies twice")
            declared = entry.group(2)
    if declared is None:
        return ()
    dependencies = tuple(declared.split(DEPENDENCY_SEPARATOR))
    for dependency in dependencies:
        if NAME_RE.fullmatch(dependency) is None:
            raise InstallError(f"invalid declared dependency: {dependency!r}")
    return dependencies


def discover_catalog(repo: Path) -> Catalog:
    entries = skill_entries(repo)
    catalog: Catalog = {}
    for name, entry in entries.items():
        try:
            text = entry.read_text(encoding="utf-8")
        except OSError as exc:
            raise InstallError(f"cannot read {entry}: {exc}", Outcome.INCOMPLETE) from exc
        try:
            dependencies = declared_dependencies(text)
        except InstallError as exc:
            raise InstallError(f"{entry}: {exc}") from exc
        for dependency in dependencies:
            if dependency not in entries:
                raise InstallError(f"{name} declares a dependency that is not an installable skill: {dependency}")
        catalog[name] = dependencies
    return catalog


def closure(catalog: Catalog, names: set[str]) -> dict[str, str | None]:
    """Map every skill that names needs, directly or through dependencies, to the skill that first
    required it, or to None when it is one of names. Breadth-first, so O(skills + dependencies)."""
    required_by: dict[str, str | None] = dict.fromkeys(sorted(names))
    queue = deque(required_by)
    while queue:
        name = queue.popleft()
        for dependency in catalog[name]:
            if dependency not in required_by:
                required_by[dependency] = name
                queue.append(dependency)
    return required_by


def parse_names(values: list[str], option: str, catalog: set[str]) -> set[str]:
    result: set[str] = set()
    for value in values:
        for name in value.split(","):
            if not name or NAME_RE.fullmatch(name) is None:
                raise InstallError(f"{option} contains an invalid skill name: {name!r}", Outcome.INCOMPLETE)
            if name not in catalog:
                raise InstallError(f"{option} names an unknown skill: {name}", Outcome.INCOMPLETE)
            result.add(name)
    return result
