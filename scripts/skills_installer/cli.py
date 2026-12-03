"""Selective, recoverable skill installer."""

from __future__ import annotations

import argparse
from collections.abc import Callable
import os
from pathlib import Path
import signal
import sys

from outcome import Outcome

from .catalog import closure, discover_catalog, parse_names
from .config import InstallConfig
from .errors import InstallError
from .hooks import Boundary, Hooks, Stage
from .journal import TransactionId
from .state import ensure_private_state_directory, installer_lock
from .transaction import build_transaction, commit, recover


def install(args, hooks: Hooks, new_transaction_id: Callable[[], TransactionId]) -> Outcome:
    try:
        repo = Path(args.repo).resolve(strict=True)
    except OSError as exc:
        raise InstallError(f"cannot read repository: {exc}", Outcome.INCOMPLETE) from exc
    catalog = discover_catalog(repo)
    names = set(catalog)
    if args.list_mode:
        if args.only or args.exclude:
            raise InstallError("--list cannot be combined with --only or --exclude", Outcome.INCOMPLETE)
        for name in sorted(names):
            print(name)
        return Outcome.PASSED

    only = parse_names(args.only, "--only", names)
    excluded = parse_names(args.exclude, "--exclude", names)
    required_by = closure(catalog, (only if args.only else names) - excluded)
    for name in sorted(excluded):
        if name in required_by:
            raise InstallError(f"--exclude {name} is a dependency of {required_by[name]}", Outcome.INCOMPLETE)
    added = sorted(name for name, requirer in required_by.items() if requirer is not None)
    if added:
        print(f"Added dependencies of the selected skills: {', '.join(added)}")
    selected = sorted(required_by)
    if not selected:
        print("No skills selected; no target directories changed.")
        return Outcome.PASSED

    config = InstallConfig.from_env(os.environ)
    ensure_private_state_directory(config.state_dir)
    with installer_lock(config.state_dir):
        journal_path = config.state_dir / "journal.json"
        hooks.at(Boundary(Stage.AFTER_LOCK))

        archived = recover(journal_path, repo, config.target_dirs)
        if archived is not None:
            print(f"Recovered interrupted installer transaction; journal: {archived}")

        transaction = build_transaction(repo, selected, config.target_dirs, new_transaction_id())
        if not transaction.operations:
            print("Selected skills are already installed.")
            return Outcome.PASSED

        commit(transaction, journal_path, hooks)
        print(f"Installed {len(selected)} selected skills into {', '.join(map(str, config.target_dirs))}.")
        for path in transaction.backup_roots():
            if path.is_dir():
                print(f"Retained same-filesystem backup: {path}")
        return Outcome.PASSED


def main(
    argv: list[str] | None = None,
    hooks: Hooks = Hooks(),
    new_transaction_id: Callable[[], TransactionId] = TransactionId.new,
) -> Outcome:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, help=argparse.SUPPRESS)
    parser.add_argument("--list", dest="list_mode", action="store_true", help="list installable skill names")
    parser.add_argument("--only", action="append", default=[], metavar="NAME[,NAME]", help="install only named skills")
    parser.add_argument("--exclude", action="append", default=[], metavar="NAME[,NAME]", help="exclude named skills")
    args = parser.parse_args(argv)

    def interrupted(signum, _frame):
        raise InstallError(f"installer interrupted by signal {signum}")

    for name in ("SIGINT", "SIGTERM", "SIGHUP"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), interrupted)
    try:
        return install(args, hooks, new_transaction_id)
    except InstallError as exc:
        print(f"install.sh: {exc}", file=sys.stderr)
        return exc.outcome
    except (OSError, ValueError) as exc:
        print(f"install.sh: {exc}", file=sys.stderr)
        return Outcome.FAILED
