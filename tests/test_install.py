"""Tests for install.sh and update.sh: the Python version checks.

Every `python3*` name is replaced by a stub so that no network or real venv is needed:
the stub answers the version question, and fakes `-m venv` and `-m pip`.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

pytestmark = pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")

STUB = """#!/bin/bash
case "$*" in
  *"sys.version_info >="*) echo "$STUB_VERDICT" ;;
  *"-m venv"*)
    mkdir -p .venv/bin
    echo "home = stub" > .venv/pyvenv.cfg
    : > .venv/bin/activate
    printf '#!/bin/bash\\necho ok\\n' > .venv/bin/python
    chmod +x .venv/bin/python ;;
  *"-m pip"*) ;;
  *"sys.version_info.major"*) echo 3.12 ;;
esac
"""


def _project(tmp_path: Path) -> Path:
    """A folder with the scripts, an empty requirements file and user data."""
    proj = tmp_path / "proj"
    proj.mkdir()
    for name in ("install.sh", "update.sh", "run.sh"):
        shutil.copy(ROOT / name, proj / name)
    (proj / "requirements.txt").write_text("")
    (proj / "data").mkdir()
    (proj / "data" / "ledger.sqlite").write_text("mine")
    (proj / "raw").mkdir()
    (proj / "raw" / "statement.csv").write_text("mine")
    return proj


def _stub_bin(tmp_path: Path) -> Path:
    stub_dir = tmp_path / "bin"
    stub_dir.mkdir()
    # Every name the scripts look for, so that no real Python on the machine is found.
    for name in (
        "python3",
        "python3.13",
        "python3.12",
        "python3.11",
        "python3.10",
        "python",
    ):
        stub = stub_dir / name
        stub.write_text(STUB)
        stub.chmod(0o755)
    return stub_dir


def _old_venv(proj: Path, with_cfg: bool = True) -> None:
    (proj / ".venv" / "bin").mkdir(parents=True)
    (proj / ".venv" / "bin" / "python").write_text("#!/bin/bash\necho old\n")
    (proj / ".venv" / "bin" / "python").chmod(0o755)
    (proj / ".venv" / "bin" / "activate").write_text("")
    (proj / ".venv" / "marker").write_text("x")
    if with_cfg:
        (proj / ".venv" / "pyvenv.cfg").write_text("version = 3.9.6\n")


def _run(proj: Path, script: str, stub_dir: Path, verdict: str):
    env = {
        "PATH": f"{stub_dir}:/usr/bin:/bin",
        "STUB_VERDICT": verdict,
        "HOME": str(proj),
    }
    return subprocess.run(
        ["bash", script],
        cwd=proj,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


def _data_untouched(proj: Path) -> bool:
    return (proj / "data" / "ledger.sqlite").read_text() == "mine" and (
        proj / "raw" / "statement.csv"
    ).read_text() == "mine"


def test_old_venv_is_rebuilt_and_data_is_kept(tmp_path):
    proj = _project(tmp_path)
    _old_venv(proj)
    result = _run(proj, "install.sh", _stub_bin(tmp_path), "ok")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "rebuilding" in result.stdout
    assert not (proj / ".venv" / "marker").exists()
    assert (proj / ".venv" / "pyvenv.cfg").exists()
    assert _data_untouched(proj)


def test_a_current_venv_is_kept(tmp_path):
    proj = _project(tmp_path)
    _old_venv(proj)
    (proj / ".venv" / "bin" / "python").write_text("#!/bin/bash\necho ok\n")
    result = _run(proj, "install.sh", _stub_bin(tmp_path), "ok")
    assert result.returncode == 0, result.stdout + result.stderr
    assert (proj / ".venv" / "marker").exists()


def test_a_folder_that_is_not_a_venv_is_never_removed(tmp_path):
    proj = _project(tmp_path)
    _old_venv(proj, with_cfg=False)
    result = _run(proj, "install.sh", _stub_bin(tmp_path), "ok")
    assert result.returncode == 1
    assert "left alone" in result.stdout
    assert (proj / ".venv" / "marker").exists()
    assert _data_untouched(proj)


def test_install_stops_without_python_310(tmp_path):
    proj = _project(tmp_path)
    _old_venv(proj)
    result = _run(proj, "install.sh", _stub_bin(tmp_path), "old")
    assert result.returncode == 1
    assert "Python 3.10+ is required" in result.stdout
    assert (proj / ".venv" / "marker").exists()
    assert _data_untouched(proj)


def test_update_checks_python_before_anything_else(tmp_path):
    proj = _project(tmp_path)
    result = _run(proj, "update.sh", _stub_bin(tmp_path), "old")
    assert result.returncode == 1
    assert "Python 3.10+ is required" in result.stdout
    assert "Nothing was changed" in result.stdout
    assert not (proj / ".git").exists()
