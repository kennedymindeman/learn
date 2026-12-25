"""The one place that talks to the model, through the `claude` or `copilot` CLI."""

import json
import os
import subprocess
import tempfile
import threading
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

TIMEOUT = 600  # seconds; a lesson written from long source pages takes a while
SEARCH_TIMEOUT = 300  # seconds, the source search
_limit = ContextVar("limit", default=None)  # set by time_limit
# No MCP servers, no user/project/local settings (so no auto mode or hooks), no
# customizations, and a permission mode that refuses anything not explicitly allowed.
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
# LEARN_LLM=copilot runs GitHub Copilot CLI instead, for machines where that is the
# model you may use. The prompt is piped on stdin, which runs it non-interactively; -s
# prints only the reply. An empty --available-tools gives the model no tools (Copilot
# CLI 1.0.122 or later; older versions read it as every tool). Your own Copilot
# instructions never load, and built-in MCP servers load only for search, which needs
# GitHub's web_search. Copilot hooks still run; this CLI has no switch to skip them.
COPILOT_ISOLATION = [
    "-s",
    "--no-ask-user",
    "--no-auto-update",
    "--no-custom-instructions",
]
COPILOT_NO_TOOLS = ["--disable-builtin-mcps", "--available-tools="]
COPILOT_SEARCH = [
    "--available-tools=web_search",
    "--allow-tool=github-mcp-server(web_search)",
]
# Copilot reads "@path" in a prompt as a file to attach, even piped and even outside
# the working directory. Prompts carry fetched pages and other text the learner doesn't
# control, so a word joiner after each "@" keeps it from naming a file.
WORD_JOINER = "⁠"
BACKENDS = ("claude", "copilot")


class Unavailable(RuntimeError):
    """The model or the transcriber failed. The message is written for him: the API sends
    it with a 502. Any detail goes in the cause, which only the server's log shows."""


@contextmanager
def time_limit(seconds: float):
    """Calls made by this thread inside the block stop after `seconds` instead of the
    general limit. Not an argument of `ask`, so whatever stands in for `ask` (the UI
    tests' server) keeps its signature."""
    token = _limit.set(seconds)
    try:
        yield
    finally:
        _limit.reset(token)


def _run(cmd: list[str], prompt: str, cwd: str, timeout: float) -> str:
    """Run `cmd` with `prompt` on stdin; return its stdout. Raises TimeoutExpired once
    `timeout` is up, whatever the CLI or its children are doing. subprocess.run can't
    promise that on Windows, where it writes the prompt before it starts the clock and,
    after killing the CLI, waits for every child holding an output pipe. So output goes to
    files, and a thread writes the prompt. The files get a folder only this account can
    open, because the temp folder itself can be shared with others on Windows."""
    data = prompt.encode("utf-8")
    with tempfile.TemporaryDirectory(
        prefix="learn-llm-out-", ignore_cleanup_errors=True
    ) as private:
        out, err = Path(private, "out"), Path(private, "err")
        with out.open("wb") as o, err.open("wb") as e:
            proc = subprocess.Popen(
                cmd, stdin=subprocess.PIPE, stdout=o, stderr=e, cwd=cwd
            )

        def feed():
            try:
                with proc.stdin as pipe:
                    pipe.write(data)
            except OSError:
                pass  # the CLI ended without reading it all; its exit code tells

        threading.Thread(target=feed, daemon=True).start()
        try:
            code = proc.wait(timeout)
        except BaseException:  # Ctrl+C too
            proc.kill()
            proc.wait()
            raise
        # Opened anew: a child still printing shares the first handles' position, so
        # rewinding those would let it write over the reply.
        stdout, stderr = out.read_bytes(), err.read_bytes()
    if code:  # before the strict decode, whose ValueError would hide the failure
        raise subprocess.CalledProcessError(
            code,
            cmd,
            stdout.decode("utf-8", "replace"),
            stderr.decode("utf-8", "replace"),
        )
    return stdout.decode("utf-8")


def ask(prompt: str, search: bool = False) -> tuple[dict, str]:
    """Run the model CLI LEARN_LLM names (`claude`, the default, or `copilot`); return the
    JSON object in its reply and the model that answered.

    With `search` the model may use web search and nothing else (finding sources);
    otherwise it has no tools at all. It never fetches pages: the app does that itself,
    with the guards in lessons.fetch_text. The prompt goes on stdin, and the process runs
    from an empty temp dir so no project instructions are picked up. Raises ValueError for
    an unknown LEARN_LLM and subprocess.TimeoutExpired.
    """
    backend = os.environ.get("LEARN_LLM", "claude")
    if backend not in BACKENDS:
        raise ValueError(
            f"LEARN_LLM must be one of {', '.join(BACKENDS)}, not {backend!r}"
        )
    copilot = backend == "copilot"
    if copilot:
        cmd = [
            "copilot",
            *COPILOT_ISOLATION,
            *(COPILOT_SEARCH if search else COPILOT_NO_TOOLS),
        ]
        prompt = prompt.replace("@", "@" + WORD_JOINER)
    else:
        tools = (
            ["--tools", "WebSearch", "--allowedTools", "WebSearch"]
            if search
            else ["--tools", ""]
        )
        cmd = ["claude", "-p", "--output-format", "json", *tools, *ISOLATION]
    # Removed when done; on Windows a process the CLI started can still hold it (#46), so a
    # failed cleanup leaves the dir in %TEMP% rather than losing the reply.
    with tempfile.TemporaryDirectory(
        prefix="learn-llm-", ignore_cleanup_errors=True
    ) as cwd:
        limit = _limit.get() or (SEARCH_TIMEOUT if search else TIMEOUT)
        stdout = _run(cmd, prompt, cwd, limit)
    if copilot:  # -s prints only the reply; the model is whatever Copilot is set to use
        # A model that copies the prompt (a quoted span, code) copies the joiner too.
        text = stdout.replace(WORD_JOINER, "")
        model = "copilot:" + os.environ.get("COPILOT_MODEL", "default")
    else:
        out = json.loads(stdout)
        text, model = out["result"], ",".join(out.get("modelUsage") or ["unknown"])
    # The model may wrap the object in prose or a code fence; take the outermost braces.
    return json.loads(text[text.index("{") : text.rindex("}") + 1]), model
