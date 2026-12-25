"""One card at a time: sessions of a single review, and the reviews coming up (issue 134)."""

import json
import threading
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime, timedelta, timezone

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
    store.record_review(conn, cid, Rating.Good, "", at=at, origin="lesson")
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


def upcoming(conn, until=None, limit=30):
    until = until or store.now() + timedelta(hours=1)
    return [c["card_id"] for c in session.upcoming(conn, until, limit)]


def query(until, limit=30):
    return "/reviews/upcoming?" + urllib.parse.urlencode(
        {"until": until, "limit": limit}
    )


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
    assert broken not in upcoming(conn)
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


LATE = session.STALE_AFTER + timedelta(minutes=1)


def reclaim(conn, how):
    """Take back what idle sessions left open, as another session's start or a server's
    start does. Returns the other session, if any."""
    if how == "session":
        return session.start(conn)
    api.make_server(port=0).server_close()


@pytest.mark.parametrize("how", ["session", "server"])
@pytest.mark.parametrize("requested", [False, True])
def test_a_late_answer_gets_its_card_again_and_only_one(
    conn, fake, clock, how, requested
):
    card, second = scheduled(conn, "one"), scheduled(conn, "two")
    if requested:
        card, second = second, card
    sid = session.start(conn, single=True, card_id=card if requested else None)
    old = session.next_step(conn, sid)
    assert old["card_id"] == card
    clock[0] += LATE
    urgent = scheduled(conn, "due since, and first in order")
    with conn:  # last reviewed longest ago
        conn.execute(
            "UPDATE cards SET fsrs_card = json_set(fsrs_card, '$.last_review', ?)"
            " WHERE id = ?",
            ((NOW - timedelta(days=900)).isoformat(), urgent),
        )
    assert upcoming(conn)[0] == urgent
    reclaim(conn, how)
    with pytest.raises(LookupError):
        session.submit(conn, sid, old["step_id"], "right")
    step = session.next_step(conn, sid)
    assert step["card_id"] == card and step["step_id"] != old["step_id"]
    assert session.next_step(conn, sid)["step_id"] == step["step_id"]
    answer(conn, sid, step)
    assert session.next_step(conn, sid) is None
    assert session.next_step(conn, sid) is None


@pytest.mark.parametrize("answered", [False, True])
def test_a_late_answer_never_takes_a_card_another_session_took(
    conn, fake, clock, answered
):
    card, second = scheduled(conn, "one"), scheduled(conn, "two")
    sid = session.start(conn, single=True, card_id=card)
    old = session.next_step(conn, sid)
    clock[0] += LATE
    other = reclaim(conn, "session")
    taken = session.next_step(conn, other)
    assert taken["card_id"] == card
    if answered:
        answer(conn, other, taken)
    with pytest.raises(LookupError):
        session.submit(conn, sid, old["step_id"], "right")
    step = session.next_step(conn, sid)
    assert step["card_id"] == second
    answer(conn, sid, step)
    assert session.next_step(conn, sid) is None


@pytest.mark.parametrize("gone", ["ended", "idle"])
def test_a_late_answer_gets_its_card_back_from_a_session_left_unanswered(
    conn, fake, clock, gone
):
    card, _ = scheduled(conn, "one"), scheduled(conn, "two")
    sid = session.start(conn, single=True, card_id=card)
    old = session.next_step(conn, sid)
    clock[0] += LATE
    other = reclaim(conn, "session")
    assert served(conn, other) == card
    if gone == "ended":
        session.end(conn, other)
    else:
        clock[0] += LATE
    with pytest.raises(LookupError):
        session.submit(conn, sid, old["step_id"], "right")
    assert upcoming(conn)[0] == card
    step = session.next_step(conn, sid)
    assert step["card_id"] == card
    answer(conn, sid, step)
    assert session.next_step(conn, sid) is None


def test_a_late_answer_with_nothing_left_to_review_is_done(conn, fake, clock):
    scheduled(conn, "one")
    sid = session.start(conn, single=True)
    session.next_step(conn, sid)
    clock[0] += LATE
    other = reclaim(conn, "session")
    session.next_step(conn, other)
    assert session.next_step(conn, sid) is None


@pytest.mark.parametrize("how", ["session", "server"])
def test_an_answered_session_left_idle_is_done(conn, fake, clock, how):
    for prompt in ("one", "two"):
        scheduled(conn, prompt)
    sid = session.start(conn, single=True)
    answer(conn, sid, session.next_step(conn, sid))
    clock[0] += LATE
    reclaim(conn, how)
    assert session.next_step(conn, sid) is None


