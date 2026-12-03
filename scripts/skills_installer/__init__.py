"""The installer behind install.sh, one module per concern; cli's docstring says what it does.

errors       InstallError, the one failure every module raises, carrying the Outcome install.sh exits with
paths        canonical absolute paths, directory-chain checks, exact links and directory fsync
catalog      installable skills in this checkout, their declared dependencies and the closure
config       the install targets and InstallConfig, read once from the environment
hooks        Hooks and the closed Boundary type a test observes or interrupts through main()
state        the private state directory and its all-target lock
journal      TransactionId and the on-disk transaction journal with its one encoder and decoder
transaction  planning, applying, committing, rolling back and recovering a journal
cli          the command line: arguments, signals and the install sequence
"""

from .catalog import DEPENDENCY_SEPARATOR, declared_dependencies, discover_catalog
from .cli import main
from .config import TARGETS
from .errors import InstallError
from .hooks import Boundary, Hooks, Stage
from .journal import Journal, TransactionId

__all__ = [
    "DEPENDENCY_SEPARATOR", "TARGETS", "Boundary", "Hooks", "InstallError", "Journal", "Stage", "TransactionId",
    "declared_dependencies", "discover_catalog", "main",
]
