"""Command line: diagnose / demo / --list / --help / --version.

Exit codes: diagnose 0 = a cause was identified · 1 = no cause found, or
the pasted text is not an Unknown-command error · 2 = usage error. demo
0 = the demo returned the expected cause (all of them, for --all) ·
1 = it returned a different cause, or no cause · 2 = usage error. --list
0 = list printed · 2 = usage error. Exit code 2 is never used for a
diagnosis result.
"""

import argparse
import json
import os
import sys

from . import __version__
from .causes import CAUSES, CAUSE_TABLE_HELP
from .demo import ALL_DEMO_IDS, CONTROL_ID, FIXTURE_IDS, list_demos, run_demo
from .diagnose import UsageError, diagnose
from .listing import list_commands

USAGE = """\
claude-unknown-command diagnose /<command-name> ["<pasted text>"] [--project PATH] [--home PATH] [--json]
claude-unknown-command demo <cause-id> [--json]
claude-unknown-command demo --list
claude-unknown-command demo --all [--json]
claude-unknown-command --list [--project PATH] [--home PATH] [--json]
claude-unknown-command --help
claude-unknown-command --version"""


def _build_parser():
    parser = argparse.ArgumentParser(
        prog="claude-unknown-command",
        description="Why Claude Code says \"Unknown command: /name\" — "
                    "paste the command name, get the one cause and the "
                    "exact fix.",
        epilog=CAUSE_TABLE_HELP + "\n\n--home is a test override for the "
                "config root (default: your real home). It exists so the "
                "demo library can ship a fake home; it is not a normal "
                "user flag.",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", action="version",
                        version="claude-unknown-command %s" % __version__)
    parser.add_argument("--list", action="store_true",
                        help="list every loaded command with its source "
                             "file")
    parser.add_argument("--project", default=None, metavar="PATH",
                        help="project root to search (default: current "
                             "directory)")
    parser.add_argument("--home", default=None, metavar="PATH",
                        help="test override for the config root (default: "
                             "your real home); used by the demo library")
    parser.add_argument("--json", action="store_true",
                        help="machine-readable JSON on stdout")
    sub = parser.add_subparsers(dest="command")

    diag = sub.add_parser(
        "diagnose",
        help="check the command layer by layer, return one named cause + "
             "the exact fix",
        description="Check the command layer by layer and return the one "
                    "cause and the exact fix.",
        epilog=CAUSE_TABLE_HELP,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    diag.add_argument("name", nargs="?",
                      help="command name, with or without the leading /, "
                           "exactly as typed or pasted")
    diag.add_argument("text", nargs="?", default=None,
                      help="exact text pasted from the screen: the error "
                           "text, or the message you typed (optional)")
    diag.add_argument("--project", default=None, metavar="PATH",
                      help="project root to search (default: current "
                           "directory)")
    diag.add_argument("--home", default=None, metavar="PATH",
                      help="test override for the config root (default: "
                           "your real home); used by the demo library")
    diag.add_argument("--json", action="store_true",
                      help="machine-readable JSON on stdout")

    demo = sub.add_parser(
        "demo",
        help="run a deliberately broken demo command and check the verdict",
        description="Run a demo fixture — a deliberately broken command — "
                    "and check the verdict against the expected cause.",
        epilog="Demo fixtures: %s (plus %s, the negative control).\n%s"
               % (", ".join(FIXTURE_IDS), CONTROL_ID, CAUSE_TABLE_HELP),
        formatter_class=argparse.RawDescriptionHelpFormatter)
    demo.add_argument("cause_id", nargs="?",
                      help="demo fixture to run, e.g. wrong-folder")
    demo.add_argument("--list", action="store_true",
                      help="list the demo fixtures")
    demo.add_argument("--all", action="store_true",
                      help="run all 11 cause fixtures")
    demo.add_argument("--json", action="store_true",
                      help="machine-readable JSON on stdout")
    return parser


def _checked_line(checked):
    shown = checked[:5]
    extra = len(checked) - len(shown)
    suffix = (" (+%d more locations checked — see --json for the full "
              "list)" % extra) if extra else ""
    return "Checked: %s%s" % (", ".join(shown), suffix)


def _print_diagnosis(diagnosis, as_json):
    if as_json:
        print(json.dumps(diagnosis.to_json()))
        return
    if diagnosis.cause is not None:
        cause = CAUSES[diagnosis.cause]
        print("Cause: %s — %s" % (diagnosis.cause, cause["name"]))
        print("Problem: %s" % diagnosis.detail)
        print("Fix: %s" % diagnosis.fix)
        if diagnosis.checked:
            print(_checked_line(diagnosis.checked))
    elif diagnosis.detail.startswith("Not an Unknown-command error"):
        print("Not an Unknown-command error")
        print("Hint: %s" % diagnosis.fix)
    else:
        print(diagnosis.detail)
        if diagnosis.checked:
            print(_checked_line(diagnosis.checked))
        print("Hint: %s" % diagnosis.fix)
    if diagnosis.note:
        print("Note: %s" % diagnosis.note)


def _cmd_diagnose(args):
    if not args.name:
        print("error: diagnose needs a command name",
              file=sys.stderr)
        return 2
    try:
        diagnosis, exit_code = diagnose(
            args.name, text=args.text,
            project=args.project, home=args.home)
    except UsageError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    _print_diagnosis(diagnosis, args.json)
    return exit_code


def _demo_human(result):
    diagnosis = result["diagnosis"]
    cause = diagnosis["cause"]
    if cause is not None:
        print("Cause: %s — %s" % (cause, CAUSES[cause]["name"]))
        print("Problem: %s" % diagnosis["detail"])
        print("Fix: %s" % diagnosis["fix"])
    else:
        print(diagnosis["detail"])
    if diagnosis["checked"]:
        print(_checked_line(diagnosis["checked"]))
    expected = result["expected"] or "no cause"
    print("%s — demo %s: expected %s, got %s"
          % ("PASS" if result["pass"] else "FAIL", result["demo"],
             expected, cause or "no cause"))


def _cmd_demo(args):
    if args.list and (args.cause_id or args.all):
        print("error: --list takes no cause id and cannot combine with "
              "--all", file=sys.stderr)
        return 2
    if args.all and args.cause_id:
        print("error: --all takes no cause id", file=sys.stderr)
        return 2
    if args.list:
        for fixture_id, line in list_demos():
            tag = " (negative control)" if fixture_id == CONTROL_ID else ""
            print("%s%s — %s" % (fixture_id, tag, line))
        return 0
    if args.all:
        results = []
        all_pass = True
        for fixture_id in FIXTURE_IDS:
            result = run_demo(fixture_id)
            results.append(result)
            all_pass = all_pass and result["pass"]
        if args.json:
            print(json.dumps({"results": [
                {"demo": r["demo"], "expected": r["expected"],
                 "actual": r["actual"], "pass": r["pass"],
                 "diagnosis": r["diagnosis"]} for r in results],
                "pass": all_pass}))
        else:
            for result in results:
                print("%s %s — cause: %s"
                      % ("PASS" if result["pass"] else "FAIL",
                         result["demo"],
                         result["actual"] or "no cause"))
            passed = sum(1 for r in results if r["pass"])
            print("%d/%d demos passed" % (passed, len(results)))
        return 0 if all_pass else 1
    if not args.cause_id:
        print("error: demo needs a cause id, --list, or --all",
              file=sys.stderr)
        return 2
    if args.cause_id not in ALL_DEMO_IDS:
        print("error: unknown demo %r — run `demo --list` to see the "
              "fixtures" % args.cause_id, file=sys.stderr)
        return 2
    result = run_demo(args.cause_id)
    if args.json:
        print(json.dumps({
            "demo": result["demo"],
            "expected": result["expected"],
            "actual": result["actual"],
            "pass": result["pass"],
            "diagnosis": result["diagnosis"],
        }))
    else:
        _demo_human(result)
    return 0 if result["pass"] else 1


def _cmd_list(args):
    project = args.project or os.getcwd()
    home = args.home or os.path.expanduser("~")
    if not os.path.isdir(project) or not os.access(project, os.R_OK):
        print("error: project directory %r does not exist or is not "
              "readable" % project, file=sys.stderr)
        return 2
    if not os.path.isdir(home) or not os.access(home, os.R_OK):
        print("error: --home path %r does not exist or is not readable"
              % home, file=sys.stderr)
        return 2
    commands, checked = list_commands(project, home)
    if args.json:
        print(json.dumps({"commands": commands, "checked": checked}))
        return 0
    if not commands:
        print("No custom commands found")
        print(_checked_line(checked))
        return 0
    for entry in commands:
        line = "%s — %s" % (entry["name"], entry["source"])
        if entry["note"]:
            line += " (%s)" % entry["note"]
        print(line)
    return 0


def main(argv=None):
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command == "diagnose":
        return _cmd_diagnose(args)
    if args.command == "demo":
        return _cmd_demo(args)
    if args.list:
        return _cmd_list(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
