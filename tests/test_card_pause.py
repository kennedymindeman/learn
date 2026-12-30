"""The card pause: cards never answered in Learn stay out of reviews, untouched."""

from datetime import timedelta

import pytest
from fsrs import Rating

from learn import api, cli, session, store


def due_card(conn, prompt, origin):
    cid = store.add_card(conn, prompt, "A", "test", idea_units=["u"])
    at = store.now() - timedelta(days=60)
    store.record_review(conn, cid, Rating.Good, "", at=at, origin=origin)
    return cid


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
