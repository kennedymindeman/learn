"""learn#89: the iOS build number comes from pyproject.toml's version, and an upload must raise it."""

import runpy
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "ios" / "scripts" / "version.py"


def run(monkeypatch, capsys, version, last=None, tmp_path=None):
    """Run version.py in-process as if pyproject.toml had this version; (exit code, stdout, stderr)."""
    monkeypatch.setattr(tomllib, "loads", lambda _: {"project": {"version": version}})
    argv = [str(SCRIPT)]
    if last is not None:
        (tmp_path / "last-upload").write_text(last)
        argv.append(str(tmp_path / "last-upload"))
    monkeypatch.setattr(sys, "argv", argv)
    try:
        runpy.run_path(str(SCRIPT))
        code = 0
    except SystemExit as e:
        print(e.code, file=sys.stderr)
        code = 1
    out = capsys.readouterr()
    return code, out.out.strip(), out.err


@pytest.mark.parametrize(
    ("version", "out"),
    [("0.2.0", "0.2.0 200"), ("1.2.3", "1.2.3 10203"), ("0.99.99", "0.99.99 9999")],
)
def test_build_is_major_minor_patch(monkeypatch, capsys, version, out):
    assert run(monkeypatch, capsys, version)[:2] == (0, out)


@pytest.mark.parametrize(
    "version", ["0.2", "1.0", "banana", "0.100.0", "0.1.100", "01.2.0"]
)
def test_a_version_that_is_not_strict_major_minor_patch_fails(
    monkeypatch, capsys, version
):
    code, _, err = run(monkeypatch, capsys, version)
    assert code == 1 and "major.minor.patch" in err


def test_a_build_not_above_the_last_upload_is_refused(monkeypatch, capsys, tmp_path):
    for last in ("abc123\n200\n", "abc123\n201\n"):
        code, _, err = run(monkeypatch, capsys, "0.2.0", last, tmp_path)
        assert code == 1 and "not above the last upload's 2" in err, last
    assert run(monkeypatch, capsys, "0.2.1", "abc123\n200\n", tmp_path)[:2] == (
        0,
        "0.2.1 201",
    )


@pytest.mark.parametrize(
    "last", ["", "abc123\n", "abc123\n\n", "abc123\n2O0\n", "abc123\n-1\n"]
)
def test_a_last_upload_without_a_build_number_is_refused(
    monkeypatch, capsys, tmp_path, last
):
    code, _, err = run(monkeypatch, capsys, "0.2.0", last, tmp_path)
    assert code == 1 and "should be the last upload's build number" in err


def test_the_repo_version_derives_as_a_script(tmp_path):
    """The real script on the real pyproject.toml, with no last-upload file yet."""
    r = subprocess.run(
        [sys.executable, SCRIPT, tmp_path / "missing"],
        capture_output=True,
        text=True,
        check=False,
    )
    version, build = r.stdout.split()
    assert r.returncode == 0 and build.isdigit()
    with open(SCRIPT.parents[2] / "pyproject.toml", "rb") as f:
        assert version == tomllib.load(f)["project"]["version"]
