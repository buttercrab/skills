"""Load scripts/outcome and scripts/skills_installer once and register them, so the installer's imports resolve."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import sys


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def _load(name: str, location: Path, package: bool = False):
    spec = importlib.util.spec_from_file_location(
        name, location / "__init__.py" if package else location,
        submodule_search_locations=[str(location)] if package else None,
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


outcome = _load("outcome", SCRIPTS / "outcome.py")
skills_installer = _load("skills_installer", SCRIPTS / "skills_installer", package=True)
