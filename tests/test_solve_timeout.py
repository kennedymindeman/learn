"""A model CLI that hangs must not hold up a lesson's re-solve check (#37)."""

import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

from learn import lessons, llm

REAL_ASK = llm.ask  # before conftest's isolate fixture replaces it

# Run in place of the CLI: `mode` says how it misbehaves. It hangs on its first `hangs`
# runs, then answers. "child" also leaves a process holding its output pipes; "deaf" never
# reads its prompt; "chatty" leaves a process that prints for 2 s after the reply;
# "garbled" fails after printing a byte that isn't UTF-8.
FAKE_CLI = """
import json, subprocess, sys, time
from pathlib import Path
here, mode, hangs, backend = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), sys.argv[4]
if mode != "deaf":
    sys.stdin.read()
runs = here / "runs"
n = len(runs.read_text()) if runs.exists() else 0
runs.write_text("x" * (n + 1))
if mode in ("child", "answers"):
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(25)"])
    with (here / "children").open("a") as f:
        f.write(f"{child.pid}\\n")
if n < hangs:
    time.sleep(25)
reply = json.dumps({"result": "4"})
if mode == "garbled":
    sys.stdout.buffer.write(b"\\xfc")
if mode in ("fails", "garbled"):
    sys.exit("not logged in")
print(reply if backend == "copilot" else json.dumps({"result": reply, "modelUsage": {"m": {}}}), flush=True)
if mode == "chatty":
    dots = "import os, time; end = time.time() + 2\\nwhile time.time() < end: os.write(1, b'.')"
    subprocess.Popen([sys.executable, "-c", dots])
    time.sleep(0.5)
"""


@pytest.fixture(params=["claude", "copilot"])
def cli(request, monkeypatch, tmp_path):
    """The real llm.ask, running a fake CLI under this Python; no model CLI can start."""
    script = tmp_path / "fake_cli.py"
    script.write_text(FAKE_CLI)
    real_popen = subprocess.Popen
    # Not the venv's launcher, so the process killed is the fake CLI itself.
    python = getattr(sys, "_base_executable", None) or sys.executable
    how = {"mode": "hang", "hangs": 0}

    def popen(cmd, *args, **kw):
        assert cmd[0] == request.param
        how["stdout"] = kw["stdout"]
        fake = [str(script), str(tmp_path), how["mode"], str(how["hangs"]), cmd[0]]
        return real_popen([python, *fake], *args, **kw)

    monkeypatch.setenv("LEARN_LLM", request.param)
    monkeypatch.setattr(subprocess, "Popen", popen)
    monkeypatch.setattr(llm, "ask", REAL_ASK)
    how["runs"] = lambda: len((tmp_path / "runs").read_text())
    yield how
    children = tmp_path / "children"
    for pid in children.read_text().split() if children.exists() else ():
        try:
            os.kill(int(pid), signal.SIGTERM)
        except OSError:
            pass  # it has already ended


def test_a_hung_solve_is_cut_off_before_the_general_limit(cli, monkeypatch):
    monkeypatch.setattr(llm, "TIMEOUT", 8)
    monkeypatch.setattr(lessons, "SOLVE_TIMEOUT", 2, raising=False)
    cli["hangs"] = 1
    start = time.monotonic()
    assert lessons._solved_again("What is 2 \u00d7 2?", "4") == ""
    assert time.monotonic() - start < 8
    assert cli["runs"]() == 3  # one hung, then both solves


@pytest.mark.parametrize("mode", ["hang", "child", "deaf"])
def test_a_timeout_ends_the_wait_whatever_the_cli_does(cli, monkeypatch, mode):
    """A child of the CLI can outlive it and hold its pipes, and a prompt larger than the
    pipe's buffer blocks its writer until the CLI reads it."""
    monkeypatch.setattr(llm, "TIMEOUT", 2)
    cli.update(mode=mode, hangs=1)
    start = time.monotonic()
    with pytest.raises(subprocess.TimeoutExpired):
        llm.ask("x" * 1_000_000)
    assert time.monotonic() - start < 10


def test_a_reply_is_kept_when_a_child_of_the_cli_outlives_it(cli, monkeypatch):
    monkeypatch.setattr(llm, "TIMEOUT", 8)
    cli["mode"] = "answers"
    start = time.monotonic()
    assert llm.ask("hi")[0] == {"result": "4"}
    assert time.monotonic() - start < 8


def test_a_reply_is_kept_while_a_child_of_the_cli_still_prints(cli, monkeypatch):
    if os.environ["LEARN_LLM"] == "claude":
        pytest.skip("its whole output must be JSON, so the child's own text spoils it")
    cli["mode"] = "chatty"
    assert llm.ask("hi")[0] == {"result": "4"}


def test_output_is_kept_in_a_folder_of_its_own(cli):
    """The temp folder itself can be open to other accounts on Windows."""
    llm.ask("hi")
    folder = Path(cli["stdout"].name).parent
    assert folder.parent == Path(tempfile.gettempdir())
    assert not folder.exists()  # removed with the reply in it


@pytest.mark.parametrize("mode", ["fails", "garbled"])
def test_a_failed_cli_raises_with_what_it_said(cli, mode):
    cli["mode"] = mode
    with pytest.raises(subprocess.CalledProcessError) as e:
        llm.ask("hi")
    assert e.value.returncode == 1 and "not logged in" in e.value.stderr
