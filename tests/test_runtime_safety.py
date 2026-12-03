from __future__ import annotations
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import uuid

from exit_codes import FAILED, INCOMPLETE, PASSED
from installer_package import skills_installer
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/validation"))
import state_manifest as receipts
HERMETIC_RUNNER = ROOT / "tools/validation/hermetic_run.sh"
AMBIENT_CAPTURE = ROOT / "tools/validation/ambient_baseline.py"

class StateManifestTests(unittest.TestCase):
    def test_strict_json_rejects_duplicates_and_nonfinite_numbers(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "value.json"
            for value in ('{"a":1,"a":2}', '{"a":NaN}'):
                path.write_text(value)
                with self.assertRaises(receipts.ContractError):
                    receipts.strict_load(path)

    def run_cli(self, *arguments):
        return subprocess.run(
            [sys.executable, "-B", str(ROOT / "tools/validation/state_manifest.py"), *arguments],
            text=True,
            capture_output=True,
            check=False,
        )

    def test_cli_exit_codes_follow_the_table(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            valid = base / "valid.json"
            valid.write_text('{"a":1}')
            invalid = base / "invalid.json"
            invalid.write_text('{"a":NaN}')
            empty = base / "empty-profile.json"
            empty.write_text(json.dumps({"schema_version": receipts.AMBIENT_PROFILE_VERSION, "entries": []}))
            older = base / "v1-profile.json"
            older.write_text(json.dumps({"schema_version": "portfolio-ambient-watch-profile/v1", "entries": []}))
            for arguments, expected in (
                (["hash", str(valid)], PASSED),
                (["hash", str(invalid)], FAILED),
                (["watch-paths", "--repo", temp, "--profile", str(empty), "--host-home", temp], FAILED),
                (["watch-paths", "--repo", temp, "--profile", str(older), "--host-home", temp], INCOMPLETE),
                (["hash", str(base / "absent.json")], INCOMPLETE),
                (["hash"], INCOMPLETE),
            ):
                with self.subTest(arguments=arguments):
                    self.assertEqual(expected, self.run_cli(*arguments).returncode)


class AmbientWatchProfileTests(unittest.TestCase):
    def test_shipped_profile_watches_every_installer_target(self):
        home = Path("/home/watched")
        watched = receipts.resolve_ambient_watch_profile(
            ROOT / "tools/validation/ambient-watches.json",
            repo=ROOT,
            host_home=home,
        )
        for target in skills_installer.TARGETS:
            with self.subTest(target=target.env_var):
                self.assertIn(str(home / target.home_path), watched)


class HermeticRun:
    environment: dict[str, str] | None = None

    def run_hermetic(
        self,
        repo: Path,
        receipt: Path,
        command: list[str],
        network: str = "deny",
        runner_options: list[str] | None = None,
        environment: dict[str, str] | None = None,
        profile: dict | None = None,
    ):
        run_root = receipt.parent / f"run-{uuid.uuid4()}"
        profile_path = receipt.parent / f"watch-profile-{uuid.uuid4()}.json"
        categories = sorted(receipts.REQUIRED_AMBIENT_CATEGORIES)
        profile_path.write_text(
            json.dumps(
                profile
                or {
                    "schema_version": receipts.AMBIENT_PROFILE_VERSION,
                    "entries": [
                        {"category": category, "base": "absolute", "path": str(receipt.parent / f"watch-{category}")}
                        for category in categories
                    ],
                }
            )
        )
        result = subprocess.run(
            [
                str(HERMETIC_RUNNER),
                "--repo",
                str(repo),
                "--receipt",
                str(receipt),
                "--run-root",
                str(run_root),
                "--network",
                network,
                "--watch-profile",
                str(profile_path),
                *(runner_options or []),
                "--",
                *command,
            ],
            text=True,
            capture_output=True,
            check=False,
            env=environment or self.environment,
        )
        return result, run_root


class HermeticRunnerTests(HermeticRun, unittest.TestCase):
    """Exit codes, receipts and environment, through a pass-through sandbox-exec so they run on every host."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        shim = base / "bin" / "sandbox-exec"
        shim.parent.mkdir()
        shim.write_text('#!/bin/sh\n[ "$1" = -f ] && shift 2\n[ "$1" = -- ] && shift\nexec "$@"\n')
        shim.chmod(0o755)
        self.environment = {**os.environ, "PATH": f"{shim.parent}{os.pathsep}{os.environ.get('PATH', '')}"}
        self.base = base
        self.repo = base / "repo"
        self.repo.mkdir()
        self.receipt = base / "receipt.json"

    def test_runner_requires_watch_profile(self):
        result = subprocess.run(
            [str(HERMETIC_RUNNER), "--repo", str(self.repo), "--receipt", str(self.receipt), "--", "/bin/true"],
            text=True,
            capture_output=True,
            check=False,
            env=self.environment,
        )
        self.assertEqual(result.returncode, INCOMPLETE)

    def test_command_exit_codes_become_verdicts(self):
        for status, verdict, expected in (
            (PASSED, "passed", PASSED),
            (FAILED, "failed", FAILED),
            (INCOMPLETE, "incomplete", INCOMPLETE),
            (3, "failed", FAILED),
            (137, "failed", FAILED),
        ):
            with self.subTest(status=status):
                result, run_root = self.run_hermetic(self.repo, self.receipt, ["/bin/bash", "-c", f"exit {status}"])
                self.assertEqual(result.returncode, expected, result.stderr)
                data = json.loads(self.receipt.read_text())
                self.assertEqual(data["command_exit_code"], status)
                self.assertEqual(data["verdict"], verdict)
                self.assertFalse(run_root.exists())

    def test_watched_state_drift_is_unsafe_and_exits_failed(self):
        watched = self.base / "watch-python"
        result, _ = self.run_hermetic(self.repo, self.receipt, ["/bin/bash", "-c", f'printf drift >"{watched}"'])
        self.assertEqual(result.returncode, FAILED)
        data = json.loads(self.receipt.read_text())
        self.assertEqual(data["verdict"], "unsafe")
        self.assertFalse(data["state_unchanged"])

    def test_runner_failure_before_the_command_is_incomplete(self):
        marker = self.base / "ran"
        result, run_root = self.run_hermetic(
            self.repo,
            self.receipt,
            ["/bin/bash", "-c", f'printf ran >"{marker}"'],
            profile={"schema_version": receipts.AMBIENT_PROFILE_VERSION, "entries": [{"category": "unknown", "base": "home", "path": "x"}]},
        )
        self.assertEqual(result.returncode, INCOMPLETE, result.stderr)
        self.assertFalse(marker.exists())
        self.assertFalse(self.receipt.exists())
        self.assertFalse(run_root.exists())

class HermeticIsolationTests(HermeticRun, unittest.TestCase):
    def setUp(self):
        if not shutil.which("sandbox-exec"):
            self.skipTest("technical isolation unavailable: sandbox-exec missing")
        probe = subprocess.run(["sandbox-exec", "-p", "(version 1)(allow default)", "/usr/bin/true"], capture_output=True)
        if probe.returncode:
            self.skipTest("sandbox-exec unavailable: " + probe.stderr.decode(errors="replace").strip())

    def test_runner_allows_only_owned_run_root_writes(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            repo = base / "repo"
            repo.mkdir()
            (repo / "source.txt").write_text("stable")
            receipt = base / "receipt.json"
            result, run_root = self.run_hermetic(
                repo,
                receipt,
                ["/bin/bash", "-c", 'printf ok >"$RUN_ROOT/owned.txt"'],
            )
            self.assertEqual(result.returncode, PASSED, result.stderr)
            self.assertFalse(run_root.exists())
            data = json.loads(receipt.read_text())
            self.assertEqual(data["verdict"], "passed")
            self.assertTrue(data["state_unchanged"])
            self.assertTrue(data["pre_state"]["watched"])
            self.assertRegex(data["watch_profile_digest"], r"^[0-9a-f]{64}$")

    def test_runner_denies_write_outside_run_root(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            repo = base / "repo"
            repo.mkdir()
            outside = repo / "forbidden.txt"
            receipt = base / "receipt.json"
            result, _ = self.run_hermetic(
                repo,
                receipt,
                ["/bin/bash", "-c", f'printf unsafe >"{outside}"'],
            )
            self.assertEqual(result.returncode, FAILED)
            self.assertFalse(outside.exists())
            data = json.loads(receipt.read_text())
            self.assertEqual(data["verdict"], "failed")
            self.assertTrue(data["state_unchanged"])

    def test_deny_network_blocks_loopback_bind(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            repo = base / "repo"
            repo.mkdir()
            receipt = base / "receipt.json"
            program = "import socket; s=socket.socket(); s.bind(('127.0.0.1',0))"
            result, _ = self.run_hermetic(repo, receipt, ["python3", "-B", "-c", program])
            self.assertEqual(result.returncode, FAILED)
            self.assertEqual(json.loads(receipt.read_text())["verdict"], "failed")

    def test_loopback_policy_denies_external_connection(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            repo = base / "repo"
            repo.mkdir()
            receipt = base / "receipt.json"
            program = "import socket\ns=socket.socket(); s.settimeout(0.25)\ntry: s.connect(('192.0.2.1',80))\nexcept OSError as e: assert e.errno == 1, repr(e)\nelse: raise AssertionError('external networking allowed')"
            result, _ = self.run_hermetic(repo, receipt, ["python3", "-B", "-c", program], network="loopback")
            self.assertEqual(result.returncode, PASSED, result.stderr)

    def test_loopback_network_is_available_without_external_network(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            repo = base / "repo"
            repo.mkdir()
            receipt = base / "receipt.json"
            program = (
                "import socket; "
                "server=socket.socket(); server.bind(('127.0.0.1',0)); server.listen(); "
                "client=socket.socket(); client.connect(server.getsockname()); "
                "peer,_=server.accept(); client.send(b'x'); "
                "assert peer.recv(1)==b'x'; peer.close(); client.close(); server.close()"
            )
            result, _ = self.run_hermetic(repo, receipt, ["python3", "-B", "-c", program], network="loopback")
            self.assertEqual(result.returncode, PASSED, result.stderr)


class AmbientBaselineTests(unittest.TestCase):
    def run_baseline(self, command: str, repo: Path, roots: Path, *extra: str):
        options = [item for target in skills_installer.TARGETS for item in (f"--{target.name}-root", str(roots / target.name))]
        return subprocess.run(
            [sys.executable, "-B", str(AMBIENT_CAPTURE), command, "--repo", str(repo), *options, *extra],
            text=True,
            capture_output=True,
            check=False,
        )

    def installed_fixture(self, root: Path) -> tuple[Path, Path, Path]:
        repo = root / "repo"
        (repo / "tests").mkdir(parents=True)
        (repo / "skills" / "one").mkdir(parents=True)
        (repo / "scripts" / "__pycache__").mkdir(parents=True)
        (repo / "skills" / "one" / "SKILL.md").write_text("fixture")
        pyc = repo / "scripts" / "__pycache__" / "one.pyc"
        pyc.write_bytes(b"stable")
        roots = root / "roots"
        for target in skills_installer.TARGETS:
            (roots / target.name).mkdir(parents=True)
            os.symlink(repo / "skills" / "one", roots / target.name / "one")
        return repo, roots, pyc

    def test_capture_rejects_symlink_repository_root(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = root / "repo"
            repo.mkdir()
            linked_repo = root / "linked-repo"
            os.symlink(repo, linked_repo)
            result = self.run_baseline("capture", linked_repo, root / "roots")
            self.assertEqual(result.returncode, FAILED)
            self.assertIn("repository root must be a real directory", result.stderr)

    def test_capture_covers_every_installer_target(self):
        with tempfile.TemporaryDirectory() as temp:
            repo, roots, _ = self.installed_fixture(Path(temp))
            captured = self.run_baseline("capture", repo, roots)
            self.assertEqual(captured.returncode, PASSED, captured.stderr)
            self.assertEqual(
                sorted(target.name for target in skills_installer.TARGETS),
                sorted(link["root"] for link in json.loads(captured.stdout)["installed_links"]),
            )
            (roots / skills_installer.TARGETS[-1].name / "one").unlink()
            self.assertEqual(self.run_baseline("capture", repo, roots).returncode, FAILED)

    def test_capture_and_validate_detects_link_or_pyc_drift(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo, roots, pyc = self.installed_fixture(root)
            manifest = root / "ambient.json"
            captured = self.run_baseline("capture", repo, roots)
            self.assertEqual(captured.returncode, PASSED, captured.stderr)
            manifest.write_text(captured.stdout)
            valid = self.run_baseline("validate", repo, roots, "--manifest", str(manifest))
            self.assertEqual(valid.returncode, PASSED, valid.stderr)
            pyc.write_bytes(b"drift")
            invalid = self.run_baseline("validate", repo, roots, "--manifest", str(manifest))
            self.assertEqual(invalid.returncode, FAILED)

    def test_validate_without_a_readable_current_manifest_is_incomplete(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo, roots, _ = self.installed_fixture(root)
            older = root / "v1.json"
            captured = self.run_baseline("capture", repo, roots)
            older.write_text(json.dumps(json.loads(captured.stdout) | {"schema_version": "portfolio-ambient-baseline/v1"}))
            for extra in ((), ("--manifest", str(root / "absent.json")), ("--manifest", str(older))):
                with self.subTest(extra=extra):
                    self.assertEqual(self.run_baseline("validate", repo, roots, *extra).returncode, INCOMPLETE)


if __name__ == "__main__":
    unittest.main()
