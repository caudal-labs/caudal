"""Codex hook payloads follow the documented hooks contract and Codex's
apply_patch/unified-exec PostToolUse tests. All data and storage are synthetic.
"""

from __future__ import annotations

import importlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from caudal import Store

HOOKS = Path(__file__).resolve().parents[2] / "hooks"
SCRIPT = HOOKS / "codex_hook.py"
CWD = "/work/shop"


@pytest.fixture
def hook(monkeypatch):
    monkeypatch.syspath_prepend(str(HOOKS))
    return importlib.import_module("codex_hook")


def payload(event, **fields):
    return {
        "session_id": "example-session",
        "cwd": CWD,
        "hook_event_name": event,
        "model": "example-model",
        "permission_mode": "default",
        **fields,
    }


def post(tool, command, response):
    return payload("PostToolUse", turn_id="turn-1", tool_name=tool,
                   tool_use_id="call-1", tool_input={"command": command},
                   tool_response=response)


def test_prompt_and_session_reuse_shared_context(hook, monkeypatch):
    calls = []

    class FakeClient:
        def events(self, space, events):
            calls.append((space, events))

        def next(self, space, src, k):
            return [{"id": "file:src/pay.py", "score": 1.0}]

    monkeypatch.setattr(hook.shared, "client", lambda c: FakeClient())
    monkeypatch.delenv("CAUDAL_SPACE", raising=False)
    monkeypatch.delenv("CAUDAL_ACTOR", raising=False)
    assert hook.handle(payload("SessionStart", source="startup"))["hookSpecificOutput"]["hookEventName"] == "SessionStart"
    assert not calls
    result = hook.handle(payload("UserPromptSubmit", turn_id="turn-1", prompt="Read src/pay.py"))
    assert result["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit"
    assert "file:src/pay.py (1.00)" in result["hookSpecificOutput"]["additionalContext"]
    assert calls[0][0] == "project:shop"
    assert calls[0][1][0]["dst"] == "file:src/pay.py"


def test_patch_records_headers_only_and_deduplicates(hook, monkeypatch):
    calls = []
    monkeypatch.setattr(hook.shared, "remember", lambda c, files, strength, kind: calls.append((files, strength, kind)))
    patch = ("*** Begin Patch\n*** Update File: /work/shop/src/pay.py\n@@\n"
             "-old\n+embedded_secret.py\n*** Move to: src/payments.py\n"
             "*** Add File: docs/new guide.md\n+another_secret.txt\n"
             "*** Delete File: old.txt\n*** Update File: src/pay.py\n*** End Patch")
    hook.handle(post("apply_patch", patch, "Success. Updated files."))
    assert calls == [(["file:src/pay.py", "file:src/payments.py", "file:docs/new guide.md", "file:old.txt"], 1.0, "edit")]


def test_failed_and_unrecognized_patches_do_not_record_edits(hook, monkeypatch):
    calls = []
    monkeypatch.setattr(hook.shared, "remember", lambda *args: calls.append(args))
    patch = "*** Begin Patch\n*** Update File: src/pay.py\n*** End Patch"
    hook.handle(post("apply_patch", patch, "apply_patch verification failed"))
    hook.handle(post("apply_patch", patch, None))
    hook.handle(post("mcp__unrelated__tool", patch, "Success. Updated files."))
    hook.handle(payload("Stop", turn_id="turn-1"))
    assert calls == []


def test_shell_records_file_mentions_not_guessed_failures(hook, monkeypatch):
    calls = []
    monkeypatch.setattr(hook.shared, "remember", lambda c, files, strength, kind: calls.append((files, strength, kind)))
    hook.handle(post("Bash", "pytest tests/test_pay.py", "Exit code 1\nsecret-output.txt"))
    hook.handle(post("Bash", "cat src/pay.py", "ok"))
    assert calls == [(["file:tests/test_pay.py"], 0.5, "shell"), (["file:src/pay.py"], 0.5, "shell")]


def test_stdio_hook_shares_embedded_memory_and_never_blocks(tmp_path):
    db = tmp_path / "memory.db"
    env = {k: v for k, v in os.environ.items() if not k.startswith("CAUDAL_")}
    env.update(CAUDAL_DB=str(db), CAUDAL_ACTOR="user:me")

    def run(event, extra_env=None):
        result = subprocess.run([sys.executable, str(SCRIPT)], input=json.dumps(event),
                                text=True, capture_output=True, timeout=5,
                                env={**env, **(extra_env or {})})
        assert result.returncode == 0, result.stderr
        assert result.stderr == ""
        return result.stdout

    assert run(payload("SessionStart", source="startup")) == ""
    assert run(post("apply_patch", "*** Add File: src/pay.py\n+secret\n", "Success. Updated files.")) == ""
    focus = json.loads(run(payload("SessionStart", source="resume")))
    assert "file:src/pay.py" in focus["hookSpecificOutput"]["additionalContext"]
    assert Store(db).next("project:shop", "user:me", 1)[0]["id"] == "file:src/pay.py"

    assert run(payload("UserPromptSubmit", prompt="missing.py"), {"CAUDAL_HOOKS": "off"}) == ""
    assert run(["invalid input"]) == ""
    # A directory cannot be opened as the SQLite database.
    assert run(payload("SessionStart"), {"CAUDAL_DB": str(tmp_path)}) == ""
    assert {item["id"] for item in Store(db).next("project:shop", "user:me", 10)} == {"file:src/pay.py"}
