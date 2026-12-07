"""Wrapper tests: invoke the `claude-unknown-command` wrapper exactly as a
user would after cloning — via sys.executable, so the suite passes 100%
on a raw clone where the executable bit was lost on upload (Day 3
lesson). No test in this repo relies on the wrapper being executable.
"""

import os
import subprocess
import sys
import unittest

from _helpers import REPO_ROOT

WRAPPER = os.path.join(REPO_ROOT, "claude-unknown-command")


def run_wrapper(*argv, **kwargs):
    return subprocess.run(
        [sys.executable, WRAPPER] + list(argv),
        cwd=REPO_ROOT, capture_output=True, text=True, timeout=120,
        **kwargs)


class TestWrapper(unittest.TestCase):
    def test_version(self):
        proc = run_wrapper("--version")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("claude-unknown-command", proc.stdout)

    def test_help(self):
        proc = run_wrapper("--help")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("The 11 causes", proc.stdout)

    def test_diagnose_wrong_folder_fixture(self):
        proc = run_wrapper(
            "diagnose", "standup", "--project",
            "examples/demo/wrong-folder")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("Cause: wrong-folder", proc.stdout)
        self.assertIn("commands/standup.md", proc.stdout)
        self.assertIn("mv commands/standup.md "
                      ".claude/commands/standup.md", proc.stdout)

    def test_demo_message_position(self):
        proc = run_wrapper("demo", "message-position")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("Cause: message-position", proc.stdout)
        self.assertIn("PASS", proc.stdout)

    def test_demo_all(self):
        proc = run_wrapper("demo", "--all")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("11/11 demos passed", proc.stdout)

    def test_list_control_ok(self):
        # --home points at a fixture with no .claude/commands, so the
        # project copy wins and prints with its relative path.
        proc = run_wrapper("--list", "--project",
                           "examples/demo/control-ok", "--home",
                           "examples/demo/wrong-folder")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("/standup — .claude/commands/standup.md", proc.stdout)

    def test_python_module_entrypoint(self):
        proc = subprocess.run(
            [sys.executable, "-m", "unknown_command", "--version"],
            cwd=REPO_ROOT, capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 0)
        self.assertIn("claude-unknown-command", proc.stdout)


if __name__ == "__main__":
    unittest.main()