@pytest.mark.parametrize("replaced", [False, True])
def test_an_ended_or_replaced_session_stays_done(conn, fake, clock, replaced):
    scheduled(conn, "one")
    sid = session.start(conn, single=True)
    session.next_step(conn, sid)
    clock[0] += LATE
    if not replaced:
        session.end(conn, sid)
    session.start(conn, replaces=sid if replaced else None)
    assert session.next_step(conn, sid) is None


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


# The reviews coming up


def test_upcoming_lists_due_cards_in_serving_order_then_later_ones(conn, fake, clock):
    soon = scheduled(conn, "soon", due=NOW + timedelta(hours=2))
    sooner = scheduled(conn, "sooner", due=NOW + timedelta(hours=1))
    scheduled(conn, "tomorrow", due=NOW + timedelta(days=1))
    store.add_card(conn, "never learned", "A", "test")
    first, second = scheduled(conn, "one"), scheduled(conn, "two")
    until = NOW + timedelta(hours=2)  # due exactly then counts
    assert upcoming(conn, until) == [first, second, sooner, soon]
    assert upcoming(conn, until, limit=3) == [first, second, sooner]
    assert upcoming(conn, until.astimezone(timezone(timedelta(hours=-5)))) == [
        first,
        second,
        sooner,
        soon,
    ]
    sid = session.start(conn)
    for card in (first, second):
        step = session.next_step(conn, sid)
        assert step["card_id"] == card
        answer(conn, sid, step)


def test_upcoming_gives_questions_only_and_changes_nothing(call, conn):
    card = scheduled(
        conn, "Which?", kind="mc", options=["A", "B"], explanation="Because."
    )
    old = session.start(conn)
    session.next_step(conn, old)
    session.end(conn, old)  # its open card is not reclaimed by a read
    before = list(conn.iterdump())
    status, out = call("GET", query((store.now() + timedelta(hours=1)).isoformat()))
    assert status == 200
    due = store.get_card(conn, card)["due"]
    assert out == {"cards": [{"card_id": card, "prompt": "Which?", "due": due}]}
    assert datetime.fromisoformat(due).utcoffset() is not None
    assert list(conn.iterdump()) == before


def test_upcoming_leaves_out_what_a_session_would_not_serve(conn, fake, clock):
    graded, opened, revealer, other = (
        scheduled(conn, p) for p in ("graded", "opened", "revealer", "other")
    )
    with conn:
        conn.execute("INSERT INTO book_card_reveals VALUES (?,?)", (revealer, other))
    first = session.start(conn)
    answer(conn, first, session.next_step(conn, first))  # its grade isn't applied yet
    second = session.start(conn)
    assert served(conn, second) == opened
    assert upcoming(conn) == [other]
    clock[0] += session.STALE_AFTER  # a new session would take back the open card
    assert upcoming(conn) == [opened, other]
    assert graded not in upcoming(conn)


@pytest.mark.parametrize("ended", [False, True])
def test_upcoming_leaves_out_an_open_repair(conn, fake, ended):
    broken = scheduled(conn, "broken")
    sid = session.start(conn)
    aid = answer(conn, sid, session.next_step(conn, sid), "wrong")
    with conn:
        conn.execute("UPDATE attempts SET settled = 1 WHERE id = ?", (aid,))
        att = conn.execute("SELECT * FROM attempts WHERE id = ?", (aid,)).fetchone()
        session.queue_repair(conn, att, [broken])
    session.next_step(conn, sid)
    later = session.start(conn, replaces=sid)
    assert served(conn, later) == broken
    if ended:
        session.end(conn, later)
    assert upcoming(conn) == []


def test_upcoming_ignores_the_daily_cap(conn, fake, monkeypatch):
    card = scheduled(conn, "one")
    monkeypatch.setattr(session, "DAILY_REVIEW_CAP", 0)
    assert upcoming(conn, store.now() + timedelta(days=1)) == [card]


@pytest.mark.parametrize(
    "path",
    [
        "/reviews/upcoming",
        "/reviews/upcoming?limit=3",
        "/reviews/upcoming?until=2026-12-22T20:00:00Z",
        query("soon"),
        query("2026-12-22T20:00:00"),
        query("2026-12-22"),
        query("0001-01-01T00:00:00+05:00"),
        *(
            query("2026-12-22T20:00:00+00:00", limit)
            for limit in (0, 31, -1, "+3", "1.5", "true", "")
        ),
    ],
)
def test_upcoming_refuses_bad_values(call, path):
    assert call("GET", path)[0] == 400


@pytest.mark.parametrize("limit", [1, 30])
def test_upcoming_accepts_its_limits(call, limit):
    for until in ("2026-12-22T20:00:00Z", "2026-12-22T15:00:00-05:00"):
        assert call("GET", query(until, limit)) == (200, {"cards": []})
