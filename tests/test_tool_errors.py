from __future__ import annotations

from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from meaco_mcp import server as server_mod
from meaco_mcp.http_auth import BearerTokenMiddleware


async def _call_tool(tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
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
    result = body.get("result")
    assert isinstance(result, dict)
    return result


@pytest.mark.asyncio
async def test_get_status_config_error_sets_is_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("MEACO_DEVICE_ID", raising=False)
    monkeypatch.delenv("MEACO_LOCAL_KEY", raising=False)
    monkeypatch.delenv("MEACO_DEVICES_FILE", raising=False)
    result = await _call_tool("get_status", {})
    assert result["isError"] is True
    text = result["content"][0]["text"]
    assert "Device id and local key required" in text


@pytest.mark.asyncio
async def test_set_mode_connection_error_sets_is_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FailingController:
        def set_mode_sync(self, mode: str) -> str:
            raise ConnectionError("Could not reach the Meaco on your LAN.")

    monkeypatch.setattr(server_mod, "_get_controller", lambda: FailingController())
    result = await _call_tool("set_mode", {"mode": "night"})
    assert result["isError"] is True
    assert "Could not reach the Meaco on your LAN." in result["content"][0]["text"]


@pytest.mark.asyncio
async def test_successful_tool_call_is_not_an_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class OkController:
        def set_power_sync(self, on: bool) -> str:
            return "power on" if on else "power off"

    monkeypatch.setattr(server_mod, "_get_controller", lambda: OkController())
    result = await _call_tool("set_power", {"on": True})
    assert result.get("isError") is False
    assert result["content"][0]["text"] == "power on"
