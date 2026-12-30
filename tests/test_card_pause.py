"""The card pause: cards never answered in Learn stay out of reviews, untouched."""

from datetime import UTC, datetime, timedelta

import pytest
from fsrs import Rating

from learn import api, audit, books, cli, lessons, lookups, reading, session, store
from test_books import CONTENT
from test_reading import order_ok, run, section
from test_repairs import act, missed, practice  # noqa: F401  (missed: a fixture)


def due_card(conn, prompt, origin, due=None):
    cid = store.add_card(conn, prompt, "A", "test", idea_units=["u"])
    at = store.now() - timedelta(days=60)
    store.record_review(conn, cid, Rating.Good, "", at=at, origin=origin)
    if due:
        set_due(conn, due, cid)
    return cid


def set_due(conn, when, cid):
    with conn:
        conn.execute("UPDATE cards SET due = ? WHERE id = ?", (when.isoformat(), cid))


def reveal(conn, card, other):
    with conn:
        conn.execute("INSERT INTO book_card_reveals VALUES (?,?)", (card, other))


def due_ids(conn, at=None):
    return {c["id"] for c in session._due(conn, at)}


@pytest.fixture
def deck(conn):
    return {
        origin: due_card(conn, origin, origin)
        for origin in ("import", "port", "lesson", "review", "drill")
    }


def saved(conn):
    return [
        [tuple(r) for r in conn.execute(f"SELECT * FROM {table} ORDER BY id")]
        for table in ("cards", "review_logs", "attempts")
    ]


def paused_until(conn):
    return api.get_today(conn, {})[1]["cards_paused_until"]


def test_pause_and_resume_leave_every_card_as_it_was(conn, deck):
    before, today = saved(conn), store.today(conn)
    assert (session.reviews_due(conn), paused_until(conn)) == (5, None)
    store.set_card_pause(conn, today + timedelta(days=14))
    assert session.reviews_due(conn) == 3
    assert paused_until(conn) == (today + timedelta(days=14)).isoformat()
    assert {c["card_id"] for c in session.upcoming(conn, store.now(), 30)} == {
        deck[origin] for origin in ("lesson", "review", "drill")
    }
    store.set_card_pause(conn, None)
    assert (session.reviews_due(conn), paused_until(conn)) == (5, None)
    assert saved(conn) == before


def test_a_session_serves_only_answered_cards_while_paused(conn, deck, fake):
    store.set_card_pause(conn, store.today(conn))
    sid, served = session.start(conn), []
    while step := session.next_step(conn, sid):
        served.append(step["prompt"])
        session.submit(conn, sid, step["step_id"], "right")
        session.drain()
    assert sorted(served) == ["drill", "lesson", "review"]


def test_the_pause_ends_by_itself_after_its_last_day(conn, deck, monkeypatch):
    store.set_card_pause(conn, store.today(conn))
    assert session.reviews_due(conn) == 3
    tomorrow = store.now() + timedelta(days=1)
    monkeypatch.setattr(store, "now", lambda: tomorrow)
    assert (session.reviews_due(conn), paused_until(conn)) == (5, None)


def test_a_card_left_open_by_an_ended_session_is_paused_too(conn):
    due_card(conn, "ported", "port")
    sid = session.start(conn)
    assert session.next_step(conn, sid)["prompt"] == "ported"
    session.end(conn, sid)
    assert session.reviews_due(conn) == 1
    store.set_card_pause(conn, store.today(conn))
    assert session.reviews_due(conn) == 0
    session.start(conn)  # takes the open card back
    assert session.reviews_due(conn) == 0
    store.set_card_pause(conn, None)
    assert session.reviews_due(conn) == 1


def test_the_command_sets_and_ends_the_pause(conn, capsys):
    today = store.today(conn)
    cli.main(["pause-cards", today.isoformat()])
    assert paused_until(conn) == today.isoformat()
    cli.main(["pause-cards", "--off"])
    assert paused_until(conn) is None
    assert capsys.readouterr().out.splitlines() == [
        f"Cards paused through {today}.",
        "Card pause is off.",
    ]
    yesterday = (today - timedelta(days=1)).isoformat()
    for wrong in ([], [yesterday], [today.isoformat(), "--off"]):
        with pytest.raises(SystemExit):
            cli.main(["pause-cards", *wrong])
    assert paused_until(conn) is None


