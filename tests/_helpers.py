"""Shared test helpers: a temp project + a fake home per test, so no test
ever touches the real home or the real ~/.claude.json.
"""

import json
import os
import tempfile
import unittest

from unknown_command.diagnose import diagnose

VALID_COMMAND = """\
---
description: A test command.
---

Do the test thing.
"""

VALID_SKILL = """\
---
name: {name}
description: A test skill.
---

Do the test thing.
"""

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def fake_token():
    """A token-shaped string built at runtime, never written literally.

    Day 7 lesson: test fixtures must never contain literal token-shaped
    strings — secret scanning rejects the push otherwise.
    """
    return "sk-" + "ant-" + "api03-" + "X" * 16


class Env(unittest.TestCase):
    """A temp project dir and a fake home dir, both torn down after."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.project = os.path.join(self._tmp.name, "project")
        self.home = os.path.join(self._tmp.name, "home")
        os.makedirs(self.project)
        os.makedirs(self.home)

    def tearDown(self):
        self._tmp.cleanup()

    # -- builders -------------------------------------------------------
    def write(self, rel_path, content, root=None):
        path = os.path.join(root or self.project, rel_path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)
        return path

    def write_command(self, name="standup", where="project", content=None,
                      path=None):
        root = self.project if where == "project" else self.home
        rel = path or os.path.join(".claude", "commands", name + ".md")
        return self.write(rel, content if content is not None
                          else VALID_COMMAND, root=root)

    def write_skill(self, name="standup", where="project", content=None):
        root = self.project if where == "project" else self.home
        return self.write(
            os.path.join(".claude", "skills", name, "SKILL.md"),
            content if content is not None else VALID_SKILL.format(name=name),
            root=root)

    def write_settings(self, data, filename=".claude/settings.local.json",
                       where="project"):
        root = self.project if where == "project" else self.home
        path = os.path.join(root, filename)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            if isinstance(data, str):
                handle.write(data)
            else:
                json.dump(data, handle)
        return path

    # -- diagnose -------------------------------------------------------
    def check(self, command, **kwargs):
        """diagnose() with the temp project/home, run from the project dir
        (the normal case: the user starts Claude Code in the project, so
        cause 8 cannot fire unless the test says otherwise)."""
        kwargs.setdefault("project", self.project)
        kwargs.setdefault("home", self.home)
        kwargs.setdefault("cwd", self.project)
        return diagnose(command, **kwargs)
