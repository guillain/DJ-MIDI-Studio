#!/usr/bin/env python3
"""Set up a workstation for lean Claude Code sessions (macOS, Linux, Windows).

    uv run --no-project python tools/claude/install.py           # show what would change
    uv run --no-project python tools/claude/install.py --apply   # do it
    uv run --no-project python tools/claude/install.py --apply --tools   # + pyright, plugin

Standard library only. Touches only the *user* Claude Code settings
(~/.claude/settings.json, or $CLAUDE_CONFIG_DIR), after a timestamped backup, and
never overwrites a value already set unless --force. The project's shared settings
live in .claude/settings.json (committed) and need no install.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLUGIN = "pyright-lsp@claude-plugins-official"

# User-level defaults. Values already present in the DJ's settings win.
USER_ENV = {
    # Cap what one command's output can add to the context (characters).
    "BASH_MAX_OUTPUT_LENGTH": "20000",
    # Cap what one MCP tool answer can add to the context (tokens).
    "MAX_MCP_OUTPUT_TOKENS": "10000",
}


def claude_dir() -> Path:
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def load(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def plan_settings(current: dict, statusline_cmd: str, model: str | None, force: bool) -> tuple[dict, list[str]]:
    new = json.loads(json.dumps(current))
    changes: list[str] = []

    def put(key: str, value, label: str) -> None:
        if key not in new or (force and new[key] != value):
            new[key] = value
            changes.append(label)

    put("statusLine", {"type": "command", "command": statusline_cmd, "padding": 0},
        "status line: model · ctx % · cost · branch")
    if model:
        put("model", model, f"default model: {model} (switch any time with /model)")
    env = new.setdefault("env", {})
    for key, value in USER_ENV.items():
        if key not in env or (force and env[key] != value):
            env[key] = value
            changes.append(f"env {key}={value}")
    if not env:
        new.pop("env")
    return new, changes


def install_statusline(target_dir: Path, apply: bool) -> str:
    target = target_dir / "claude-kit" / "statusline.py"
    if apply:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(HERE / "statusline.py", target)
    # The base interpreter, not a virtualenv's: a venv can be deleted, the status line must survive.
    python = Path(getattr(sys, "_base_executable", "") or sys.executable)
    return f'"{python}" "{target}"'


def check_tools() -> list[str]:
    lines = []
    for name, why in [
        ("uv", "project toolchain"),
        ("git", "status line branch"),
        ("node", "optional: npx ccusage (cost reports)"),
        ("pyright-langserver", f"needed by the {PLUGIN} plugin"),
        ("claude", "Claude Code CLI"),
    ]:
        found = shutil.which(name)
        lines.append(f"  {'ok ' if found else '-- '} {name:<20} {why}")
    return lines


def run(cmd: list[str]) -> None:
    print("  $", " ".join(cmd))
    try:
        subprocess.run(cmd, check=False)
    except OSError as error:
        print(f"    skipped: {error}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="write the changes (default: dry run)")
    parser.add_argument("--force", action="store_true", help="replace values already set")
    parser.add_argument("--model", default="sonnet", help="default model, or 'keep' (default: sonnet)")
    parser.add_argument("--tools", action="store_true", help="also install pyright and the LSP plugin")
    args = parser.parse_args(argv)

    base = claude_dir()
    settings_path = base / "settings.json"
    current = load(settings_path)
    cmd = install_statusline(base, args.apply)
    new, changes = plan_settings(current, cmd, None if args.model == "keep" else args.model, args.force)

    print(f"Claude Code user settings: {settings_path}")
    for change in changes or ["nothing to change"]:
        print(f"  + {change}")
    if args.apply and changes:
        if settings_path.exists():
            backup = settings_path.with_name(f"settings.json.bak-{time.strftime('%Y%m%d-%H%M%S')}")
            shutil.copy2(settings_path, backup)
            print(f"  backup: {backup}")
        settings_path.parent.mkdir(parents=True, exist_ok=True)
        settings_path.write_text(json.dumps(new, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if args.tools and args.apply:
        if not shutil.which("pyright-langserver") and shutil.which("uv"):
            run(["uv", "tool", "install", "pyright"])
        if shutil.which("claude"):
            run(["claude", "plugin", "install", PLUGIN])
    elif args.tools:
        print("  (--tools needs --apply)")
    print("Tools:")
    print("\n".join(check_tools()))
    if not args.apply:
        print("Dry run: add --apply to write.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
