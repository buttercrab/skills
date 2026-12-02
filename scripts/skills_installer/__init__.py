"""The installer behind install.sh, one module per concern; cli's docstring says what it does.

errors       InstallError, the one failure every module raises
paths        canonical absolute paths, directory-chain checks, exact links and directory fsync
catalog      installable skill names in this checkout and the retired names
config       the install targets and InstallConfig, read once from the environment
hooks        FaultHooks, the test-only crash, failure and hold points, read once from the environment
state        the private state directory and its all-target lock
journal      the on-disk transaction journal and its one encoder and decoder
transaction  planning, applying, committing, rolling back and recovering a journal
cli          the command line: arguments, signals and the install sequence
"""

from .catalog import discover_catalog
from .cli import main
from .config import TARGETS
from .errors import InstallError
from .journal import Journal

__all__ = ["TARGETS", "InstallError", "Journal", "discover_catalog", "main"]
