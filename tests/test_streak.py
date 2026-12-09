from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from fsrs import Rating

from learn import store, streak

def test_pause_storage_and_progress(conn):
    today = store.local_day(store.now())
    pid = streak.add_pause(conn, today + timedelta(days=3), today + timedelta(days=5))
    assert [p["id"] for p in streak.progress(conn)["pauses"]] == [pid]
    assert streak.paused_days(conn) == {today + timedelta(days=i) for i in (3, 4, 5)}
    streak.clear_pause(conn, pid)
    assert streak.progress(conn)["pauses"] == []


def test_learned_after_three_spaced_passes_and_demoted_by_lapse(conn):
    cid = store.add_card(conn, "Q", "A", "s")
    t = datetime(2026, 9, 1, 12, tzinfo=timezone.utc)
    store.record_review(conn, cid, Rating.Good, "", at=t, origin="lesson")
    for d in (2, 6, 15):
        store.record_review(conn, cid, Rating.Good, "", at=t + timedelta(days=d))
    assert [c["card_id"] for c in streak.learned_cards(conn)] == [cid]
    store.record_review(conn, cid, Rating.Again, "", at=t + timedelta(days=40))
    assert streak.learned_cards(conn) == []


def test_learned_survives_cosmetic_edits_but_not_a_reset(conn):
    cid = store.add_card(conn, "Q", "A", "s")
    t = datetime(2026, 9, 1, 12, tzinfo=timezone.utc)
    store.record_review(conn, cid, Rating.Good, "", at=t, origin="lesson")
    for d in (2, 6, 15):
        store.record_review(conn, cid, Rating.Good, "", at=t + timedelta(days=d))
    store.edit_card(conn, cid, explanation="cosmetic")  # version 2, state kept
    assert [c["card_id"] for c in streak.learned_cards(conn)] == [cid]
    store.edit_card(conn, cid, answer="B")  # version 3: a new question, state reset
    assert streak.learned_cards(conn) == []


def test_pause_rules(conn):
    today = store.local_day(store.now())
    with pytest.raises(ValueError):
        streak.add_pause(conn, today - timedelta(days=1), today + timedelta(days=2))
    started = streak.add_pause(conn, today, today + timedelta(days=2))
    with pytest.raises(LookupError) as e:
        streak.clear_pause(conn, started)
    assert not isinstance(e.value, KeyError)  # it exists; it has begun
    later = streak.add_pause(conn, today + timedelta(days=5), today + timedelta(days=6))
    streak.clear_pause(conn, later)
    with pytest.raises(KeyError):
        streak.clear_pause(conn, later)


def test_days_follow_the_client_timezone(conn):
    t = datetime(2026, 10, 14, 23, 30, tzinfo=timezone.utc)
    store.set_timezone(conn, "Pacific/Kiritimati")  # UTC+14: already the 15th
    assert store.local_day(t, conn) == date(2026, 10, 15)
    store.set_timezone(conn, "Pacific/Pago_Pago")   # UTC-11: still the 14th
    assert store.local_day(t, conn) == date(2026, 10, 14)
    with pytest.raises(ValueError):
        store.set_timezone(conn, "Not/AZone")


def test_daily_streak_uses_freezes_and_refills_them():
    d = date(2026, 11, 1)
    on = lambda *ks: {d + timedelta(days=k) for k in ks}  # noqa: E731
    assert streak.daily(set(), set(), d) == {"streak": 0, "freezes": 2}
    # Today not done yet breaks nothing; a missed day spends a freeze and adds nothing.
    assert streak.daily(on(0, 1, 3), set(), d + timedelta(days=4)) == {"streak": 3, "freezes": 1}
    # Three misses with two freezes end it; the next streak starts with both again.
    assert streak.daily(on(0, 4, 5), set(), d + timedelta(days=5)) == {"streak": 2, "freezes": 2}
    # Every 7th streak day earns one back, up to 2.
    s = streak.daily(on(0, 2, 4, *range(5, 10)), set(), d + timedelta(days=9))
    assert s == {"streak": 8, "freezes": 1}
    # A paused day can't be missed: without a review it is neither a miss nor a streak day.
    assert streak.daily(on(0, 2), on(1), d + timedelta(days=2)) == {"streak": 2, "freezes": 2}
    # A review on a paused day still counts.
    assert streak.daily(on(0, 1, 2), on(1), d + timedelta(days=2)) == {"streak": 3, "freezes": 2}


def test_today_counts_late_reviews_for_the_evening_before(conn):
    store.set_timezone(conn, "America/Chicago")
    cid = store.add_card(conn, "Q", "A", "s")
    chicago = ZoneInfo("America/Chicago")
    at = lambda day, h, m=0: datetime(2026, 11, day, h, m, tzinfo=chicago).astimezone(
        timezone.utc)  # noqa: E731
    store.record_review(conn, cid, Rating.Good, "", at=at(1, 21), origin="lesson")
    store.record_review(conn, cid, Rating.Good, "", at=at(3, 3, 59))  # counts for the 2nd
    # Nothing on the 3rd or 4th: the 3rd uses a freeze, the 4th is still today at 03:30.
    s = streak.today_status(conn, at(5, 3, 30))
    assert (s["streak"], s["freezes"], s["reviewed_today"]) == (2, 1, False)
    store.record_review(conn, cid, Rating.Good, "", at=at(5, 1))  # the 4th's review
    s = streak.today_status(conn, at(5, 3, 30))
    assert (s["streak"], s["freezes"], s["reviewed_today"]) == (3, 1, True)
    # At 04:00 the 5th begins: nothing done in it yet, and the run stands.
    s = streak.today_status(conn, at(5, 4))
    assert (s["streak"], s["freezes"], s["reviewed_today"]) == (3, 1, False)
    assert streak.today_status(conn, at(5, 4) + timedelta(days=40))["streak"] == 0
    # Imports and drills aren't his reviews of the day.
    store.record_review(conn, store.add_card(conn, "Q2", "A", "s"), Rating.Good, "",
                        at=at(5, 12), origin="import")
    assert streak.today_status(conn, at(5, 13))["reviewed_today"] is False


def test_today_ends_at_four_across_the_dst_change(conn):
    store.set_timezone(conn, "America/Chicago")
    # 2026-11-01 02:00 CDT falls back to 01:00 CST: 03:30 CST is still the 31st's night.
    assert streak.review_day(datetime(2026, 11, 1, 9, 30, tzinfo=timezone.utc), conn) == date(
        2026, 10, 31)
    assert streak.review_day(datetime(2026, 11, 1, 10, tzinfo=timezone.utc), conn) == date(
        2026, 11, 1)


