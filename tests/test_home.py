import json
from datetime import timedelta

from fsrs import Rating

from learn import api, lessons, session, store


def home(conn):
    status, page = api.home(conn, {})
    assert status == 200
    return json.loads(page.split('id="data">', 1)[1].split("</script>", 1)[0])


def test_home_estimates_only_reviews_the_next_session_can_serve(conn, monkeypatch):
    card = store.add_card(conn, "Question?", "A", "source", idea_units=["A"])
    store.record_review(
        conn,
        card,
        Rating.Good,
        "",
        at=store.now() - timedelta(days=10),
        origin="lesson",
    )
    monkeypatch.setattr(session, "question_seconds", lambda conn: 61)
    sid = session.start(conn)
    session.next_step(conn, sid)
    assert home(conn)["review_minutes"] == 0
    session.end(conn, sid)
    data = home(conn)
    assert data["reviews_due"] == 1
    assert data["review_minutes"] == 2
    assert data["lesson_opens"] is None


def test_home_distinguishes_available_and_deferred_lessons(conn, fake, monkeypatch):
    lessons.create(conn, "An example lesson")
    assert home(conn)["lesson_opens"] == "now"
    monkeypatch.setattr(session, "fits", lambda conn, count: {"fits": False})
    assert home(conn)["lesson_opens"] == "tomorrow"
    assert not conn.execute("SELECT 1 FROM sessions").fetchone()
