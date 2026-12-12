# Claude Code slash command not showing

You typed `/name` in Claude Code and got `Unknown command: /name` — or your custom command never appears in the `/` menu — and nothing on screen says why. This tool tells you which of the 11 causes it is and the exact fix: paste the command name, get one cause and one copy-pasteable fix. Prove it to yourself in under 5 minutes — the repo ships 11 deliberately broken demo commands, one per cause, and `sh examples/demo/demo.sh` passes all 11.

> **Getting `Unknown skill: <name>` instead?** That's a different error. This tool diagnoses only `Unknown command: /name` — a command *file* Claude Code didn't load. If Claude Code says `Unknown skill`, your *skill folder* wasn't found; use our sibling tool [claude-unknown-skill](https://github.com/toukirtasnim/claude-unknown-skill), which diagnoses the 7 causes behind that error.

[![tests](https://github.com/toukirtasnim/claude-unknown-command/actions/workflows/test.yml/badge.svg)](https://github.com/toukirtasnim/claude-unknown-command/actions/workflows/test.yml)

![Terminal diagnosis: Unknown command /standup, cause wrong-folder because the file is at commands/standup.md, fix is the exact mv into .claude/commands, 11 of 11 demos passed](assets/unknown-command-diagnosis.svg)

**Before:** `Unknown command: /standup` — and no hint whether the folder, the extension, the capitalisation, the launch directory, or a settings file is to blame.
**After:** one named cause (`wrong-folder`), the nearest match it found, and the exact `mv` that fixes it.

## Install

```bash
git clone https://github.com/toukirtasnim/claude-unknown-command.git
cd claude-unknown-command
python3 claude-unknown-command --help
```

Python 3, standard library only — no packages to install, no `claude` binary needed, no network calls, and no setup step: run it with `python3` exactly as every command below does.

## Quickstart — diagnose your own command

Run it from your project folder, with the command name as you typed it:

```bash
python3 claude-unknown-command diagnose /standup
```

If you have the error text or the message you typed, paste it too — the tool reads it before anything else:

```bash
python3 claude-unknown-command diagnose /standup "Unknown command: /standup"
python3 claude-unknown-command diagnose /standup "please run /standup"
```

Real output — a command saved in the wrong folder:

```
$ python3 claude-unknown-command diagnose standup --project examples/demo/wrong-folder
Cause: wrong-folder — Wrong folder — file is not where Claude Code reads
Problem: the command is not in a loadable location — the nearest match is commands/standup.md
Fix: mv commands/standup.md .claude/commands/standup.md — then run /reload-skills in Claude Code
Checked: .claude/commands/standup.md, ~/.claude/commands/standup.md, .claude/skills/standup/SKILL.md, ~/.claude/skills/standup/SKILL.md, commands/standup.md
Note: No message pasted — the message-position check was skipped.
```

One cause, one fix, and the locations it checked so you can see it looked in the right places. It never edits anything — it prints the fix, you run it.

## Prove it works — the 5-minute success test

```bash
sh examples/demo/demo.sh
```

```
PASS message-position — cause: message-position
PASS name-invalid — cause: name-invalid
PASS wrong-folder — cause: wrong-folder
PASS wrong-extension — cause: wrong-extension
PASS single-file-skill — cause: single-file-skill
PASS case-mismatch — cause: case-mismatch
PASS subfolder-prefix — cause: subfolder-prefix
PASS wrong-directory — cause: wrong-directory
PASS skill-wins — cause: skill-wins
PASS skill-overrides — cause: skill-overrides
PASS user-invocable — cause: user-invocable
11/11 demos passed
```

Exit code 0. The demo library in `examples/demo/` holds one deliberately broken command per cause (plus a negative control), all synthetic — no real commands, no real `~/.claude.json`, no `claude` binary needed. Each fixture has a one-line `README.md` stating what it breaks, so you can inspect the broken command yourself and see the same verdict.

Try the individual steps:

```bash
# 1. One broken command, diagnosed directly
python3 claude-unknown-command diagnose standup --project examples/demo/wrong-folder
# -> cause 3 (wrong-folder), fix: mv commands/standup.md .claude/commands/standup.md. Exit 0.

# 2. The message-position demo — the command is fine, the message wasn't
python3 claude-unknown-command demo message-position
# -> cause 1 (message-position), PASS, fix: put /standup at the very start
#    of your message. Exit 0.

# 3. The same diagnosis as JSON
python3 claude-unknown-command diagnose standup --project examples/demo/wrong-folder --json
```

```json
{"command": "standup", "cause": "wrong-folder", "cause_name": "Wrong folder \u2014 file is not where Claude Code reads", "detail": "the command is not in a loadable location \u2014 the nearest match is commands/standup.md", "fix": "mv commands/standup.md .claude/commands/standup.md \u2014 then run /reload-skills in Claude Code", "found_at": null, "checked": [".claude/commands/standup.md", "~/.claude/commands/standup.md", ".claude/skills/standup/SKILL.md", "~/.claude/skills/standup/SKILL.md", "commands/standup.md"], "matched": true}
```

```bash
# 4. A command that loads fine — run from INSIDE the fixture, not from the
#    repo root (from the root, --project would point elsewhere and you'd
#    get cause 8, wrong directory, instead)
cd examples/demo/control-ok
python3 ../../.python3 claude-unknown-command diagnose standup
cd ../../..
```

```
No cause found — the command looks loadable from here (found at .claude/commands/standup.md)
Checked: .claude/commands/standup.md, ~/.claude/commands/standup.md, .claude/skills/standup/SKILL.md, ~/.claude/skills/standup/SKILL.md, .claude/settings.json (+2 more locations checked — see --json for the full list)
Hint: check the spelling in the `/` menu with `/skills`, or paste the exact error text
Note: No message pasted — the message-position check was skipped.
```

Exit code 1 — no cause found is not an error, it means the command looks loadable from here.

```bash
# 5. A command that doesn't exist anywhere
python3 claude-unknown-command diagnose frobnicate-nope
# -> Cause: wrong-folder — ... "frobnicate-nope" does not exist on disk ...
#    Fix: create .claude/commands/frobnicate-nope.md. Exit 0.

# 6. List what Claude Code would actually load from a project
python3 claude-unknown-command --list --project examples/demo/subfolder-prefix
```

```
/git:sync — .claude/commands/git/sync.md
```

Subfolder commands show with their colon name. A skill that shadows a command file is flagged on the line (`skill wins over ...`).

## The 11 causes

Checked in this fixed order — the first failing check is the verdict. Never two causes, never a ranked list.

| # | Cause | What it means | Fix (summary) |
|---|---|---|---|
| 1 | Message position | `/name` wasn't at the very start of your message, so it was plain text | Put `/name` at the very start of your message |
| 2 | Name invalid | Refused characters (`<`, `>`, hidden/control characters), a reserved name (`ship`, `ship-local`, `steward`), or over 256 characters | Rename to a plain name / pick another name / shorten it |
| 3 | Wrong folder | The file isn't where Claude Code reads — e.g. `commands/standup.md` (no leading dot), `claude/commands/`, `.claude/command/` (singular), `.claude/skill/`, or a skill folder with no `SKILL.md` | The exact `mv` to `.claude/commands/<name>.md` (or `create .claude/commands/<name>.md` if it doesn't exist anywhere) |
| 4 | Wrong extension | Saved as `.txt` or `.md.txt` instead of `.md` | `mv .claude/commands/<name>.txt .claude/commands/<name>.md` |
| 5 | Skill saved as a single file | `.claude/skills/<name>.md` — a skill needs its own folder with `SKILL.md` inside | `mkdir -p .claude/skills/<name> && mv .claude/skills/<name>.md .claude/skills/<name>/SKILL.md` |
| 6 | Case mismatch | `Standup.md` on disk, `/standup` typed — names are case-sensitive | Rename the file, or retype with the file's exact capitalisation |
| 7 | Subfolder colon prefix | `.claude/commands/git/sync.md` is `/git:sync`, not `/sync` | Type `/git:sync, not /sync` |
| 8 | Wrong launch directory | Claude Code was started in another folder than the project | `cd <project> && claude` |
| 9 | Skill-wins collision | Both `.claude/commands/<name>.md` and `.claude/skills/<name>/SKILL.md` exist — the skill runs, the command file never does | Edit the skill (the file that runs), or rename the command file |
| 10 | skillOverrides | A settings file sets `"skillOverrides": {"<name>": "off"}` | Re-enable it in `/skills` (Space until the check mark returns), or delete the `"off"` entry |
| 11 | user-invocable | The frontmatter says `user-invocable: false` — Claude-only, left out of the `/` menu | Delete the `user-invocable: false` line |

A broken frontmatter does **not** hide a command: a blank line above the opening `---`, or invalid YAML, still loads — only the description drops. The only frontmatter cause is `user-invocable: false`. (That key was tested on a skill in the guide; it applies to command files through the same documented frontmatter mechanism.)

## Usage

```
python3 claude-unknown-command diagnose /<command-name> ["<pasted text>"] [--project PATH] [--home PATH] [--json]
python3 claude-unknown-command demo <cause-id> [--json]
python3 claude-unknown-command demo --list
python3 claude-unknown-command demo --all [--json]
python3 claude-unknown-command --list [--project PATH] [--home PATH] [--json]
python3 claude-unknown-command --help
python3 claude-unknown-command --version
```

- `diagnose` — check the command layer by layer, return one named cause and the exact fix. The name works with or without the leading `/`. `--project` sets the project root (default: current directory). Paste the exact error text or the message you typed as the second argument when you have it — the message-position check only runs when a message was pasted.
- `demo` — run one deliberately broken demo fixture (`demo wrong-folder`), list them all (`demo --list`), or run all 11 (`demo --all`). Prints `PASS`/`FAIL` against the expected cause.
- `--list` — every loaded command with its source file: project and personal `.claude/commands/`, project and personal `.claude/skills/`.
- `--json` — one JSON object on stdout, nothing else. `diagnose` returns `command`, `cause`, `cause_name`, `detail`, `fix`, `found_at`, `checked`, `matched`. `demo --all` returns a `results` array plus `pass`.
- `--home` is a test override for the config root (default: your real home). It exists so the demo library can ship a fake home; it is not a normal user flag.
- `--help` prints the usage, flags, exit codes, and the 11-cause table.

Exit codes:

| Code | `diagnose` | `demo` | `--list` |
|---|---|---|---|
| 0 | A cause was identified | The expected cause (all of them, for `--all`) | List printed |
| 1 | No cause found, or the pasted text is not an Unknown-command error | A different cause, or none | — |
| 2 | Usage error (missing name, bad flag, project/home dir missing or unreadable) | Usage error | Usage error |

Exit code 2 is never used for a diagnosis result.

Where it searches, in order: project `.claude/commands/<name>.md`, personal `~/.claude/commands/<name>.md`, project `.claude/skills/<name>/SKILL.md`, personal `~/.claude/skills/<name>/SKILL.md`, then the near-miss locations for causes 3–5. Pasted text is matched on stable keywords — `Unknown command`, `disabled via skillOverrides`, `only be invoked by Claude` — not on an exact full-string match, so wording differences in newer Claude Code versions still classify. It only knows what you paste — it can't see your live Claude Code session, so paste the message exactly as you typed it.

## What it does NOT do

- **No auto-fixing.** It prints the fix; it never runs it, never edits a command, a skill, or a settings file. There is no `--fix` mode.
- **No `Unknown skill` diagnosis.** That's the sibling tool [claude-unknown-skill](https://github.com/toukirtasnim/claude-unknown-skill).
- **No loaded-but-never-triggers diagnosis.** A command that loads but Claude never invokes is a different failure — see [claude-skill-doctor](https://github.com/toukirtasnim/claude-skill-doctor).
- **No frontmatter-syntax diagnosis.** A blank line above `---` or invalid YAML does not hide a command (see above). Frontmatter validation belongs to `claude plugin validate`.
- **No plugin validation.** A `/plugin-name:skill-name` that fails because the plugin isn't installed is a plugin problem, not a command-file problem.
- **No VS Code trust diagnosis.** If *all* project commands vanish at once in VS Code, that is a trust issue — the sibling skill tool owns that check.
- **No execution, no network, no credentials.** It never executes a command body (a body is a prompt, not code — only frontmatter is read, for `user-invocable:` only), never makes a network call, never prints a command file's body — only its path and the single frontmatter line that failed, if any.

## Troubleshooting

| Symptom | Likely reason | What to do |
|---|---|---|
| `Permission denied` running the tool | You ran it as `./claude-unknown-command` and the file is not executable in your clone | Use the documented form: `python3 claude-unknown-command ...` — no setup step needed |
| Exit code 2, usage error | Missing command name, a bad flag, or a `--project` / `--home` directory that does not exist or cannot be read | Check the path exists and re-run; `python3 claude-unknown-command --help` prints the exact usage |
| `Not an Unknown-command error` | The pasted text matches none of the recognised error lines | Paste the exact text from the screen, or diagnose by name alone |
| `No cause found`, exit 1 | The command looks loadable from every location the tool can see | Check the spelling in the `/` menu with `/skills`, or paste the message you typed so the message-position check can run |
| Cause 8 (wrong directory) you did not expect | `--project` was given explicitly and differs from the folder you ran from | Start Claude Code inside the project (`cd <project> && claude`), or run the diagnose from the project root |
| A demo prints `FAIL` | The tool's verdict differs from the fixture's expected cause — a real regression | Re-run `sh examples/demo/demo.sh`, then open an issue with the full output |
| `python3: command not found` | Python 3 is not installed or not on your PATH | Install Python 3; the tool needs nothing beyond the standard library |

## FAQ

**My command loads but Claude never uses it.**
That's not this error. Your command is found — it just never triggers. Use [claude-skill-doctor](https://github.com/toukirtasnim/claude-skill-doctor), which diagnoses loaded-but-never-triggers.

**All my project commands vanished at once in VS Code.**
That points at the VS Code trust bug, not at any one command file. The sibling [claude-unknown-skill](https://github.com/toukirtasnim/claude-unknown-skill) owns the trust check — this tool doesn't re-implement it.

**I pasted the error and got "Not an Unknown-command error".**
Paste the exact text from the screen — the error line (`Unknown command: /name`), the `disabled via skillOverrides` reply, the `only be invoked by Claude` reply, or the message you typed. Anything else can't be classified, and the tool says so instead of guessing.

**It says "No cause found" — so what's wrong?**
From where the tool can see, the command looks loadable. Check the spelling in the `/` menu with `/skills`, or paste the exact error text so the message-position check can run. The tool reads folders and files on disk; it can't see your live session.

**Does it work outside the terminal — `-p` runs, VS Code chat, cloud sessions?**
Yes, for the file cause. Outside the interactive terminal an unmatched slash name is sent to Claude as normal text instead of showing `Unknown command`, but the underlying file cause is the same and this tool still diagnoses it.

**My frontmatter is broken — is that why the command doesn't show?**
No. A blank line above `---` or invalid YAML does not hide a command — it still loads, only its description drops. The only frontmatter line that hides a command is `user-invocable: false` (cause 11).

**Does it read or print my command files' contents?**
No. It reads frontmatter only, for the single `user-invocable:` key, and prints paths — never a command body, which can contain anything, including secrets you pasted in.

**Why does `diagnose` say cause 8 when I point `--project` at a folder?**
Cause 8 only fires when `--project` was given explicitly and differs from the directory you ran from. Claude Code loads project commands from the folder where it starts (and its parents up to the repo root), so start Claude Code inside the project: `cd <project> && claude`. Commands in your personal `~/.claude/` folders load from any directory and never trigger this cause.

**What if my command name has a hidden character?**
Paste it exactly — the tool shows offending characters escaped (e.g. `U+200B` for a zero-width space) instead of silently dropping them, and prints the concrete rename to a clean name.

**Why is my Claude Code slash command not showing up?**
One of 11 file/message causes: message position, an invalid name, wrong folder, wrong extension, a skill saved as a single file, case mismatch, a subfolder colon prefix, the wrong launch directory, a skill shadowing the command, `skillOverrides` off, or `user-invocable: false`. The diagnose checks them in that fixed order and names the first one that fails.

**How do I list the commands Claude Code would load from my project?**
Run `python3 claude-unknown-command --list --project /path/to/my-project`. Each loaded command prints with its source file; subfolder commands show their colon name, and a skill shadowing a command file is flagged on the line. Add `--json` for machine-readable output.

## More from this series

- [claude-unknown-skill](https://github.com/toukirtasnim/claude-unknown-skill) — `Unknown skill: <name>`: the 7 causes a skill does not load, one fix each.
- [claude-subagent-not-used](https://github.com/toukirtasnim/claude-subagent-not-used) — a subagent Claude Code ignores: wrong folder, broken frontmatter, zero tools, deny rules.
- [claude-skill-doctor](https://github.com/toukirtasnim/claude-skill-doctor) — a command or skill that loads but the model never invokes it.
- [claude-hook-doctor](https://github.com/toukirtasnim/claude-hook-doctor) — a Claude Code hook that never fires.

## Neighbours, not competitors

- [claude-unknown-skill](https://github.com/toukirtasnim/claude-unknown-skill) — the `Unknown skill` error; a different error, a different tool.
- [claude-skill-doctor](https://github.com/toukirtasnim/claude-skill-doctor) — a command/skill that loads but the model never invokes.
- [picklog.cc — "Claude Code Custom Commands Not Working: 164 Issues Sorted"](https://picklog.cc/blog/claude-code-custom-commands-not-working) — the best demand evidence for this problem (164 GitHub issues sorted, 19 headless runs) and the source for case-sensitivity, but a blog, not a diagnoser you can run on your project.
- `claude plugin validate` — checks the plugin manifest and skill frontmatter only. No layout, name, launch-directory, collision, or skillOverrides diagnosis, and no fix text.
- ib-sec-mcp's `validate_claude_config.py` — lints frontmatter and tools only. No layout, name, directory, collision, or settings diagnosis, and no fix text.

The three guides (agentkoji, shifttheculture, meetzest) plus the AI Parabellum guide explain these causes in prose. None of them is a diagnoser you can run on your own project. No GitHub or PyPI search found a slash-command diagnoser — no repo owns the error phrase `Unknown command: /name`.

## Verification

Verified 2026-12-05: the 11 causes were checked against the Dec 2 AI Parabellum guide, which tested them in a real terminal on Claude Code 2.1.332; this tool itself was verified only on its synthetic demo fixtures and unit tests (no live `claude` binary in the build environment). All 11 demo fixtures pass (`sh examples/demo/demo.sh`, exit 0) and 132 unit tests pass (`python3 -m unittest discover -s tests`).

- AI Parabellum, 2 Dec 2026 — "Claude Code Custom Slash Command Not Showing? Fixes" (tested v2.1.332 in a real terminal; 8 reproduced causes + reserved names from the official docs). https://aiparabellum.com/claude-code-custom-slash-command-not-showing/
- picklog.cc, 17 Sep 2026 — "Claude Code Custom Commands Not Working: 164 Issues Sorted" (164 GitHub issues sorted, 19 headless runs on Claude Code 2.1.271; case-sensitivity + subfolder prefix reproduced). https://picklog.cc/blog/claude-code-custom-commands-not-working
- Official Claude Code docs — commands page (code.claude.com/docs/en/commands): "A command is only recognized at the start of your message"; skills page: skill beats command file, enterprise > personal > project precedence, plugin namespacing.
- agentkoji, 27 Oct 2026 — "Claude Code Slash Commands: Cheat Sheet and Custom Commands" (start-of-message rule, source: official commands docs).
- aiwithghost, 19 Oct 2026 — "Claude Code Slash Commands: The Ones to Learn First" (start-of-message rule, source: official commands docs).

## License

MIT — see [LICENSE](LICENSE).
