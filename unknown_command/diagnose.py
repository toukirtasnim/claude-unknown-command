"""The diagnose engine: check the command layer by layer, return one named
cause and the exact fix.

Check order is the table order, 1-11. The first failing check is the
verdict; never two causes, never a ranked list.

Notes on the order, each pinned to the spec:
- Cause 1 (message-position) is decided from the pasted text alone, before
  any disk check. The two other text verdicts — "disabled via
  skillOverrides" (cause 10) and "only be invoked by Claude" (cause 11) —
  are checked before the generic "Unknown command" case, because they are
  the more specific evidence: a message that says the command is disabled
  via skillOverrides IS the cause-10 message, whatever else it contains.
- Cause 2 (name) runs before any disk lookup: a name with refused
  characters makes every lookup miss, so "command not found" is never
  reported for a name that fails the name check.
- Causes 3-7 are the "not found in a loadable path" explanations, in
  table order. If nothing is found anywhere, the fallback verdict is
  cause 3 ("does not exist on disk").
- Cause 8 (wrong-directory) only fires when the file was actually found
  under --project and --project is neither the cwd nor an ancestor of the
  cwd (within the git repository root). A file found only in the personal
  dirs never triggers it: personal commands load from any directory.
- Cause 9 (skill-wins) fires when both a command file and a skill share
  the name. Causes 10-11 always read the file that actually runs — the
  skill, when a collision exists — never the shadowed command file. In
  table order cause 9 fires first when both exist, so the frontmatter
  rule is observable as: with a collision, the tool never reports cause 11
  from the shadowed command file's frontmatter, and found_at names the
  skill.
- Cause 11 (user-invocable) reads frontmatter with a plain line-scan for
  the one key — no YAML parser. It only fires when the file's first line
  is exactly "---" and a closing "---" exists: per the Dec 2 guide (Fix 4)
  a blank line above the opening dashes, or invalid/unclosed frontmatter,
  means Claude Code treats the whole file as content and the key has no
  effect — so it does not hide the command. The only frontmatter cause is
  user-invocable: false.

Cause 11 verification note (required by the spec): the Dec 2 guide tested
user-invocable: false on a SKILL, not on a .claude/commands/*.md file. The
command-file application rests on the documented shared mechanism —
custom commands and skills are now the same feature, files in
.claude/commands/ keep working with the same frontmatter (official skills
docs, "Command files" section: a Markdown file in .claude/commands/ …
supports the same frontmatter except `name` and `paths`; `user-invocable`
hides it from the `/` menu) — and could not be live-verified in this build
environment (no claude binary).
The demo fixture for cause 11 uses a command file on that basis.

Precedence when several loadable files share a name (official docs via
the Dec 2 guide, Fix 7): a skill beats a command file with the same name,
and personal beats project. So the file that runs is, in order: personal
skill, project skill, personal command, project command.

The tool is read-only: it reads command/skill files, settings JSON files,
and directory listings. It never edits a command, a skill, or a settings
file, never runs a fix, never executes a command body (a command body is
a prompt, not code — only frontmatter is read), never makes a network
call, never prints a command file's body (only its path, and the single
frontmatter line that failed, if any).
"""

import json
import os
import re
import unicodedata

from .causes import CAUSES

RESERVED_NAMES = ("ship", "ship-local", "steward")
# Official docs via the AI Parabellum guide (Fix 5 quotes the debug log).
MAX_NAME_LENGTH = 256

# Characters that are never valid in a command name: < and > (see the
# debug-log line quoted in causes.py), plus control characters and the
# hidden / blank-like characters the docs refuse.
_BAD_NAME_CHARS = set("<>")

# Human-readable names for the invisible characters users most often
# paste or inherit by accident.
_INVISIBLE_NAMES = {
    0x200B: "zero-width space",
    0x200C: "zero-width non-joiner",
    0x200D: "zero-width joiner",
    0xFEFF: "byte order mark",
    0x00A0: "non-breaking space",
    0x2007: "figure space",
    0x202F: "narrow no-break space",
    0x2060: "word joiner",
}


class UsageError(Exception):
    """Input/usage error — exit code 2, never a diagnosis result."""


