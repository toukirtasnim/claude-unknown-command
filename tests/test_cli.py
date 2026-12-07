"""Tests for the CLI surface: flags, exit codes, --json shape, --help."""

import io
import json
import os
import sys
from contextlib import redirect_stdout, redirect_stderr

from unknown_command.cli import main
from unknown_command import __version__
from _helpers import Env, REPO_ROOT


def run_cli(argv, cwd=None):
    """Run main(argv), capturing stdout/stderr; return (exit, out, err).

    cwd: temporarily change into this directory first — diagnose reads the
    current working directory for cause 8, so a test that passes
    --project must run from the project dir, as a user would.
    """
    out, err = io.StringIO(), io.StringIO()
    previous = os.getcwd()
    try:
        if cwd is not None:
            os.chdir(cwd)
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
    except SystemExit as exc:
        code = exc.code
    finally:
        os.chdir(previous)
    return code, out.getvalue(), err.getvalue()


class TestCli(Env):
    def test_version(self):
        code, out, _ = run_cli(["--version"])
        self.assertEqual(code, 0)
        self.assertIn(__version__, out)

    def test_top_help(self):
        code, out, _ = run_cli(["--help"])
        self.assertEqual(code, 0)
        self.assertIn("diagnose", out)
        self.assertIn("demo", out)
        self.assertIn("--list", out)
        self.assertIn("The 11 causes", out)
        self.assertIn("message-position", out)
        self.assertIn("user-invocable", out)
        self.assertIn("Exit codes", out)

    def test_diagnose_help(self):
        code, out, _ = run_cli(["diagnose", "--help"])
        self.assertEqual(code, 0)
        self.assertIn("--project", out)
        self.assertIn("--home", out)
        self.assertIn("test override", out)
        self.assertIn("wrong-folder", out)

    def test_demo_help(self):
        code, out, _ = run_cli(["demo", "--help"])
        self.assertEqual(code, 0)
        self.assertIn("--all", out)
        self.assertIn("wrong-folder", out)

    def test_no_args_is_usage_error(self):
        code, _, _ = run_cli([])
        self.assertEqual(code, 2)

    def test_diagnose_no_name_is_usage_error(self):
        code, _, err = run_cli(["diagnose"])
        self.assertEqual(code, 2)
        self.assertIn("command name", err)

    def test_bad_flag_is_usage_error(self):
        code, _, _ = run_cli(["diagnose", "standup", "--nope"])
        self.assertEqual(code, 2)

    def test_missing_project_is_usage_error(self):
        code, _, err = run_cli(["diagnose", "standup", "--project",
                                "/no/such/dir"])
        self.assertEqual(code, 2)
        self.assertIn("project directory", err)

    def test_missing_home_is_usage_error(self):
        code, _, err = run_cli(["diagnose", "standup", "--home",
                                "/no/such/home"])
        self.assertEqual(code, 2)
        self.assertIn("--home", err)

    def test_diagnose_json_shape_cause(self):
        self.write_command("standup", path="commands/standup.md")
        code, out, _ = run_cli(["diagnose", "standup", "--project",
                                self.project, "--home", self.home, "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(
            set(data.keys()),
            {"command", "cause", "cause_name", "detail", "fix",
             "found_at", "checked", "matched"})
        self.assertEqual(data["command"], "standup")
        self.assertEqual(data["cause"], "wrong-folder")
        self.assertTrue(data["matched"])
        self.assertIsNone(data["found_at"])
        # One JSON object on stdout, nothing else.
        self.assertEqual(out.strip().count("\n"), 0)

    def test_diagnose_json_shape_no_cause(self):
        self.write_command("standup")
        code, out, _ = run_cli(["diagnose", "standup", "--project",
                                self.project, "--home", self.home, "--json"],
                               cwd=self.project)
        self.assertEqual(code, 1)
        data = json.loads(out)
        self.assertIsNone(data["cause"])
        self.assertIsNone(data["cause_name"])
        self.assertFalse(data["matched"])
        self.assertEqual(data["found_at"], ".claude/commands/standup.md")

    def test_diagnose_json_shape_not_an_error(self):
        code, out, _ = run_cli(["diagnose", "standup", "hello",
                                "--project", self.project,
                                "--home", self.home, "--json"])
        self.assertEqual(code, 1)
        data = json.loads(out)
        self.assertIsNone(data["cause"])
        self.assertIn("Not an Unknown-command error", data["detail"])

    def test_demo_json_shape(self):
        code, out, _ = run_cli(["demo", "wrong-folder", "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(
            set(data.keys()),
            {"demo", "expected", "actual", "pass", "diagnosis"})
        self.assertEqual(data["demo"], "wrong-folder")
        self.assertTrue(data["pass"])

    def test_demo_all_json_shape(self):
        code, out, _ = run_cli(["demo", "--all", "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(set(data.keys()), {"results", "pass"})
        self.assertEqual(len(data["results"]), 11)
        self.assertTrue(data["pass"])
        self.assertTrue(all(r["pass"] for r in data["results"]))

    def test_demo_unknown_id_is_usage_error(self):
        code, _, err = run_cli(["demo", "no-such-cause"])
        self.assertEqual(code, 2)
        self.assertIn("unknown demo", err)

    def test_demo_no_args_is_usage_error(self):
        code, _, _ = run_cli(["demo"])
        self.assertEqual(code, 2)

    def test_demo_list(self):
        code, out, _ = run_cli(["demo", "--list"])
        self.assertEqual(code, 0)
        self.assertIn("wrong-folder", out)
        self.assertIn("control-ok", out)
        self.assertIn("negative control", out)

    def test_demo_all(self):
        code, out, _ = run_cli(["demo", "--all"])
        self.assertEqual(code, 0)
        self.assertIn("11/11 demos passed", out)

    def test_list_json_shape(self):
        self.write_command("standup")
        self.write_command("sync", path=".claude/commands/git/sync.md")
        code, out, _ = run_cli(["--list", "--project", self.project,
                                "--home", self.home, "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(set(data.keys()), {"commands", "checked"})
        self.assertEqual([c["name"] for c in data["commands"]],
                         ["/git:sync", "/standup"])
        self.assertEqual(data["commands"][0]["kind"], "command")
        self.assertIsNone(data["commands"][0]["note"])

    def test_list_human_empty(self):
        code, out, _ = run_cli(["--list", "--project", self.project,
                                "--home", self.home])
        self.assertEqual(code, 0)
        self.assertIn("No custom commands found", out)
        self.assertIn("Checked:", out)

    def test_list_human_collision(self):
        self.write_command("standup")
        self.write_skill("standup")
        code, out, _ = run_cli(["--list", "--project", self.project,
                                "--home", self.home])
        self.assertEqual(code, 0)
        self.assertIn("/standup — .claude/skills/standup/SKILL.md "
                      "(skill wins over .claude/commands/standup.md)", out)

    def test_list_missing_project_is_usage_error(self):
        code, _, err = run_cli(["--list", "--project", "/no/such/dir"])
        self.assertEqual(code, 2)

    def test_success_test_step_2(self):
        # SPEC success test 2: diagnose the wrong-folder demo directly.
        code, out, _ = run_cli(["diagnose", "standup", "--project",
                                os.path.join(REPO_ROOT, "examples", "demo",
                                             "wrong-folder")])
        self.assertEqual(code, 0)
        self.assertIn("Cause: wrong-folder", out)
        self.assertIn("commands/standup.md", out)
        self.assertIn("mv commands/standup.md "
                      ".claude/commands/standup.md", out)

    def test_success_test_step_6(self):
        # SPEC success test 6: nonsense name, no project → cause 3, exit 0.
        code, out, _ = run_cli(["diagnose", "nonsense-name-xyz",
                                "--project", self.project,
                                "--home", self.home])
        self.assertEqual(code, 0)
        self.assertIn("Cause: wrong-folder", out)
        self.assertIn("does not exist on disk", out)


if __name__ == "__main__":
    import unittest
    unittest.main()
