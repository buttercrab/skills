from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import stat
from typing import NamedTuple
import uuid

from outcome import Outcome

from .catalog import NAME_RE, skill_source
from .errors import InstallError
from .paths import canonical_absolute, exact_link, fsync_directory


JOURNAL_VERSION = "skills-install-transaction/v3"
BACKUP_PREFIX = ".skills-install-backup-"
TX_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,79}$")


@dataclass(frozen=True)
class TransactionId:
    """One installer transaction: 1 to 80 ASCII letters, digits and hyphens, not starting with a hyphen.

    Construction validates, so every TransactionId names a valid backup directory and journal archive.
    """

    value: str

    def __post_init__(self) -> None:
        if not isinstance(self.value, str) or TX_RE.fullmatch(self.value) is None:
            raise InstallError(f"invalid transaction ID: {self.value!r}")

    @classmethod
    def new(cls) -> TransactionId:
        return cls(str(uuid.uuid4()))

    @classmethod
    def parse(cls, value: object) -> TransactionId:
        """Decode an untyped value, such as a journal field."""
        return cls(value)


def backup_root(target_dir: Path, txid: TransactionId) -> Path:
    return target_dir / f"{BACKUP_PREFIX}{txid.value}"


class Original(NamedTuple):
    link: str | None

    def to_json(self) -> dict:
        if self.link is None:
            return {"kind": "absent"}
        return {"kind": "symlink", "target": self.link}

    def is_at(self, target: Path) -> bool:
        if self.link is None:
            return not os.path.lexists(target)
        return exact_link(target, self.link)


class Operation(NamedTuple):
    target: Path
    original: Original

    @property
    def name(self) -> str:
        return self.target.name


class Journal(NamedTuple):
    transaction_id: TransactionId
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
            "transaction_id": self.transaction_id.value,
            "repository_root": str(self.repo),
            "created_directories": [str(path) for path in self.created_directories],
            "backup_roots": [str(path) for path in self.backup_roots()],
            "operations": [
                {
                    "name": operation.name,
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
        if set(value) != expected or value.get("schema_version") != JOURNAL_VERSION:
            raise InstallError("closed transaction journal fields differ")
        repository_root = value.get("repository_root")
        if not isinstance(repository_root, str):
            raise InstallError("invalid journal repository root")
        if repository_root != str(repo):
            raise ForeignJournal(repository_root)
        txid = TransactionId.parse(value.get("transaction_id"))
        for field in ("created_directories", "backup_roots", "operations"):
            if not isinstance(value.get(field), list):
                raise InstallError(f"journal {field} must be a list")
        operations: list[Operation] = []
        targets = set()
        roots = set()
        parents = set()
        for item in value["operations"]:
            if not isinstance(item, dict) or set(item) != {"name", "source", "target", "backup", "original"}:
                raise InstallError("invalid journal operation")
            name = item.get("name")
            if not isinstance(name, str) or NAME_RE.fullmatch(name) is None:
                raise InstallError("invalid journal skill name")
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
            operation = Operation(Path(item["target"]), Original(original.get("target")))
            root = backup_root(operation.target.parent, txid)
            if operation.name != name or item["source"] != skill_source(repo, name):
                raise InstallError("journal skill paths differ")
            if item["backup"] != str(root / name) or operation.target in targets:
                raise InstallError("journal backup path or duplicate target differs")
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


class UnreadableJournal(InstallError):
    """A pending journal this installer cannot decode: another installer version's format, or damage.

    backup_roots holds the journal's own backup directories when its JSON parses, and None otherwise.
    """

    def __init__(self, reason: str, backup_roots: tuple[str, ...] | None):
        super().__init__(reason, Outcome.INCOMPLETE)
        self.backup_roots = backup_roots


class ForeignJournal(InstallError):
    """A pending journal in this installer's format, written by the checkout at repository_root."""

    def __init__(self, repository_root: str):
        super().__init__(f"pending transaction belongs to {repository_root}", Outcome.FAILED)
        self.repository_root = repository_root


def read_journal(path: Path, repo: Path) -> Journal:
    """Decode the pending journal at path; every decode failure is an UnreadableJournal or a ForeignJournal."""
    try:
        value = strict_json(path)
    except InstallError as exc:
        raise UnreadableJournal(str(exc), None) from exc
    try:
        return Journal.from_json(value, repo)
    except ForeignJournal:
        raise
    except InstallError as exc:
        roots = value.get("backup_roots")
        recorded = tuple(roots) if isinstance(roots, list) and all(isinstance(root, str) for root in roots) else None
        raise UnreadableJournal(str(exc), recorded) from exc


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


def archive_journal(path: Path, prefix: str, txid: TransactionId) -> Path:
    destination = path.parent / f"{prefix}-{txid.value}.json"
    if os.path.lexists(destination):
        raise InstallError(f"journal archive collision: {destination}")
    os.replace(path, destination)
    fsync_directory(path.parent)
    return destination
