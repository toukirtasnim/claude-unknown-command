"""The 11-cause table — the product. One cause, one deterministic local check,
one exact fix. The table is the source of truth for diagnose matching and
output; do not add a 12th cause, merge causes, or change a fix without a
named source.

Check order is the table order, 1-11: message-position (from the pasted
text), name, wrong-folder, wrong-extension, single-file-skill,
case-mismatch, subfolder-prefix, wrong-directory, skill-wins,
skill-overrides, user-invocable. The first failing check is the verdict;
never two causes, never a ranked list.

Sources (verified 2026-12-05 against Claude Code 2.1.332):
- AI Parabellum, 2 Dec 2026 — "Claude Code Custom Slash Command Not
  Showing? Fixes" (tested in a real terminal, v2.1.332): wrong folder,
  wrong extension, single-file skill, subfolder prefix, wrong launch
  directory, user-invocable, skillOverrides, skill-wins collision,
  refused-name characters, reserved names (from the official docs).
- picklog.cc, 17 Sep 2026 — case-sensitivity + subfolder prefix
  reproduced (19 headless runs, Claude Code 2.1.271).
- Official Claude Code docs (code.claude.com/docs/en/commands): "A command
  is only recognized at the start of your message" (message-position).
- The 256-character name limit and the reserved names ship, ship-local,
  steward come from the official docs via the AI Parabellum guide (Fix 5
  quotes the debug log: "a name may not hold hidden, direction-changing
  or blank-like characters, < or >, or be over 256 characters"; Fix 7
  lists the reserved names).
"""

# Cause ids, in check order (the table order).
CHECK_ORDER = ["message-position", "name-invalid", "wrong-folder",
               "wrong-extension", "single-file-skill", "case-mismatch",
               "subfolder-prefix", "wrong-directory", "skill-wins",
               "skill-overrides", "user-invocable"]

CAUSES = {
    "message-position": {
        "number": 1,
        "name": "Message position — command not at the start of the message",
        "short": "command not at the start of the message",
    },
    "name-invalid": {
        "number": 2,
        "name": "Name — invalid name (refused characters, reserved name, "
                "too long)",
        "short": "invalid name (refused characters, reserved name, too long)",
    },
    "wrong-folder": {
        "number": 3,
        "name": "Wrong folder — file is not where Claude Code reads",
        "short": "file is not where Claude Code reads",
    },
    "wrong-extension": {
        "number": 4,
        "name": "Wrong extension — .txt instead of .md",
        "short": ".txt instead of .md",
    },
    "single-file-skill": {
        "number": 5,
        "name": "Skill saved as a single file",
        "short": "skill saved as a single file",
    },
    "case-mismatch": {
        "number": 6,
        "name": "Case mismatch — file name capitalisation differs",
        "short": "file name capitalisation differs",
    },
    "subfolder-prefix": {
        "number": 7,
        "name": "Subfolder colon prefix — command lives in a subfolder",
        "short": "command lives in a subfolder — needs /dir:name",
    },
    "wrong-directory": {
        "number": 8,
        "name": "Wrong launch directory — Claude Code started in another "
                "folder",
        "short": "Claude Code started in another folder",
    },
    "skill-wins": {
        "number": 9,
        "name": "Skill-wins collision — a skill and a command file share "
                "the name",
        "short": "a skill and a command file share the name",
    },
    "skill-overrides": {
        "number": 10,
        "name": "skillOverrides — the command is turned off in settings",
        "short": "turned off in settings (skillOverrides)",
    },
    "user-invocable": {
        "number": 11,
        "name": "user-invocable — frontmatter says Claude-only",
        "short": "frontmatter says Claude-only",
    },
}

CAUSE_TABLE_HELP = """\
The 11 causes (checked in order 1-11 — one cause, one fix):
  1 message-position   command not at the start of the message
  2 name-invalid       invalid name (refused characters, reserved name, too long)
  3 wrong-folder       file is not where Claude Code reads
  4 wrong-extension    .txt instead of .md
  5 single-file-skill  skill saved as a single file
  6 case-mismatch      file name capitalisation differs
  7 subfolder-prefix   command lives in a subfolder — needs /dir:name
  8 wrong-directory    Claude Code started in another folder
  9 skill-wins         a skill and a command file share the name
 10 skill-overrides    turned off in settings (skillOverrides)
 11 user-invocable     frontmatter says Claude-only

Exit codes: diagnose 0 = a cause was identified · 1 = no cause found, or
the pasted text is not an Unknown-command error · 2 = usage error
(missing name, bad flag, project/home dir missing or unreadable). demo
0 = the demo returned the expected cause (all of them, for --all) ·
1 = it returned a different cause, or no cause · 2 = usage error. --list
0 = list printed · 2 = usage error. Exit code 2 is never used for a
diagnosis result — only for usage / input errors."""
