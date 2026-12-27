import runpy
from datetime import timedelta
from pathlib import Path

from fsrs import Rating

from learn import lessons, session, store

REPORT = Path(__file__).parents[1] / "scripts" / "tutor_recall.py"


def submit(conn, sid, step, answer, hints=0):
    client = {"device": "web", "hints": hints}
    aid = session.submit(conn, sid, step["step_id"], answer, client)["attempt_id"]
    session.drain()
    session.set_grade(conn, aid, None, {"revealed_at": 42})
    return aid


def review_pairs(conn, fake, monkeypatch):
    fake.probe = None
    for i in range(3):
        cid = store.add_card(conn, f"Question {i}", "answer", "test", idea_units=["u"])
        store.record_review(
            conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10)
        )

    sid = session.start(conn)
    first = {}
    for i in range(3):
        step = session.next_step(conn, sid)
        aid = submit(conn, sid, step, "wrong")
        first[step["card_id"]] = aid
        with conn:
            conn.execute(
                "UPDATE attempts SET tutor_question = 'Why?' WHERE id = ?", (aid,)
            )
        if i == 0:
            for _ in range(2):
                lessons.confused(conn, step["step_id"], question="My private reply")
    while step := session.next_step(conn, sid):
        submit(conn, sid, step, "right")  # same-session retries

    later = store.now() + timedelta(days=10)
    monkeypatch.setattr(store, "now", lambda: later)
    sid = session.start(conn)
    _, without, hinted = first
    for _ in range(3):
        step = session.next_step(conn, sid)
        cid = step["card_id"]
        submit(
            conn,
            sid,
            step,
            "wrong" if cid == without else "right",
            hints=int(cid == hinted),
        )
    session.next_step(conn, sid)
    return first[without]


def test_later_recall(conn, fake, monkeypatch, capsys):
    no_request = review_pairs(conn, fake, monkeypatch)

    runpy.run_path(str(REPORT), run_name="__main__")
    output = capsys.readouterr().out
    assert "Tutor replied   1 correct out of 1" in output
    assert "No tutor request   0 correct out of 1" in output
    assert "private" not in output

    with conn:
        conn.execute("UPDATE confusions SET reply = NULL")
        conn.execute("UPDATE attempts SET card_version = 2 WHERE id = ?", (no_request,))
    runpy.run_path(str(REPORT), run_name="__main__")
    assert capsys.readouterr().out.count("0 correct out of 0") == 2


def test_first_scheduled_answer_only(conn, fake, monkeypatch, capsys):
    review_pairs(conn, fake, monkeypatch)
    with conn:
        conn.execute("UPDATE attempts SET received_at = ?", (store.now().isoformat(),))
    later = store.now() + timedelta(days=365)
    monkeypatch.setattr(store, "now", lambda: later)
    sid = session.start(conn)
    while step := session.next_step(conn, sid):
        submit(conn, sid, step, "right")
    runpy.run_path(str(REPORT), run_name="__main__")
    assert capsys.readouterr().out.count("0 correct out of 0") == 2
