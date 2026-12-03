"""Run the installer and exit with status 97 at one boundary, as a crash there would."""
import os
import sys

from installer_hooks import Scripted
from installer_package import skills_installer


if __name__ == "__main__":
    stage, index, *argv = sys.argv[1:]
    boundary = skills_installer.Boundary(skills_installer.Stage(stage), int(index) if index else None)
    raise SystemExit(skills_installer.main(argv, Scripted({boundary: lambda: os._exit(97)})))
