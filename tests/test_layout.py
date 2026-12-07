"""Tests for causes 3-7: wrong folder, wrong extension, single-file skill,
case mismatch, subfolder prefix — plus the loadable paths and the
"does not exist on disk" fallback.
"""

from _helpers import Env


class TestLoadablePaths(Env):
    def test_found_in_project_commands(self):
        self.write_command("standup")
        diagnosis, code = self.check("standup")
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)
        self.assertEqual(diagnosis.found_at, ".claude/commands/standup.md")

    def test_found_in_personal_commands(self):
        self.write_command("standup", where="home")
        diagnosis, code = self.check("standup")
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)
        self.assertIn(".claude/commands/standup.md", diagnosis.found_at)

    def test_found_as_project_skill(self):
        self.write_skill("standup")
        diagnosis, code = self.check("standup")
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)
        self.assertEqual(diagnosis.found_at,
                         ".claude/skills/standup/SKILL.md")

    def test_found_as_personal_skill(self):
        self.write_skill("standup", where="home")
        diagnosis, code = self.check("standup")
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)

    def test_colon_name_resolves_subfolder_file(self):
        self.write_command("sync", path=".claude/commands/git/sync.md")
        diagnosis, code = self.check("git:sync")
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)
        self.assertEqual(diagnosis.found_at,
                         ".claude/commands/git/sync.md")


class TestWrongFolder(Env):
    def test_no_dot_commands(self):
        self.write_command("standup", path="commands/standup.md")
        diagnosis, code = self.check("standup")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "wrong-folder")
        self.assertIn("commands/standup.md", diagnosis.detail)
        self.assertEqual(
            diagnosis.fix,
            "mv commands/standup.md .claude/commands/standup.md — then "
            "run /reload-skills in Claude Code")

    def test_no_dot_claude(self):
        self.write_command("standup", path="claude/commands/standup.md")
        diagnosis, code = self.check("standup")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "wrong-folder")
        self.assertIn("claude/commands/standup.md", diagnosis.detail)
        self.assertIn("mv claude/commands/standup.md "
                      ".claude/commands/standup.md", diagnosis.fix)

    def test_singular_command_dir(self):
        self.write_command("standup", path=".claude/command/standup.md")
        diagnosis, code = self.check("standup")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "wrong-folder")
        self.assertIn("mv .claude/command/standup.md "
                      ".claude/commands/standup.md", diagnosis.fix)

    def test_singular_skill_dir(self):
        self.write_skill("standup", where="project")
        # Move the skill into the singular dir by hand.
        import os
        import shutil
        src = os.path.join(self.project, ".claude", "skills", "standup")
        dst = os.path.join(self.project, ".claude", "skill", "standup")
        shutil.move(src, dst)
        diagnosis, code = self.check("standup")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "wrong-folder")
        self.assertIn("mv .claude/skill/standup/SKILL.md "
                      ".claude/skills/standup/SKILL.md", diagnosis.fix)

    def test_skill_folder_without_skill_md(self):
        import os
        os.makedirs(os.path.join(self.project, ".claude", "skills",
                                 "standup"))
        diagnosis, code = self.check("standup")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "wrong-folder")
        self.assertIn(".claude/skills/standup exists", diagnosis.detail)
        self.assertEqual(
            diagnosis.fix,
            "create .claude/skills/standup/SKILL.md with frontmatter "
            "name: standup on line 1")

    def test_near_miss_order(self):
        # Both near-misses exist: commands/ wins (first in spec order).
        self.write_command("standup", path="commands/standup.md")
        self.write_command("standup", path="claude/commands/standup.md")
        diagnosis, code = self.check("standup")
        self.assertEqual(diagnosis.cause, "wrong-folder")
        self.assertIn("commands/standup.md", diagnosis.detail)
        self.assertNotIn("claude/commands/standup.md", diagnosis.detail)

    def test_personal_near_miss(self):
        self.write_command("standup", where="home",
                           path="commands/standup.md")
        diagnosis, code = self.check("standup")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "wrong-folder")
        self.assertIn("commands/standup.md", diagnosis.detail)

    def test_personal_loadable_beats_project_near_miss(self):
        # A loadable personal copy means the command loads: no cause 3.
        self.write_command("standup", where="home")
        self.write_command("standup", path="commands/standup.md")
        diagnosis, code = self.check("standup")
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)

    def test_does_not_exist_anywhere(self):
        diagnosis, code = self.check("nonsense")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "wrong-folder")
        self.assertIn("does not exist on disk", diagnosis.detail)
        self.assertEqual(diagnosis.fix,
                         "create .claude/commands/nonsense.md")


