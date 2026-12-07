"""Tests for cause 10 (skillOverrides) and cause 11 (user-invocable).

Includes the binding non-causes: a blank line above the opening ---, or
unclosed frontmatter, does NOT hide a command — so user-invocable: false
in such a file must not fire cause 11.
"""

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


class TestSkillOverrides(Env):
    def test_settings_local_json(self):
        self.write_command("tidy")
        self.write_settings({"skillOverrides": {"tidy": "off"}})
        diagnosis, code = self.check("tidy")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "skill-overrides")
        self.assertIn(".claude/settings.local.json", diagnosis.detail)
        self.assertIn("press Space", diagnosis.fix)
        self.assertIn('.claude/settings.local.json', diagnosis.fix)

    def test_settings_json(self):
        self.write_command("tidy")
        self.write_settings({"skillOverrides": {"tidy": "off"}},
                            filename=".claude/settings.json")
        diagnosis, code = self.check("tidy")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "skill-overrides")
        self.assertIn(".claude/settings.json", diagnosis.detail)

    def test_home_settings_json(self):
        self.write_command("tidy")
        self.write_settings({"skillOverrides": {"tidy": "off"}},
                            filename=".claude/settings.json", where="home")
        diagnosis, code = self.check("tidy")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "skill-overrides")

    def test_overrides_on_does_not_fire(self):
        self.write_command("tidy")
        self.write_settings({"skillOverrides": {"tidy": "on"}})
        diagnosis, code = self.check("tidy")
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)

    def test_overrides_for_another_name_does_not_fire(self):
        self.write_command("tidy")
        self.write_settings({"skillOverrides": {"standup": "off"}})
        diagnosis, code = self.check("tidy")
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)

    def test_broken_settings_json_is_skipped(self):
        self.write_command("tidy")
        self.write_settings("{not json")
        diagnosis, code = self.check("tidy")
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)

    def test_overrides_beats_user_invocable(self):
        # Table order: cause 10 before cause 11.
        self.write_command("tidy", content=USER_INVOCABLE_COMMAND)
        self.write_settings({"skillOverrides": {"tidy": "off"}})
        diagnosis, code = self.check("tidy")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "skill-overrides")


class TestUserInvocable(Env):
    def test_command_file(self):
        self.write_command("tidy", content=USER_INVOCABLE_COMMAND)
        diagnosis, code = self.check("tidy")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "user-invocable")
        self.assertIn('line 3 of .claude/commands/tidy.md', diagnosis.detail)
        self.assertEqual(
            diagnosis.fix,
            "Delete the user-invocable: false line from "
            ".claude/commands/tidy.md.")

    def test_skill_file(self):
        self.write_skill("tidy", content=USER_INVOCABLE_SKILL)
        diagnosis, code = self.check("tidy")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "user-invocable")
        self.assertIn(".claude/skills/tidy/SKILL.md", diagnosis.detail)

    def test_user_invocable_true_does_not_fire(self):
        self.write_command(
            "tidy",
            content="---\ndescription: Tidy.\nuser-invocable: true\n---\n\nTidy.\n")
        diagnosis, code = self.check("tidy")
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)

    def test_no_frontmatter_does_not_fire(self):
        self.write_command("tidy", content="Tidy the workspace.\n")
        diagnosis, code = self.check("tidy")
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)

    def test_blank_line_above_dashes_does_not_fire(self):
        # Binding non-cause: a blank line above --- means Claude Code
        # treats the whole file as content — the key has no effect.
        self.write_command(
            "tidy",
            content="\n---\ndescription: Tidy.\nuser-invocable: false\n---\n\nTidy.\n")
        diagnosis, code = self.check("tidy")
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)

    def test_unclosed_frontmatter_does_not_fire(self):
        self.write_command(
            "tidy",
            content="---\ndescription: Tidy.\nuser-invocable: false\n\nTidy.\n")
        diagnosis, code = self.check("tidy")
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)

    def test_key_in_body_does_not_fire(self):
        self.write_command(
            "tidy",
            content="---\ndescription: Tidy.\n---\n\nuser-invocable: false\n")
        diagnosis, code = self.check("tidy")
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)


if __name__ == "__main__":
    import unittest
    unittest.main()
