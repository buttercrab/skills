from __future__ import annotations

import contextlib
import fcntl
import os
from pathlib import Path
import stat

from .errors import InstallError
from .paths import fsync_directory, inspect_directory_chain


def ensure_private_state_directory(path: Path) -> None:
    missing = inspect_directory_chain(path, "installer state directory")
    for item in missing:
        item.mkdir(mode=0o700)
        fsync_directory(item.parent)
    if path.is_symlink() or not path.is_dir():
        raise InstallError(f"unsafe installer state directory: {path}")
    info = path.stat()
    if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077:
        raise InstallError(f"installer state directory must be user-owned mode 0700: {path}")


@contextlib.contextmanager
def installer_lock(state_dir: Path):
    lock_path = state_dir / "lock"
    if lock_path.is_symlink():
        raise InstallError(f"unsafe installer lock: {lock_path}")
    descriptor = os.open(
        lock_path,
        os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0),
        0o600,
    )
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid():
            raise InstallError(f"unsafe installer lock: {lock_path}")
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise InstallError("another installer transaction holds the all-target lock") from exc
        try:
            yield
        finally:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
    finally:
        os.close(descriptor)