class TestWrongExtension(Env):
    def test_txt(self):
        self.write_command("tidy", path=".claude/commands/tidy.txt")
        diagnosis, code = self.check("tidy")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "wrong-extension")
        self.assertEqual(
            diagnosis.fix,
            "mv .claude/commands/tidy.txt .claude/commands/tidy.md — "
            "then run /reload-skills in Claude Code")

    def test_md_txt(self):
        self.write_command("tidy", path=".claude/commands/tidy.md.txt")
        diagnosis, code = self.check("tidy")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "wrong-extension")
        self.assertIn("mv .claude/commands/tidy.md.txt "
                      ".claude/commands/tidy.md", diagnosis.fix)

    def test_personal_txt(self):
        self.write_command("tidy", where="home",
                           path=".claude/commands/tidy.txt")
        diagnosis, code = self.check("tidy")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "wrong-extension")
        self.assertIn("tidy.txt", diagnosis.detail)

    def test_near_miss_beats_extension(self):
        # Table order: cause 3 before cause 4.
        self.write_command("tidy", path="commands/tidy.md")
        self.write_command("tidy", path=".claude/commands/tidy.txt")
        diagnosis, code = self.check("tidy")
        self.assertEqual(diagnosis.cause, "wrong-folder")


class TestSingleFileSkill(Env):
    def test_project_loose_file(self):
        self.write(".claude/skills/shiplog.md",
                   "---\nname: shiplog\n---\n\nLog it.\n")
        diagnosis, code = self.check("shiplog")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "single-file-skill")
        self.assertEqual(
            diagnosis.fix,
            "mkdir -p .claude/skills/shiplog && mv "
            ".claude/skills/shiplog.md .claude/skills/shiplog/SKILL.md — "
            "then run /reload-skills in Claude Code")

    def test_personal_loose_file(self):
        self.write(".claude/skills/shiplog.md",
                   "---\nname: shiplog\n---\n\nLog it.\n", root=self.home)
        diagnosis, code = self.check("shiplog")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "single-file-skill")
        self.assertIn("shiplog.md", diagnosis.detail)


class TestCaseMismatch(Env):
    def test_command_file_capitalised(self):
        self.write_command("Standup", path=".claude/commands/Standup.md")
        diagnosis, code = self.check("standup")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "case-mismatch")
        self.assertIn(".claude/commands/Standup.md", diagnosis.detail)
        self.assertIn("mv .claude/commands/Standup.md "
                      ".claude/commands/standup.md", diagnosis.fix)
        self.assertIn("/Standup", diagnosis.fix)

    def test_skill_folder_capitalised(self):
        self.write_skill("Standup")
        diagnosis, code = self.check("standup")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "case-mismatch")
        self.assertIn(".claude/skills/Standup", diagnosis.detail)
        self.assertIn("/Standup", diagnosis.fix)

    def test_personal_case_mismatch(self):
        self.write_command("Standup", where="home",
                           path=".claude/commands/Standup.md")
        diagnosis, code = self.check("standup")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "case-mismatch")

    def test_exact_case_loads(self):
        self.write_command("Standup", path=".claude/commands/Standup.md")
        diagnosis, code = self.check("Standup")
        self.assertEqual(code, 1)
        self.assertIsNone(diagnosis.cause)


class TestSubfolderPrefix(Env):
    def test_project_subfolder(self):
        self.write_command("sync", path=".claude/commands/git/sync.md")
        diagnosis, code = self.check("sync")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "subfolder-prefix")
        self.assertIn(".claude/commands/git/sync.md", diagnosis.detail)
        self.assertEqual(diagnosis.fix, "type /git:sync, not /sync")

    def test_personal_subfolder(self):
        self.write_command("sync", where="home",
                           path=".claude/commands/git/sync.md")
        diagnosis, code = self.check("sync")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "subfolder-prefix")
        self.assertEqual(diagnosis.fix, "type /git:sync, not /sync")

    def test_deep_subfolder_uses_colons(self):
        self.write_command("sync",
                           path=".claude/commands/a/b/sync.md")
        diagnosis, code = self.check("sync")
        self.assertEqual(code, 0)
        self.assertEqual(diagnosis.cause, "subfolder-prefix")
        self.assertEqual(diagnosis.fix, "type /a:b:sync, not /sync")

    def test_shallowest_match_first(self):
        self.write_command("sync", path=".claude/commands/git/sync.md")
        self.write_command("sync", path=".claude/commands/a/b/sync.md")
        diagnosis, code = self.check("sync")
        self.assertEqual(diagnosis.cause, "subfolder-prefix")
        self.assertEqual(diagnosis.fix, "type /git:sync, not /sync")


if __name__ == "__main__":
    import unittest
    unittest.main()
