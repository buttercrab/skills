#!/usr/bin/env python3
"""Selective, recoverable skill installer and owned-link migration."""

from __future__ import annotations

import argparse
from enum import Enum
import fcntl
import json
import os
from pathlib import Path
import re
import signal
import stat
import sys
import time
from typing import NamedTuple
import uuid


JOURNAL_VERSION = "skills-install-transaction/v2"
LEGACY_JOURNAL_VERSION = "skills-install-transaction/v1"
RETIRED_NAMES = frozenset({
    "align-work", "execute-goal-loop", "mine-history-tool-landscapes", "agent-mail",
    "brief-linked-evidence", "map-technical-landscapes", "front-agent-orchestration",
    "responsive-coordinator",
})
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


class Target(NamedTuple):
    env_var: str
    home_path: str
    label: str


TARGETS = (
    Target("AGENT_SKILLS_DIR", ".agents/skills", "Agent skill directory"),
    Target("CODEX_SKILLS_DIR", ".codex/skills", "Codex skill directory"),
    Target("CLAUDE_SKILLS_DIR", ".claude/skills", "Claude skill directory"),
)
TX_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,79}$")


class InstallError(RuntimeError):
    pass


def lexists(path: Path) -> bool:
    return os.path.lexists(path)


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
        if lexists(current):
            info = current.lstat()
            if stat.S_ISLNK(info.st_mode):
                raise InstallError(f"{label} contains a symlink component: {current}")
            if not stat.S_ISDIR(info.st_mode):
                raise InstallError(f"{label} contains a non-directory component: {current}")
        else:
            missing.append(current)
    return missing


def make_missing_directories(paths: list[Path], boundary) -> None:
    for index, path in enumerate(paths, 1):
        if lexists(path):
            info = path.lstat()
            if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
                raise InstallError(f"directory path changed during transaction: {path}")
            continue
        path.mkdir(mode=0o755)
        fsync_directory(path.parent)
        boundary(f"after-target-dir:{index}")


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


def strict_json(path: Path) -> dict:
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise InstallError(f"unsafe transaction journal: {path}")

    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise InstallError(f"duplicate journal key: {key}")
            result[key] = value
        return result

    try:
        value = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=pairs)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise InstallError(f"invalid transaction journal: {exc}") from exc
    if not isinstance(value, dict):
        raise InstallError("transaction journal root must be an object")
    return value