# Cards that come due with no review log


def joined_book(conn):
    books.import_book(conn, CONTENT)
    reading.move_bookmark(conn, conn.execute("SELECT id FROM books").fetchone()[0], 30)


def looked_up_word(conn):
    books.import_book(conn, CONTENT)
    with conn:
        lookup = conn.execute(
            "INSERT INTO lookups (book_id, section_id, word, ch, meaning, created_at)"
            " SELECT book_id, id, 'caprice', 1, 'A whim.', '' FROM book_sections"
            " WHERE idx = 0"
        ).lastrowid
    cid, _ = lookups.accept(conn, lookup)
    set_due(conn, store.now(), cid)  # a day later


def offered_card(conn):
    with conn:
        conn.execute(
            "INSERT INTO confusions (id, flag_id, step_id, mode, reply, created_at)"
            " VALUES (1, 1, 1, 'unknown', ?, '')",
            ('[{"text": "Q?", "answer": "A", "idea_units": ["a"]}]',),
        )
    lessons.add_offered(conn, 1, 0)


def audit_split(conn):
    cid = store.add_card(conn, "Two asks?", "A and B", "s", idea_units=["a", "b"])
    store.record_review(conn, cid, Rating.Good, "both")  # answered, not due yet
    half = {"prompt": "The second ask?", "answer": "B", "idea_units": ["b"]}
    audit.apply(conn, {"repairs": [{"id": cid, "action": "split", "add": [half]}]})


@pytest.mark.parametrize(
    ("make", "due"),
    [(joined_book, 81), (looked_up_word, 1), (offered_card, 1), (audit_split, 1)],
)
def test_a_card_due_without_a_log_is_paused_until_he_answers_it(conn, fake, make, due):
    make(conn)
    assert len(store.due_cards(conn)) == due
    assert not conn.execute(
        "SELECT 1 FROM review_logs l JOIN cards c ON c.id = l.card_id WHERE c.due <= ?",
        (store.now().isoformat(),),
    ).fetchone()
    store.set_card_pause(conn, store.today(conn))
    assert (due_ids(conn), session.reviews_due(conn)) == (set(), 0)
    assert session.next_step(conn, session.start(conn)) is None
    store.set_card_pause(conn, None)
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    session.submit(conn, sid, step["step_id"], "right")
    session.drain()
    session.end(conn, sid)
    session.recover(conn)
    set_due(conn, store.now(), step["card_id"])
    store.set_card_pause(conn, store.today(conn))
    assert due_ids(conn) == {step["card_id"]}


def test_a_break_runs_as_usual_but_its_recall_picks_wait(conn, fake):
    books.import_book(conn, CONTENT)
    store.set_card_pause(conn, store.today(conn))
    reading.move_bookmark(conn, conn.execute("SELECT id FROM books").fetchone()[0], 6)
    steps = run(conn, session.start(conn, section=section(conn, 0)))
    assert reading._unfinished(conn, section(conn, 0)) == 0
    assert order_ok(conn, steps)
    picks = {c["id"] for c in store.due_cards(conn)}
    assert len(picks) == 3 and picks.isdisjoint(s.get("card_id") for s in steps)
    assert (due_ids(conn), session.reviews_due(conn)) == (set(), 0)
    store.set_card_pause(conn, None)
    assert due_ids(conn) == picks


# Cards he has answered


