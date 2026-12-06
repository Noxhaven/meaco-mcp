from __future__ import annotations

import json
import os
import subprocess
import sys

import click

from meaco_mcp.controller import MeacoController


@click.group()
def main() -> None:
    """Meaco Arete Two MCP — local Tuya (tinytuya) control."""


@main.command("serve")
@click.option("--transport", type=click.Choice(["stdio", "http"]), default=None)
def serve(transport: str | None) -> None:
    chosen = transport or os.environ.get("MCP_TRANSPORT", "http")
    if chosen == "stdio":
        from meaco_mcp.server import main_stdio

        main_stdio()
    else:
        from meaco_mcp.server import main_http

        main_http()


@main.command("scan")
def scan_cmd() -> None:
    """Run tinytuya LAN scan (discover IPs and device ids)."""
    raise SystemExit(subprocess.call([sys.executable, "-m", "tinytuya", "scan"]))


@main.command("status")
def status_cmd() -> None:
    """Print device status as JSON (no MCP server)."""
    try:
        data = MeacoController().get_status_sync()
        click.echo(json.dumps(data, indent=2))
    except Exception as exc:
        raise click.ClickException(str(exc)) from exc


if __name__ == "__main__":
    main()