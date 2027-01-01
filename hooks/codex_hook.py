#!/usr/bin/env python3
"""Codex CLI attention-memory hooks. Run with Python 3.10+ from this checkout.

Share Claude Code's local Caudal store and configuration. Never block Codex,
execute a tool command, or read the transcript.
"""

from __future__ import annotations

import json
import os
import re
import sys

import caudal_hook as shared

PATCH_FILE_RE = re.compile(r"^\*\*\* (?:Add File|Update File|Delete File|Move to): (.+)$", re.MULTILINE)


def patch_files(patch: str, cwd: str) -> list[str]:
    """Extract only file headers, not patch contents."""
    found = {}
    for match in PATCH_FILE_RE.finditer(patch):
        path = match.group(1).strip()
        if path:
            found.setdefault(shared.file_id(path, cwd), None)
    return list(found)[:8]


def handle(payload: dict) -> dict | None:
    event = payload.get("hook_event_name", "")
    if event in ("SessionStart", "UserPromptSubmit"):
        return shared.handle(payload)
    if event != "PostToolUse":
        return None

    c = shared.conf(payload.get("cwd") or os.getcwd())
    tool = payload.get("tool_name")
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return None
    command = tool_input.get("command")
    if not isinstance(command, str):
        return None

    if tool == "apply_patch":
        response = payload.get("tool_response")
        if isinstance(response, str) and response.startswith("Success."):
            shared.remember(c, patch_files(command, c["cwd"]), 1.0, "edit")
    elif tool == "Bash":
        # Codex can send the same output for successful and failed commands.
        # Record file mentions without assuming a read or a failure.
        shared.remember(c, shared.files_in(command, c["cwd"]), 0.5, "shell")
    return None


def main() -> None:
    if os.environ.get("CAUDAL_HOOKS", "").lower() in ("off", "0", "false"):
        return
    try:
        out = handle(json.load(sys.stdin))
    except Exception:  # The memory may be unavailable; never interrupt Codex.
        return
    if out:
        print(json.dumps(out))


if __name__ == "__main__":
    main()
