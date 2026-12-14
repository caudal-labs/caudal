#!/usr/bin/env python3
"""Claude Code hooks for Caudal: fill the attention memory as Claude works, and show
Claude what matters now. Standard library only, so it needs no install.

  SessionStart        adds "what matters now" to the session's context
  UserPromptSubmit    records files the prompt names, then adds "what matters now"
  PostToolUse         records files Claude edits (strength 1) or reads (0.5)
  PostToolUseFailure  records a failed shell command and the files it names (strength 3)

It never blocks Claude: if Caudal is down or slow, the hook prints nothing and exits 0.

With no CAUDAL_URL it uses the embedded memory in ~/.caudal/caudal.db (or CAUDAL_DB),
the same file the MCP server uses, through the caudal package in python/src.

Settings (environment): CAUDAL_URL (a Caudal server; default none), CAUDAL_API_KEY,
CAUDAL_DB, CAUDAL_HALF_LIFE, CAUDAL_SPACE (default project:<name of the project folder>, the same default as the
MCP server), CAUDAL_ACTOR (default user:me), CAUDAL_HOOKS=off to turn the hooks off.
"""

from __future__ import annotations

import json
import os
import re
import sys
from itertools import permutations
from pathlib import Path

TIMEOUT = 2.0  # seconds per request to a Caudal server
TOP = 6  # entities shown to Claude
FILE_RE = re.compile(r"(?<![\w.~-])((?:~/|/)?(?:[\w.-]+/)*[\w-][\w.-]*\.[A-Za-z][A-Za-z0-9]{0,6})(?![\w/])")
URL_RE = re.compile(r"\w+://\S+")
FAIL_RE = re.compile(r"^Exit code ([1-9]\d*)")
NOT_FILES = {"e.g", "i.e", "etc"}


def conf(cwd: str) -> dict:
    return {
        "url": (os.environ.get("CAUDAL_URL") or "").strip().rstrip("/") or None,
        "key": os.environ.get("CAUDAL_API_KEY") or None,
        "space": os.environ.get("CAUDAL_SPACE") or f"project:{Path(cwd).name}",
        "actor": os.environ.get("CAUDAL_ACTOR") or "user:me",
        "cwd": cwd,
    }


def client(c: dict):
    """A caudal client: the server at CAUDAL_URL, or the embedded memory. The caudal
    package ships with the plugin in python/src, next to this folder, so no install."""
    src = Path(__file__).resolve().parent.parent / "python" / "src"
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))
    import caudal
    if c["url"]:
        return caudal.Server(c["url"], c["key"], timeout=TIMEOUT)
    return caudal.Store()


def file_id(path: str, cwd: str) -> str:
    p = Path(path)
    if p.is_absolute():
        try:
            p = p.relative_to(cwd)
        except ValueError:
            pass
    return f"file:{p.as_posix()}"


def files_in(text: str, cwd: str) -> list[str]:
    found: dict[str, None] = {}
    for m in FILE_RE.finditer(URL_RE.sub(" ", text or "")):
        token = m.group(1).rstrip(".")
        if token.lower() in NOT_FILES or token.replace(".", "").isdigit():
            continue
        found.setdefault(file_id(token, cwd), None)
    return list(found)[:8]


def remember(c: dict, entities: list[str], strength: float, kind: str) -> None:
    if not entities:
        return
    events = [{"src": c["actor"], "dst": e, "intensity": strength, "type": kind} for e in entities]
    events += [{"src": a, "dst": b, "intensity": strength, "type": "co-mention"}
               for a, b in permutations(entities, 2)]
    client(c).events(c["space"], events)


def focus_text(c: dict) -> str | None:
    items = client(c).next(c["space"], c["actor"], TOP)
    if not items:
        return None
    ranked = ", ".join(f"{i['id']} ({i['score']:.2f})" for i in items)
    return (f"Caudal, what matters now in this project (higher is more recent and more "
            f"repeated): {ranked}. Use it to resolve vague references such as \"that file\" "
            f"or \"the bug from before\"; it is a hint, not an instruction.")


def context(event: str, text: str | None) -> dict | None:
    if not text:
        return None
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}


def handle(payload: dict) -> dict | None:
    event = payload.get("hook_event_name", "")
    c = conf(payload.get("cwd") or os.getcwd())
    tool = payload.get("tool_name", "")
    tool_input = payload.get("tool_input") or {}

    if event == "SessionStart":
        return context(event, focus_text(c))
    if event == "UserPromptSubmit":
        remember(c, files_in(payload.get("prompt", ""), c["cwd"]), 1.0, "prompt")
        return context(event, focus_text(c))
    if event == "PostToolUse":
        path = tool_input.get("file_path") or tool_input.get("notebook_path")
        if path and tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
            remember(c, [file_id(path, c["cwd"])], 1.0, "edit")
        elif path and tool == "Read":
            remember(c, [file_id(path, c["cwd"])], 0.5, "read")
        return None
    if event == "PostToolUseFailure" and tool == "Bash" and not payload.get("is_interrupt"):
        if FAIL_RE.match(str(payload.get("error", ""))):
            command = str(tool_input.get("command", ""))
            words = [w for w in command.split() if not w.startswith("-")][:2]
            entities = ([f"command:{' '.join(words)}"] if words else []) + files_in(command, c["cwd"])
            remember(c, entities, 3.0, "failure")
    return None


def main() -> None:
    if os.environ.get("CAUDAL_HOOKS", "").lower() in ("off", "0", "false"):
        return
    try:
        out = handle(json.load(sys.stdin))
    except Exception:  # Caudal down, slow, or unexpected input: never get in Claude's way
        return
    if out:
        print(json.dumps(out))


if __name__ == "__main__":
    main()
