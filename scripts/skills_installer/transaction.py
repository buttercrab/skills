from __future__ import annotations

import os
from pathlib import Path
import stat

from .catalog import skill_source
from .errors import InstallError
from .hooks import Boundary, Hooks, Stage
from .journal import (
    BACKUP_PREFIX, ForeignJournal, Journal, Operation, Original, TransactionId, UnreadableJournal,
    archive_journal, backup_root, read_journal, write_journal,
)
from .paths import exact_link, fsync_directory, inspect_directory_chain


def build_transaction(repo: Path, selected: list[str], target_dirs: list[Path], txid: TransactionId) -> Journal:
    created: list[Path] = []
    operations: list[Operation] = []
    for target_dir in target_dirs:
        missing = inspect_directory_chain(target_dir, "skill target directory")
        root = backup_root(target_dir, txid)
        if os.path.lexists(root):
            raise InstallError(f"backup collision: {root}")
        target_operations: list[Operation] = []
        for name in selected:
            target = target_dir / name
            if exact_link(target, skill_source(repo, name)):
                continue
            if os.path.lexists(target) and not target.is_symlink():
                raise InstallError(f"refusing to replace user-owned non-link target: {target}")
            original = Original(os.readlink(target) if target.is_symlink() else None)
            target_operations.append(Operation(target, original))
        if target_operations:
            for path in missing:
                if path not in created:
                    created.append(path)
            operations.extend(target_operations)
    return Journal(txid, repo, tuple(created), tuple(operations))


def apply_transaction(journal: Journal, hooks: Hooks) -> None:
    for index, path in enumerate(journal.created_directories, 1):
        if os.path.lexists(path):
            info = path.lstat()
            if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
                raise InstallError(f"directory path changed during transaction: {path}")
            continue
        path.mkdir(mode=0o755)
        fsync_directory(path.parent)
        hooks.at(Boundary(Stage.AFTER_TARGET_DIR, index))
    for index, root in enumerate(journal.backup_roots(), 1):
        if os.path.lexists(root):
            raise InstallError(f"backup root appeared during transaction: {root}")
        root.mkdir(mode=0o700)
        if root.stat().st_dev != root.parent.stat().st_dev:
            raise InstallError(f"backup is not on the target filesystem: {root}")
        fsync_directory(root.parent)
        hooks.at(Boundary(Stage.AFTER_BACKUP_DIR, index))

    for index, operation in enumerate(journal.operations, 1):
        target = operation.target
        if not operation.original.is_at(target):
            raise InstallError(f"target changed after preflight: {target}")
        backup = journal.backup(operation)
        if operation.original.link is not None:
            os.replace(target, backup)
            fsync_directory(backup.parent)
            fsync_directory(target.parent)
        hooks.at(Boundary(Stage.AFTER_BACKUP, index))
        if os.path.lexists(target):
            raise InstallError(f"target unexpectedly exists before linking: {target}")
        os.symlink(journal.source(operation), target)
        fsync_directory(target.parent)
        hooks.at(Boundary(Stage.AFTER_LINK, index))
    hooks.at(Boundary(Stage.BEFORE_CLEANUP))


def rollback(journal: Journal, hooks: Hooks) -> None:
    for index, operation in enumerate(reversed(journal.operations), 1):
        hooks.at(Boundary(Stage.BEFORE_ROLLBACK, index))
        target = operation.target
        source = journal.source(operation)
        backup = journal.backup(operation)
        original_target = operation.original.link
        if original_target is None:
            if exact_link(target, source):
                target.unlink()
                fsync_directory(target.parent)
            elif os.path.lexists(target):
                raise InstallError(f"rollback refused concurrent target change: {target}")
            if os.path.lexists(backup):
                raise InstallError(f"unexpected backup for originally absent target: {backup}")
            continue

        if os.path.lexists(backup):
            if not backup.is_symlink() or os.readlink(backup) != original_target:
                raise InstallError(f"rollback backup changed: {backup}")
            if exact_link(target, source):
                target.unlink()
            elif os.path.lexists(target):
                if exact_link(target, original_target):
                    raise InstallError(f"rollback found both original and backup: {target}")
                raise InstallError(f"rollback refused concurrent target change: {target}")
            os.replace(backup, target)
            fsync_directory(backup.parent)
            fsync_directory(target.parent)
        elif not exact_link(target, original_target):
            raise InstallError(f"rollback cannot reconstruct original target: {target}")

    for path in reversed(journal.backup_roots()):
        if path.is_dir() and not path.is_symlink():
            try:
                path.rmdir()
                fsync_directory(path.parent)
            except OSError as exc:
                raise InstallError(f"rollback backup directory is not empty: {path}") from exc
        elif os.path.lexists(path):
            raise InstallError(f"unsafe rollback backup root: {path}")
    for path in reversed(journal.created_directories):
        if path.is_dir() and not path.is_symlink():
            try:
                path.rmdir()
                fsync_directory(path.parent)
            except OSError as exc:
                raise InstallError(f"rollback created directory is not empty: {path}") from exc
        elif os.path.lexists(path):
            raise InstallError(f"unsafe rollback directory: {path}")


def recover(journal_path: Path, repo: Path, target_dirs: tuple[Path, ...]) -> Path | None:
    if not os.path.lexists(journal_path):
        return None
    try:
        pending = read_journal(journal_path, repo)
    except ForeignJournal as exc:
        raise InstallError(
            f"the pending transaction journal {journal_path} belongs to the checkout at {exc.repository_root}; "
            f"run install.sh from that repository to recover it.",
            exc.outcome,
        ) from exc
    except UnreadableJournal as exc:
        backups = (
            ", ".join(exc.backup_roots) if exc.backup_roots
            else f"the {BACKUP_PREFIX}* directories in {', '.join(map(str, target_dirs))}"
        )
        raise InstallError(
            f"cannot recover the pending transaction journal {journal_path}: {exc}. "
            f"Restore the skill links from {backups}, then remove the journal.",
            exc.outcome,
        ) from exc
    rollback(pending, Hooks())
    return archive_journal(journal_path, "recovered", pending.transaction_id)


def commit(journal: Journal, journal_path: Path, hooks: Hooks) -> None:
    write_journal(journal_path, journal)
    try:
        hooks.at(Boundary(Stage.AFTER_JOURNAL))
        apply_transaction(journal, hooks)
    except BaseException as original_error:
        try:
            rollback(journal, hooks)
        except (InstallError, OSError) as rollback_error:
            raise InstallError(
                f"transaction failed and rollback failed; recovery journal preserved at {journal_path}: "
                f"original={original_error}; rollback={rollback_error}"
            ) from rollback_error
        try:
            archived = archive_journal(journal_path, "failed", journal.transaction_id)
        except (InstallError, OSError) as archive_error:
            raise InstallError(
                f"transaction failed; rollback completed; journal left at {journal_path}: "
                f"original={original_error}; archive={archive_error}"
            ) from original_error
        raise InstallError(
            f"transaction failed; rollback completed; journal preserved at {archived}: {original_error}"
        ) from original_error

    for root in journal.backup_roots():
        if root.is_dir() and not any(root.iterdir()):
            root.rmdir()
            fsync_directory(root.parent)
    journal_path.unlink()
    fsync_directory(journal_path.parent)
