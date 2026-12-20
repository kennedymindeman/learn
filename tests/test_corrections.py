"""Local feedback through the same submission and polling path as both clients."""

import io
import json
import sys
import threading
from datetime import timedelta
from unittest.mock import MagicMock, Mock

import pytest
from fsrs import Rating

from learn import correction_worker, corrections, grading, session, store

QUESTION = "How does a stack remove entries?"
KEY = "It removes the last entry first."
IDEAS = ["last entry", "removed first"]
NOTE = "A stack pops the newest entry first."


def review(conn):
    cid = store.add_card(conn, QUESTION, KEY, "source", idea_units=IDEAS)
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )
    sid = session.start(conn)
    return sid, session.next_step(conn, sid)["step_id"]


@pytest.mark.parametrize(
    "answer, rating, missing",
    [("oldest", "again", IDEAS), ("close", "hard", IDEAS[:1])],
)
def test_only_note_changes(conn, fake, monkeypatch, answer, rating, missing):
    fake.probe = None
    warm, correct = Mock(), Mock(return_value=NOTE)
    monkeypatch.setattr(corrections, "warm", warm)
    monkeypatch.setattr(corrections, "correct", correct)
    sid, step = review(conn)
    warm.assert_called_once_with()
    aid = session.submit(conn, sid, step, answer)["attempt_id"]
    with pytest.raises(session.Answered):
        session.submit(conn, sid, step, answer)
    fb = session.poll_feedback(conn, aid)
    assert fb["note"] == NOTE
    assert fb["proposed"] == fb["final"] == rating
    assert fb["incomplete"] == (rating == "hard")
    assert [m["unit"] for m in fb["idea_units"] if not m["present"]] == missing
    assert session.poll_feedback(conn, aid) == fb
    assert session.set_grade(conn, aid, "good")["final"] == "good"
    row = conn.execute("SELECT * FROM attempts WHERE id = ?", (aid,)).fetchone()
    assert (row["grader_model"], row["prompt_version"]) == (
        "fake-model",
        grading.PROMPT_VERSION,
    )
    correct.assert_called_once_with(QUESTION, KEY, answer, missing)
    assert len(fake.prompts) == 1


@pytest.mark.parametrize("answer", ["right", "close", "alternate"])
def test_no_correction(conn, fake, monkeypatch, answer):
    if answer == "alternate":
        fake.other_reading = "Could refer to the base."
    correct = Mock(return_value=NOTE)
    monkeypatch.setattr(corrections, "correct", correct)
    aid = session.submit(conn, *review(conn), answer)["attempt_id"]
    fb = session.poll_feedback(conn, aid)
    assert fb["grade_status"] == "done"
    assert bool(fb["probe"]) == (answer == "close")
    assert bool(fb["other_reading"]) == (answer == "alternate")
    correct.assert_not_called()


@pytest.fixture
def process(tmp_path, monkeypatch):
    config = tmp_path / "correction-model"
    config.write_text(str(tmp_path), encoding="utf-8")
    monkeypatch.setattr(corrections, "CONFIG", config)
    monkeypatch.delenv("LEARN_CORRECTION_MODEL")
    monkeypatch.setattr(corrections, "_worker", None)
    monkeypatch.setattr(corrections, "IDLE_SECONDS", 0.3)
    proc = MagicMock()
    proc.__enter__.return_value = proc
    proc.stdin = io.StringIO()
    monkeypatch.setattr(corrections.subprocess, "Popen", Mock(return_value=proc))
    yield proc
    if worker := corrections._worker:
        worker.join(2)
        assert not worker.is_alive()
        proc.kill.assert_called()


def test_disabled_and_remote_names_never_start(process, monkeypatch):
    for setting in ("", "org/model"):
        monkeypatch.setenv("LEARN_CORRECTION_MODEL", setting)
        corrections.warm()
        assert corrections.correct(QUESTION, KEY, "A", IDEAS) is None
    corrections.subprocess.Popen.assert_not_called()


