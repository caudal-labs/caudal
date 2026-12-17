"""The MCP server on the embedded memory (the caudal package's Store), with no server."""

from __future__ import annotations

import json

import caudal
from mcp import Client

from caudal_mcp.server import build

CONF = {"url": None, "api_key": None, "space": "project:demo", "actor": "user:me"}


def data(result) -> dict:
    assert not result.is_error, result.content
    return json.loads(result.content[0].text)


async def test_mcp_tools_work_with_no_server(tmp_path):
    server = build(caudal.Store(tmp_path / "c.db"), CONF)
    async with Client(server) as c:
        data(await c.call_tool("remember", {"entities": ["topic:stroller", "stroller:koala"], "strength": 2}))
        data(await c.call_tool("remember", {"entities": ["topic:stroller", "stroller:brisa"]}))
        data(await c.call_tool("remember", {"entities": ["topic:car", "car:velora"]}))
        top = data(await c.call_tool("what_matters", {"about": "topic:stroller"}))["items"]
        assert top[0]["id"] == "stroller:koala"
        data(await c.call_tool("forget", {"entities": ["topic:car", "car:velora"]}))
        mine = [i["id"] for i in data(await c.call_tool("what_matters", {"k": 10}))["items"]]
        assert mine.index("stroller:koala") < mine.index("car:velora")
        assert "topEntities" in data(await c.call_tool("paths", {"mode": "fast"}))


async def test_recall_puts_the_users_choice_first(tmp_path):
    server = build(caudal.Store(tmp_path / "c.db"), CONF)
    async with Client(server) as c:
        data(await c.call_tool("remember", {"entities": ["topic:stroller", "stroller:koala", "stroller:brisa"]}))
        data(await c.call_tool("remember", {"entities": ["stroller:brisa"], "strength": 2}))  # chosen, topic not named
        about = data(await c.call_tool("what_matters", {"about": "topic:stroller"}))["items"]
        assert about[0]["score"] == about[1]["score"]  # the topic alone can't tell them apart
        out = data(await c.call_tool("recall", {"topics": ["topic:stroller"]}))
        assert [i["id"] for i in out["items"]][:2] == ["stroller:brisa", "stroller:koala"]


async def test_no_url_means_embedded(tmp_path):
    server = build(conf={**CONF, "db": str(tmp_path / "auto.db")})
    async with Client(server) as c:
        data(await c.call_tool("remember", {"entities": ["topic:a"]}))
    assert (tmp_path / "auto.db").exists()
