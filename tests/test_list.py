"""Tests for --list: every loaded command with its source file."""

import os

from _helpers import Env
from unknown_command.listing import list_commands


class TestList(Env):
    def test_empty(self):
        commands, checked = list_commands(self.project, self.home)
        self.assertEqual(commands, [])
        self.assertEqual(len(checked), 4)
        self.assertIn(".claude/commands", checked)

    def test_project_command(self):
        self.write_command("standup")
        commands, _ = list_commands(self.project, self.home)
        self.assertEqual(commands, [
            {"name": "/standup", "source": ".claude/commands/standup.md",
             "kind": "command", "note": None}])

    def test_subfolder_command_uses_colon(self):
        self.write_command("sync", path=".claude/commands/git/sync.md")
        commands, _ = list_commands(self.project, self.home)
        self.assertEqual(commands[0]["name"], "/git:sync")
        self.assertEqual(commands[0]["source"],
                         ".claude/commands/git/sync.md")

    def test_skill_listed(self):
        self.write_skill("standup")
        commands, _ = list_commands(self.project, self.home)
        self.assertEqual(commands, [
            {"name": "/standup",
             "source": ".claude/skills/standup/SKILL.md",
             "kind": "skill", "note": None}])

    def test_skill_folder_without_skill_md_ignored(self):
        os.makedirs(os.path.join(self.project, ".claude", "skills",
                                 "empty"))
        commands, _ = list_commands(self.project, self.home)
        self.assertEqual(commands, [])

    def test_non_md_files_ignored(self):
        self.write_command("tidy", path=".claude/commands/tidy.txt")
        commands, _ = list_commands(self.project, self.home)
        self.assertEqual(commands, [])

    def test_collision_flagged_on_the_line(self):
        self.write_command("standup")
        self.write_skill("standup")
        commands, _ = list_commands(self.project, self.home)
        self.assertEqual(len(commands), 1)
        self.assertEqual(commands[0]["name"], "/standup")
        self.assertEqual(commands[0]["source"],
                         ".claude/skills/standup/SKILL.md")
        self.assertEqual(commands[0]["kind"], "skill")
        self.assertEqual(commands[0]["note"],
                         "skill wins over .claude/commands/standup.md")

    def test_personal_beats_project(self):
        self.write_command("standup")
        self.write_command("standup", where="home")
        commands, _ = list_commands(self.project, self.home)
        self.assertEqual(len(commands), 1)
        self.assertTrue(commands[0]["source"].endswith(
            ".claude/commands/standup.md"))
        # The personal copy wins: its source is under the (fake) home.
        self.assertTrue(commands[0]["source"].startswith(self.home))

    def test_sorted_by_name(self):
        self.write_command("zebra")
        self.write_command("apple")
        self.write_skill("mango")
        commands, _ = list_commands(self.project, self.home)
        self.assertEqual([c["name"] for c in commands],
                         ["/apple", "/mango", "/zebra"])


if __name__ == "__main__":
    import unittest
    unittest.main()
