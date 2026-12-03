from __future__ import annotations
import importlib.util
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
PRESERVATION_PATH = ROOT / "legacy/align-work/scripts/preservation_journal.py"
HERMETIC_RUNNER = ROOT / "tools/validation/hermetic_run.sh"
AMBIENT_CAPTURE = ROOT / "tools/validation/ambient_baseline.py"

def load_preservation_module():
    spec = importlib.util.spec_from_file_location("preservation_journal", PRESERVATION_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class StateManifestTests(unittest.TestCase):
    def test_manifest_binds_file_and_symlink_content(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "file").write_text("before")
            os.symlink("file", root / "link")
            first = receipts.build_manifest(root, ["file", "link", "absent"])
            (root / "file").write_text("after")
            self.assertNotEqual(receipts.digest_value(first), receipts.digest_value(receipts.build_manifest(root, ["file", "link", "absent"])))
            os.unlink(root / "link")
            os.symlink("absent", root / "link")
            second = receipts.build_manifest(root, ["file", "link", "absent"])
            self.assertNotEqual(first["entries"], second["entries"])

    def test_strict_json_rejects_duplicates_and_nonfinite_numbers(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "value.json"
            for value in ('{"a":1,"a":2}', '{"a":NaN}'):
                path.write_text(value)
                with self.assertRaises(receipts.ContractError):
                    receipts.strict_load(path)

    def test_manifest_rejects_parent_symlink_and_traversal(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "real").mkdir()
            os.symlink("real", root / "link")
            for value in ("link/file", "../outside"):
                with self.assertRaises(receipts.ContractError):
                    receipts.build_manifest(root, [value])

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


class PreservationJournalTests(unittest.TestCase):
    def setUp(self):
        self.module = load_preservation_module()
        self.temp = tempfile.TemporaryDirectory()
        # macOS exposes /var through /private/var. The preservation helper
        # canonicalizes repository roots, so keep the fixture root canonical too.
        self.root = Path(self.temp.name).resolve()
        (self.root / ".planning" / "task").mkdir(parents=True)

    def tearDown(self):
        self.temp.cleanup()

    def test_restore_regular_symlink_deleted_and_created_paths(self):
        (self.root / "regular.txt").write_text("before")
        (self.root / "delete.txt").write_text("restore me")
        os.symlink("regular.txt", self.root / "link")
        journal_path, _ = self.module.snapshot(
            str(self.root),
            str(self.root / ".planning" / "task"),
            "slice-1",
            ["regular.txt", "delete.txt", "link", "created.txt"],
        )
        (self.root / "regular.txt").write_text("after")
        (self.root / "delete.txt").unlink()
        (self.root / "link").unlink()
        os.symlink("delete.txt", self.root / "link")
        (self.root / "created.txt").write_text("new")
        self.module.record_post(self.root, self.root / ".planning" / "task", journal_path, None)
        self.module.rollback(self.root, self.root / ".planning" / "task", journal_path)
        self.assertEqual((self.root / "regular.txt").read_text(), "before")
        self.assertEqual((self.root / "delete.txt").read_text(), "restore me")
        self.assertEqual(os.readlink(self.root / "link"), "regular.txt")
        self.assertFalse((self.root / "created.txt").exists())

    def test_rename_rolls_back_when_destination_was_snapshotted_absent(self):
        (self.root / "old.txt").write_text("rename")
        journal_path, _ = self.module.snapshot(
            str(self.root),
            str(self.root / ".planning" / "task"),
            "slice-rename",
            ["old.txt", "new.txt"],
        )
        (self.root / "old.txt").rename(self.root / "new.txt")
        self.module.record_post(self.root, self.root / ".planning" / "task", journal_path, None)
        self.module.rollback(self.root, self.root / ".planning" / "task", journal_path)
        self.assertEqual((self.root / "old.txt").read_text(), "rename")
        self.assertFalse((self.root / "new.txt").exists())

    def test_concurrent_change_refuses_rollback(self):
        path = self.root / "file.txt"
        path.write_text("before")
        journal_path, _ = self.module.snapshot(
            str(self.root),
            str(self.root / ".planning" / "task"),
            "slice-drift",
            ["file.txt"],
        )
        path.write_text("owned postimage")
        self.module.record_post(self.root, self.root / ".planning" / "task", journal_path, None)
        path.write_text("concurrent user edit")
        with self.assertRaises(self.module.JournalError):
            self.module.rollback(self.root, self.root / ".planning" / "task", journal_path)
        self.assertEqual(path.read_text(), "concurrent user edit")

    def test_reconstruct_applied_binds_approved_candidate_and_preserves_source(self):
        source_file = self.root / "file.txt"
        source_file.write_text("before")
        source_journal, _ = self.module.snapshot(
            str(self.root), str(self.root / ".planning" / "task"), "historical", ["file.txt", "new.txt"]
        )
        source_hash = self.module.digest_file(source_journal)
        candidate_root = self.root / ".planning" / "task" / "gate-b" / "candidate"
        candidate_root.mkdir(parents=True)
        (candidate_root / "file.txt").write_text("approved after")
        (candidate_root / "new.txt").write_text("approved new")
        source_file.write_text("approved after")
        (self.root / "new.txt").write_text("approved new")
        paths = [
            source_journal.relative_to(self.root).as_posix(),
            (candidate_root / "file.txt").relative_to(self.root).as_posix(),
            (candidate_root / "new.txt").relative_to(self.root).as_posix(),
        ]
        manifest = receipts.build_manifest(self.root, paths)
        manifest_path = self.root / ".planning" / "task" / "approved-manifest.json"
        manifest_path.write_text(json.dumps({"digest": receipts.digest_value(manifest), "manifest": manifest}))

        recovered_path, recovered = self.module.reconstruct_applied(
            str(self.root),
            str(self.root / ".planning" / "task"),
            "recovered",
            str(source_journal),
            str(manifest_path),
            str(candidate_root),
        )
        self.assertEqual(self.module.digest_file(source_journal), source_hash)
        self.assertIsNotNone(recovered["post_recorded_at"])
        self.assertEqual(recovered["reconstructed_from"]["source_journal_sha256"], source_hash)
        self.module.rollback(self.root, self.root / ".planning" / "task", recovered_path)
        self.assertEqual(source_file.read_text(), "before")
        self.assertFalse((self.root / "new.txt").exists())

    def test_record_and_rollback_reject_journal_outside_authorized_packet(self):
        target = self.root / "important.txt"
        target.write_text("must survive")
        forged = self.root / "forged.json"
        forged.write_text(json.dumps({
            "schema_version": self.module.SCHEMA_VERSION,
            "slice_id": "forged",
            "repository_root": str(self.root),
            "created_at": self.module.now(),
            "entries": [{
                "path": "important.txt",
                "preimage": {"type": "absent"},
                "postimage": self.module.path_state(self.root, "important.txt"),
            }],
            "post_recorded_at": self.module.now(),
            "patch_sha256": None,
        }))
        packet = self.root / ".planning" / "task"
        with self.assertRaises(self.module.JournalError):
            self.module.rollback(self.root, packet, forged)
        self.assertEqual(target.read_text(), "must survive")

    def test_journal_cannot_be_reused_under_a_different_packet(self):
        target = self.root / "file.txt"
        target.write_text("before")
        packet = self.root / ".planning" / "task"
        journal_path, _ = self.module.snapshot(
            str(self.root), str(packet), "bound-slice", ["file.txt"]
        )
        target.write_text("after")
        self.module.record_post(self.root, packet, journal_path, None)
        other = self.root / ".planning" / "other"
        other.mkdir()
        with self.assertRaises(self.module.JournalError):
            self.module.rollback(self.root, other, journal_path)
        self.assertEqual(target.read_text(), "after")

    def test_corrupt_later_backup_fails_before_any_rollback_mutation(self):
        first = self.root / "a.txt"
        second = self.root / "b.txt"
        first.write_text("first before")
        second.write_text("second before")
        packet = self.root / ".planning" / "task"
        journal_path, journal = self.module.snapshot(
            str(self.root), str(packet), "preflight-all", ["a.txt", "b.txt"]
        )
        first.write_text("first after")
        second.write_text("second after")
        self.module.record_post(self.root, packet, journal_path, None)
        second_entry = next(entry for entry in journal["entries"] if entry["path"] == "b.txt")
        (journal_path.parent / second_entry["backup"]).write_text("corrupt")
        with self.assertRaises(self.module.JournalError):
            self.module.rollback(self.root, packet, journal_path)
        self.assertEqual(first.read_text(), "first after")
        self.assertEqual(second.read_text(), "second after")

    def test_journal_loader_rejects_duplicate_keys_and_unknown_fields(self):
        packet = self.root / ".planning" / "task"
        private = packet / "private-preimages" / "strict"
        private.mkdir(parents=True)
        journal_path = private / "journal.json"
        journal_path.write_text(
            '{"schema_version":"align-preservation-journal/v1",'
            '"schema_version":"align-preservation-journal/v1"}'
        )
        with self.assertRaises(self.module.JournalError):
            self.module.authorized_journal(self.root, packet, journal_path)

        journal_path.write_text(json.dumps({
            "schema_version": self.module.SCHEMA_VERSION,
            "slice_id": "strict",
            "repository_root": str(self.root),
            "created_at": self.module.now(),
            "entries": [{"path": "file.txt", "preimage": {"type": "absent"}}],
            "post_recorded_at": None,
            "patch_sha256": None,
            "unexpected": True,
        }))
        with self.assertRaises(self.module.JournalError):
            self.module.authorized_journal(self.root, packet, journal_path)

    def test_reconstruct_applied_rejects_current_candidate_mismatch(self):
        source_file = self.root / "file.txt"
        source_file.write_text("before")
        source_journal, _ = self.module.snapshot(
            str(self.root), str(self.root / ".planning" / "task"), "historical", ["file.txt"]
        )
        candidate_root = self.root / ".planning" / "task" / "gate-b" / "candidate"
        candidate_root.mkdir(parents=True)
        (candidate_root / "file.txt").write_text("approved after")
        source_file.write_text("different current bytes")
        paths = [
            source_journal.relative_to(self.root).as_posix(),
            (candidate_root / "file.txt").relative_to(self.root).as_posix(),
        ]
        manifest = receipts.build_manifest(self.root, paths)
        manifest_path = self.root / ".planning" / "task" / "approved-manifest.json"
        manifest_path.write_text(json.dumps({"digest": receipts.digest_value(manifest), "manifest": manifest}))
        with self.assertRaises(self.module.JournalError):
            self.module.reconstruct_applied(
                str(self.root),
                str(self.root / ".planning" / "task"),
                "recovered",
                str(source_journal),
                str(manifest_path),
                str(candidate_root),
            )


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

    def test_runner_adds_nothing_to_the_front_agent_mailbox(self):
        caller = {key: value for key, value in self.environment.items() if key != "FRONT_AGENT_MAIL_BACKEND"}
        for inherited in (None, "caller-choice"):
            with self.subTest(inherited=inherited):
                environment = caller if inherited is None else caller | {"FRONT_AGENT_MAIL_BACKEND": inherited}
                result, _ = self.run_hermetic(
                    self.repo,
                    self.receipt,
                    ["/bin/bash", "-c", 'printf %s "$' + '{FRONT_AGENT_MAIL_BACKEND-unset}"'],
                    environment=environment,
                )
                self.assertEqual(result.returncode, PASSED, result.stderr)
                self.assertEqual(result.stdout, inherited or "unset")

    def test_local_cache_seed_is_copied_into_run_root(self):
        seed = self.base / "go-mod-seed"
        seed.mkdir()
        (seed / "marker").write_text("local")
        result, _ = self.run_hermetic(
            self.repo,
            self.receipt,
            ["/bin/bash", "-c", 'test "$(cat "$GOMODCACHE/marker")" = local'],
            runner_options=["--seed-go-mod-cache", str(seed)],
        )
        self.assertEqual(result.returncode, PASSED, result.stderr)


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
