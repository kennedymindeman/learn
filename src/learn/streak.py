"""The daily review streak with freezes and planned pauses, and the cards he has learned.

A day counts with one review and ends at 04:00 local (see daily). A pause set ahead keeps
its days from counting either way.
"""

from datetime import date, datetime, timedelta

from fsrs import Rating

from learn import reading, store

LEARNED_SESSIONS = 3      # passing reviews on separate days, since the last lapse


DAY_STARTS = 4            # o'clock local: reviews past midnight count for the evening before
DAILY_FREEZES = 2         # missed days a daily streak survives; a new streak starts with both
REFILL_EVERY = 7          # streak days that earn one freeze back


def review_day(at: datetime, conn) -> date:
    """The day a review counts for: local, ending at DAY_STARTS o'clock. Shifted in wall-clock
    time, so a DST night still ends at 04:00."""
    return (at.astimezone(store._zone(conn)) - timedelta(hours=DAY_STARTS)).date()


def daily(counted: set[date], paused: set[date], today: date) -> dict:
    """The daily streak: a day with a review extends it, a missed day uses a freeze, and a
    miss with none left ends it. Today is not over yet. A paused day can't be missed, and a
    review on a paused day still counts."""
    run, freezes = 0, DAILY_FREEZES
    d = min(counted, default=today)
    while d <= today:
        if d in counted:
            run += 1
            if run % REFILL_EVERY == 0:
                freezes = min(DAILY_FREEZES, freezes + 1)
        elif d == today or d in paused or not run:
            pass
        elif freezes:
            freezes -= 1
        else:
            run, freezes = 0, DAILY_FREEZES
        d += timedelta(days=1)
    return {"streak": run, "freezes": freezes}


def today_status(conn, at: datetime | None = None) -> dict:
    """GET /today: whether today's review day has a review yet, and the daily streak. A review
    is any graded answer that moved a card's schedule, a card's first included."""
    at = at or store.now()
    days = [review_day(datetime.fromisoformat(r[0]), conn) for r in conn.execute(
        "SELECT reviewed_at FROM review_logs WHERE origin IN ('review', 'lesson')")]
    today = review_day(at, conn)
    return {"reviewed_today": today in days} | daily(set(days), paused_days(conn), today)


def paused_days(conn) -> set[date]:
    days = set()
    for row in conn.execute("SELECT start, end FROM pauses"):
        d, end = date.fromisoformat(row["start"]), date.fromisoformat(row["end"])
        while d <= end:
            days.add(d)
            d += timedelta(days=1)
    return days


def add_pause(conn, start: date, end: date) -> int:
    """Pauses are set ahead of time: they can start today but not in the past."""
    if end < start:
        raise ValueError("pause ends before it starts")
    if start < store.today(conn):
        raise ValueError("a pause can't start in the past")
    with conn:
        return conn.execute("INSERT INTO pauses (start, end) VALUES (?,?)",
                            (start.isoformat(), end.isoformat())).lastrowid


def clear_pause(conn, pause_id: int) -> None:
    """Only a pause that hasn't started can be removed; past paused days stay paused."""
    row = conn.execute("SELECT start FROM pauses WHERE id = ?", (pause_id,)).fetchone()
    if row is None:
        raise KeyError(pause_id)
    if date.fromisoformat(row["start"]) <= store.today(conn):
        raise LookupError("this pause has already started")
    with conn:
        conn.execute("DELETE FROM pauses WHERE id = ?", (pause_id,))


def learned_cards(conn) -> list[dict]:
    """Cards recalled correctly on LEARNED_SESSIONS separate days since their last lapse,
    counting only reviews since the card's content last changed."""
    days: dict[int, set] = {}
    # Reviews since the card's latest content reset; cosmetic edits don't count as one.
    for log in conn.execute("SELECT l.card_id, l.reviewed_at, l.rating FROM review_logs l"
                            " WHERE l.origin = 'review' AND l.card_version >= coalesce((SELECT"
                            " max(version) FROM card_versions v WHERE v.card_id = l.card_id"
                            " AND v.reset = 1), 1) ORDER BY l.id"):
        if log["rating"] == Rating.Again:
            days[log["card_id"]] = set()
        else:
            day = store.local_day(datetime.fromisoformat(log["reviewed_at"]), conn)
            days.setdefault(log["card_id"], set()).add(day)
    ids = [cid for cid, d in days.items() if len(d) >= LEARNED_SESSIONS]
    return [{"card_id": r["id"], "prompt": reading.shown(conn, r)["prompt"], "source": r["source"]}
            for r in conn.execute(f"SELECT * FROM cards WHERE id IN ({','.join('?' * len(ids))})"
                                  " ORDER BY id", ids)]


def progress(conn, today: date | None = None) -> dict:
    today = today or store.today(conn)
    return {
        "pauses": [dict(r) for r in conn.execute("SELECT * FROM pauses WHERE end >= ?"
                                                 " ORDER BY start", (today.isoformat(),))],
        "learned": learned_cards(conn),
    }
