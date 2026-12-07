"""Tests for cause 8 (wrong launch directory) and cause 9 (skill-wins
collision), including the skill-wins frontmatter rule: causes 10-11 read
the file that actually runs (the skill), never the shadowed command file.
"""

import os

from _helpers import Env

USER_INVOCABLE_COMMAND = """\
---
description: Tidy up the workspace.
user-invocable: false
---

Tidy the workspace.
"""

USER_INVOCABLE_SKILL = """\
---
name: tidy
description: Tidy up the workspace.
user-invocable: false
---

Tidy the workspace.
"""


class TestWrongDirectory(Env):
    def _child_project(self):
        child = os.path.join(self._tmp.name, "notes-app")
        os.makedirs(os.path.join(child, ".claude", "commands"))
        with open(os.path.join(child, ".claude", "commands",
                               "standup.md"), "w",
                  encoding="utf-8") as handle:
            handle.write("---\ndescription: Standup.\n---\n\nStandup.\n")
        return child

    def test_started_one_level_above(self):
        child = self._child_project()
        diagnosis, code = self.check(
            "standup", project=child, cwd=self._tmp.name)
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "wrong-directory")
        self.assertIn(child, diagnosis.detail)
        self.assertEqual(diagnosis.fix, "cd %s && claude" % child)

    def test_relative_project_fix(self):
        child = self._child_project()
        diagnosis, code = self.check(
            "standup", project="notes-app", cwd=self._tmp.name)
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "wrong-directory")
        self.assertEqual(diagnosis.fix, "cd notes-app && claude")

    def test_started_inside_a_subfolder_still_loads(self):
        child = self._child_project()
        sub = os.path.join(child, "src")
        os.makedirs(sub)
        diagnosis, code = self.check(
            "standup", project=child, cwd=sub)
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)

    def test_project_is_cwd(self):
        child = self._child_project()
        diagnosis, code = self.check(
            "standup", project=child, cwd=child)
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)

    def test_personal_command_never_triggers(self):
        # A personal command loads from any directory.
        self.write_command("standup", where="home")
        diagnosis, code = self.check(
            "standup", project=self.project, cwd=self._tmp.name)
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)

    def test_file_nowhere_is_cause_3_not_cause_8(self):
        diagnosis, code = self.check(
            "standup", project=self.project, cwd=self._tmp.name)
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "wrong-folder")

    def test_project_above_repo_root_fires(self):
        # Repo root is the child project; the parent project is above it,
        # so starting in the child's subfolder does not load the parent.
        parent = os.path.join(self._tmp.name, "parent")
        child = os.path.join(parent, "notes-app")
        os.makedirs(os.path.join(parent, ".claude", "commands"))
        with open(os.path.join(parent, ".claude", "commands",
                               "standup.md"), "w",
                  encoding="utf-8") as handle:
            handle.write("---\ndescription: Standup.\n---\n\nStandup.\n")
        os.makedirs(os.path.join(child, ".git"))
        deep = os.path.join(child, "src")
        os.makedirs(deep)
        diagnosis, code = self.check(
            "standup", project=parent, cwd=deep)
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "wrong-directory")

    def test_project_is_repo_root_does_not_fire(self):
        parent = os.path.join(self._tmp.name, "parent")
        child = os.path.join(parent, "notes-app")
        os.makedirs(os.path.join(parent, ".claude", "commands"))
        with open(os.path.join(parent, ".claude", "commands",
                               "standup.md"), "w",
                  encoding="utf-8") as handle:
            handle.write("---\ndescription: Standup.\n---\n\nStandup.\n")
        os.makedirs(os.path.join(parent, ".git"))
        deep = os.path.join(child, "src")
        os.makedirs(deep)
        diagnosis, code = self.check(
            "standup", project=parent, cwd=deep)
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)


class TestSkillWins(Env):
    def test_project_command_plus_project_skill(self):
        self.write_command("standup")
        self.write_skill("standup")
        diagnosis, code = self.check("standup")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "skill-wins")
        self.assertIn(".claude/commands/standup.md", diagnosis.detail)
        self.assertIn(".claude/skills/standup/SKILL.md", diagnosis.detail)
        self.assertIn("The skill wins: edit .claude/skills/standup/SKILL.md",
                      diagnosis.fix)
        self.assertEqual(diagnosis.found_at,
                         ".claude/skills/standup/SKILL.md")

    def test_project_command_plus_personal_skill(self):
        self.write_command("standup")
        self.write_skill("standup", where="home")
        diagnosis, code = self.check("standup")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "skill-wins")

    def test_personal_command_plus_project_skill(self):
        self.write_command("standup", where="home")
        self.write_skill("standup")
        diagnosis, code = self.check("standup")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "skill-wins")

    def test_command_only_is_not_a_collision(self):
        self.write_command("standup")
        diagnosis, code = self.check("standup")
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)

    def test_skill_only_is_not_a_collision(self):
        self.write_skill("standup")
        diagnosis, code = self.check("standup")
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)

    def test_shadowed_command_frontmatter_is_not_read(self):
        # The command file says user-invocable: false, the skill does
        # not. Cause 11 must not fire from the shadowed file: the
        # verdict is the collision (cause 9), in table order.
        self.write_command("tidy", content=USER_INVOCABLE_COMMAND)
        self.write_skill("tidy")
        diagnosis, code = self.check("tidy")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "skill-wins")

    def test_running_file_is_the_skill_when_both_exist(self):
        # The skill has user-invocable: false; the verdict is still the
        # collision (cause 9 fires first), but found_at names the skill —
        # the file that runs.
        self.write_command("tidy")
        self.write_skill("tidy", content=USER_INVOCABLE_SKILL)
        diagnosis, code = self.check("tidy")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "skill-wins")
        self.assertEqual(diagnosis.found_at,
                         ".claude/skills/tidy/SKILL.md")

    def test_text_verdict_names_the_skill_file(self):
        # With the pasted "only be invoked by Claude" text, the cause-11
        # verdict names the skill file, not the shadowed command file.
        self.write_command("tidy")
        self.write_skill("tidy", content=USER_INVOCABLE_SKILL)
        diagnosis, code = self.check(
            "tidy",
            text="This skill can only be invoked by Claude, not directly "
                 "by users.")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "user-invocable")
        self.assertIn(".claude/skills/tidy/SKILL.md", diagnosis.detail)


if __name__ == "__main__":
    import unittest
    unittest.main()
