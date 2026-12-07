"""The demo library: 12 fixtures of deliberately broken commands, one per
cause plus a negative control, runnable offline with fake homes.

Each fixture lives in examples/demo/<fixture-id>/ and holds a minimal fake
project tree (and, where the cause needs it, a fake home), a one-line
README.md stating what it breaks, and a demo.json manifest naming the
command, the expected cause, and the flags the diagnosis needs:

  {"command": "standup", "expected": "wrong-folder"}
  {"command": "standup", "expected": "message-position",
   "text": "please run /standup"}
  {"command": "standup", "expected": "wrong-directory",
   "project": "notes-app"}
  {"command": "tidy", "expected": "skill-overrides", "home": "home"}

`demo <fixture-id>` copies the fixture to a fresh temp dir (a cold state
every run — no real commands, no real ~/.claude.json, no claude binary),
runs diagnose on it, and prints PASS when the returned cause equals the
expected one. Fixtures that do not ship their own fake home get a fresh
empty one, so a real ~/.claude/commands can never leak into a demo run.

`demo --all` runs the 11 cause fixtures (not the control) and prints a
PASS/FAIL table. `demo control-ok` runs the negative control and passes
when no cause is found.
"""

import json
import os
import shutil
import tempfile

from .diagnose import diagnose

DEMO_DIR = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "examples", "demo")

# The 11 cause fixtures, in cause-table order.
FIXTURE_IDS = ["message-position", "name-invalid", "wrong-folder",
               "wrong-extension", "single-file-skill", "case-mismatch",
               "subfolder-prefix", "wrong-directory", "skill-wins",
               "skill-overrides", "user-invocable"]
CONTROL_ID = "control-ok"
ALL_DEMO_IDS = FIXTURE_IDS + [CONTROL_ID]


def _load_manifest(fixture_dir):
    with open(os.path.join(fixture_dir, "demo.json"), "r",
              encoding="utf-8") as handle:
        return json.load(handle)


def run_demo(fixture_id):
    """Run one demo fixture from a cold state.

    Returns a dict: {"demo": id, "expected": cause-or-None,
    "actual": cause-or-None, "pass": bool, "diagnosis": {...}}.
    Raises FileNotFoundError for an unknown fixture and ValueError for a
    malformed manifest.
    """
    fixture_dir = os.path.join(DEMO_DIR, fixture_id)
    if not os.path.isdir(fixture_dir):
        raise FileNotFoundError("no demo fixture %r" % fixture_id)
    manifest = _load_manifest(fixture_dir)
    expected = manifest.get("expected")
    with tempfile.TemporaryDirectory(
            prefix="claude-unknown-command-demo-") as workdir:
        shutil.copytree(fixture_dir, workdir, dirs_exist_ok=True)
        cwd = (os.path.join(workdir, manifest["cwd"])
               if manifest.get("cwd") else workdir)
        project = manifest.get("project")
        if manifest.get("home"):
            home = os.path.join(workdir, manifest["home"])
        else:
            home = os.path.join(workdir, ".fake-home")
            os.makedirs(home, exist_ok=True)
        diagnosis, _exit = diagnose(
            manifest["command"],
            text=manifest.get("text"),
            project=project,
            home=home,
            cwd=cwd)
    return {
        "demo": fixture_id,
        "expected": expected,
        "actual": diagnosis.cause,
        "pass": diagnosis.cause == expected,
        "diagnosis": diagnosis.to_json(),
    }


def list_demos():
    """[(fixture id, one-line README)] for --list, causes then control."""
    rows = []
    for fixture_id in ALL_DEMO_IDS:
        readme = os.path.join(DEMO_DIR, fixture_id, "README.md")
        try:
            with open(readme, "r", encoding="utf-8") as handle:
                first = handle.read().strip().splitlines()[0]
        except (OSError, IndexError):
            first = ""
        rows.append((fixture_id, first))
    return rows