class Diagnosis(object):
    """One diagnosis: the verdict, the evidence, the fix."""

    def __init__(self, command):
        self.command = command       # the name exactly as pasted
        self.cause = None            # cause id, or None when no cause found
        self.cause_name = None
        self.detail = ""
        self.fix = ""
        self.found_at = None         # display path where found, or None
        self.checked = []            # display paths/locations searched
        self.matched = False
        self.note = None             # human-output note (no text pasted)

    def set_cause(self, cause_id, detail, fix):
        self.cause = cause_id
        self.cause_name = CAUSES[cause_id]["name"]
        self.detail = detail
        self.fix = fix
        self.matched = True

    def to_json(self):
        """The exact --json shape from the spec: these 8 keys, nothing else."""
        return {
            "command": self.command,
            "cause": self.cause,
            "cause_name": self.cause_name,
            "detail": self.detail,
            "fix": self.fix,
            "found_at": self.found_at,
            "checked": self.checked,
            "matched": self.matched,
        }


def escape_invisible(name):
    """Render a name with every offending character escaped as U+XXXX.

    Used so a hidden character is shown, never silently dropped: e.g.
    "demo<U+200B>skill".
    """
    out = []
    for ch in name:
        code = ord(ch)
        if code < 0x20 or code == 0x7F or ch in _BAD_NAME_CHARS or \
                unicodedata.category(ch) in ("Cf", "Zs") and ch != " ":
            out.append("U+%04X" % code)
        else:
            out.append(ch)
    return "".join(out)


def _is_offending(ch):
    """True if the character fails cause 2(a): control, hidden, blank-like
    (other than a plain space), or < >."""
    code = ord(ch)
    if code < 0x20 or code == 0x7F:
        return True
    if ch in _BAD_NAME_CHARS:
        return True
    category = unicodedata.category(ch)
    if category == "Cf":
        return True
    if category == "Zs" and ch != " ":
        return True
    return False


def _offending_chars(name):
    """(position, char) pairs for every character failing cause 2(a)."""
    return [(i, ch) for i, ch in enumerate(name) if _is_offending(ch)]


def _describe_char(ch):
    code = ord(ch)
    name = _INVISIBLE_NAMES.get(code)
    if name:
        return "U+%04X (%s)" % (code, name)
    if code < 0x20 or code == 0x7F:
        return "U+%04X (control character)" % code
    if ch in _BAD_NAME_CHARS:
        return "'%s' (U+%04X)" % (ch, code)
    return "U+%04X" % code


def _clean_name(name):
    """The pasted name with the offending characters removed (spec: the
    clean name is the name with the offending characters removed)."""
    clean = "".join(ch for ch in name if not _is_offending(ch))
    clean = re.sub(r"[^a-z0-9-]", "", clean.lower())
    return clean or "my-command"


class _Context(object):
    """Resolved project/home/cwd roots plus per-run display helpers."""

    def __init__(self, project, home, cwd, project_arg):
        self.project = project
        self.home = home
        self.cwd = cwd
        self.project_arg = project_arg   # the --project string as passed
        self.real_home = os.path.abspath(os.path.expanduser("~"))
        self._loadable = None            # cached _search_loadable result
        self._overrides = None           # cached _scan_overrides result

    def project_display(self, rel_path):
        """A project path as the user sees it: relative to the project."""
        return rel_path.replace(os.sep, "/")

    def home_display(self, rel_path):
        """A config-root path: ~/.claude/... for the real home, else absolute."""
        if self.home == self.real_home:
            return "~/" + rel_path.replace(os.sep, "/")
        return os.path.join(self.home, rel_path).replace(os.sep, "/")

    @property
    def project_arg_display(self):
        """The --project value as the user typed it (for the cd fix)."""
        if self.project_arg is not None:
            return self.project_arg
        return self.project


def _read_text(path):
    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        return handle.read()


