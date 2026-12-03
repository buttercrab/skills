"""The one Hooks harness of the installer tests, used in-process and by the crash script."""
from __future__ import annotations

from installer_package import skills_installer


class Scripted(skills_installer.Hooks):
    """Records every boundary a run reaches, in order, and runs the step given for that boundary."""

    def __init__(self, steps=None):
        self.steps = steps or {}
        self.reached = []

    def at(self, boundary):
        self.reached.append(boundary)
        step = self.steps.get(boundary)
        if step is not None:
            step()


def failure(boundary):
    def fail():
        raise skills_installer.InstallError(f"injected installer failure at {boundary}")
    return fail
