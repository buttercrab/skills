from __future__ import annotations

import os
from pathlib import Path
import stat

from .errors import InstallError


def fsync_directory(path: Path) -> None:
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def canonical_absolute(value: str | Path, label: str) -> Path:
    text = os.fspath(value)
    if "\x00" in text:
        raise InstallError(f"{label} contains NUL")
    path = Path(os.path.abspath(os.path.expanduser(text)))
    if not path.is_absolute():
        raise InstallError(f"{label} must be absolute")
    return path


def inspect_directory_chain(path: Path, label: str) -> list[Path]:
    """Reject symlink or non-directory components and return absent directories."""
    path = canonical_absolute(path, label)
    current = Path(path.anchor)
    missing: list[Path] = []
    for part in path.parts[1:]:
        current = current / part
        if os.path.lexists(current):
            info = current.lstat()
            if stat.S_ISLNK(info.st_mode):
                raise InstallError(f"{label} contains a symlink component: {current}")
            if not stat.S_ISDIR(info.st_mode):
                raise InstallError(f"{label} contains a non-directory component: {current}")
        else:
            missing.append(current)
    return missing


def exact_link(path: Path, target: str) -> bool:
    return path.is_symlink() and os.readlink(path) == target
