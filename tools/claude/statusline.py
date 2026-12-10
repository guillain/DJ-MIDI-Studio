#!/usr/bin/env python3
"""Claude Code status line: model · context used · session cost · git branch.

Standard library only, same on macOS, Linux and Windows. Claude Code pipes a JSON
object on stdin; fields missing in older versions are worked out from the transcript.
Installed by tools/claude/install.py.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

WARN_AT = 50  # % of the context window: time to /compact or /clear
CLEAR_AT = 75
WINDOW = 200_000  # fallback when Claude Code doesn't give the window size


def _transcript_tokens(path: str) -> int:
    """Context size of the last assistant turn, read from the end of the transcript."""
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - 400_000))
            lines = f.read().decode("utf-8", "ignore").splitlines()
    except OSError:
        return 0
    for line in reversed(lines):
        try:
            usage = json.loads(line).get("message", {}).get("usage")
        except (ValueError, AttributeError):
            continue
        if usage:
            return sum(usage.get(k, 0) or 0 for k in (
                "input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
    return 0


def _context_percent(data: dict) -> int | None:
    window = data.get("context_window") or {}
    pct = window.get("used_percentage")
    if isinstance(pct, (int, float)):
        return round(pct)
    used = _transcript_tokens(data.get("transcript_path") or "")
    if not used:
        return None
    size = window.get("context_window_size") or WINDOW
    return round(100 * used / size)


def _branch(cwd: str) -> str:
    try:
        out = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=cwd or None,
                             capture_output=True, text=True, timeout=1, check=False)
        return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def render(data: dict) -> str:
    parts = [(data.get("model") or {}).get("display_name") or "?"]
    pct = _context_percent(data)
    if pct is not None:
        colour = "32" if pct < WARN_AT else "33" if pct < CLEAR_AT else "31"
        hint = "" if pct < WARN_AT else " → /compact" if pct < CLEAR_AT else " → /clear"
        parts.append(f"\033[{colour}mctx {pct}%{hint}\033[0m")
    cost = (data.get("cost") or {}).get("total_cost_usd")
    if isinstance(cost, (int, float)):
        parts.append(f"${cost:.2f}")
    branch = _branch((data.get("workspace") or {}).get("current_dir") or data.get("cwd") or "")
    if branch:
        parts.append(branch)
    return " · ".join(parts)


def main() -> None:
    try:
        data = json.load(sys.stdin)
    except ValueError:
        data = {}
    sys.stdout.write(render(data))


if __name__ == "__main__":
    main()