def test_a_split_half_answered_only_as_repair_practice_is_served(conn, missed):  # noqa: F811
    sid, first, aid = missed
    proposal = act(conn, aid)
    while proposal["state"] == "question":
        proposal = practice(conn, aid, proposal)
    act(conn, aid, "save", revision=proposal["revision"])
    second = conn.execute("SELECT max(id) FROM cards").fetchone()[0]
    for half in (first, second):  # with no other cards, one in each session
        sid = session.start(conn, replaces=sid)
        step = session.next_step(conn, sid)
        assert step["card_id"] == half
        session.submit(conn, sid, step["step_id"], "right")
        session.drain()
    session.end(conn, sid)
    session.recover(conn)
    assert [
        r[0]
        for r in conn.execute(
            "SELECT origin FROM review_logs WHERE card_id = ?", (second,)
        )
    ] == ["import"]
    set_due(conn, store.now(), second)
    store.set_card_pause(conn, store.today(conn))
    assert second in due_ids(conn)


def test_an_answer_still_waiting_for_its_grade_counts(conn, monkeypatch):
    """An audit's edit retires an ungraded answer, so the card can be due before the grade."""
    monkeypatch.setattr(session, "_spawn_grade", lambda conn, aid: None)
    cid = due_card(conn, "old", "port")
    sid = session.start(conn)
    session.submit(conn, sid, session.next_step(conn, sid)["step_id"], "right")
    plan = {"repairs": [{"id": cid, "action": "edit", "set": {"prompt": "new"}}]}
    audit.apply(conn, plan)
    store.set_card_pause(conn, store.today(conn))
    step = session.next_step(conn, sid)
    assert (step["card_id"], step["prompt"]) == (cid, "new")


def test_a_paused_card_holds_back_no_answered_card(conn, fake):
    answered, other = due_card(conn, "answered", "review"), due_card(conn, "o", "port")
    reveal(conn, answered, other)
    assert reading.held_back(conn) == {answered}
    assert due_ids(conn) == {other}
    store.set_card_pause(conn, store.today(conn))
    assert reading.held_back(conn) == set()
    sid = session.start(conn)
    assert session.next_step(conn, sid)["card_id"] == answered
    session.end(conn, sid)
    store.set_card_pause(conn, None)
    session.recover(conn)
    assert due_ids(conn) == {other}


def test_an_answered_card_still_holds_back_one_that_reveals_it_while_paused(conn):
    card, other = due_card(conn, "card", "review"), due_card(conn, "other", "drill")
    reveal(conn, card, other)
    store.set_card_pause(conn, store.today(conn))
    assert due_ids(conn) == {other}


# Plans for a later date


def test_a_plan_past_the_pauses_end_brings_the_paused_cards_back(conn, monkeypatch):
    now = datetime(2026, 12, 29, 18, tzinfo=UTC)
    monkeypatch.setattr(store, "now", lambda: now)
    store.set_timezone(conn, "America/Chicago")
    store.set_card_pause(conn, store.today(conn) + timedelta(days=2))
    over = datetime(2027, 1, 1, 6, tzinfo=UTC)  # midnight in Chicago

    def day(n):
        return now + timedelta(days=n)

    today = due_card(conn, "today", "review")
    paused = due_card(conn, "paused", "port")
    paused_later = due_card(conn, "paused later", "port", day(5))
    during = due_card(conn, "during", "review", day(1))
    after = due_card(conn, "after", "review", day(4))
    reveal(conn, during, paused)  # served before the paused card is back
    reveal(conn, after, paused)  # waits for it, as outside a pause

    def plan(until):
        cards = session.upcoming(conn, until, 30)
        return [(c["card_id"], datetime.fromisoformat(c["due"])) for c in cards]

    first = [
        (today, datetime.fromisoformat(store.get_card(conn, today)["due"])),
        (during, day(1)),
    ]
    assert plan(over - timedelta(seconds=1)) == first
    assert plan(over) == [*first, (paused, over)]
    assert plan(day(7)) == [*first, (paused, over), (paused_later, day(5))]
    assert due_ids(conn, over - timedelta(seconds=1)) == {today, during}
    assert due_ids(conn, over) == {today, paused}
    assert due_ids(conn, day(7)) == {today, paused, paused_later}
    store.set_card_pause(conn, datetime.max.date())
    assert plan(day(7)) == [*first, (after, day(4))]
