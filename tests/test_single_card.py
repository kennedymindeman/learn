"""One card at a time: sessions of a single review (issue 134)."""

import json
import threading
import urllib.error
import urllib.request
from datetime import UTC, datetime, timedelta

import pytest
from fsrs import Rating

from learn import api, grading, lessons, session, store

NOW = datetime(2026, 12, 22, 18, tzinfo=UTC)


@pytest.fixture
def clock(monkeypatch):
    at = [NOW]
    monkeypatch.setattr(store, "now", lambda: at[0])
    return at


@pytest.fixture
def call(conn, fake):
    server = api.make_server(port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def call(method, path, body=None):
        req = urllib.request.Request(
            f"http://127.0.0.1:{server.server_port}{path}",
            method=method,
            headers={"Content-Type": "application/json"} if method == "POST" else {},
            data=None if body is None else json.dumps(body).encode(),
        )
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    yield call
    server.shutdown()
    server.server_close()


def scheduled(conn, prompt, due=None, **fields):
    """A synthetic card in reviews, due now unless `due` is given. Cards added first are
    served first: each was last reviewed longer ago."""
    n = conn.execute("SELECT count(*) FROM cards").fetchone()[0]
    cid = store.add_card(conn, prompt, "A", "test", idea_units=["u"], **fields)
    at = store.now() - timedelta(days=60 - n)
    store.record_review(conn, cid, Rating.Good, "", at=at, origin="import")
    if due is not None:
        with conn:
            conn.execute(
                "UPDATE cards SET due = ? WHERE id = ?", (due.isoformat(), cid)
            )
    return cid


def answer(conn, sid, step, given="right"):
    aid = session.submit(conn, sid, step["step_id"], given)["attempt_id"]
    session.drain()
    return aid


def served(conn, sid):
    step = session.next_step(conn, sid)
    return step and step.get("card_id")


# A single session


def test_serves_the_requested_card_again_until_answered_then_done(conn, fake):
    first, wanted, _ = (scheduled(conn, p) for p in ("one", "two", "three"))
    sid = session.start(conn, single=True, card_id=wanted)
    step = session.next_step(conn, sid)
    assert step["card_id"] == wanted
    again = session.next_step(conn, sid)
    assert (again["step_id"], again["card_id"]) == (step["step_id"], wanted)
    answer(conn, sid, step)
    assert session.next_step(conn, sid) is None
    assert session.next_step(conn, sid) is None  # the reply to done was lost
    assert served(conn, session.start(conn, single=True)) == first  # "One more"


def test_done_before_the_grade_arrives_and_the_grade_still_applies(
    conn, fake, monkeypatch
):
    gate = threading.Event()
    real = grading.grade
    monkeypatch.setattr(grading, "grade", lambda *a: gate.wait(10) and real(*a))
    card = scheduled(conn, "one")
    scheduled(conn, "two")
    sid = session.start(conn, single=True, card_id=card)
    step = session.next_step(conn, sid)
    aid = session.submit(conn, sid, step["step_id"], "right")["attempt_id"]
    assert session.next_step(conn, sid) is None
    assert session.feedback(conn, aid)["grade_status"] == "pending"
    gate.set()
    session.drain()
    assert session.feedback(conn, aid)["applied"]
    assert session.next_step(conn, sid) is None


def test_a_miss_queues_its_retry_for_a_later_session(conn, fake):
    card = scheduled(conn, "one")
    sid = session.start(conn, single=True)
    answer(conn, sid, session.next_step(conn, sid), "wrong")
    assert session.next_step(conn, sid) is None
    waiting = conn.execute(
        "SELECT card_id FROM steps WHERE retry = 1 AND served_at IS NULL"
    )
    assert [r[0] for r in waiting] == [card]
    assert session.next_step(conn, sid) is None
    assert session.next_step(conn, session.start(conn, single=True)) is None
    step = session.next_step(conn, session.start(conn))  # without `replaces`
    assert (step["card_id"], step["retry"]) == (card, True)


def test_a_failed_grade_is_asked_for_before_done(conn, fake, monkeypatch):
    def fail(*a):
        raise ValueError("no grade")

    monkeypatch.setattr(grading, "grade", fail)
    scheduled(conn, "one")
    sid = session.start(conn, single=True)
    aid = answer(conn, sid, session.next_step(conn, sid))
    with pytest.raises(session.NeedsGrade):
        session.next_step(conn, sid)
    session.set_grade(conn, aid, "good")
    assert session.next_step(conn, sid) is None


def test_an_unservable_card_falls_back_to_the_next_due_review(conn, fake):
    first = scheduled(conn, "one")
    later = scheduled(conn, "later", due=store.now() + timedelta(hours=2))
    new = store.add_card(conn, "never learned", "A", "test")
    for wanted in (later, new, 9999):
        sid = session.start(conn, single=True, card_id=wanted)
        assert served(conn, sid) == first
        session.end(conn, sid)


def test_a_card_open_in_a_live_session_falls_back(conn, fake):
    first, second = scheduled(conn, "one"), scheduled(conn, "two")
    other = session.start(conn)
    assert served(conn, other) == first
    assert served(conn, session.start(conn, single=True, card_id=first)) == second
    assert served(conn, other) == first


def test_a_card_that_reveals_a_due_one_falls_back_and_an_open_one_is_taken_back(
    conn, fake
):
    revealer, other = scheduled(conn, "revealer"), scheduled(conn, "other")
    sid = session.start(conn, single=True, card_id=revealer)
    assert served(conn, sid) == revealer
    with conn:
        conn.execute("INSERT INTO book_card_reveals VALUES (?,?)", (revealer, other))
    assert served(conn, sid) == other  # still one card: the first was never answered
    answer(conn, sid, session.next_step(conn, sid))
    assert session.next_step(conn, sid) is None


def test_nothing_due_or_the_daily_cap_reached_is_done(conn, fake, monkeypatch):
    later = scheduled(conn, "later", due=store.now() + timedelta(hours=2))
    assert served(conn, session.start(conn, single=True, card_id=later)) is None
    card = scheduled(conn, "one")
    scheduled(conn, "two")
    monkeypatch.setattr(session, "DAILY_REVIEW_CAP", 1)
    sid = session.start(conn, single=True, card_id=card)
    step = session.next_step(conn, sid)
    assert session.next_step(conn, sid)["step_id"] == step["step_id"]
    answer(conn, sid, step)
    assert session.next_step(conn, sid) is None
    assert session.next_step(conn, session.start(conn, single=True)) is None


def test_never_serves_a_waiting_lesson_step(conn, fake):
    lessons.create(conn, "monkey patching")
    assert session.next_step(conn, session.start(conn, single=True)) is None
    card = scheduled(conn, "one")
    sid = session.start(conn, single=True)
    step = session.next_step(conn, sid)
    assert step["card_id"] == card and not step["lesson"]
    answer(conn, sid, step)
    assert session.next_step(conn, sid) is None
    assert session.next_step(conn, session.start(conn))["kind"] != "question"


def test_never_serves_a_ready_repair(conn, fake):
    broken = scheduled(conn, "broken")
    rest = [scheduled(conn, str(n)) for n in range(5)]
    old = session.start(conn)
    aid = answer(conn, old, session.next_step(conn, old), "wrong")
    with conn:  # as an approved repair does
        conn.execute("UPDATE attempts SET settled = 1 WHERE id = ?", (aid,))
        att = conn.execute("SELECT * FROM attempts WHERE id = ?", (aid,)).fetchone()
        session.queue_repair(conn, att, [broken])
    for _ in range(session.RETRY_GAP):
        answer(conn, old, session.next_step(conn, old))
    session.end(conn, old)
    sid = session.start(conn, single=True, card_id=broken)
    step = session.next_step(conn, sid)
    assert step["card_id"] == rest[3] and not step["retry"]
    session.end(conn, sid)
    assert served(conn, session.start(conn)) == broken  # it was ready


@pytest.mark.parametrize("how", ["ended", "idle", "replaced"])
def test_an_unanswered_card_is_released(conn, fake, clock, monkeypatch, how):
    monkeypatch.setattr(session, "DAILY_REVIEW_CAP", 1)  # its slot comes back too
    card = scheduled(conn, "one")
    scheduled(conn, "two")
    sid = session.start(conn, single=True)
    step = session.next_step(conn, sid)
    assert step["card_id"] == card
    if how == "ended":
        session.end(conn, sid)
    elif how == "idle":
        clock[0] += session.STALE_AFTER
    new = session.start(conn, replaces=sid if how == "replaced" else None)
    assert served(conn, new) == card
    with pytest.raises(LookupError):
        session.submit(conn, sid, step["step_id"], "right")


def test_single_over_http(call, conn):
    card = scheduled(conn, "one")
    old = call("POST", "/sessions", {})[1]["session_id"]
    status, out = call(
        "POST", "/sessions", {"single": True, "card_id": card, "replaces": old}
    )
    assert status == 201
    assert set(out) == {"session_id", "review_minutes", "lesson_minutes"}
    sid = out["session_id"]
    status, step = call("POST", f"/sessions/{sid}/next")
    assert (status, step["card_id"]) == (200, card)
    body = {"step_id": step["step_id"], "answer": "right"}
    assert call("POST", f"/sessions/{sid}/attempts", body)[0] == 201
    session.drain()
    status, out = call("POST", f"/sessions/{sid}/next")
    assert (status, out["done"]) == (200, True)


@pytest.mark.parametrize(
    "bad",
    [
        {"single": 1},
        {"single": "true"},
        {"single": True, "card_id": True},
        {"single": True, "card_id": "1"},
        {"single": True, "card_id": 1.0},
        {"single": True, "card_id": 0},
        {"single": True, "card_id": 2**63},
        {"card_id": 1},
        {"single": False, "card_id": 1},
        {"single": True, "section": 1},
    ],
)
def test_a_bad_single_request_is_refused_and_ends_nothing(call, conn, bad):
    sid = session.start(conn)
    assert call("POST", "/sessions", {"replaces": sid} | bad)[0] == 400
    assert call("GET", f"/sessions/{sid}")[1]["ended"] is False
    assert conn.execute("SELECT count(*) FROM sessions").fetchone()[0] == 1


@pytest.mark.parametrize("body", [None, {}, {"single": False}, {"single": None}])
def test_other_requests_start_a_normal_session(call, conn, body):
    cards = [scheduled(conn, "one"), scheduled(conn, "two")]
    status, out = call("POST", "/sessions", body)
    assert status == 201
    sid = out["session_id"]
    for card in cards:
        step = session.next_step(conn, sid)
        assert step["card_id"] == card
        answer(conn, sid, step)
    assert session.next_step(conn, sid) is None
    assert call("GET", f"/sessions/{sid}")[1]["ended"] is False
