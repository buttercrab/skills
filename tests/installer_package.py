"""Load scripts/skills_installer once and register it, so its relative imports resolve."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import sys


PACKAGE = Path(__file__).resolve().parents[1] / "scripts" / "skills_installer"


def _load():
    spec = importlib.util.spec_from_file_location(
        PACKAGE.name, PACKAGE / "__init__.py", submodule_search_locations=[str(PACKAGE)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


skills_installer = _load()
