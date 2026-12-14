"""Tests for hooks/caudal_hook.py, the Claude Code hooks (standard library only)."""

from __future__ import annotations

import importlib.util
import io
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "hooks" / "caudal_hook.py"
spec = importlib.util.spec_from_file_location("caudal_hook", SCRIPT)
hook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hook)

CWD = "/work/shop"


@pytest.fixture
def calls(monkeypatch):
    sent = []

    def fake_call(c, method, path, body=None, params=None):
        sent.append((method, path, body, params))
        if path == "/next":
            return {"items": [{"id": "file:src/pay.py", "score": 4.5}, {"id": "topic:refunds", "score": 1.25}]}
        return {"accepted": 1}

    monkeypatch.setattr(hook, "call", fake_call)
    monkeypatch.delenv("CAUDAL_SPACE", raising=False)
    return sent


def run(payload: dict) -> dict | None:
    return hook.handle({"cwd": CWD, **payload})


def edges(body: dict) -> set:
    return {(e["src"], e["dst"], e["intensity"]) for e in body["events"]}


def test_prompt_records_named_files_and_adds_focus(calls):
    out = run({"hook_event_name": "UserPromptSubmit",
               "prompt": "Why does src/pay.py fail? See /work/shop/tests/test_pay.py, e.g. v1.2 or https://x.io/a.html"})
    (_, path, body, _), (_, nxt, _, params) = calls
    assert path == "/events" and body["space"] == "project:shop"
    assert {d for s, d, _ in edges(body) if s == "user:me"} == {"file:src/pay.py", "file:tests/test_pay.py"}
    assert nxt == "/next" and params["src"] == "user:me"
    text = out["hookSpecificOutput"]["additionalContext"]
    assert out["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit"
    assert "file:src/pay.py (4.50)" in text and "topic:refunds (1.25)" in text


def test_session_start_only_reads(calls):
    out = run({"hook_event_name": "SessionStart", "source": "startup"})
    assert [c[1] for c in calls] == ["/next"]
    assert out["hookSpecificOutput"]["hookEventName"] == "SessionStart"


def test_edits_count_more_than_reads(calls):
    run({"hook_event_name": "PostToolUse", "tool_name": "Edit", "tool_input": {"file_path": f"{CWD}/src/pay.py"}})
    run({"hook_event_name": "PostToolUse", "tool_name": "Read", "tool_input": {"file_path": "/etc/hosts"}})
    run({"hook_event_name": "PostToolUse", "tool_name": "Grep", "tool_input": {"pattern": "x"}})
    assert edges(calls[0][2]) == {("user:me", "file:src/pay.py", 1.0)}
    assert edges(calls[1][2]) == {("user:me", "file:/etc/hosts", 0.5)}
    assert len(calls) == 2


def test_failed_command_is_strong_and_links_its_files(calls):
    run({"hook_event_name": "PostToolUseFailure", "tool_name": "Bash",
         "tool_input": {"command": "pytest -x tests/test_pay.py"}, "error": "Exit code 1\nFAILED"})
    assert edges(calls[0][2]) >= {("user:me", "command:pytest tests/test_pay.py", 3.0),
                                  ("user:me", "file:tests/test_pay.py", 3.0),
                                  ("file:tests/test_pay.py", "command:pytest tests/test_pay.py", 3.0)}


def test_interrupts_and_non_exit_errors_are_ignored(calls):
    run({"hook_event_name": "PostToolUseFailure", "tool_name": "Bash", "tool_input": {"command": "sleep 9"},
         "error": "Exit code 130", "is_interrupt": True})
    run({"hook_event_name": "PostToolUseFailure", "tool_name": "Bash", "tool_input": {"command": "ls"},
         "error": "Permission denied by user"})
    assert calls == []


def test_never_gets_in_the_way(monkeypatch, capsys):
    def down(*a, **kw):
        raise OSError("connection refused")

    monkeypatch.setattr(hook, "call", down)
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps({"hook_event_name": "SessionStart", "cwd": CWD})))
    hook.main()
    monkeypatch.setattr("sys.stdin", io.StringIO("not json"))
    hook.main()
    assert capsys.readouterr().out == ""


def test_can_be_turned_off(monkeypatch, calls, capsys):
    monkeypatch.setenv("CAUDAL_HOOKS", "off")
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps({"hook_event_name": "SessionStart", "cwd": CWD})))
    hook.main()
    assert calls == [] and capsys.readouterr().out == ""


def test_embedded_mode_writes_the_local_file_the_mcp_server_reads(tmp_path, monkeypatch):
    """With no CAUDAL_URL the hook records to ~/.caudal/caudal.db (here CAUDAL_DB)."""
    from caudal_mcp.embedded import Store

    monkeypatch.delenv("CAUDAL_URL", raising=False)
    monkeypatch.delenv("CAUDAL_SPACE", raising=False)
    monkeypatch.setenv("CAUDAL_DB", str(tmp_path / "c.db"))
    run({"hook_event_name": "PostToolUse", "tool_name": "Edit",
         "tool_input": {"file_path": f"{CWD}/src/pay.py"}})
    out = run({"hook_event_name": "SessionStart"})
    assert "file:src/pay.py (1.00)" in out["hookSpecificOutput"]["additionalContext"]
    assert Store(tmp_path / "c.db").next("project:shop", "user:me", 5)[0]["id"] == "file:src/pay.py"