def _read_json(path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def _safe_join(base, rel):
    """Join rel under base, dropping empty / "." / ".." segments, so a name
    containing "/" can never escape the base directory (e.g. "//standup"
    resolves to <base>/standup, never to /standup)."""
    parts = [p for p in rel.replace("\\", "/").split("/")
             if p not in ("", ".", "..")]
    return os.path.join(base, *parts) if parts else base


def _exact_file(path):
    """True if the file exists with exactly that spelling. Listing-based,
    so it works on case-insensitive filesystems too: os.path.isfile would
    return True for Standup.md when asked for standup.md."""
    directory, filename = os.path.split(path)
    try:
        return filename in os.listdir(directory)
    except OSError:
        return False


def _command_rel(name):
    """The command-file path under .claude/commands/: each ":" in the typed
    name becomes "/" (a file at .claude/commands/git/sync.md is /git:sync)."""
    return name.replace(":", "/") + ".md"


# --------------------------------------------------------------------------
# Loadable-path search (shared by causes 3-11)
# --------------------------------------------------------------------------

def _search_loadable(ctx, name, diagnosis):
    """Find every loadable file for the name, in the spec's search order.

    Returns a dict: {"command": (abs, display) or None, "skill": (abs,
    display) or None, "project_found": bool, "personal_found": bool,
    "winner": (kind, abs, display) or None}. The winner is the file that
    actually runs (skill beats command file, personal beats project).
    Cached on the context: the checked list is appended once only.
    """
    if ctx._loadable is not None:
        return ctx._loadable

    cmd_rel = _command_rel(name)
    skill_rel = os.path.join(name, "SKILL.md")
    candidates = [
        ("command", "project",
         _safe_join(os.path.join(ctx.project, ".claude", "commands"), cmd_rel),
         ctx.project_display(".claude/commands/" + cmd_rel)),
        ("command", "personal",
         _safe_join(os.path.join(ctx.home, ".claude", "commands"), cmd_rel),
         ctx.home_display(".claude/commands/" + cmd_rel)),
        ("skill", "project",
         _safe_join(os.path.join(ctx.project, ".claude", "skills"), skill_rel),
         ctx.project_display(".claude/skills/" + name + "/SKILL.md")),
        ("skill", "personal",
         _safe_join(os.path.join(ctx.home, ".claude", "skills"), skill_rel),
         ctx.home_display(".claude/skills/" + name + "/SKILL.md")),
    ]
    found = {}
    by_kind_scope = {}
    for kind, scope, path, display in candidates:
        diagnosis.checked.append(display)
        if _exact_file(path):
            found.setdefault(kind, (path, display))
            by_kind_scope[(kind, scope)] = (path, display)
    # Winner precedence: personal skill, project skill, personal command,
    # project command.
    winner = None
    for kind, scope in (("skill", "personal"), ("skill", "project"),
                        ("command", "personal"), ("command", "project")):
        if (kind, scope) in by_kind_scope:
            path, display = by_kind_scope[(kind, scope)]
            winner = (kind, path, display)
            break
    result = {
        "command": found.get("command"),
        "skill": found.get("skill"),
        "project_found": bool(by_kind_scope.get(("command", "project")) or
                             by_kind_scope.get(("skill", "project"))),
        "personal_found": bool(by_kind_scope.get(("command", "personal")) or
                              by_kind_scope.get(("skill", "personal"))),
        "winner": winner,
    }
    if winner is not None:
        diagnosis.found_at = winner[2]
    ctx._loadable = result
    return result


# --------------------------------------------------------------------------
# Pasted-text classification (cause 1, plus the text verdicts for 10/11)
# --------------------------------------------------------------------------

def _scan_overrides(ctx, name, diagnosis):
    """Scan the three settings files for skillOverrides "<name>": "off".

    Returns the display path of the first file that disables the command,
    or None. Appends the settings paths to the checked list (once only).
    """
    if ctx._overrides is not None:
        return ctx._overrides
    ctx._overrides = None
    settings = [
        (os.path.join(ctx.project, ".claude", "settings.json"),
         ctx.project_display(".claude/settings.json")),
        (os.path.join(ctx.project, ".claude", "settings.local.json"),
         ctx.project_display(".claude/settings.local.json")),
        (os.path.join(ctx.home, ".claude", "settings.json"),
         ctx.home_display(".claude/settings.json")),
    ]
    for path, display in settings:
        diagnosis.checked.append(display)
        try:
            data = _read_json(path)
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        overrides = data.get("skillOverrides")
        if not isinstance(overrides, dict):
            continue
        value = overrides.get(name)
        if isinstance(value, str) and value.strip().lower() == "off":
            ctx._overrides = display
            return display
    return None


def _overrides_fix(name, settings_display):
    return ('In Claude Code, open /skills, highlight %s, press Space until '
            'the check mark returns, then Esc to save — or delete the "off" '
            'entry for %s from %s (or set it to "on").'
            % (name, name, settings_display))


def _classify_text(ctx, name, text, diagnosis):
    """Classify the pasted text. Returns "proceed", "verdict" (a cause was
    set on the diagnosis), or "not-error". Runs before any disk check
    except the lookups needed to name the file for the cause-10/11 text
    verdicts."""
    low = text.lower()
    if "disabled via skilloverrides" in low:
        settings_path = _scan_overrides(ctx, name, diagnosis)
        if settings_path:
            detail = ('the pasted text says the command "is disabled via '
                      'skillOverrides" — %s sets skillOverrides "%s" to '
                      '"off"' % (settings_path, name))
        else:
            detail = ('the pasted text says the command "is disabled via '
                      'skillOverrides" — no settings file on disk names it, '
                      'but the message is the diagnosis')
        diagnosis.set_cause(
            "skill-overrides", detail,
            _overrides_fix(name, settings_path or
                           ".claude/settings.local.json"))
        return "verdict"
    if "only be invoked by claude" in low:
        loadable = _search_loadable(ctx, name, diagnosis)
        winner = loadable["winner"]
        if winner is not None:
            detail = ('the pasted text says "This skill can only be '
                      'invoked by Claude, not directly by users" — the '
                      'file is %s' % winner[2])
            fix = ("Delete the user-invocable: false line from %s."
                   % winner[2])
        else:
            detail = ('the pasted text says "This skill can only be '
                      'invoked by Claude, not directly by users" — no '
                      'command file for it was found on disk')
            fix = ("Delete the user-invocable: false line from the "
                   "command file.")
        diagnosis.set_cause("user-invocable", detail, fix)
        return "verdict"
    if "unknown command" in low:
        return "proceed"
    slash = "/" + name
    if slash in text and not text.startswith(slash):
        detail = ("the pasted message contains /%s but does not start "
                  "with it — a slash anywhere but the start is plain text"
                  % name)
        fix = ("Put /%s at the very start of your message — anything "
               "before it turns the whole message into plain text. Text "
               "after the name is fine; it becomes the command's "
               "arguments." % name)
        diagnosis.set_cause("message-position", detail, fix)
        return "verdict"
    if text.startswith(slash):
        return "proceed"
    diagnosis.detail = ('Not an Unknown-command error — paste the exact '
                        'error text from the screen, e.g. "Unknown '
                        'command: /%s"' % name)
    diagnosis.fix = ('paste the exact error text from the screen, e.g. '
                     '"Unknown command: /%s"' % name)
    return "not-error"


# --------------------------------------------------------------------------
# Cause 2 — name
# --------------------------------------------------------------------------

def _check_name(ctx, name, diagnosis):
    """Validate the typed name before any disk lookup. Returns True if
    cause 2 fired. Sub-checks in spec order: (a) refused characters,
    (b) reserved name, (c) over 256 characters."""
    bad = _offending_chars(name)
    double_space = "  " in name
    leading_space = name[:1] == " "
    trailing_space = name[-1:] == " "
    if bad or double_space or leading_space or trailing_space:
        problems = []
        if bad:
            shown = ", ".join(
                "%s at position %d" % (_describe_char(ch), pos)
                for pos, ch in bad)
            problems.append("contains a hidden or invalid character: %s"
                            % shown)
        if double_space:
            problems.append("contains two spaces in a row")
        if leading_space:
            problems.append("has a leading space")
        if trailing_space:
            problems.append("has a trailing space")
        detail = ("the pasted name %s %s — the visible name does not "
                  "match any file on disk"
                  % (escape_invisible(name), "; ".join(problems)))
        clean = _clean_name(name)
        fix = ("Rename the file to a plain name using only lowercase "
               "letters, numbers, and hyphens: mv .claude/commands/%s "
               ".claude/commands/%s"
               % (escape_invisible(name), clean))
        diagnosis.set_cause("name-invalid", detail, fix)
        return True
    if name in RESERVED_NAMES:
        detail = ("the name %r is reserved by Claude Code" % name)
        fix = ("rename it — %s is reserved by Claude Code, pick another "
               "name" % name)
        diagnosis.set_cause("name-invalid", detail, fix)
        return True
    if len(name) > MAX_NAME_LENGTH:
        detail = ("the name is %d characters long — command names are at "
                  "most %d characters" % (len(name), MAX_NAME_LENGTH))
        fix = "shorten the name to 256 characters or fewer"
        diagnosis.set_cause("name-invalid", detail, fix)
        return True
    return False


# --------------------------------------------------------------------------
# Cause 3 — wrong folder (near-misses, then "does not exist")
# --------------------------------------------------------------------------

# Near-miss kinds, in spec order. Each entry: (kind, relative path under
# the root, destination path it should move to).
def _near_miss_candidates(name):
    cmd_rel = _command_rel(name)
    return [
        ("no-dot-commands", "commands/" + cmd_rel,
         ".claude/commands/" + cmd_rel),
        ("no-dot-claude", "claude/commands/" + cmd_rel,
         ".claude/commands/" + cmd_rel),
        ("singular-command", ".claude/command/" + cmd_rel,
         ".claude/commands/" + cmd_rel),
        ("singular-skill", ".claude/skill/" + name + "/SKILL.md",
         ".claude/skills/" + name + "/SKILL.md"),
    ]


def _check_near_miss(ctx, name, diagnosis):
    """Search the near-misses, project first (spec order), then personal.
    Returns True if cause 3 fired on a near-miss."""
    for root, display_root in (
            (ctx.project, ctx.project_display),
            (ctx.home, ctx.home_display)):
        for _kind, rel, dest in _near_miss_candidates(name):
            path = _safe_join(root, rel)
            display = display_root(rel)
            diagnosis.checked.append(display)
            if _exact_file(path):
                dest_display = display_root(dest)
                detail = ("the command is not in a loadable location — "
                          "the nearest match is %s" % display)
                fix = ("mv %s %s — then run /reload-skills in Claude Code"
                       % (display, dest_display))
                diagnosis.set_cause("wrong-folder", detail, fix)
                return True
        # Folder exists but holds no SKILL.md.
        folder_rel = ".claude/skills/%s/" % name
        folder = os.path.join(root, ".claude", "skills", name)
        folder_display = display_root(folder_rel)
        diagnosis.checked.append(folder_display)
        if os.path.isdir(folder) and not _exact_file(
                os.path.join(folder, "SKILL.md")):
            dest = ".claude/skills/%s/SKILL.md" % name
            dest_display = (ctx.project_display(dest)
                            if root == ctx.project
                            else ctx.home_display(dest))
            detail = ("the folder %s exists but holds no SKILL.md — a "
                      "skill needs its own folder with SKILL.md inside"
                      % folder_display.rstrip("/"))
            fix = ("create %s with frontmatter name: %s on line 1"
                   % (dest_display, name))
            diagnosis.set_cause("wrong-folder", detail, fix)
            return True
    return False


# --------------------------------------------------------------------------
# Cause 4 — wrong extension
# --------------------------------------------------------------------------

def _check_extension(ctx, name, diagnosis):
    """Search <name>.txt and <name>.md.txt under both commands dirs."""
    for root, display_root in (
            (ctx.project, ctx.project_display),
            (ctx.home, ctx.home_display)):
        for suffix in (".txt", ".md.txt"):
            rel = ".claude/commands/" + name + suffix
            path = _safe_join(root, rel)
            display = display_root(rel)
            diagnosis.checked.append(display)
            if _exact_file(path):
                dest_rel = ".claude/commands/" + name + ".md"
                dest_display = display_root(dest_rel)
                detail = ("the command exists as %s — only .md files load"
                          % display)
                fix = ("mv %s %s — then run /reload-skills in Claude Code"
                       % (display, dest_display))
                diagnosis.set_cause("wrong-extension", detail, fix)
                return True
    return False


# --------------------------------------------------------------------------
# Cause 5 — skill saved as a single file
# --------------------------------------------------------------------------

def _check_single_file_skill(ctx, name, diagnosis):
    """Search .claude/skills/<name>.md — a loose file where a folder is
    required."""
    for root, display_root in (
            (ctx.project, ctx.project_display),
            (ctx.home, ctx.home_display)):
        rel = ".claude/skills/%s.md" % name
        path = _safe_join(root, rel)
        display = display_root(rel)
        diagnosis.checked.append(display)
        if _exact_file(path):
            skills_display = display_root(".claude/skills/%s" % name)
            dest_display = display_root(
                ".claude/skills/%s/SKILL.md" % name)
            detail = ("the skill is a loose file at %s — a skill needs "
                      "its own folder with SKILL.md inside; a flat file "
                      "is not loaded" % display)
            fix = ("mkdir -p %s && mv %s %s — then run /reload-skills "
                   "in Claude Code"
                   % (skills_display, display, dest_display))
            diagnosis.set_cause("single-file-skill", detail, fix)
            return True
    return False


# --------------------------------------------------------------------------
# Cause 6 — case mismatch
# --------------------------------------------------------------------------

def _walk_command_names(base):
    """Yield (depth, rel_path) for every .md file under base, shallowest
    first, then alphabetical. rel_path uses "/" separators."""
    found = []
    if not os.path.isdir(base):
        return found
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = sorted(d for d in dirnames
                             if not d.startswith("."))
        rel_dir = os.path.relpath(dirpath, base)
        depth = 0 if rel_dir == "." else rel_dir.count(os.sep) + 1
        if depth > 5:
            dirnames[:] = []
            continue
        for filename in sorted(filenames):
            if not filename.endswith(".md") or filename.startswith("."):
                continue
            rel = filename if rel_dir == "." else \
                rel_dir.replace(os.sep, "/") + "/" + filename
            found.append((depth, rel))
    found.sort()
    return found


def _check_case(ctx, name, diagnosis):
    """Case-insensitive search of the commands and skills dirs for a name
    equal ignoring case but different in exact spelling. Listing-based,
    so it works on case-insensitive filesystems too."""
    for root, display_root in (
            (ctx.project, ctx.project_display),
            (ctx.home, ctx.home_display)):
        base = os.path.join(root, ".claude", "commands")
        diagnosis.checked.append(
            display_root(".claude/commands/"))
        for _depth, rel in _walk_command_names(base):
            command_name = rel[:-3].replace("/", ":")
            if command_name.lower() == name.lower() and \
                    command_name != name:
                display = display_root(".claude/commands/" + rel)
                dest = display_root(".claude/commands/" +
                                    _command_rel(name))
                detail = ("the file on disk is %s — the name differs "
                          "only in capitalisation from /%s"
                          % (display, name))
                fix = ("mv %s %s — or retype the command with the file's "
                       "exact capitalisation: /%s"
                       % (display, dest, command_name))
                diagnosis.set_cause("case-mismatch", detail, fix)
                return True
        skills_base = os.path.join(root, ".claude", "skills")
        diagnosis.checked.append(display_root(".claude/skills/"))
        try:
            folders = sorted(os.listdir(skills_base))
        except OSError:
            folders = []
        for folder in folders:
            if not os.path.isdir(os.path.join(skills_base, folder)):
                continue
            if folder.lower() == name.lower() and folder != name:
                display = display_root(".claude/skills/" + folder)
                dest = display_root(".claude/skills/" + name)
                detail = ("the folder on disk is %s — the name differs "
                          "only in capitalisation from /%s"
                          % (display, name))
                fix = ("mv %s %s — or retype the command with the file's "
                       "exact capitalisation: /%s"
                       % (display, dest, folder))
                diagnosis.set_cause("case-mismatch", detail, fix)
                return True
    return False


# --------------------------------------------------------------------------
# Cause 7 — subfolder colon prefix
# --------------------------------------------------------------------------

def _check_subfolder(ctx, name, diagnosis):
    """Search .claude/commands/*/<name>.md (recursive, shallowest match
    first, then alphabetical) under both commands dirs."""
    if ":" in name:
        return False
    for root, display_root in (
            (ctx.project, ctx.project_display),
            (ctx.home, ctx.home_display)):
        base = os.path.join(root, ".claude", "commands")
        diagnosis.checked.append(
            display_root(".claude/commands/*/%s.md" % name))
        best = None
        for depth, rel in _walk_command_names(base):
            if depth == 0:
                continue
            if os.path.basename(rel)[:-3] != name:
                continue
            if best is None or (depth, rel) < best:
                best = (depth, rel)
        if best is not None:
            _depth, rel = best
            dir_part = os.path.dirname(rel).replace("/", ":")
            display = display_root(".claude/commands/" + rel)
            detail = ("the command lives in a subfolder at %s — it is "
                      "/%s:%s, not /%s" % (display, dir_part, name, name))
            fix = "type /%s:%s, not /%s" % (dir_part, name, name)
            diagnosis.set_cause("subfolder-prefix", detail, fix)
            return True
    return False


# --------------------------------------------------------------------------
# Cause 8 — wrong launch directory
# --------------------------------------------------------------------------

def _is_loadable_ancestor(project, cwd):
    """True if project is the cwd or an ancestor of it within the git
    repository root (Claude Code loads project commands from the folder
    where it starts and from every parent up to the repo root)."""
    path = cwd
    while True:
        if path == project:
            return True
        if os.path.exists(os.path.join(path, ".git")):
            return False
        parent = os.path.dirname(path)
        if parent == path:
            return False
        path = parent


def _check_wrong_directory(ctx, name, diagnosis, loadable):
    """Only fires when --project was given explicitly (so it differs from
    the cwd), the command was found under --project, and it was not found
    in the personal dirs (those load from any directory)."""
    if not loadable["project_found"]:
        return False
    if loadable["personal_found"]:
        return False
    if ctx.project == ctx.cwd:
        return False
    if _is_loadable_ancestor(ctx.project, ctx.cwd):
        return False
    found_display = diagnosis.found_at
    detail = ("the command was found in the project %s at %s, but Claude "
              "Code was started in %s — project commands load from the "
              "folder where Claude Code starts and its parents up to the "
              "repo root, not from a subfolder"
              % (ctx.project_arg_display, found_display, ctx.cwd))
    fix = "cd %s && claude" % ctx.project_arg_display
    diagnosis.set_cause("wrong-directory", detail, fix)
    return True


# --------------------------------------------------------------------------
# Cause 9 — skill-wins collision
# --------------------------------------------------------------------------

def _check_skill_wins(ctx, name, diagnosis, loadable):
    """Both a command file and a skill share the name. The skill runs;
    the command file never does."""
    if loadable["command"] is None or loadable["skill"] is None:
        return False
    cmd_display = loadable["command"][1]
    skill_display = loadable["skill"][1]
    detail = ("both %s and %s exist — the skill runs, the command file "
              "never does" % (cmd_display, skill_display))
    fix = ("The skill wins: edit %s — that is the file that runs — or "
           "rename %s to something else so the two stop sharing a name."
           % (skill_display, cmd_display))
    diagnosis.set_cause("skill-wins", detail, fix)
    return True


# --------------------------------------------------------------------------
# Cause 10 — skillOverrides
# --------------------------------------------------------------------------

def _check_overrides(ctx, name, diagnosis):
    """Read the settings files for skillOverrides "<name>": "off"."""
    settings_path = _scan_overrides(ctx, name, diagnosis)
    if settings_path is None:
        return False
    detail = ('%s sets skillOverrides "%s" to "off" — the command is '
              'hidden from Claude and the / menu' % (settings_path, name))
    diagnosis.set_cause("skill-overrides", detail,
                        _overrides_fix(name, settings_path))
    return True


# --------------------------------------------------------------------------
# Cause 11 — user-invocable
# --------------------------------------------------------------------------

_USER_INVOCABLE_RE = re.compile(
    r"^\s*user-invocable\s*:\s*[\"']?false[\"']?\s*(#.*)?$",
    re.IGNORECASE)


def _find_user_invocable(text):
    """Line number (1-based) of a `user-invocable: false` line inside the
    frontmatter block, or None. Only counts when the file's first line is
    exactly "---" and a closing "---" exists — otherwise Claude Code
    treats the whole file as content and the key has no effect."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    # The frontmatter block must close: an unclosed block is invalid YAML,
    # so the key has no effect and the command still loads.
    closing = None
    for index in range(1, min(len(lines), 100)):
        if lines[index].strip() == "---":
            closing = index
            break
    if closing is None:
        return None
    for index in range(1, closing):
        if _USER_INVOCABLE_RE.match(lines[index]):
            return index + 1
    return None


def _check_user_invocable(ctx, name, diagnosis, loadable):
    """Only runs when a command/skill file was found. Reads the frontmatter
    of the file that actually runs (the skill, if cause 9 applies)."""
    winner = loadable["winner"]
    if winner is None:
        return False
    _kind, path, display = winner
    try:
        text = _read_text(path)
    except OSError:
        return False
    lineno = _find_user_invocable(text)
    if lineno is None:
        return False
    detail = ('line %d of %s says "user-invocable: false" — the command '
              'is background knowledge for Claude only, so it is left out '
              'of the / menu' % (lineno, display))
    fix = "Delete the user-invocable: false line from %s." % display
    diagnosis.set_cause("user-invocable", detail, fix)
    return True


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------

def diagnose(command, text=None, project=None, home=None, cwd=None):
    """Run the 11-cause checks in the fixed table order.

    Returns (Diagnosis, exit_code): 0 = a cause was identified,
    1 = no cause found, or the pasted text is not an Unknown-command
    error, 2 = usage error (raised as UsageError — see below).
    Raises UsageError for a missing command name, a missing/unreadable
    project dir, or a missing/unreadable --home dir.
    """
    if not command or not command.strip():
        raise UsageError("no command name given")
    raw = command
    name = command[1:] if command.startswith("/") else command
    if not name:
        raise UsageError("no command name given")

    cwd_abs = os.path.abspath(cwd or os.getcwd())
    if project is None:
        project_abs = cwd_abs
        project_arg = None
    else:
        project_abs = (project if os.path.isabs(project) else
                       os.path.normpath(os.path.join(cwd_abs, project)))
        project_arg = project
    if not os.path.isdir(project_abs) or not os.access(project_abs, os.R_OK):
        raise UsageError("project directory %r does not exist or is not "
                         "readable" % (project if project is not None
                                       else project_abs))
    home_abs = os.path.abspath(home or os.path.expanduser("~"))
    if not os.path.isdir(home_abs) or not os.access(home_abs, os.R_OK):
        raise UsageError("--home path %r does not exist or is not readable"
                         % home_abs)

    ctx = _Context(project_abs, home_abs, cwd_abs, project_arg)
    diagnosis = Diagnosis(raw)

    # The pasted text is the first check (cause 1, plus the cause-10/11
    # text verdicts). If it classifies to a verdict, that is the answer.
    if text is None:
        diagnosis.note = ("No message pasted — the message-position check "
                          "was skipped.")
    else:
        outcome = _classify_text(ctx, name, text, diagnosis)
        if outcome == "verdict":
            return diagnosis, 0
        if outcome == "not-error":
            return diagnosis, 1

    # Cause 2 — name first: a bad pasted name breaks every lookup below.
    if _check_name(ctx, name, diagnosis):
        return diagnosis, 0

    # The loadable-path search, shared by causes 3-11.
    loadable = _search_loadable(ctx, name, diagnosis)

    # Causes 3-7 — the "not found in a loadable path" explanations.
    if loadable["winner"] is None:
        if _check_near_miss(ctx, name, diagnosis):
            return diagnosis, 0
        if _check_extension(ctx, name, diagnosis):
            return diagnosis, 0
        if _check_single_file_skill(ctx, name, diagnosis):
            return diagnosis, 0
        if _check_case(ctx, name, diagnosis):
            return diagnosis, 0
        if _check_subfolder(ctx, name, diagnosis):
            return diagnosis, 0
        # Fallback: nothing explained it and nothing exists on disk.
        diagnosis.set_cause(
            "wrong-folder",
            'the command "%s" does not exist on disk — no file for it in '
            'the project or personal commands/skills folders' % name,
            "create .claude/commands/%s.md" % name)
        return diagnosis, 0

    # Cause 8 — wrong launch directory.
    if _check_wrong_directory(ctx, name, diagnosis, loadable):
        return diagnosis, 0

    # Cause 9 — skill-wins collision.
    if _check_skill_wins(ctx, name, diagnosis, loadable):
        return diagnosis, 0

    # Cause 10 — skillOverrides.
    if _check_overrides(ctx, name, diagnosis):
        return diagnosis, 0

    # Cause 11 — user-invocable.
    if _check_user_invocable(ctx, name, diagnosis, loadable):
        return diagnosis, 0

    diagnosis.detail = ("No cause found — the command looks loadable from "
                        "here (found at %s)" % diagnosis.found_at)
    diagnosis.fix = ("check the spelling in the `/` menu with `/skills`, "
                     "or paste the exact error text")
    return diagnosis, 1
