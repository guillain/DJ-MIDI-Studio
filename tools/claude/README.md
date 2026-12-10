# Claude Code kit — lean, reproducible sessions

The same Claude Code setup on every workstation (macOS, Linux, Windows), tuned to spend fewer tokens.
Most of the cost of a session is **re-reading the context at every step** (cache reads were ~99 % of the
tokens in this project), so everything here makes that context smaller or shorter-lived.

## Table of Contents

- [Install on a new workstation](#install-on-a-new-workstation)
- [What is shared, what is per machine](#what-is-shared-what-is-per-machine)
- [Tools from outside Claude Code](#tools-from-outside-claude-code)
- [Working habits](#working-habits)

## Install on a new workstation

Needs `git`, [`uv`](https://docs.astral.sh/uv/) and Claude Code. Same commands in zsh, bash and PowerShell:

```bash
git clone https://github.com/guillain/DJ-MIDI-Studio && cd DJ-MIDI-Studio
uv run --no-project python tools/claude/install.py                  # dry run: shows the plan
uv run --no-project python tools/claude/install.py --apply --tools  # do it
```

`install.py` backs up `~/.claude/settings.json` (or `$CLAUDE_CONFIG_DIR`), adds only what is missing
(`--force` to replace, `--model keep` to keep your default model) and can be re-run at any time.

## What is shared, what is per machine

| Where | Content | How it travels |
|---|---|---|
| `CLAUDE.md` (root, ~15 KB) | rules every change follows + map | git |
| `src/djmidi/<subsystem>/CLAUDE.md` | detailed notes, loaded only when working in that folder | git |
| `.claude/settings.json` | permissions (fewer prompts), reads denied on `uv.lock`/`*.qm`/builds, output cap, `pyright-lsp` plugin | git |
| `.claude/skills/deliver/` | the delivery workflow as a skill (costs nothing until used) | git |
| `~/.claude/settings.json` | status line, default model (Sonnet), output caps | `install.py` |
| `~/.claude/projects/…/memory/` | Claude's memory of the maintainer's decisions | per machine (copy the folder to move it) |
| `.claude/settings.local.json` | personal permissions | never committed |

## Tools from outside Claude Code

| Tool | Why | Status |
|---|---|---|
| **Status line** (`statusline.py`) | model · context % · cost · branch; turns yellow → `/compact`, red → `/clear` | installed by `install.py` |
| **`pyright-lsp`** plugin (official marketplace) + `pyright` | go-to-definition / references instead of reading whole files | enabled by the project; `--tools` installs pyright |
| **[ccusage](https://github.com/ryoppippi/ccusage)** | cost per day / session / 5 h block from the local logs: `npx ccusage@latest daily`, `… session`, `… blocks --live` | run on demand, needs Node |
| `context7` plugin (official) | up-to-date library docs (PySide6, mutagen…) instead of web searches | optional: `/plugin install context7@claude-plugins-official` |
| `serena` plugin | semantic code navigation | not recommended: overlaps pyright-lsp and adds many tools |

## Working habits

- **One idea = one session**: `/clear` once a feature is delivered; CLAUDE.md, memory and git carry the context.
- **Sonnet by default**, `/model opus` for architecture, binary formats or a bug that resists; lower the effort
  for translations, docs and version bumps.
- **Precise requests** (file, expected behaviour, test) avoid exploration.
- **Watch the status line**: past 50 %, `/compact`; past 75 %, finish and `/clear`.
- **Unattended batches and multi-agent workflows** multiply the cost: give them an explicit cap.
- Check the bill with `npx ccusage@latest daily` and `/context` to see what fills the window.
