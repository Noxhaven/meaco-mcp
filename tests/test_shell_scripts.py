from __future__ import annotations

import shutil
import stat
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def _all_shell_scripts() -> list[Path]:
    return sorted(
        p
        for p in REPO_ROOT.rglob("*.sh")
        if ".venv" not in p.parts and ".git" not in p.parts
    )


def test_shebang_shell_scripts_are_executable() -> None:
    scripts = _all_shell_scripts()
    assert scripts, "expected shell scripts in repository"
    for path in scripts:
        first_line = path.read_text(encoding="utf-8").splitlines()[0]
        if first_line.startswith("#!"):
            mode = path.stat().st_mode
            assert mode & stat.S_IXUSR, (
                f"{path.relative_to(REPO_ROOT)} has a shebang ({first_line}) "
                "but is missing executable permission (+x)"
            )


def test_shell_scripts_pass_bash_syntax_check() -> None:
    for path in _all_shell_scripts():
        proc = subprocess.run(
            ["bash", "-n", str(path)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, f"{path}: {proc.stderr}"


def test_shell_scripts_pass_shellcheck_when_available() -> None:
    shellcheck = shutil.which("shellcheck")
    if not shellcheck:
        return
    scripts = [str(p) for p in _all_shell_scripts()]
    proc = subprocess.run(
        [shellcheck, "-s", "bash", *scripts],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_mac_setup_does_not_silently_skip_local_network_app() -> None:
    text = (REPO_ROOT / "mac-setup.sh").read_text(encoding="utf-8")
    assert '[[ -x "${ROOT}/macos/install-local-network-app.sh" ]]' not in text
    assert 'bash "${ROOT}/macos/install-local-network-app.sh"' in text
