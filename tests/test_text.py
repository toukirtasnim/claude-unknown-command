"""Tests for the pasted-text classification (cause 1, plus the cause-10/11
text verdicts) and the "not an Unknown-command error" stop.
"""

from _helpers import Env


class TestPastedText(Env):
    def test_unknown_command_proceeds_to_disk_checks(self):
        self.write_command("standup")
        diagnosis, code = self.check("standup",
                                     text="Unknown command: /standup")
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)

    def test_unknown_command_case_insensitive(self):
        diagnosis, code = self.check("standup",
                                     text="UNKNOWN COMMAND: /standup")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "wrong-folder")

    def test_message_position(self):
        self.write_command("standup")
        diagnosis, code = self.check("standup", text="please run /standup")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "message-position")
        self.assertIn("very start of your message", diagnosis.fix)

    def test_message_position_fix_is_verbatim(self):
        diagnosis, code = self.check("standup", text="please run /standup")
        self.assertEqual(
            diagnosis.fix,
            "Put /standup at the very start of your message — anything "
            "before it turns the whole message into plain text. Text "
            "after the name is fine; it becomes the command's arguments.")

    def test_text_starting_with_command_proceeds(self):
        self.write_command("standup")
        diagnosis, code = self.check("standup",
                                     text="/standup please do it")
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)

    def test_text_starting_with_command_but_missing_on_disk(self):
        diagnosis, code = self.check("standup", text="/standup")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "wrong-folder")

    def test_skilloverrides_text_with_settings_file(self):
        self.write_command("tidy")
        self.write_settings({"skillOverrides": {"tidy": "off"}})
        diagnosis, code = self.check(
            "tidy", text="This skill is disabled via skillOverrides")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "skill-overrides")
        self.assertIn(".claude/settings.local.json", diagnosis.detail)
        self.assertIn("press Space", diagnosis.fix)

    def test_skilloverrides_text_without_settings_file(self):
        # The text is the diagnosis even when no settings file on this
        # disk names it.
        self.write_command("tidy")
        diagnosis, code = self.check(
            "tidy", text="This skill is disabled via skillOverrides")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "skill-overrides")

    def test_only_be_invoked_text_names_the_file(self):
        self.write_command(
            "tidy",
            content="---\ndescription: Tidy.\nuser-invocable: false\n---\n\nTidy.\n")
        diagnosis, code = self.check(
            "tidy",
            text="This skill can only be invoked by Claude, not directly "
                 "by users.")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "user-invocable")
        self.assertIn(".claude/commands/tidy.md", diagnosis.detail)

    def test_only_be_invoked_text_without_file(self):
        diagnosis, code = self.check(
            "tidy",
            text="This skill can only be invoked by Claude, not directly "
                 "by users.")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "user-invocable")

    def test_not_an_error(self):
        diagnosis, code = self.check("standup", text="hello world")
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)
        self.assertTrue(diagnosis.detail.startswith(
            "Not an Unknown-command error"))
        self.assertIn("Unknown command: /standup", diagnosis.fix)

    def test_not_an_error_even_with_valid_file(self):
        self.write_command("standup")
        diagnosis, code = self.check("standup", text="hello world")
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)

    def test_no_text_skips_message_position(self):
        self.write_command("standup")
        diagnosis, code = self.check("standup")
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)
        self.assertIsNotNone(diagnosis.note)
        self.assertIn("message-position check was skipped", diagnosis.note)

    def test_no_text_missing_file_is_cause_3(self):
        diagnosis, code = self.check("standup")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "wrong-folder")


if __name__ == "__main__":
    import unittest
    unittest.main()
