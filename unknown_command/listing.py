"""--list: every loaded command with its source file.

Scans project .claude/commands/, personal ~/.claude/commands/, project
.claude/skills/, personal ~/.claude/skills/. One line per command name:
subfolder commands print with their colon name (/git:sync), and a
skill-wins collision is flagged on the line. When several loadable files
share a name, the file that runs wins (skill beats command file, personal
beats project — official docs via the Dec 2 guide, Fix 7).
"""

import os

from .diagnose import _Context, _exact_file


def list_commands(project, home):
    """Return (commands, checked).

    commands: [{"name": "/standup", "source": "<path>",
    "kind": "command"|"skill", "note": "<collision note or null>"}, ...]
    sorted by name. checked: the folders searched, in display form.
    """
    project = os.path.abspath(project or os.getcwd())
    home = os.path.abspath(home or os.path.expanduser("~"))
    ctx = _Context(project, home, os.getcwd(), None)
    checked = []
    found = {}  # name -> list of (rank, source display, kind)

    def scan_commands(base, display_base, rank):
        checked.append(display_base)
        if not os.path.isdir(base):
            return
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = sorted(d for d in dirnames
                                 if not d.startswith("."))
            rel_dir = os.path.relpath(dirpath, base)
            for filename in sorted(filenames):
                if not filename.endswith(".md") or filename.startswith("."):
                    continue
                rel = filename if rel_dir == "." else \
                    rel_dir.replace(os.sep, "/") + "/" + filename
                cmd_name = rel[:-3].replace("/", ":")
                display = display_base + "/" + rel
                found.setdefault(cmd_name, []).append(
                    (rank, display, "command"))

    def scan_skills(base, display_base, rank):
        checked.append(display_base)
        if not os.path.isdir(base):
            return
        for folder in sorted(os.listdir(base)):
            skill_dir = os.path.join(base, folder)
            if not os.path.isdir(skill_dir):
                continue
            if not _exact_file(os.path.join(skill_dir, "SKILL.md")):
                continue
            display = display_base + "/" + folder + "/SKILL.md"
            found.setdefault(folder, []).append((rank, display, "skill"))

    # Rank = precedence of the file that runs: personal skill (0) beats
    # project skill (1) beats personal command (2) beats project command (3).
    scan_commands(os.path.join(project, ".claude", "commands"),
                  ctx.project_display(".claude/commands"), 3)
    scan_commands(os.path.join(home, ".claude", "commands"),
                  ctx.home_display(".claude/commands"), 2)
    scan_skills(os.path.join(project, ".claude", "skills"),
                ctx.project_display(".claude/skills"), 1)
    scan_skills(os.path.join(home, ".claude", "skills"),
                ctx.home_display(".claude/skills"), 0)

    commands = []
    for name in sorted(found):
        options = sorted(found[name], key=lambda item: item[0])
        rank, source, kind = options[0]
        note = None
        kinds = {option[2] for option in options}
        if "skill" in kinds and "command" in kinds:
            cmd_source = next(option[1] for option in options
                              if option[2] == "command")
            note = "skill wins over %s" % cmd_source
        commands.append({"name": "/" + name, "source": source,
                         "kind": kind, "note": note})
    return commands, checked
