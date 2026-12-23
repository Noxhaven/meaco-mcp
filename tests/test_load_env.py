from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
LOAD_ENV_SH = REPO_ROOT / "load_env.sh"


def _run_load_env(
    dotenv_path: Path,
    keys: tuple[str, ...],
    extra_env: dict[str, str] | None = None,
) -> dict[str, str | None]:
    env = {**os.environ, **(extra_env or {})}
    for k in keys:
        if extra_env is None or k not in extra_env:
            env.pop(k, None)
    script = (
        f'set -euo pipefail; source "{LOAD_ENV_SH}"; '
        f'load_dotenv_preserve "{dotenv_path}"; '
        'python3 -c "import json, os, sys; '
        'print(json.dumps({k: os.environ.get(k) for k in sys.argv[1:]}))" '
        + " ".join(keys)
    )
    proc = subprocess.run(
        ["bash", "-c", script],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"load_env.sh failed: {proc.stderr}"
    return json.loads(proc.stdout)


def test_load_env_preserves_existing_and_skips_blank_values(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "# top-level comment\n"
        "MCP_HOST=127.0.0.1\n"
        "MCP_PORT=9001\n"
        "EMPTY_VAR=\n",
        encoding="utf-8",
    )
    result = _run_load_env(
        env_file,
        ("MCP_HOST", "MCP_PORT", "EMPTY_VAR"),
        extra_env={"MCP_PORT": "8002"},
    )
    assert result == {
        "MCP_HOST": "127.0.0.1",
        "MCP_PORT": "8002",
        "EMPTY_VAR": None,
    }


def test_load_env_ignores_indented_comments_and_invalid_identifiers(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "  # MEACO_HOST=192.0.2.50\n"
        "bad-key=1\n"
        "123INVALID=2\n"
        "=no_key\n"
        "VALID_KEY=ok\n",
        encoding="utf-8",
    )
    result = _run_load_env(env_file, ("VALID_KEY", "MEACO_HOST"))
    assert result == {"VALID_KEY": "ok", "MEACO_HOST": None}


def test_load_env_strips_crlf_line_endings(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_bytes(b"MCP_HOST=127.0.0.1\r\nMCP_PORT=8002\r\n")
    result = _run_load_env(env_file, ("MCP_HOST", "MCP_PORT"))
    assert result == {"MCP_HOST": "127.0.0.1", "MCP_PORT": "8002"}
