import pytest
from httpx import ASGITransport, AsyncClient
from starlette.applications import Starlette

from meaco_mcp.http_auth import BearerTokenMiddleware


@pytest.mark.asyncio
async def test_bearer_rejects_missing():
    app = Starlette()
    app.add_middleware(BearerTokenMiddleware, token="secret")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1") as c:
        assert (await c.get("/")).status_code == 401


@pytest.mark.asyncio
async def test_tools_list(monkeypatch):
    monkeypatch.setenv("MCP_AUTH_TOKEN", "t")
    from meaco_mcp.server import mcp

    app = mcp.streamable_http_app(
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
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1") as c:
            await c.post(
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
            r = await c.post(
                "/mcp",
                headers=headers,
                json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            )
            names = {t["name"] for t in r.json()["result"]["tools"]}
            assert "get_status" in names
            assert "set_mode" in names
            assert "set_target_humidity" in names