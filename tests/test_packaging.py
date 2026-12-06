from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def test_wheel_builds(tmp_path: Path) -> None:
    wheel_dir = tmp_path / "wheels"
    wheel_dir.mkdir()
    env = {**os.environ, "PIP_NO_INDEX": "1"}
    proc = subprocess.run(
        [sys.executable, "-m", "build", "--wheel", "--no-isolation", "-o", str(wheel_dir)],
        cwd=Path(__file__).resolve().parents[1],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert list(wheel_dir.glob("meaco_mcp-*.whl")) or list(wheel_dir.glob("meaco-*.whl"))
