"""Tests for cause 2 — the name itself is invalid.

Sub-checks in spec order: (a) refused characters / hidden characters /
two spaces / leading-trailing space, (b) reserved name, (c) over 256
characters. The name check runs before any disk lookup.
"""

from _helpers import Env


class TestNameInvalid(Env):
    def test_refused_angle_brackets(self):
        diagnosis, code = self.check("fix<bug>")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "name-invalid")
        self.assertIn("U+003C", diagnosis.detail)
        self.assertIn("U+003E", diagnosis.detail)
        self.assertIn("mv .claude/commands/fixU+003CbugU+003E "
                      ".claude/commands/fixbug", diagnosis.fix)

    def test_zero_width_space_built_at_runtime(self):
        # U+200B built here, never typed into a filename or a literal.
        name = "demo" + "\u200b" + "skill"
        diagnosis, code = self.check(name)
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "name-invalid")
        self.assertIn("U+200B", diagnosis.detail)
        self.assertIn("zero-width space", diagnosis.detail)
        self.assertIn("demoskill", diagnosis.fix)

    def test_double_space(self):
        diagnosis, code = self.check("my  command")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "name-invalid")
        self.assertIn("two spaces in a row", diagnosis.detail)

    def test_leading_space(self):
        diagnosis, code = self.check(" standup")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "name-invalid")
        self.assertIn("leading space", diagnosis.detail)

    def test_trailing_space(self):
        diagnosis, code = self.check("standup ")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "name-invalid")
        self.assertIn("trailing space", diagnosis.detail)

    def test_reserved_ship(self):
        diagnosis, code = self.check("ship")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "name-invalid")
        self.assertIn("reserved", diagnosis.detail)
        self.assertEqual(
            diagnosis.fix,
            "rename it — ship is reserved by Claude Code, pick another "
            "name")

    def test_reserved_ship_local_and_steward(self):
        for name in ("ship-local", "steward"):
            diagnosis, code = self.check(name)
            self.assertEqual(code, 0, name)
            self.assertEqual(diagnosis.cause, "name-invalid", name)
            self.assertIn("reserved", diagnosis.detail, name)

    def test_too_long(self):
        name = "a" * 257
        diagnosis, code = self.check(name)
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "name-invalid")
        self.assertIn("257 characters", diagnosis.detail)
        self.assertEqual(diagnosis.fix,
                         "shorten the name to 256 characters or fewer")

    def test_exactly_256_is_not_too_long(self):
        # 256 passes the name check, so the verdict falls through to the
        # disk checks: nothing on disk, cause 3.
        diagnosis, code = self.check("a" * 256)
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "wrong-folder")
        self.assertIn("does not exist on disk", diagnosis.detail)

    def test_name_check_beats_not_found(self):
        # An invalid name is never reported as "command not found".
        diagnosis, code = self.check("fix<bug>")
        self.assertEqual(diagnosis.cause, "name-invalid")
        self.assertNotIn("does not exist", diagnosis.detail)

    def test_valid_name_passes_name_check(self):
        self.write_command("standup")
        diagnosis, code = self.check("standup")
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)

    def test_valid_name_with_hyphen_and_digits(self):
        self.write_command("deploy-v2")
        diagnosis, code = self.check("deploy-v2")
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)

    def test_leading_slash_is_stripped(self):
        self.write_command("standup")
        diagnosis, code = self.check("/standup")
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)
        self.assertEqual(diagnosis.command, "/standup")

    def test_control_character(self):
        diagnosis, code = self.check("demo\x01skill")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "name-invalid")
        self.assertIn("U+0001", diagnosis.detail)
        self.assertIn("control character", diagnosis.detail)


if __name__ == "__main__":
    import unittest
    unittest.main()
