"""A single optional local writer per Learn process, with no queue of pending cards."""

import json
import logging
import os
import queue
import subprocess
import threading
from concurrent.futures import Future
from pathlib import Path

CONFIG = Path.home() / ".config/learn/correction-model"
PYTHON = Path.home() / ".local/share/learn/corrections/bin/python"
WORKER = Path(__file__).with_name("correction_worker.py")
WAIT_SECONDS = 0.8
IDLE_SECONDS = 120
_log = logging.getLogger(__name__)
_lock = threading.Lock()
_worker = None


def _model():
    try:
        path = os.environ.get("LEARN_CORRECTION_MODEL")
        if path is None:
            path = CONFIG.read_text(encoding="utf-8").strip()
        model = Path(path)
        if model.is_absolute() and model.is_dir():
            return model
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        _log.warning("Cannot read correction settings (%s)", type(e).__name__)
    return None


def _exchange(proc, timeout, request=None):
    """Reap a stuck load or generation even if the grading job has moved on."""
    timer = threading.Timer(timeout, proc.kill)
    timer.start()
    try:
        if request is not None:
            proc.stdin.write(request + "\n")
            proc.stdin.flush()
        line = proc.stdout.readline(4096)
        if not line.endswith("\n"):
            raise ValueError("incomplete worker reply")
        return json.loads(line)
    finally:
        timer.cancel()


class _Worker(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.ready = threading.Event()
        self.requests = queue.Queue(maxsize=1)

    def run(self):
        # A slow configuration file or sleeping disk must not hold up a card.
        model = _model()
        if model is None:
            return
        try:
            with subprocess.Popen(
                [PYTHON, "-I", WORKER, model],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                encoding="utf-8",
            ) as proc:
                try:
                    self.serve(proc, model)
                finally:
                    self.ready.clear()
                    proc.kill()
        except (OSError, ValueError, RuntimeError) as e:
            # Never log the question or the learner's answer.
            _log.warning("Local correction unavailable (%s)", type(e).__name__)

    def serve(self, proc, model):
        if _exchange(proc, 60) != "ready":
            raise ValueError("worker failed to start")
        while True:
            self.ready.set()
            try:
                request, reply = self.requests.get(timeout=IDLE_SECONDS)
            except queue.Empty:
                return
            result = None
            try:
                if _model() != model:
                    return
                result = _exchange(proc, 5, request)
            finally:
                reply.set_result(result)


def warm():
    """Start loading in the background when a scheduled question is shown."""
    global _worker
    setting = os.environ.get("LEARN_CORRECTION_MODEL")
    if setting is not None and not Path(setting).is_absolute():
        return
    with _lock:
        if _worker and _worker.is_alive():
            return
        _worker = _Worker()
        try:
            _worker.start()
        except RuntimeError as e:
            _log.warning("Cannot start correction worker (%s)", type(e).__name__)


def correct(question, key, answer, missing) -> str | None:
    """Only the calling grade job can use this reply. A late one is discarded."""
    with _lock:
        if not _worker or not _worker.ready.is_set():
            return None
        data = {"question": question, "key": key, "answer": answer, "missing": missing}
        request = json.dumps(data)
        if len(request) > 16384:
            return None
        reply = Future()
        _worker.ready.clear()
        _worker.requests.put_nowait((request, reply))
    try:
        note = reply.result(timeout=WAIT_SECONDS)
    except TimeoutError:
        return None
    return _plain(note)


def _plain(note):
    if not isinstance(note, str) or "``" in note:
        return None
    note = note.replace("`", "").strip()
    if (
        note.isprintable()
        and 0 < len(note) <= 240
        and len(note.split()) <= 28
        and any(c.isalnum() for c in note)
        and not any(c in note for c in "<>{}[]")
        and note.endswith((".", "!", "?", '"', "”"))
    ):
        return note
    return None
