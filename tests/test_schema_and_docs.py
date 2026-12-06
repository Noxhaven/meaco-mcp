from __future__ import annotations

import re
from pathlib import Path
from typing import Any, get_args

import pytest
from httpx import ASGITransport, AsyncClient

from meaco_mcp import server as server_mod
from meaco_mcp.dps import MODE_FRIENDLY, MODE_TO_DPS
from meaco_mcp.http_auth import BearerTokenMiddleware
from meaco_mcp.validation import VALID_MODES, ModeInput

README_PATH = Path(__file__).resolve().parents[1] / "README.md"


def test_mode_definitions_stay_in_sync() -> None:
    literal_modes = frozenset(get_args(ModeInput))
    assert literal_modes == VALID_MODES
    assert VALID_MODES == frozenset(MODE_TO_DPS)
    assert VALID_MODES == frozenset(MODE_FRIENDLY)


@pytest.mark.asyncio
async def test_mcp_tool_schemas_encode_domain_constraints() -> None:
    tools = {t.name: t.input_schema for t in await server_mod.mcp.list_tools()}

    mode_schema = tools["set_mode"]["properties"]["mode"]
    assert frozenset(mode_schema["enum"]) == VALID_MODES

    humidity_schema = tools["set_target_humidity"]["properties"]["percent"]
    assert humidity_schema["minimum"] == 35
    assert humidity_schema["maximum"] == 70
    assert humidity_schema["multipleOf"] == 5

    for timer_tool in ("set_off_timer", "set_on_timer"):
        hours_schema = tools[timer_tool]["properties"]["hours"]
        assert hours_schema["minimum"] == 0
        assert hours_schema["maximum"] == 24


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("tool_name", "arguments"),
    [
        ("set_off_timer", {"hours": True}),
        ("set_on_timer", {"hours": False}),
        ("set_target_humidity", {"percent": True}),
        ("set_target_humidity", {"percent": 42}),
        ("set_mode", {"mode": "turbo"}),
        ("set_power", {"on": "false"}),
        ("set_child_lock", {"on": 1}),
    ],
)
async def test_http_boundary_rejects_invalid_and_coerced_inputs(
    monkeypatch: pytest.MonkeyPatch,
    tool_name: str,
    arguments: dict[str, Any],
) -> None:
    def fail_if_called() -> Any:
        raise AssertionError("Controller must not be called for invalid MCP arguments")

    monkeypatch.setattr(server_mod, "_get_controller", fail_if_called)

    app = server_mod.mcp.streamable_http_app(
        streamable_http_path="/mcp",
        json_response=True,
        stateless_http=True,
        host="0.0.0.0",
    )
    app.add_middleware(BearerTokenMiddleware, token="t")
    headers = {
        "authorization": "Bearer t",
        "accept": "application/json",
        "content-type": "application/json",
    }
    async with app.router.lifespan_context(app):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://127.0.0.1"
        ) as client:
            await client.post(
                "/mcp",
                headers=headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2025-03-26",
                        "capabilities": {},
                        "clientInfo": {"name": "t", "version": "1"},
                    },
                },
            )
            resp = await client.post(
                "/mcp",
                headers=headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {"name": tool_name, "arguments": arguments},
                },
            )
    body = resp.json()
    assert body["result"]["isError"] is True


@pytest.mark.asyncio
async def test_readme_mcp_tools_table_matches_registered_tools() -> None:
    text = README_PATH.read_text(encoding="utf-8")
    section_match = re.search(r"## MCP tools\n(.*?)(?:\n## |\Z)", text, re.DOTALL)
    assert section_match is not None, "README.md is missing an '## MCP tools' section"
    table_rows = re.findall(r"^\|\s*`([^`]+)`\s*\|", section_match.group(1), re.MULTILINE)
    documented_tools = set(table_rows)
    registered_tools = {t.name for t in await server_mod.mcp.list_tools()}
    assert documented_tools == registered_tools