def test_startup_busy_and_timeout_leave_original_grade(
    conn, fake, process, monkeypatch
):
    start, release = threading.Event(), threading.Event()

    def read(limit):
        if process.stdout.readline.call_count == 1:
            start.wait(1)
            return '"ready"\n'
        release.wait(1)
        return json.dumps(NOTE) + "\n"

    process.stdout.readline.side_effect = read
    monkeypatch.setattr(corrections, "WAIT_SECONDS", 0.05)
    sid, step = review(conn)
    worker = corrections._worker
    assert corrections.correct(QUESTION, KEY, "cold", IDEAS) is None
    start.set()
    assert worker.ready.wait(1)
    aid = session.submit(conn, sid, step, "oldest")["attempt_id"]
    fb = session.poll_feedback(conn, aid)
    assert (fb["final"], fb["note"]) == ("again", "missing the mechanism")
    assert not worker.ready.is_set()
    corrections.warm()
    assert corrections.correct(QUESTION, KEY, "busy", IDEAS) is None
    release.set()
    assert worker.ready.wait(1)
    assert session.poll_feedback(conn, aid) == fb
    assert json.loads(process.stdin.getvalue())["answer"] == "oldest"
    corrections.subprocess.Popen.assert_called_once()
    assert session.next_step(conn, sid)["retry"]


def test_configuration_io_runs_off_the_caller_thread(process, monkeypatch):
    caller = threading.current_thread()
    reads = []
    model = corrections._model

    def record_read():
        reads.append(threading.current_thread())
        return model()

    monkeypatch.setattr(corrections, "_model", record_read)
    process.stdout = io.StringIO('"ready"\n' + json.dumps(NOTE) + "\n")
    corrections.warm()
    assert corrections._worker.ready.wait(1)
    assert corrections.correct(QUESTION, KEY, "oldest", IDEAS) == NOTE
    assert reads and caller not in reads


def test_disabled_while_warm_skips_generation(process, monkeypatch):
    process.stdout = io.StringIO('"ready"\n' + json.dumps(NOTE) + "\n")
    corrections.warm()
    assert corrections._worker.ready.wait(1)
    monkeypatch.setenv("LEARN_CORRECTION_MODEL", "")
    assert corrections.correct(QUESTION, KEY, "oldest", IDEAS) is None
    assert not process.stdin.getvalue()


def test_reuse_and_failure(process):
    process.stdout = io.StringIO(
        '"ready"\n"Use `==` to compare values."\n{"grade":"pass"}\n'
        '"<think>private</think>."\n"unfinished\n'
    )
    corrections.warm()
    worker = corrections._worker
    assert worker.ready.wait(1)
    assert corrections.correct("Q", "K", "A", ["M"]) == "Use == to compare values."
    for _ in range(3):
        assert worker.ready.wait(1)
        assert corrections.correct("Q", "K", "A", ["M"]) is None
    worker.join(1)
    assert not worker.is_alive()


def test_worker_uses_fresh_context(tmp_path, monkeypatch, capsys):
    mlx, tokenizer = Mock(), Mock()
    mlx.load.return_value = ("model", tokenizer)
    mlx.generate.return_value = NOTE
    tokenizer.apply_chat_template.return_value = [1, 2]
    monkeypatch.setitem(sys.modules, "mlx_lm", mlx)
    monkeypatch.setitem(sys.modules, "mlx_lm.sample_utils", Mock())
    monkeypatch.setattr(correction_worker.os, "environ", {})
    requests = [
        json.dumps({"question": QUESTION, "key": KEY, "answer": a, "missing": IDEAS})
        for a in ("oldest", "unsure")
    ]
    monkeypatch.setattr(sys, "stdin", io.StringIO("\n".join(requests)))
    correction_worker.main(tmp_path)
    assert list(map(json.loads, capsys.readouterr().out.splitlines())) == [
        "ready",
        NOTE,
        NOTE,
    ]
    mlx.load.assert_called_once_with(
        str(tmp_path), tokenizer_config={"trust_remote_code": False}
    )
    _, first, second = tokenizer.apply_chat_template.call_args_list
    assert "oldest" in first.args[0][0]["content"]
    (message,) = second.args[0]
    assert "oldest" not in message["content"]
    assert all(s in message["content"] for s in [QUESTION, KEY, "unsure", *IDEAS])
