from __future__ import annotations

import os
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from meaco_mcp.controller import MeacoController, run_sync
from meaco_mcp.http_auth import BearerTokenMiddleware, required_mcp_token
from meaco_mcp.validation import BoolInput, HumidityInput, ModeInput, TimerHoursInput

_controller: MeacoController | None = None


def _get_controller() -> MeacoController:
    global _controller
    if _controller is None:
        _controller = MeacoController()
    return _controller


def _tool_error(exc: Exception) -> ToolError:
    if isinstance(exc, (ConnectionError, ValueError)):
        return ToolError(str(exc))
    return ToolError(f"Meaco error: {exc}")


mcp = MCPServer("meaco-aretetwo")


@mcp.tool()
async def get_status() -> dict[str, Any]:
    """Power, mode, humidity, child lock, timers, and decoded faults (incl. tank_full)."""
    try:
        return await run_sync(_get_controller().get_status_sync)
    except Exception as exc:
        raise _tool_error(exc) from exc


@mcp.tool()
async def set_power(on: BoolInput) -> str:
    try:
        return await run_sync(_get_controller().set_power_sync, on)
    except Exception as exc:
        raise _tool_error(exc) from exc


@mcp.tool()
async def set_mode(mode: ModeInput) -> str:
    """smart_humidity | laundry | night | purify."""
    try:
        return await run_sync(_get_controller().set_mode_sync, mode)
    except Exception as exc:
        raise _tool_error(exc) from exc


@mcp.tool()
async def set_target_humidity(percent: HumidityInput) -> str:
    """Target 35–70 % in steps of 5."""
    try:
        return await run_sync(_get_controller().set_target_humidity_sync, percent)
    except Exception as exc:
        raise _tool_error(exc) from exc


@mcp.tool()
async def set_child_lock(on: BoolInput) -> str:
    try:
        return await run_sync(_get_controller().set_child_lock_sync, on)
    except Exception as exc:
        raise _tool_error(exc) from exc


@mcp.tool()
async def set_off_timer(hours: TimerHoursInput) -> str:
    """0–24 hours; 0 cancels the off countdown (DP 17)."""
    try:
        return await run_sync(_get_controller().set_off_timer_sync, hours)
    except Exception as exc:
        raise _tool_error(exc) from exc


@mcp.tool()
async def set_on_timer(hours: TimerHoursInput) -> str:
    """0–24 hours; 0 cancels the on timer (DP 101)."""
    try:
        return await run_sync(_get_controller().set_on_timer_sync, hours)
    except Exception as exc:
        raise _tool_error(exc) from exc


def main_stdio() -> None:
    mcp.run(transport="stdio")


def main_http() -> None:
    import asyncio

    import uvicorn

    host = os.environ.get("MCP_HOST", "127.0.0.1")
    port = int(os.environ.get("MCP_PORT", "8002"))
    token = required_mcp_token()
    path = os.environ.get("MCP_HTTP_PATH", "/mcp")
    app = mcp.streamable_http_app(
        streamable_http_path=path,
        json_response=True,
        stateless_http=True,
        host=host,
    )
    app.add_middleware(BearerTokenMiddleware, token=token)

    async def _run() -> None:
        config = uvicorn.Config(app, host=host, port=port, log_level="info")
        await uvicorn.Server(config).serve()

    asyncio.run(_run())


if __name__ == "__main__":
    transport = os.environ.get("MCP_TRANSPORT", "http")
    if transport == "stdio":
        main_stdio()
    else:
        main_http()
