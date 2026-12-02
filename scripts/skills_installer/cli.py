"""Selective, recoverable skill installer and owned-link migration."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import signal
import sys

from .catalog import discover_catalog, parse_names
from .config import InstallConfig
from .errors import InstallError
from .hooks import FaultHooks
from .journal import TX_RE, Action
from .state import ensure_private_state_directory, installer_lock
from .transaction import build_transaction, commit, recover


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

    config = InstallConfig.from_env(os.environ)
    ensure_private_state_directory(config.state_dir)
    with installer_lock(config.state_dir):
        hooks = FaultHooks.from_env(os.environ)
        journal_path = config.state_dir / "journal.json"
        hooks.at("after-lock")
        hooks.hold_lock()

        archived = recover(journal_path, repo)
        if archived is not None:
            print(f"Recovered interrupted installer transaction; journal: {archived}")

        if TX_RE.fullmatch(config.transaction_id) is None:
            raise InstallError("SKILLS_INSTALL_TXID is invalid")
        transaction = build_transaction(repo, selected, config.target_dirs, config.transaction_id, migrate=migrate)
        if not transaction.operations:
            print("Selected skills are already installed; no migration operations requested or needed.")
            return 0

        commit(transaction, journal_path, hooks)
        print(
            f"Installed {len(selected)} selected skills into {', '.join(map(str, config.target_dirs))}. "
            f"Retired {sum(op.action is Action.RETIRE for op in transaction.operations)} owned links."
        )
        for path in transaction.backup_roots():
            if path.is_dir():
                print(f"Retained same-filesystem backup: {path}")
        return 0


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