def write_journal(path: Path, journal: Journal) -> None:
    payload = (json.dumps(journal.to_json(), sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    temporary = path.parent / f".{path.name}.{uuid.uuid4().hex}.tmp"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(temporary, flags, 0o600)
    try:
        with os.fdopen(descriptor, "wb", closefd=False) as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
    finally:
        os.close(descriptor)
    os.replace(temporary, path)
    fsync_directory(path.parent)


def archive_journal(path: Path, prefix: str, txid: str) -> Path:
    destination = path.parent / f"{prefix}-{txid}.json"
    if lexists(destination):
        raise InstallError(f"journal archive collision: {destination}")
    os.replace(path, destination)
    fsync_directory(path.parent)
    return destination


def exact_link(path: Path, target: str) -> bool:
    return path.is_symlink() and os.readlink(path) == target


def owned_retired_link(path: Path, source: str) -> bool:
    """Compare lexically: retired sources may be absent and links may be relative."""
    if not path.is_symlink():
        return False
    return canonical_absolute(path.parent / os.readlink(path), "retired link") == Path(source)


def skill_source(repo: Path, name: str) -> str:
    return str(repo / "skills" / name)


def backup_root(target_dir: Path, txid: str) -> Path:
    return target_dir / f".skills-install-backup-{txid}"


class Action(Enum):
    INSTALL = "install"
    RETIRE = "retire"


class Original(NamedTuple):
    link: str | None

    def to_json(self) -> dict:
        if self.link is None:
            return {"kind": "absent"}
        return {"kind": "symlink", "target": self.link}

    def is_at(self, target: Path) -> bool:
        if self.link is None:
            return not lexists(target)
        return exact_link(target, self.link)


class Operation(NamedTuple):
    action: Action
    target: Path
    original: Original

    @property
    def name(self) -> str:
        return self.target.name


class Journal(NamedTuple):
    transaction_id: str
    repo: Path
    created_directories: tuple[Path, ...]
    operations: tuple[Operation, ...]

    def source(self, operation: Operation) -> str:
        return skill_source(self.repo, operation.name)

    def backup(self, operation: Operation) -> Path:
        return backup_root(operation.target.parent, self.transaction_id) / operation.name

    def backup_roots(self) -> list[Path]:
        return list(dict.fromkeys(
            backup_root(operation.target.parent, self.transaction_id) for operation in self.operations
        ))

    def to_json(self) -> dict:
        return {
            "schema_version": JOURNAL_VERSION,
            "transaction_id": self.transaction_id,
            "repository_root": str(self.repo),
            "created_directories": [str(path) for path in self.created_directories],
            "backup_roots": [str(path) for path in self.backup_roots()],
            "operations": [
                {
                    "name": operation.name,
                    "action": operation.action.value,
                    "source": self.source(operation),
                    "target": str(operation.target),
                    "backup": str(self.backup(operation)),
                    "original": operation.original.to_json(),
                }
                for operation in self.operations
            ],
        }

    @classmethod
    def from_json(cls, value: dict, repo: Path) -> Journal:
        expected = {
            "schema_version", "transaction_id", "repository_root",
            "created_directories", "backup_roots", "operations",
        }
        version = value.get("schema_version")
        if set(value) != expected or not isinstance(version, str) or version not in {JOURNAL_VERSION, LEGACY_JOURNAL_VERSION}:
            raise InstallError("closed transaction journal fields differ")
        if value.get("repository_root") != str(repo):
            raise InstallError("pending transaction belongs to another repository")
        txid = value.get("transaction_id")
        if not isinstance(txid, str) or TX_RE.fullmatch(txid) is None:
            raise InstallError("invalid journal transaction ID")
        for field in ("created_directories", "backup_roots", "operations"):
            if not isinstance(value.get(field), list):
                raise InstallError(f"journal {field} must be a list")
        operations: list[Operation] = []
        targets = set()
        roots = set()
        parents = set()
        for item in value["operations"]:
            fields = {"name", "source", "target", "backup", "original"}
            if version == JOURNAL_VERSION:
                fields.add("action")
            if not isinstance(item, dict) or set(item) != fields:
                raise InstallError("invalid journal operation")
            name = item.get("name")
            if not isinstance(name, str) or NAME_RE.fullmatch(name) is None:
                raise InstallError("invalid journal skill name")
            action = item.get("action", Action.INSTALL.value)
            if not isinstance(action, str) or action not in {member.value for member in Action}:
                raise InstallError("invalid journal operation action")
            original = item.get("original")
            if (not isinstance(original, dict) or not isinstance(original.get("kind"), str)
                    or original.get("kind") not in {"absent", "symlink"}):
                raise InstallError("invalid journal original target")
            if original["kind"] == "absent" and set(original) != {"kind"}:
                raise InstallError("invalid absent journal target")
            if original["kind"] == "symlink" and (
                set(original) != {"kind", "target"} or not isinstance(original["target"], str)
                or "\x00" in original["target"]
            ):
                raise InstallError("invalid symlink journal target")
            for field in ("source", "target", "backup"):
                if not isinstance(item[field], str):
                    raise InstallError(f"journal {field} must be a string")
                path = canonical_absolute(item[field], f"journal {field}")
                if str(path) != item[field]:
                    raise InstallError(f"journal {field} is not normalized")
            operation = Operation(Action(action), Path(item["target"]), Original(original.get("target")))
            root = backup_root(operation.target.parent, txid)
            if operation.name != name or item["source"] != skill_source(repo, name):
                raise InstallError("journal skill paths differ")
            if item["backup"] != str(root / name) or operation.target in targets:
                raise InstallError("journal backup path or duplicate target differs")
            if operation.action is Action.RETIRE and (
                name not in RETIRED_NAMES or operation.original.link is None
                or canonical_absolute(operation.target.parent / operation.original.link, "retired original")
                != Path(item["source"])
            ):
                raise InstallError("journal retirement is not an owned retired link")
            operations.append(operation)
            targets.add(operation.target)
            roots.add(str(root))
            parents.add(operation.target.parent)
        for field in ("created_directories", "backup_roots"):
            items = value[field]
            if any(not isinstance(item, str) for item in items) or len(set(items)) != len(items):
                raise InstallError(f"invalid journal {field}")
            for item in items:
                if str(canonical_absolute(item, field)) != item:
                    raise InstallError(f"journal {field} is not normalized")
        if set(value["backup_roots"]) != roots:
            raise InstallError("journal backup roots differ from operations")
        if any(not any(Path(item) == parent or Path(item) in parent.parents for parent in parents)
               for item in value["created_directories"]):
            raise InstallError("journal created directory is outside target ancestors")
        return cls(txid, repo, tuple(Path(item) for item in value["created_directories"]), tuple(operations))


def rollback(journal: Journal, *, inject_failure: bool) -> None:
    fail_at = os.environ.get("SKILLS_INSTALL_FAIL_ROLLBACK_AT") if inject_failure else None
    for index, operation in enumerate(reversed(journal.operations), 1):
        if fail_at == str(index):
            raise InstallError(f"injected rollback failure at operation {index}")
        target = operation.target
        source = journal.source(operation)
        backup = journal.backup(operation)
        original_target = operation.original.link
        if original_target is None:
            if exact_link(target, source):
                target.unlink()
                fsync_directory(target.parent)
            elif lexists(target):
                raise InstallError(f"rollback refused concurrent target change: {target}")
            if lexists(backup):
                raise InstallError(f"unexpected backup for originally absent target: {backup}")
            continue

        if lexists(backup):
            if not backup.is_symlink() or os.readlink(backup) != original_target:
                raise InstallError(f"rollback backup changed: {backup}")
            if operation.action is Action.INSTALL and exact_link(target, source):
                target.unlink()
            elif lexists(target):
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
        elif lexists(path):
            raise InstallError(f"unsafe rollback backup root: {path}")
    for path in reversed(journal.created_directories):
        if path.is_dir() and not path.is_symlink():
            try:
                path.rmdir()
                fsync_directory(path.parent)
            except OSError as exc:
                raise InstallError(f"rollback created directory is not empty: {path}") from exc
        elif lexists(path):
            raise InstallError(f"unsafe rollback directory: {path}")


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


def make_boundary():
    fail_at = os.environ.get("SKILLS_INSTALL_FAIL_AT")
    crash_at = os.environ.get("SKILLS_INSTALL_CRASH_AT")
    hold_at = os.environ.get("SKILLS_INSTALL_HOLD_AT")
    hold_seconds = float(os.environ.get("SKILLS_INSTALL_HOLD_SECONDS", "10"))

    def boundary(name: str) -> None:
        if crash_at == name:
            os._exit(97)
        if fail_at == name:
            raise InstallError(f"injected installer failure at {name}")
        if hold_at == name:
            time.sleep(hold_seconds)

    return boundary


def acquire_lock(state_dir: Path):
    lock_path = state_dir / "lock"
    if lock_path.is_symlink():
        raise InstallError(f"unsafe installer lock: {lock_path}")
    descriptor = os.open(
        lock_path,
        os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0),
        0o600,
    )
    info = os.fstat(descriptor)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid():
        os.close(descriptor)
        raise InstallError(f"unsafe installer lock: {lock_path}")
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        os.close(descriptor)
        raise InstallError("another installer transaction holds the all-target lock") from exc
    return descriptor



def build_transaction(
    repo: Path,
    selected: list[str],
    target_dirs: list[Path],
    txid: str,
    *,
    migrate: bool = False,
) -> Journal:
    created: list[Path] = []
    operations: list[Operation] = []
    for target_dir in target_dirs:
        missing = inspect_directory_chain(target_dir, "skill target directory")
        root = backup_root(target_dir, txid)
        if lexists(root):
            raise InstallError(f"backup collision: {root}")
        target_operations: list[Operation] = []
        for name in selected:
            target = target_dir / name
            if exact_link(target, skill_source(repo, name)):
                continue
            if lexists(target) and not target.is_symlink():
                raise InstallError(f"refusing to replace user-owned non-link target: {target}")
            original = Original(os.readlink(target) if target.is_symlink() else None)
            target_operations.append(Operation(Action.INSTALL, target, original))
        if migrate:
            for name in sorted(RETIRED_NAMES):
                target = target_dir / name
                if not lexists(target):
                    continue
                if not owned_retired_link(target, skill_source(repo, name)):
                    print(f"Skipping retirement of user-owned target: {target}", file=sys.stderr)
                    continue
                target_operations.append(Operation(Action.RETIRE, target, Original(os.readlink(target))))
        if target_operations:
            for path in missing:
                if path not in created:
                    created.append(path)
            operations.extend(target_operations)
    return Journal(txid, repo, tuple(created), tuple(operations))


def apply_transaction(journal: Journal, boundary) -> None:
    make_missing_directories(list(journal.created_directories), boundary)
    for index, root in enumerate(journal.backup_roots(), 1):
        if lexists(root):
            raise InstallError(f"backup root appeared during transaction: {root}")
        root.mkdir(mode=0o700)
        if root.stat().st_dev != root.parent.stat().st_dev:
            raise InstallError(f"backup is not on the target filesystem: {root}")
        fsync_directory(root.parent)
        boundary(f"after-backup-dir:{index}")

    for index, operation in enumerate(journal.operations, 1):
        target = operation.target
        if not operation.original.is_at(target):
            raise InstallError(f"target changed after preflight: {target}")
        backup = journal.backup(operation)
        if operation.original.link is not None:
            os.replace(target, backup)
            fsync_directory(backup.parent)
            fsync_directory(target.parent)
        boundary(f"after-backup:{index}")
        if lexists(target):
            raise InstallError(f"target unexpectedly exists before linking: {target}")
        if operation.action is Action.RETIRE:
            boundary(f"after-retire:{index}")
            continue
        os.symlink(journal.source(operation), target)
        fsync_directory(target.parent)
        boundary(f"after-link:{index}")
    boundary("before-cleanup")


def install(args) -> int:
    repo = Path(args.repo).resolve(strict=True)
    names = set(discover_catalog(repo))
    if args.list_mode:
        if args.only or args.exclude or args.migrate:
            raise InstallError("--list cannot be combined with --only, --exclude, or --migrate")
        for name in sorted(names):
            print(name)
        return 0

    only = parse_names(args.only, "--only", names)
    excluded = parse_names(args.exclude, "--exclude", names)
    selected = sorted((only if args.only else names) - excluded)
    migrate = args.migrate or not (args.only or args.exclude)
    if not selected and not migrate:
        print("No skills selected; no target directories changed.")
        return 0

    for name in selected:
        source = repo / "skills" / name
        if source.is_symlink() or not source.is_dir() or not (source / "SKILL.md").is_file():
            raise InstallError(f"selected source failed preflight: {source}")
    home = canonical_absolute(os.environ.get("HOME", str(Path.home())), "HOME")
    target_dirs = [
        canonical_absolute(os.environ.get(target.env_var, str(home / target.home_path)), target.label)
        for target in TARGETS
    ]
    for index, directory in enumerate(target_dirs):
        for other in target_dirs[:index]:
            if directory == other:
                raise InstallError("Skill directories must be distinct")
            if directory in other.parents or other in directory.parents:
                raise InstallError("Skill directories must not overlap")
        inspect_directory_chain(directory, "Skill directory")

    state_dir = canonical_absolute(
        os.environ.get("SKILLS_INSTALL_STATE_DIR", str(home / ".skills-install-state")),
        "installer state directory",
    )
    ensure_private_state_directory(state_dir)
    lock_descriptor = acquire_lock(state_dir)
    boundary = make_boundary()
    journal_path = state_dir / "journal.json"
    try:
        boundary("after-lock")
        hold = os.environ.get("SKILLS_INSTALL_HOLD_LOCK_SECONDS")
        if hold:
            print("installer lock held", file=sys.stderr, flush=True)
            time.sleep(float(hold))

        if lexists(journal_path):
            pending = Journal.from_json(strict_json(journal_path), repo)
            rollback(pending, inject_failure=False)
            archived = archive_journal(journal_path, "recovered", pending.transaction_id)
            print(f"Recovered interrupted installer transaction; journal: {archived}")

        txid = os.environ.get("SKILLS_INSTALL_TXID", str(uuid.uuid4()))
        if TX_RE.fullmatch(txid) is None:
            raise InstallError("SKILLS_INSTALL_TXID is invalid")
        transaction = build_transaction(repo, selected, target_dirs, txid, migrate=migrate)
        if not transaction.operations:
            print("Selected skills are already installed; no migration operations requested or needed.")
            return 0

        write_journal(journal_path, transaction)
        try:
            boundary("after-journal")
            apply_transaction(transaction, boundary)
        except BaseException as original_error:
            try:
                rollback(transaction, inject_failure=True)
            except (InstallError, OSError) as rollback_error:
                raise InstallError(
                    f"transaction failed and rollback failed; recovery journal preserved at {journal_path}: "
                    f"original={original_error}; rollback={rollback_error}"
                ) from rollback_error
            try:
                archived = archive_journal(journal_path, "failed", txid)
            except (InstallError, OSError) as archive_error:
                raise InstallError(
                    f"transaction failed; rollback completed; journal left at {journal_path}: "
                    f"original={original_error}; archive={archive_error}"
                ) from original_error
            raise InstallError(
                f"transaction failed; rollback completed; journal preserved at {archived}: {original_error}"
            ) from original_error

        for root in transaction.backup_roots():
            if root.is_dir() and not any(root.iterdir()):
                root.rmdir()
                fsync_directory(root.parent)
        journal_path.unlink()
        fsync_directory(journal_path.parent)
        print(
            f"Installed {len(selected)} selected skills into {', '.join(map(str, target_dirs))}. "
            f"Retired {sum(op.action is Action.RETIRE for op in transaction.operations)} owned links."
        )
        retained = [path for path in transaction.backup_roots() if path.is_dir()]
        for path in retained:
            print(f"Retained same-filesystem backup: {path}")
        return 0
    finally:
        fcntl.flock(lock_descriptor, fcntl.LOCK_UN)
        os.close(lock_descriptor)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, help=argparse.SUPPRESS)
    parser.add_argument("--list", dest="list_mode", action="store_true", help="list installable skill names")
    parser.add_argument("--only", action="append", default=[], metavar="NAME[,NAME]", help="install only named skills")
    parser.add_argument("--exclude", action="append", default=[], metavar="NAME[,NAME]", help="exclude named skills")
    parser.add_argument(
        "--migrate", action="store_true",
        help="also retire links owned by this repository for retired skills; "
             "enabled by default only when neither --only nor --exclude is given; "
             "foreign links and real directories are preserved",
    )
    args = parser.parse_args(argv)

    def interrupted(signum, _frame):
        raise InstallError(f"installer interrupted by signal {signum}")

    for name in ("SIGINT", "SIGTERM", "SIGHUP"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), interrupted)
    try:
        return install(args)
    except (InstallError, OSError, ValueError) as exc:
        print(f"install.sh: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
