from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

from exit_codes import FAILED, INCOMPLETE, PASSED
from installer_hooks import Scripted, failure
from installer_package import skills_installer


ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "scripts" / "install_skills.py"
CRASH = Path(__file__).resolve().parent / "installer_crash.py"
CATALOG = list(skills_installer.discover_catalog(ROOT))
Boundary = skills_installer.Boundary
Stage = skills_installer.Stage
FIXED = skills_installer.TransactionId("fixed")
AUDIT = ["--only", "research-with-evidence"]


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="skills-installer-")
        self.root = Path(self.temp.name).resolve()

    def tearDown(self):
        self.temp.cleanup()

    def fixture(self, name: str = "fixture"):
        base = self.root / name
        home = base / "home"
        temporary = base / "tmp"
        state = base / "state"
        agent = base / "agent"
        codex = base / "codex"
        for path in (home, temporary):
            path.mkdir(parents=True)
        environment = os.environ.copy()
        environment.update(
            {
                "HOME": str(home),
                "TMPDIR": str(temporary),
                "SKILLS_INSTALL_STATE_DIR": str(state),
                "AGENT_SKILLS_DIR": str(agent),
                "CODEX_SKILLS_DIR": str(codex),
                "CLAUDE_SKILLS_DIR": str(base / "claude"),
                "PYTHONDONTWRITEBYTECODE": "1",
            }
        )
        return environment, agent, codex, state

    def run_installer(self, arguments=(), *, environment=None, hooks=None, transaction_id=None, expected=PASSED):
        argv = ["--repo", str(ROOT), *arguments]
        stdout, stderr = io.StringIO(), io.StringIO()
        handlers = {number: signal.getsignal(number) for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)}
        try:
            with unittest.mock.patch.dict(os.environ, environment or os.environ.copy(), clear=True), \
                    contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                try:
                    returncode = skills_installer.main(
                        argv, hooks or Scripted(),
                        skills_installer.TransactionId.new if transaction_id is None else lambda: transaction_id,
                    )
                except SystemExit as exit:
                    returncode = exit.code
        finally:
            for number, handler in handlers.items():
                signal.signal(number, handler)
        result = subprocess.CompletedProcess(argv, returncode, stdout.getvalue(), stderr.getvalue())
        self.assertEqual(expected, result.returncode, result.stderr or result.stdout)
        return result

    def run_script(self, arguments=(), *, environment=None):
        result = subprocess.run(
            [sys.executable, "-B", str(HELPER), "--repo", str(ROOT), *arguments],
            cwd=ROOT,
            env=environment,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(PASSED, result.returncode, result.stderr or result.stdout)
        return result

    def crash_at(self, boundary, arguments, environment: dict):
        result = subprocess.run(
            [sys.executable, "-B", str(CRASH), boundary.stage.value, "" if boundary.index is None else str(boundary.index),
             "--repo", str(ROOT), *arguments],
            cwd=ROOT,
            env=environment,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(97, result.returncode, result.stderr or result.stdout)

    def scenario(self, name: str, kind: str):
        """A fixture whose three targets hold foreign links ("replace") or do not exist yet ("fresh")."""
        environment, agent, codex, state = self.fixture(name)
        if kind == "replace":
            for directory in (agent, codex, Path(environment["CLAUDE_SKILLS_DIR"])):
                directory.mkdir()
                (directory / "research-with-evidence").symlink_to("/original/research-with-evidence")
        return environment, state

    def tree(self, environment: dict) -> dict:
        """Every path under the three targets, relative to the fixture, mapped to its link target or None."""
        base = Path(environment["HOME"]).parent
        result = {}
        for key in ("AGENT_SKILLS_DIR", "CODEX_SKILLS_DIR", "CLAUDE_SKILLS_DIR"):
            for directory, names, files in os.walk(environment[key]):
                result[os.path.relpath(directory, base)] = None
                for name in names + files:
                    path = os.path.join(directory, name)
                    result[os.path.relpath(path, base)] = os.readlink(path) if os.path.islink(path) else None
        return result

    def clean_run(self, kind: str):
        environment, _ = self.scenario(f"clean-{kind}", kind)
        hooks = Scripted()
        self.run_installer(AUDIT, environment=environment, hooks=hooks, transaction_id=FIXED)
        return hooks.reached, self.tree(environment)

    def remove_go(self, environment: dict):
        binary = Path(environment["HOME"]) / "empty-bin"
        binary.mkdir()
        environment["PATH"] = str(binary)

    def assert_link(self, directory: Path, name: str):
        target = directory / name
        self.assertTrue(target.is_symlink(), target)
        self.assertEqual(str((ROOT / "skills" / name).resolve()), os.readlink(target))

    def original_links(self, agent: Path, codex: Path):
        for directory in (agent, codex):
            directory.mkdir(parents=True, exist_ok=True)
            os.symlink("/original/research-with-evidence", directory / "research-with-evidence")

    def assert_original_links(self, agent: Path, codex: Path):
        for directory in (agent, codex):
            target = directory / "research-with-evidence"
            self.assertTrue(target.is_symlink())
            self.assertEqual("/original/research-with-evidence", os.readlink(target))

    def test_list_and_closed_selection(self):
        result = self.run_installer(["--list"])
        self.assertEqual(CATALOG, result.stdout.splitlines())

        environment, agent, codex, _ = self.fixture("selection")
        self.run_installer(
            ["--only", "research-with-evidence,design-with-intent", "--exclude", "design-with-intent"],
            environment=environment,
        )
        self.assert_link(agent, "research-with-evidence")
        self.assert_link(codex, "research-with-evidence")
        self.assertFalse((agent / "design-with-intent").exists())

        invalid, *_ = self.fixture("invalid")
        result = self.run_installer(["--only", "unknown-skill"], environment=invalid, expected=INCOMPLETE)
        self.assertIn("unknown skill", result.stderr)

    def test_usage_errors_are_incomplete(self):
        environment, *_ = self.fixture("usage")
        for arguments in (["--only", "Not_A_Name"], ["--list", "--only", "research-with-evidence"]):
            with self.subTest(arguments=arguments):
                self.run_installer(arguments, environment=environment, expected=INCOMPLETE)

    def test_unreadable_repository_is_incomplete(self):
        environment, *_ = self.fixture("unreadable")
        result = subprocess.run(
            [sys.executable, "-B", str(HELPER), "--repo", str(self.root / "absent"), "--list"],
            env=environment,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(INCOMPLETE, result.returncode, result.stderr)

    def test_only_adds_the_dependency_closure(self):
        environment, agent, codex, state = self.fixture("closure")
        result = self.run_installer(["--only", "review"], environment=environment)
        self.assertIn("Added dependencies of the selected skills: code-style, writing", result.stdout)
        for directory in (agent, codex, Path(environment["CLAUDE_SKILLS_DIR"])):
            self.assert_link(directory, "review")
            self.assert_link(directory, "code-style")
            self.assert_link(directory, "writing")
            self.assertFalse(os.path.lexists(directory / "research-with-evidence"))

    def test_thinking_can_be_selected_alone_or_omitted(self):
        for option in ("--only", "--exclude"):
            with self.subTest(option=option):
                environment, agent, codex, _ = self.fixture(option)
                self.run_script([option, "thinking"], environment=environment)
                expected = {"thinking"} if option == "--only" else set(CATALOG) - {"thinking"}
                for directory in (agent, codex, Path(environment["CLAUDE_SKILLS_DIR"])):
                    self.assertEqual({entry.name for entry in directory.iterdir()}, expected)
                    for name in expected:
                        self.assert_link(directory, name)

    def test_excluding_a_dependency_of_an_included_skill_is_refused(self):
        for index, (arguments, requirer) in enumerate(((["--exclude", "code-style"], "review"),
                                                       (["--only", "review", "--exclude", "code-style"],
                                                        "review"))):
            with self.subTest(arguments=arguments):
                environment, agent, codex, state = self.fixture(f"refused-exclude-{index}")
                result = self.run_installer(arguments, environment=environment, expected=INCOMPLETE)
                self.assertIn(f"--exclude code-style is a dependency of {requirer}", result.stderr)
                self.assertFalse(agent.exists())
                self.assertFalse(codex.exists())
                self.assertFalse(state.exists())

    def test_declared_dependencies_must_name_installable_skills(self):
        repo = self.root / "declared"
        skill = repo / "skills" / "needs-other"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("---\nname: needs-other\nmetadata:\n  dependencies: missing-skill\n---\n")
        with self.assertRaisesRegex(skills_installer.InstallError, "needs-other declares a dependency"):
            skills_installer.discover_catalog(repo)

    def test_dependency_decoder_accepts_one_form_and_refuses_every_other(self):
        decode = skills_installer.declared_dependencies
        self.assertEqual((), decode("---\nname: a\n---\n"))
        self.assertEqual(("b",), decode("---\nname: a\nmetadata:\n  owner: x\n  dependencies: b\n---\n"))
        self.assertEqual(("b", "c"), decode("---\nmetadata:\n  dependencies: b, c\nname: a\n---\n"))
        self.assertEqual(("b",), decode("---\n# about\nname: a\n\nmetadata:\n  dependencies: b\n---\n"))
        self.assertEqual((), decode("---\nname: a\n---\nmetadata:\n  dependencies: b\n"))
        refused = {
            "no frontmatter": "# a\n",
            "block list": "---\nmetadata:\n  dependencies:\n    - b\n---\n",
            "flow map": "---\nmetadata: {dependencies: b}\n---\n",
            "four-space indent": "---\nmetadata:\n    dependencies: b\n---\n",
            "quoted": '---\nmetadata:\n  dependencies: "b"\n---\n',
            "empty item": "---\nmetadata:\n  dependencies: b, , c\n---\n",
            "comma without space": "---\nmetadata:\n  dependencies: b,c\n---\n",
            "empty value": "---\nmetadata:\n  dependencies: \n---\n",
            "repeated metadata": "---\nmetadata:\n  dependencies: b\nmetadata:\n  owner: x\n---\n",
            "repeated dependencies": "---\nmetadata:\n  dependencies: b\n  dependencies: c\n---\n",
            "quoted key": '---\n"metadata":\n  dependencies: b\n---\n',
            "blank line in metadata": "---\nmetadata:\n\n  dependencies: b\n---\n",
            "comment in metadata": "---\nmetadata:\n# why\n  dependencies: b\n---\n",
        }
        for shape, text in refused.items():
            with self.subTest(shape=shape), self.assertRaises(skills_installer.InstallError):
                decode(text)

    def test_list_finds_the_package_under_safe_path(self):
        environment = os.environ.copy()
        environment["PYTHONSAFEPATH"] = "1"
        result = self.run_script(["--list"], environment=environment)
        self.assertEqual(CATALOG, result.stdout.splitlines())

    def test_no_go_dependency_and_default_install_all(self):
        environment, agent, codex, _ = self.fixture("no-go-default")
        self.remove_go(environment)
        result = self.run_script(environment=environment)
        self.assertNotIn("Go", result.stderr)
        for name in CATALOG:
            self.assert_link(agent, name)
            self.assert_link(codex, name)
            self.assert_link(Path(environment["CLAUDE_SKILLS_DIR"]), name)

        excluded, excluded_agent, excluded_codex, _ = self.fixture("excluded")
        self.remove_go(excluded)
        self.run_script(["--exclude", "coordinate-work"], environment=excluded)
        self.assertFalse((excluded_agent / "coordinate-work").exists())
        self.assertFalse((excluded_codex / "coordinate-work").exists())
        for directory in (excluded_agent, excluded_codex):
            self.assert_link(directory, "research-with-evidence")

    def test_claude_default_location_and_selective_install(self):
        environment, _, _, _ = self.fixture("claude-default")
        del environment["CLAUDE_SKILLS_DIR"]
        self.run_installer(["--only", "writing"], environment=environment)
        claude = Path(environment["HOME"]) / ".claude" / "skills"
        self.assert_link(claude, "writing")
        self.assertTrue((claude / "writing" / "library" / "index.md").is_file())
        self.assertFalse((claude / "research-with-evidence").exists())

        excluded, *_ = self.fixture("claude-excluded")
        self.run_installer(["--exclude", "coordinate-work"], environment=excluded)
        claude = Path(excluded["CLAUDE_SKILLS_DIR"])
        self.assert_link(claude, "writing")
        self.assertFalse((claude / "coordinate-work").exists())

    def test_claude_conflicts_fail_before_any_installation(self):
        for kind in ("nonlink", "equal-agent", "inside-codex", "symlink-parent"):
            with self.subTest(kind=kind):
                environment, agent, codex, state = self.fixture("claude-conflict-" + kind)
                claude = Path(environment["CLAUDE_SKILLS_DIR"])
                if kind == "nonlink":
                    claude.mkdir()
                    (claude / "research-with-evidence").write_text("keep")
                elif kind == "equal-agent":
                    environment["CLAUDE_SKILLS_DIR"] = str(agent)
                elif kind == "inside-codex":
                    environment["CLAUDE_SKILLS_DIR"] = str(codex / "nested")
                else:
                    real = claude.parent / "real"
                    real.mkdir()
                    claude.symlink_to(real, target_is_directory=True)
                self.run_installer(["--only", "research-with-evidence"],
                                   environment=environment, expected=FAILED)
                self.assertFalse(agent.exists())
                self.assertFalse(codex.exists())
                self.assertFalse((state / "journal.json").exists())
                if kind == "nonlink":
                    self.assertEqual("keep", (claude / "research-with-evidence").read_text())

    def test_nonlink_and_symlink_parent_fail_before_other_target_mutation(self):
        environment, agent, codex, state = self.fixture("hostile")
        agent.mkdir()
        (agent / "research-with-evidence").write_text("user owned")
        result = self.run_installer(["--only", "research-with-evidence"], environment=environment, expected=FAILED)
        self.assertIn("non-link target", result.stderr)
        self.assertEqual("user owned", (agent / "research-with-evidence").read_text())
        self.assertFalse(codex.exists())
        self.assertFalse((state / "journal.json").exists())

        linked_env, linked_agent, linked_codex, _ = self.fixture("symlink-parent")
        real = self.root / "symlink-parent" / "real"
        real.mkdir()
        parent = self.root / "symlink-parent" / "linked"
        parent.symlink_to(real, target_is_directory=True)
        linked_env["AGENT_SKILLS_DIR"] = str(parent / "skills")
        result = self.run_installer(["--only", "research-with-evidence"], environment=linked_env, expected=FAILED)
        self.assertIn("symlink component", result.stderr)
        self.assertFalse(linked_codex.exists())
        self.assertFalse(linked_agent.exists())

    def test_hostile_target_types_are_never_replaced(self):
        for kind in ("directory", "fifo"):
            with self.subTest(kind=kind):
                environment, agent, codex, state = self.fixture(f"hostile-{kind}")
                agent.mkdir()
                target = agent / "research-with-evidence"
                if kind == "directory":
                    target.mkdir()
                else:
                    os.mkfifo(target)
                result = self.run_installer(
                    ["--only", "research-with-evidence"], environment=environment, expected=FAILED
                )
                self.assertIn("non-link target", result.stderr)
                self.assertTrue(target.exists())
                self.assertFalse(codex.exists())
                self.assertFalse((state / "journal.json").exists())

    def test_journal_decodes_to_the_value_it_encodes(self):
        environment, agent, codex, state = self.fixture("round-trip")
        self.original_links(agent, codex)
        self.crash_at(Boundary(Stage.AFTER_JOURNAL), ["--only", "research-with-evidence,writing"], environment)
        value = json.loads((state / "journal.json").read_text())
        journal = skills_installer.Journal.from_json(value, ROOT)
        self.assertEqual(value, journal.to_json())

    def test_rollback_os_error_reports_the_recovery_journal(self):
        if os.geteuid() == 0:
            self.skipTest("root may unlink inside a read-only directory")
        environment, agent, codex, state = self.fixture("rollback-os-error")

        def interrupt_read_only():
            agent.chmod(0o555)
            signal.raise_signal(signal.SIGTERM)

        try:
            result = self.run_installer(["--only", "research-with-evidence"], environment=environment,
                                        hooks=Scripted({Boundary(Stage.AFTER_LINK, 1): interrupt_read_only}), expected=FAILED)
        finally:
            agent.chmod(0o755)
        self.assertIn("rollback failed; recovery journal preserved at", result.stderr)
        self.assertIn(str(state / "journal.json"), result.stderr)
        self.assertIn("rollback=[Errno 13]", result.stderr)
        self.assertTrue((state / "journal.json").exists())

        result = self.run_installer(["--only", "research-with-evidence"], environment=environment)
        self.assertIn("Recovered interrupted installer transaction", result.stdout)
        self.assert_link(agent, "research-with-evidence")
        self.assertFalse((state / "journal.json").exists())

    def test_all_target_lock_rejects_concurrent_invocation(self):
        environment, agent, codex, state = self.fixture("concurrent")
        second = []

        def run_second():
            second.append(self.run_installer(["--only", "research-with-evidence"], environment=environment, expected=FAILED))

        self.run_installer(["--only", "research-with-evidence"], environment=environment,
                           hooks=Scripted({Boundary(Stage.AFTER_LOCK): run_second}))
        self.assertIn("all-target lock", second[0].stderr)
        self.assert_link(agent, "research-with-evidence")
        self.assert_link(codex, "research-with-evidence")

    def test_backup_collision_refuses_before_mutation(self):
        environment, agent, codex, state = self.fixture("collision")
        self.original_links(agent, codex)
        (agent / ".skills-install-backup-fixed").mkdir()
        result = self.run_installer(["--only", "research-with-evidence"], environment=environment,
                                    transaction_id=FIXED, expected=FAILED)
        self.assertIn("backup collision", result.stderr)
        self.assert_original_links(agent, codex)
        self.assertFalse((state / "journal.json").exists())

    def test_replaced_links_keep_same_filesystem_backups(self):
        environment, agent, codex, state = self.fixture("retained-backups")
        self.original_links(agent, codex)
        result = self.run_installer(["--only", "research-with-evidence"], environment=environment,
                                    transaction_id=FIXED)
        self.assertIn("Retained same-filesystem backup", result.stdout)
        for directory in (agent, codex):
            self.assert_link(directory, "research-with-evidence")
            backup_root = directory / ".skills-install-backup-fixed"
            backup = backup_root / "research-with-evidence"
            self.assertTrue(backup.is_symlink())
            self.assertEqual("/original/research-with-evidence", os.readlink(backup))
            self.assertEqual(directory.stat().st_dev, backup_root.stat().st_dev)
        self.assertFalse((state / "journal.json").exists())

    def test_failure_at_every_boundary_restores_the_targets(self):
        stages = set()
        for kind in ("replace", "fresh"):
            reached, _ = self.clean_run(kind)
            journaled = reached.index(Boundary(Stage.AFTER_JOURNAL))
            for number, boundary in enumerate(reached):
                stages.add(boundary.stage)
                with self.subTest(kind=kind, boundary=str(boundary)):
                    environment, state = self.scenario(f"failure-{kind}-{number}", kind)
                    before = self.tree(environment)
                    result = self.run_installer(AUDIT, environment=environment,
                                                hooks=Scripted({boundary: failure(boundary)}), expected=FAILED)
                    self.assertIn(f"injected installer failure at {boundary}", result.stderr)
                    self.assertEqual(number >= journaled, "rollback completed" in result.stderr)
                    self.assertEqual(before, self.tree(environment))
                    self.assertFalse((state / "journal.json").exists())
                    archives = list(state.glob("failed-*.json"))
                    self.assertEqual(int(number >= journaled), len(archives))
                    for archive in archives:
                        skills_installer.Journal.from_json(json.loads(archive.read_text()), ROOT)
        self.assertEqual(set(Stage) - {Stage.BEFORE_ROLLBACK}, stages)

    def test_crash_at_every_boundary_recovers_to_the_clean_result(self):
        for kind in ("replace", "fresh"):
            reached, clean = self.clean_run(kind)
            journaled = reached.index(Boundary(Stage.AFTER_JOURNAL))
            for number, boundary in enumerate(reached):
                with self.subTest(kind=kind, boundary=str(boundary)):
                    environment, state = self.scenario(f"crash-{kind}-{number}", kind)
                    self.crash_at(boundary, AUDIT, environment)
                    journal = state / "journal.json"
                    self.assertEqual(number >= journaled, journal.is_file())
                    txid = json.loads(journal.read_text())["transaction_id"] if journal.is_file() else None
                    result = self.run_installer(AUDIT, environment=environment, transaction_id=FIXED)
                    self.assertEqual(number >= journaled, "Recovered interrupted installer transaction" in result.stdout)
                    self.assertEqual(clean, self.tree(environment))
                    self.assertFalse(journal.exists())
                    if txid is not None:
                        self.assertTrue((state / f"recovered-{txid}.json").is_file())

    def test_failed_rollback_preserves_journal_then_recovers(self):
        environment, agent, codex, state = self.fixture("rollback-failure")
        self.original_links(agent, codex)
        failed = Scripted({Boundary(Stage.AFTER_LINK, 1): failure(Boundary(Stage.AFTER_LINK, 1)),
                           Boundary(Stage.BEFORE_ROLLBACK, 1): failure(Boundary(Stage.BEFORE_ROLLBACK, 1))})
        result = self.run_installer(["--only", "research-with-evidence"], environment=environment,
                                    hooks=failed, expected=FAILED)
        self.assertIn("rollback failed", result.stderr)
        self.assertTrue((state / "journal.json").is_file())

        result = self.run_installer(["--only", "research-with-evidence"], environment=environment)
        self.assertIn("Recovered interrupted installer transaction", result.stdout)
        self.assert_link(agent, "research-with-evidence")
        self.assert_link(codex, "research-with-evidence")
        self.assertFalse((state / "journal.json").exists())

    def test_signal_after_first_link_rolls_back(self):
        environment, agent, codex, state = self.fixture("signal")
        self.original_links(agent, codex)
        result = self.run_installer(
            ["--only", "research-with-evidence"], environment=environment,
            hooks=Scripted({Boundary(Stage.AFTER_LINK, 1): lambda: signal.raise_signal(signal.SIGTERM)}), expected=FAILED,
        )
        self.assertIn("installer interrupted by signal", result.stderr)
        self.assertIn("rollback completed", result.stderr)
        self.assert_original_links(agent, codex)
        self.assertFalse((state / "journal.json").exists())

    def test_recovery_refuses_a_target_recreated_beside_its_backup(self):
        environment, agent, codex, state = self.fixture("concurrent-recreate")
        self.original_links(agent, codex)
        self.crash_at(Boundary(Stage.AFTER_BACKUP, 1), AUDIT, environment)
        # Even an identical newly created link must not be removed by rollback.
        (agent / "research-with-evidence").symlink_to("/original/research-with-evidence")
        result = self.run_installer(["--only", "research-with-evidence"], environment=environment, expected=FAILED)
        self.assertIn("both original and backup", result.stderr)
        self.assertEqual("/original/research-with-evidence", os.readlink(agent / "research-with-evidence"))
        self.assertTrue((state / "journal.json").is_file())

    def test_migration_flag_is_rejected(self):
        environment, agent, codex, state = self.fixture("migrate-flag")
        result = self.run_installer(["--migrate"], environment=environment, expected=INCOMPLETE)
        self.assertIn("unrecognized arguments: --migrate", result.stderr)
        self.assertFalse(agent.exists())
        self.assertFalse(state.exists())

    def test_transaction_ids_are_validated_on_construction(self):
        for value in ("", "-leading-hyphen", "has space", "a" * 81, 7):
            with self.subTest(value=value), self.assertRaises(skills_installer.InstallError):
                skills_installer.TransactionId.parse(value)
        self.assertEqual("fixed", skills_installer.TransactionId.parse("fixed").value)

    def test_boundaries_take_an_index_exactly_when_their_stage_repeats(self):
        for stage in Stage:
            with self.subTest(stage=stage.value):
                if stage.indexed:
                    self.assertEqual(f"{stage.value}:2", str(Boundary(stage, 2)))
                    for invalid in ((), (0,)):
                        with self.assertRaises(ValueError):
                            Boundary(stage, *invalid)
                else:
                    self.assertEqual(stage.value, str(Boundary(stage)))
                    with self.assertRaises(ValueError):
                        Boundary(stage, 1)

    def pending_journal(self, name: str):
        environment, agent, codex, state = self.fixture(name)
        self.original_links(agent, codex)
        self.crash_at(Boundary(Stage.AFTER_LINK, 1), AUDIT, environment)
        return environment, agent, codex, state / "journal.json"

    def assert_journal_untouched(self, journal: Path, text: str, agent: Path, codex: Path):
        self.assertEqual(text, journal.read_text())
        self.assert_link(agent, "research-with-evidence")
        self.assertEqual("/original/research-with-evidence", os.readlink(codex / "research-with-evidence"))

    def test_journals_of_older_installers_are_refused_with_recovery_instructions(self):
        def v2_install(value):
            value["schema_version"] = "skills-install-transaction/v2"
            for operation in value["operations"]:
                operation["action"] = "install"

        def v2_retire(value):
            v2_install(value)
            value["operations"][0]["action"] = "retire"

        def v1(value):
            value["schema_version"] = "skills-install-transaction/v1"

        for index, edit in enumerate((v2_install, v2_retire, v1)):
            with self.subTest(edit=edit.__name__):
                environment, agent, codex, journal = self.pending_journal(f"older-journal-{index}")
                value = json.loads(journal.read_text())
                edit(value)
                journal.write_text(json.dumps(value))
                result = self.run_installer(AUDIT, environment=environment, expected=INCOMPLETE)
                self.assertIn(f"cannot recover the pending transaction journal {journal}", result.stderr)
                self.assertIn(f"Restore the skill links from {', '.join(value['backup_roots'])}, "
                              "then remove the journal.", result.stderr)
                self.assert_journal_untouched(journal, json.dumps(value), agent, codex)

    def test_a_journal_that_does_not_parse_points_at_the_target_directories(self):
        environment, agent, codex, journal = self.pending_journal("unparsed-journal")
        journal.write_text("not json")
        result = self.run_installer(AUDIT, environment=environment, expected=INCOMPLETE)
        self.assertIn(f"cannot recover the pending transaction journal {journal}", result.stderr)
        self.assertIn(".skills-install-backup-* directories in", result.stderr)
        self.assertIn(str(agent), result.stderr)
        self.assert_journal_untouched(journal, "not json", agent, codex)

    def test_a_journal_of_another_checkout_is_left_for_that_checkout(self):
        environment, agent, codex, journal = self.pending_journal("foreign-journal")
        other = "/elsewhere/skills"
        value = json.loads(journal.read_text())
        value["repository_root"] = other
        journal.write_text(json.dumps(value))
        result = self.run_installer(AUDIT, environment=environment, expected=FAILED)
        self.assertIn(f"the pending transaction journal {journal} belongs to the checkout at {other}; "
                      "run install.sh from that repository to recover it.", result.stderr)
        self.assertNotIn("remove the journal", result.stderr)
        self.assert_journal_untouched(journal, json.dumps(value), agent, codex)

if __name__ == "__main__":
    unittest.main()
