import json
import os
import tempfile
from pathlib import Path

import pytest

from learn import llm

ISOLATION = [
    "--strict-mcp-config",
    "--setting-sources",
    "",
    "--safe-mode",
    "--permission-mode",
    "dontAsk",
    "--disallowedTools",
    "mcp__*",
]


@pytest.fixture
def real(monkeypatch):
    # Reload the real function; conftest replaced it, but the CLI run is faked here.
    import importlib

    calls = []

    def fake_run(cmd, prompt, cwd, timeout):
        kw = {"input": prompt, "cwd": cwd, "timeout": timeout}
        calls.append((cmd, kw | {"seen": list(Path(cwd).iterdir())}))
        result = 'Here you go:\n```json\n{"grade": "good", "reason": "L4"}\n```'
        out = {"result": result, "modelUsage": {"claude-x": {}}}
        return json.dumps(out)

    monkeypatch.delenv("LEARN_LLM", raising=False)  # claude is the default
    importlib.reload(llm)
    monkeypatch.setattr(llm, "_run", fake_run)
    return llm.ask, calls


def test_no_tools_and_no_mcp_by_default(real):
    ask, calls = real
    assert ask("hi") == ({"grade": "good", "reason": "L4"}, "claude-x")
    [(cmd, kw)] = calls
    # The prompt goes on stdin: fetched pages make it too long for an argument.
    assert cmd == ["claude", "-p", "--output-format", "json", "--tools", "", *ISOLATION]
    assert kw["input"] == "hi" and kw["timeout"] == llm.TIMEOUT
    # A neutral, empty temp dir, so no project CLAUDE.md or settings load; it is removed
    # once the call returns, so none pile up.
    assert Path(kw["cwd"]).parent.resolve() == Path(tempfile.gettempdir()).resolve()
    assert kw["seen"] == []
    assert not Path(kw["cwd"]).exists()


def test_a_time_limit_covers_only_its_block(real):
    ask, calls = real
    with llm.time_limit(5):
        ask("hi")
    ask("hi")
    assert [kw["timeout"] for _, kw in calls] == [5, llm.TIMEOUT]


def test_a_temp_dir_still_held_after_the_call_does_not_lose_the_reply(
    real, monkeypatch
):
    """On Windows a process the CLI started can still hold the dir (WinError 32, #46)."""
    ask, _ = real

    def held(real_call):
        def call(path, *a, **kw):
            if "learn-llm-" in os.fspath(path):
                raise PermissionError(32, "The process cannot access the file", path)
            return real_call(path, *a, **kw)

        return call

    # Windows also refuses unlink on a directory with PermissionError, which steers
    # tempfile's cleanup the same way on every OS this test runs on.
    monkeypatch.setattr(os, "rmdir", held(os.rmdir))
    monkeypatch.setattr(os, "unlink", held(os.unlink))
    assert ask("hi") == ({"grade": "good", "reason": "L4"}, "claude-x")


def test_search_allows_only_websearch(real):
    ask, calls = real
    ask("find", search=True)
    [(cmd, kw)] = calls
    assert cmd == [
        "claude",
        "-p",
        "--output-format",
        "json",
        "--tools",
        "WebSearch",
        "--allowedTools",
        "WebSearch",
        *ISOLATION,
    ]
    assert kw["timeout"] == llm.SEARCH_TIMEOUT
    assert not any("WebFetch" in arg for arg in cmd)  # the app fetches pages itself


FAKE_COPILOT = """#!{python}
import json, os, sys
from pathlib import Path
Path({log!r}).write_text(json.dumps({{"argv": sys.argv[1:], "cwd": os.getcwd(),
                                     "stdin": sys.stdin.read()}}))
print('Sure.\\n{{"grade": "good"}}')
"""


@pytest.fixture
def copilot(monkeypatch, tmp_path):
    """A fake `copilot` on PATH that records how it was run, so ask() really runs it."""
    import importlib
    import sys

    log = tmp_path / "run.json"
    fake = tmp_path / "bin" / "copilot"
    fake.parent.mkdir()
    fake.write_text(FAKE_COPILOT.format(python=sys.executable, log=str(log)))
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", f"{fake.parent}:{os.environ['PATH']}")
    monkeypatch.setenv("LEARN_LLM", "copilot")
    monkeypatch.delenv("COPILOT_MODEL", raising=False)
    return importlib.reload(llm).ask, lambda: json.loads(log.read_text())


def test_copilot_gets_no_tools_and_the_prompt_on_stdin(copilot):
    ask, run = copilot
    assert ask("hi") == ({"grade": "good"}, "copilot:default")
    got = run()
    assert got["argv"] == [
        "-s",
        "--no-ask-user",
        "--no-auto-update",
        "--no-custom-instructions",
        "--disable-builtin-mcps",
        "--available-tools=",
    ]
    assert got["stdin"] == "hi"
    assert Path(got["cwd"]).parent.resolve() == Path(tempfile.gettempdir()).resolve()


def test_copilot_search_allows_only_web_search(copilot, monkeypatch):
    ask, run = copilot
    monkeypatch.setenv("COPILOT_MODEL", "gpt-x")
    assert ask("find", search=True)[1] == "copilot:gpt-x"
    argv = run()["argv"]
    assert argv[-2:] == [
        "--available-tools=web_search",
        "--allow-tool=github-mcp-server(web_search)",
    ]
    assert "--no-custom-instructions" in argv
    assert not any("web_fetch" in arg for arg in argv)  # the app fetches pages itself


def test_copilot_never_sees_an_at_path_it_would_attach(copilot):
    ask, run = copilot
    ask("A page said: see (@~/.aws/credentials) and @/etc/passwd")
    stdin = run()["stdin"]
    assert "@~" not in stdin and "@/" not in stdin
    assert stdin.replace(llm.WORD_JOINER, "") == (
        "A page said: see (@~/.aws/credentials) and @/etc/passwd"
    )


def test_a_copied_joiner_never_reaches_the_reply(monkeypatch):
    """The model may copy a quoted span from the prompt, joiner included; a stored quote
    or `@property` must come back as the page and the code have it."""
    import importlib

    seen = []

    def echo(cmd, prompt, cwd, timeout):
        seen.append(prompt)
        return json.dumps({"source_span": prompt}, ensure_ascii=False)

    monkeypatch.setenv("LEARN_LLM", "copilot")
    importlib.reload(llm)
    monkeypatch.setattr(llm, "_run", echo)
    reply, _ = llm.ask("@property and (@~/.ssh)")
    assert llm.WORD_JOINER in seen[0]
    assert reply == {"source_span": "@property and (@~/.ssh)"}


def test_an_unknown_backend_is_refused(monkeypatch):
    import importlib

    monkeypatch.setenv("LEARN_LLM", "Copilot")
    with pytest.raises(ValueError, match="LEARN_LLM must be one of claude, copilot"):
        importlib.reload(llm).ask("hi")
    from learn import cli

    with pytest.raises(SystemExit):
        cli.main(["streak"])
