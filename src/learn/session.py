"""Open-ended sessions: due reviews first, then lesson cards, until the learner stops.
A card missed in a session comes back in it after RETRY_GAP others, ahead of due reviews.

Answers are graded in the background. A grade takes effect once he has moved on to the
next card and the grade exists, whichever comes last; an override replaces it, even later.
The CLI and the HTTP API both drive sessions through these functions.
"""

import json
import math
import statistics
import threading
from datetime import UTC, date, datetime, time, timedelta
from itertools import pairwise

from fsrs import Card, Rating, Scheduler

from learn import corrections, grading, jev, lessons, reading, store, streak, taps

DAILY_REVIEW_CAP = 100  # reviews served per local day
BUDGET_START = 15  # minutes a day of forecast reviews a new lesson or break must fit
BUDGET_MIN, BUDGET_MAX = 5, 60
BUDGET_LOWER = 0.8  # after a day that ends with reviews left undone
BUDGET_RAISE_AFTER = 7  # days running with due reviews all done, then one minute more
FORECAST_WEEKS = 4
RETRY_GAP = 3  # other cards between a miss and its retry, or a card shown and asked
EXPLAIN_SECONDS = 20  # reading time per explanation card
SHOWN_AGAIN = timedelta(seconds=1)  # a next call this soon repeats a shown card
QUESTION_SECONDS = 45  # per question until attempts are timed
STALE_AFTER = timedelta(minutes=30)  # an idle session's open cards can be reclaimed
MAX_GRADE_TRIES = 3  # then the attempt waits for a manual grade
FEEDBACK_WAIT_SECONDS = 4  # one GET can catch a grade or follow-up
EASY_START_SECONDS = 3  # from seeing the question to beginning an answer
EASY_FINISH_SECONDS = 15  # from seeing it to finishing, before speech transcription

GRADES = {r.name.lower(): r for r in Rating}
SIGNALS = (
    "rendered_at",
    "first_input_at",
    "submitted_at",
    "revealed_at",
    "graded_at",
    "input_mode",
    "device",
    "edits",
    "hints",
    "confidence",
)

_jobs: list[threading.Thread] = []
_writers: list[threading.Thread] = []  # writing options for a tap (taps.write)
# A review step shown and taken back unanswered, or a retry an override dropped: in no
# session, never served again, its id kept so it is never handed to another card while a
# client may still hold it. Takes the time as its parameter.
TAKEN_BACK = "session_id = NULL, served_at = NULL, done_at = ?"


def _check_client(client):
    """Client signals: an object of scalar values, plus an `events` list."""
    if client is None:
        return {}
    if not isinstance(client, dict):
        raise ValueError("client must be an object")
    for k, v in client.items():
        if k == "events":
            if not isinstance(v, list):
                raise ValueError("client.events must be a list")
        elif v is not None and not isinstance(v, (str, int, float, bool)):
            raise ValueError(f"client.{k} must be a string, number or boolean")
    return client


# Applying, undoing and overriding a grade run one at a time: the background grader and
# a request can otherwise both act on one attempt. (store's helpers commit as they go,
# so a single SQLite transaction can't span them.)
_lock = threading.RLock()
# A poll needn't wait on an unrelated session write. Take this after _lock when using both.
_feedback_changed = threading.Condition()


def drain(options=False):
    """Wait for background grading to finish (CLI and tests). With `options`, also for the
    options still being written (tests only): a card can do without them."""
    while _jobs:
        _jobs.pop().join()
    while options and _writers:
        _writers.pop().join()


_inflight: set[int] = set()  # attempts this process is grading right now


class Answered(LookupError):
    """The question already has an answer, say one resent after a lost response; the API
    answers 409 naming the attempt, so the client can show its feedback."""

    def __init__(self, attempt_id):
        super().__init__("this question already has an answer")
        self.attempt_id = attempt_id


class NeedsGrade(LookupError):
    """Grading failed; he must grade this attempt before moving on (the API answers 409)."""

    def __init__(self, attempt_id):
        super().__init__(f"attempt {attempt_id} needs a grade before moving on")
        self.attempt_id = attempt_id


def recover(conn, stale_after: timedelta = STALE_AFTER) -> None:
    """Pick up what sessions left behind, so stopping anywhere loses nothing.

    Only sessions that ended, or sat idle longer than `stale_after`, are reclaimed: an
    answered card he never moved on from counts as moved on, and a card shown but never
    answered goes back in the queue (a due review is simply picked again). A live session
    on another device keeps what it shows. Grades lost with their thread, or that failed,
    are redone up to MAX_GRADE_TRIES times. Then every grade that can apply, applies.
    """
    lessons.fail_unfinished(conn, lessons.GENERATION_LIMIT)
    now = store.now().isoformat()
    cutoff = (store.now() - stale_after).isoformat()
    idle = (
        "SELECT id FROM sessions WHERE ended_at IS NOT NULL"
        " OR coalesce(last_seen_at, created_at) <= ?"
    )
    with conn:
        conn.execute(
            f"UPDATE steps SET done_at = ? WHERE done_at IS NULL AND id IN (SELECT"
            f" step_id FROM attempts WHERE moved_on_at IS NULL AND session_id IN"
            f" ({idle}))",
            (now, cutoff),
        )
        conn.execute(
            f"UPDATE attempts SET moved_on_at = ? WHERE moved_on_at IS NULL"
            f" AND session_id IN ({idle})",
            (now, cutoff),
        )
        open_steps = (
            "served_at IS NOT NULL AND done_at IS NULL AND id NOT IN"
            f" (SELECT step_id FROM attempts) AND session_id IN ({idle})"
        )
        conn.execute(
            f"UPDATE steps SET {TAKEN_BACK} WHERE {open_steps} AND lesson_id IS NULL"
            " AND retry = 0",
            (now, cutoff),
        )
        conn.execute(
            f"UPDATE steps SET served_at = NULL, session_id = CASE WHEN retry = 1"
            f" THEN session_id END WHERE {open_steps}",
            (cutoff,),
        )
    for (aid,) in conn.execute(
        "SELECT id FROM attempts WHERE grade_tries < ? AND (grade_status = 'pending'"
        " OR grade_status = 'failed' AND final IS NULL)",
        (MAX_GRADE_TRIES,),
    ).fetchall():
        _spawn_grade(conn, aid)
    for (aid,) in conn.execute(
        "SELECT id FROM attempts WHERE probe_answer IS NOT NULL"
        " AND probe_result IS NULL"
    ).fetchall():  # a check lost
        _spawn_probe(conn, aid)
    # Out of tries and not being graded here: hand it to him rather than hide the card.
    with _lock, conn:
        for (aid,) in conn.execute(
            "SELECT id FROM attempts WHERE grade_status = 'pending'"
            " AND grade_tries >= ?",
            (MAX_GRADE_TRIES,),
        ).fetchall():
            if aid not in _inflight:
                conn.execute(
                    "UPDATE attempts SET grade_status = 'failed', reason ="
                    " '(grading was interrupted)' WHERE id = ?",
                    (aid,),
                )
    for (aid,) in conn.execute("SELECT id FROM attempts WHERE settled = 0").fetchall():
        _try_settle(conn, aid)


def start(
    conn,
    replaces: int | None = None,
    section: int | None = None,
    single: bool = False,
    card_id: int | None = None,
) -> int:
    """A new session. `replaces` ends that earlier session (same device), so whatever it
    left is reclaimed now rather than after STALE_AFTER. With `section`, the session is
    that book section's break and serves nothing else (reading.pick). With `single`, it
    serves one review, `card_id` if it can be served, and nothing else (_pick_single)."""
    if single and section is not None:
        raise ValueError("a single session can't be a section's break")
    if card_id is not None and not single:
        raise ValueError("card_id needs single")
    if section is not None:
        reading.check_section(conn, section)
    if replaces is not None:
        end(conn, replaces)
    recover(conn)
    now = store.now().isoformat()
    with conn:
        sid = conn.execute(
            "INSERT INTO sessions (created_at, last_seen_at) VALUES (?,?)", (now, now)
        ).lastrowid
        if section is not None:
            conn.execute("INSERT INTO book_sessions VALUES (?,?)", (sid, section))
        if single:
            conn.execute("INSERT INTO single_sessions VALUES (?,?)", (sid, card_id))
        return sid


def end(conn, sid: int) -> None:
    with conn:
        if not conn.execute(
            "UPDATE sessions SET ended_at = coalesce(ended_at, ?) WHERE id = ?",
            (store.now().isoformat(), sid),
        ).rowcount:
            raise KeyError(sid)


def _touch(conn, sid):
    with conn:
        if not conn.execute(
            "UPDATE sessions SET last_seen_at = ? WHERE id = ?",
            (store.now().isoformat(), sid),
        ).rowcount:
            raise KeyError(sid)


def needs_grade(conn) -> list[dict]:
    """Attempts grading gave up on, waiting for him to grade them."""
    out = []
    for r in conn.execute(
        "SELECT id, card_id, step_id, answer, reason FROM attempts WHERE grade_status"
        " = 'failed' AND final IS NULL ORDER BY id"
    ).fetchall():
        c = taps.asked(conn, r["card_id"], _step(conn, r["step_id"]))
        out.append(
            {
                "attempt_id": r["id"],
                "prompt": c["prompt"],
                "answer": r["answer"],
                "reference": c["answer"],
                "explanation": c["explanation"],
                "note": r["reason"],
            }
        )
    return out


def _step(conn, step_id):
    return conn.execute("SELECT * FROM steps WHERE id = ?", (step_id,)).fetchone()


def question_seconds(conn) -> float:
    """Median client-timed question duration (render to grade, else to submit). Not of a
    free-recall card's tap: its later reviews take longer."""
    times = [
        r[0]
        for r in conn.execute(
            "SELECT coalesce(graded_at, submitted_at) - rendered_at FROM attempts"
            " WHERE typeof(rendered_at) IN ('integer', 'real')"
            " AND typeof(coalesce(graded_at, submitted_at)) IN ('integer', 'real')"
            " AND NOT EXISTS (SELECT 1 FROM steps s WHERE s.id = step_id"
            " AND s.tap IS NOT NULL)"
        )
        if r[0] is not None and r[0] > 0
    ]
    return statistics.median(times) if times else QUESTION_SECONDS


def _reviews_served_today(conn) -> int:
    return conn.execute(
        "SELECT count(*) FROM steps WHERE lesson_id IS NULL AND retry = 0"
        f" AND kind = 'question' AND served_at >= ? AND {reading.NOT_BOOK}",
        (store.midnight(conn),),
    ).fetchone()[0]


def _due(conn, at: datetime | None = None, *, restarting=False) -> list:
    """Due cards not already shown in a session nor waiting on a grade to take effect, nor
    queued for repair practice or revealing a card that must be answered first. With `at`,
    the cards due by then, held back or not as of now. With `restarting`, a card shown in
    a session that ended or went idle counts as recover() will leave it."""
    shown, params = "", ()
    if restarting:  # an answer not yet applied, or a repair, still holds its card
        shown = (
            " AND (repair_after IS NOT NULL OR session_id NOT IN (SELECT id FROM"
            " sessions WHERE ended_at IS NOT NULL OR"
            " coalesce(last_seen_at, created_at) <= ?))"
        )
        params = (_cutoff(),)
    busy = {
        r[0]
        for r in conn.execute(
            "SELECT card_id FROM attempts WHERE settled = 0 UNION SELECT card_id FROM steps"
            f" WHERE served_at IS NOT NULL AND done_at IS NULL AND card_id IS NOT NULL{shown}"
            " UNION SELECT card_id FROM steps WHERE repair_after IS NOT NULL"
            " AND retry = 1 AND served_at IS NULL",
            params,
        )
    }
    busy |= reading.held_back(conn)
    return [c for c in store.due_cards(conn, at) if c["id"] not in busy]


def _due_in(conn, sid) -> list:
    """Due cards session `sid` may ask: none by recall that it left as a tap."""
    unsent = taps.unsent(conn, sid)
    return [
        c
        for c in _due(conn)
        if c["id"] not in unsent or taps.first_question(conn, sid, c["id"])
    ]


def _in_turn(conn, due) -> tuple[list, list, list]:
    """Due cards split by how a session serves them, each part in the order given: ones to
    ask (first those shown RETRY_GAP cards ago or more, then those he has answered before),
    never-answered ones to show, and ones shown too recently to ask yet."""
    unanswered = store.never_answered(conn)
    shown = {
        s["card_id"]: s
        for s in conn.execute(
            "SELECT * FROM steps WHERE kind = 'explain' AND lesson_id IS NULL"
        )
    }
    ready, answered, new, waiting = [], [], [], []
    for card in due:
        if card["id"] not in unanswered:
            answered.append(card)
        elif (step := shown.get(card["id"])) is None:
            new.append(card)
        else:
            since = conn.execute(
                "SELECT 1 FROM steps WHERE (served_at, id) > (?, ?) LIMIT ?",
                (step["served_at"], step["id"], RETRY_GAP),
            ).fetchall()
            (ready if len(since) == RETRY_GAP else waiting).append(card)
    return ready + answered, new, waiting


def _askable(conn, due) -> list:
    """The due cards a single session may ask: none that he has yet to be shown."""
    ask, _, waiting = _in_turn(conn, due)
    return ask + waiting


def upcoming(conn, until: datetime, limit: int) -> list[dict]:
    """Up to `limit` reviews a new single session could serve by `until`: the ones due now,
    in serving order, then the rest as they come due. Changes nothing, and gives the question
    alone. Today's review cap doesn't count: `until` may be another day."""
    now = _askable(conn, _due(conn, restarting=True))
    seen = {c["id"] for c in now}
    later = [
        c
        for c in _askable(conn, _due(conn, until.astimezone(UTC), restarting=True))
        if c["id"] not in seen
    ]
    later.sort(key=lambda c: (c["due"], c["id"]))
    return [
        {
            "card_id": c["id"],
            "prompt": reading.shown(conn, c)["prompt"],
            "due": c["due"],
        }
        for c in (now + later)[:limit]
    ]


def _reviews_on_restart(conn) -> tuple[int, int, int]:
    """Preview what recover() will return to the queue without changing any session."""
    unanswered = slots = retries = 0
    midnight = store.midnight(conn)
    for row in conn.execute(
        "SELECT s.served_at, s.retry, a.id AS attempt_id, a.final, a.settled"
        " FROM steps s LEFT JOIN attempts a ON a.step_id = s.id"
        " WHERE s.served_at IS NOT NULL AND s.done_at IS NULL"
        " AND s.lesson_id IS NULL AND s.item_id IS NULL AND s.card_id IS NOT NULL"
        " AND s.session_id NOT IN (SELECT session_id FROM book_sessions)"
        " AND s.session_id IN (SELECT id FROM sessions WHERE ended_at IS NOT NULL"
        " OR coalesce(last_seen_at, created_at) <= ?)",
        (_cutoff(),),
    ):
        if row["attempt_id"] is not None:
            if row["final"] == Rating.Again and not row["settled"]:
                retries += 1
        elif row["retry"]:
            retries += 1
        else:
            unanswered += 1
            if row["served_at"] >= midnight:
                slots += 1
    return unanswered, slots, retries


def _workload(conn, *, restarting=False) -> tuple[int, int]:
    """Review questions due within today's cap and unfinished lesson retries."""
    due = len(_due(conn))
    slots = DAILY_REVIEW_CAP - _reviews_served_today(conn)
    retries = 0
    if restarting:
        unanswered, released, retries = _reviews_on_restart(conn)
        due += unanswered
        slots += released
    reviews = min(due, max(0, slots)) + retries
    # Include retries queued after their session ended. Lesson retries have an item.
    lesson_retries, review_retries = conn.execute(
        "SELECT count(item_id), count(*) - count(item_id) FROM steps WHERE retry = 1"
        f" AND served_at IS NULL AND {_OPEN_RETRY}",
        (_cutoff(),),
    ).fetchone()
    return reviews + review_retries, lesson_retries


def reviews_due(conn) -> int:
    """Reviews within today's cap plus retries, which don't use the cap."""
    reviews, _ = _workload(conn, restarting=True)
    return reviews


def estimate(conn) -> dict:
    """Minutes of due reviews (within today's cap) and of unfinished lessons. Never counts."""
    q = question_seconds(conn)
    reviews, lesson_retries = _workload(conn)
    lesson = sum(
        q if r[0] == "question" else EXPLAIN_SECONDS
        for r in conn.execute(
            "SELECT kind FROM steps WHERE lesson_id IS NOT NULL AND served_at IS NULL"
        )
    )
    lesson += lesson_retries * q
    return {
        "review_minutes": math.ceil(reviews * q / 60),
        "lesson_minutes": math.ceil(lesson / 60),
    }


# A retry outside section breaks, or a break's once that break has ended or gone idle, so a
# card missed there is never stranded. Not one of a card a book import removed (unlinked
# and out of reviews): it waits in case the question is put back. Takes the idle cutoff as
# its parameter.
_OPEN_RETRY = (
    f"({reading.NOT_BOOK} OR session_id IN (SELECT id FROM sessions WHERE"
    " ended_at IS NOT NULL OR coalesce(last_seen_at, created_at) <= ?))"
    " AND card_id NOT IN (SELECT card_id FROM book_card_state WHERE removed_at"
    " IS NOT NULL)"
)


def _cutoff() -> str:
    return (store.now() - STALE_AFTER).isoformat()


def _serial(conn, sid) -> int:
    return conn.execute(
        "SELECT count(*) FROM steps WHERE session_id = ? AND served_at IS NOT NULL",
        (sid,),
    ).fetchone()[0]


def _place(conn, step) -> int:
    """What _serial was once `step` was served."""
    return conn.execute(
        "SELECT count(*) FROM steps WHERE session_id = ? AND (served_at, id) <= (?, ?)",
        (step["session_id"], step["served_at"], step["id"]),
    ).fetchone()[0]


def _back_at(conn, sid) -> str:
    """When he last came back to the session after it sat idle, "" if it never did. Read
    from what it served and he answered: last_seen_at already holds the current call."""
    times = [
        r[0]
        for r in conn.execute(
            "SELECT served_at FROM steps WHERE session_id = ? AND served_at IS NOT NULL"
            " UNION SELECT received_at FROM attempts WHERE session_id = ? ORDER BY 1",
            (sid, sid),
        )
    ]
    back = ""
    for before, after in pairwise([*times, store.now().isoformat()]):
        gap = datetime.fromisoformat(after) - datetime.fromisoformat(before)
        if gap >= STALE_AFTER:
            back = after
    return back


# Like store.scheduler, without fuzzing, so a forecast is the same each time it is asked.
_forecaster = Scheduler(
    desired_retention=store.scheduler.desired_retention,
    learning_steps=(),
    relearning_steps=(),
    enable_fuzzing=False,
)
# A review_card call takes about a millisecond, and the gate is asked on every pick: one
# card's forecast reviews, by its FSRS state and tomorrow's date (intervals are whole days,
# so the time of day doesn't move them), and a database's budget, by day.
_walks: dict = {}
_budgets: dict = {}


def _day_start(conn, day: date) -> str:
    """streak.DAY_STARTS o'clock local starting `day`'s review day, as a UTC ISO string
    comparable with stored times."""
    zone = store._zone(conn)
    start = (
        datetime.combine(day, time(streak.DAY_STARTS), zone)
        if zone
        else datetime.combine(day, time(streak.DAY_STARTS)).astimezone()
    )
    return start.astimezone(UTC).isoformat()


def forecast(conn, new_cards: int = 0) -> dict:
    """Daily review time over the next FORECAST_WEEKS weeks from tomorrow, in the busiest
    week, if `new_cards` more graduate now. FSRS schedules each scheduled card forward,
    every review rated Good; today's due cards are taken as done today. Minutes round up;
    the other fields are the working behind them, never a count (api's no_counts)."""
    now, zone = store.now(), store._zone(conn)
    tomorrow = store.today(conn) + timedelta(days=1)
    counts = [0] * (7 * FORECAST_WEEKS)

    def walk(state):  # the day indexes of one card's reviews; state None: a new card
        key = (state, tomorrow, str(zone))
        if key not in _walks:
            if len(_walks) > 100_000:
                _walks.clear()
            card = (
                Card.from_json(state)
                if state
                else _forecaster.review_card(Card(due=now), Rating.Good, now)[0]
            )
            days = []
            while (
                day := (
                    (t := max(card.due, now)).astimezone(zone).date() - tomorrow
                ).days
            ) < len(counts):
                days += [day] if day >= 0 else []
                card, _ = _forecaster.review_card(card, Rating.Good, t)
            _walks[key] = days
        return _walks[key]

    for row in conn.execute("SELECT fsrs_card FROM cards WHERE due IS NOT NULL"):
        for day in walk(row[0]):
            counts[day] += 1
    for day in walk(None) if new_cards else ():
        counts[day] += new_cards
    week = max(range(FORECAST_WEEKS), key=lambda w: sum(counts[7 * w : 7 * w + 7]))
    reviews = sum(counts[7 * week : 7 * week + 7])
    q = question_seconds(conn)
    return {
        "minutes": math.ceil(reviews * q / (7 * 60)),
        "seconds_per_review": round(q),
        "week_from": (tomorrow + timedelta(days=7 * week)).isoformat(),
        "exact": reviews * q / (7 * 60),
    }


def budget(conn) -> dict:
    """Today's review-time budget in minutes, and why it last changed: BUDGET_START, then
    every day since settings.budget_start replayed. A day that ends with a card still
    unanswered that was already due at the day's last answer (or, with no answer that day,
    before the day ended) lowers it; a day with cards due and all answered counts toward a
    raise; a day with none due, or paused (streak.paused_days), changes nothing. Kept until
    the day, the review logs, or the attempts change."""
    start = date.fromisoformat(
        conn.execute(
            "SELECT value FROM settings WHERE key = 'budget_start'"
        ).fetchone()[0]
    )
    key = (
        str(store.db_path_of(conn)),
        streak.review_day(store.now(), conn),
        start,
        BUDGET_START,
        *conn.execute(
            "SELECT max(id), count(*), (SELECT max(id) FROM attempts) FROM review_logs"
        ).fetchone(),
    )
    if key not in _budgets:
        if len(_budgets) > 1000:
            _budgets.clear()
        _budgets[key] = _replay(conn, start)
    return dict(_budgets[key])


def _replay(conn, start: date) -> dict:
    # Each card's due after each of its reviews: the next review's prev_card, else today's.
    dues: dict[int, list] = {}
    for r in conn.execute(
        "SELECT card_id, reviewed_at, prev_card FROM review_logs ORDER BY id"
    ):
        dues.setdefault(r[0], []).append((r[1], r[2] and json.loads(r[2])["due"]))
    current = dict(conn.execute("SELECT id, due FROM cards"))
    # An answer counts once it arrives, its grade pending or not, as _due holds it back.
    answered: dict[int, list] = {}
    for r in conn.execute("SELECT card_id, received_at FROM attempts"):
        answered.setdefault(r[0], []).append(r[1])
    paused = streak.paused_days(conn)

    def due_at(card_id, t):
        for reviewed_at, prev_due in dues.get(card_id, ()):
            if reviewed_at >= t:
                return prev_due
        return current.get(card_id)

    minutes, run, reason = BUDGET_START, 0, "Starting budget: no change yet."
    day, today = (
        start,
        streak.review_day(store.now(), conn),
    )  # the streak's day, ending 04:00
    while day < today:
        begin, end = _day_start(conn, day), _day_start(conn, day + timedelta(days=1))
        label = f"{day:%b} {day.day}"
        # A card due after the day's last answer couldn't be served that day: it counts toward
        # the next. A day with no answer counts every card due before it ended.
        last = max(
            (a for times in answered.values() for a in times if begin <= a < end),
            default=end,
        )
        if day in paused:  # like the streak: a paused day can't be missed
            pass
        elif any(
            (d := due_at(cid, end))
            and d < end
            and d <= last
            and not any(d <= a < end for a in answered.get(cid, ()))
            for cid in current
        ):
            run, old = 0, minutes
            if minutes > BUDGET_MIN:
                minutes = max(BUDGET_MIN, round(minutes * BUDGET_LOWER))
            if minutes != old:
                reason = (
                    f"Lowered from {old} to {minutes} min: reviews were left undone"
                    f" on {label}."
                )
        elif any((d := due_at(cid, begin)) and d < end for cid in current):
            run += 1
            if run == BUDGET_RAISE_AFTER:
                run, old = 0, minutes
                if minutes < BUDGET_MAX:
                    minutes += 1
                if minutes != old:
                    reason = (
                        f"Raised from {old} to {minutes} min: due reviews were all done"
                        f" {BUDGET_RAISE_AFTER} days running, through {label}."
                    )
        day += timedelta(days=1)
    return {"minutes": minutes, "reason": reason}


def fits(conn, new_cards: int) -> dict:
    """Whether `new_cards` more fit today's budget, with the forecast and budget it used."""
    f, b = forecast(conn, new_cards), budget(conn)
    return {
        "fits": f.pop("exact") <= b["minutes"],
        "minutes": b["minutes"],
        "reason": b["reason"],
        "forecast": f,
    }


def _new_cards(conn, lesson_id) -> int:
    """A lesson's cards not yet in reviews."""
    return conn.execute(
        "SELECT count(DISTINCT s.card_id) FROM steps s JOIN cards c ON c.id ="
        " s.card_id WHERE s.lesson_id = ? AND s.kind = 'question' AND"
        " c.fsrs_card IS NULL",
        (lesson_id,),
    ).fetchone()[0]


# A lesson step not yet served, in a lesson that has served one: a lesson under way.
_STARTED = (
    "lesson_id IS NOT NULL AND served_at IS NULL AND EXISTS (SELECT 1 FROM steps t"
    " WHERE t.lesson_id = s.lesson_id AND t.served_at IS NOT NULL)"
)


def _started_lesson(conn) -> int | None:
    row = conn.execute(
        f"SELECT lesson_id FROM steps s WHERE {_STARTED}"
        " ORDER BY lesson_id, pos LIMIT 1"
    ).fetchone()
    return row and row[0]


def lesson_ahead(conn) -> tuple[int | None, bool]:
    """The lesson a session serves next, and whether it can today: (id or None, today).

    A started lesson comes first, else the earliest with steps left. A started lesson
    always finishes. One not yet started waits while due reviews are past today's review
    cap, or while the review forecast with its cards is over the budget (fits). _pick
    serves by this rule; the progress bar and opens() report it.
    """
    lesson_id = _started_lesson(conn)
    if lesson_id is not None:
        return lesson_id, True
    lesson_id = conn.execute(
        "SELECT min(lesson_id) FROM steps WHERE lesson_id IS NOT NULL"
        " AND served_at IS NULL"
    ).fetchone()[0]
    if lesson_id is None:
        return None, False
    blocked = _due(conn) and _reviews_served_today(conn) >= DAILY_REVIEW_CAP
    return lesson_id, not blocked and fits(conn, _new_cards(conn, lesson_id))["fits"]


def opens(conn, lesson_id: int) -> str | None:
    """When a session will serve the lesson: "now" (after any due reviews), "tomorrow"
    (a cap is reached), "later" (another lesson comes first), or None when none of it is
    left to serve."""
    if not conn.execute(
        "SELECT 1 FROM steps WHERE lesson_id = ? AND served_at IS NULL", (lesson_id,)
    ).fetchone():
        return None
    ahead, today = lesson_ahead(conn)
    if ahead != lesson_id:
        return "later" if today else "tomorrow"
    return "now" if today else "tomorrow"


def queue_repair(conn, att, card_ids):
    """In the approval transaction, chain each repair to the question before its gap.
    Existing retry rows keep their ids but cannot show the old question again."""
    previous = att["step_id"]
    for cid in card_ids:
        conn.execute(
            f"UPDATE steps SET {TAKEN_BACK}, retry = 0 WHERE card_id = ? AND retry = 1"
            " AND served_at IS NULL",
            (store.now().isoformat(), cid),
        )
        previous = conn.execute(
            "INSERT INTO steps (session_id, kind, card_id, retry, repair_after)"
            " VALUES (?, 'question', ?, 1, ?)",
            (att["session_id"], cid, previous),
        ).lastrowid


def _repair_turn(conn, sid):
    """Count answered questions across restarts. A split sibling waits for the
    preceding repair's answer and then its own gap. If work runs out, allow a
    shorter gap only on a fresh visit, after the previous session ended."""
    pending = conn.execute(
        "SELECT id, card_id, repair_after FROM steps WHERE repair_after IS NOT NULL"
        f" AND retry = 1 AND served_at IS NULL AND {_OPEN_RETRY} ORDER BY id",
        (_cutoff(),),
    ).fetchall()
    held = reading.held_back(conn) | taps.unsent(conn, sid) if pending else set()
    fallback = None
    for step in pending:
        if step["card_id"] in held:
            continue
        before = conn.execute(
            "SELECT a.id, a.moved_on_at, a.session_id, s.ended_at, s.last_seen_at"
            " FROM steps p LEFT JOIN attempts a ON a.step_id = p.id"
            " LEFT JOIN sessions s ON s.id = a.session_id WHERE p.id = ?",
            (step["repair_after"],),
        ).fetchone()
        if before is None:  # the preceding sibling was deleted with its history
            return step["id"], None
        if not before["moved_on_at"]:
            continue
        intervening = conn.execute(
            "SELECT 1 FROM attempts WHERE id > ? AND received_at >= ? AND card_id != ? LIMIT ?",
            (before["id"], before["moved_on_at"], step["card_id"], RETRY_GAP),
        ).fetchall()
        if len(intervening) == RETRY_GAP:
            return step["id"], None
        if before["session_id"] != sid and (
            before["ended_at"] or before["last_seen_at"] <= _cutoff()
        ):
            fallback = fallback or step["id"]
    return None, fallback


def _pick(conn, sid):
    """Choose a ready repair, a retry of this session's own miss whose gap has passed, a
    due review, a ready retry left over from another session or from before this one sat
    idle, a lesson step (only when no reviews can be served; a new lesson only within the
    budget), then a remaining retry or a repair deferred from an earlier session. A
    never-answered card is shown before it is asked (_in_turn); shown too recently, it
    is asked last.
    A section break serves only its own steps, and a single session one due review."""
    single = conn.execute(
        "SELECT card_id FROM single_sessions WHERE session_id = ?", (sid,)
    ).fetchone()
    if single:
        return _pick_single(conn, sid, single["card_id"])
    serial = _serial(conn, sid)
    if section := reading.section_of(conn, sid):
        retries, ready = _open_retries(
            conn, sid, serial, reading.retries(conn, section)
        )
        return reading.pick(conn, sid, section, [r["id"] for r in retries], ready)
    repair, deferred = _repair_turn(conn, sid)
    if repair:
        return repair
    retries, ready = _open_retries(
        conn,
        sid,
        serial,
        conn.execute(
            "SELECT id, session_id, queued_at_serial, card_id, (SELECT received_at FROM"
            " attempts WHERE retry_step_id = steps.id AND session_id = ?) AS"
            " missed_at FROM steps WHERE retry = 1"
            f" AND served_at IS NULL AND repair_after IS NULL AND {_OPEN_RETRY} ORDER BY id",
            (sid, _cutoff()),
        ).fetchall(),
    )
    back = _back_at(conn, sid)  # an earlier miss is left over, like another session's
    for r in retries:
        if r["missed_at"] and r["missed_at"] >= back and r["id"] in ready:
            return r["id"]
    room = _reviews_served_today(conn) < DAILY_REVIEW_CAP
    ask, new, waiting = _in_turn(conn, _due_in(conn, sid))
    due = ask + new
    if due and room:
        return _add_review(conn, sid, due[0]["id"], show=not ask)
    if ready:
        return ready[0]
    if not (due and room):  # new material waits while reviews are behind
        # A started lesson always finishes, closing block included, even past the caps;
        # the budget only decides whether another lesson may start today.
        lesson_id, today = lesson_ahead(conn)
        if lesson_id is not None and today:
            while _old_guess(
                conn,
                step := conn.execute(
                    "SELECT * FROM steps WHERE lesson_id = ? AND served_at IS NULL"
                    " ORDER BY pos LIMIT 1",
                    (lesson_id,),
                ).fetchone(),
            ):
                now = (
                    store.now().isoformat()
                )  # skipped: done, in no session, no attempt
                conn.execute(
                    "UPDATE steps SET served_at = ?, done_at = ? WHERE id = ?",
                    (now, now, step["id"]),
                )
            return step["id"]
    if waiting and room and not (retries or deferred):
        return _add_review(conn, sid, waiting[0]["id"])
    return retries[0]["id"] if retries else deferred


def _add_review(conn, sid, card_id, show=False) -> int:
    """Part of the caller's transaction: a step asking a due card or, with `show`, giving
    its question and answer to read. That one is an explanation, which every client draws.
    A shown card's first question gives options to tap if they are ready (taps)."""
    kind, body, tap = "question", "", None
    if show:
        card = reading.shown(conn, store.get_card(conn, card_id))
        kind, body = "explain", f"{card['prompt']}\n\nAnswer: {card['answer']}"
    else:
        tap = taps.first_question(conn, sid, card_id)
    return conn.execute(
        "INSERT INTO steps (session_id, kind, body, card_id, tap) VALUES (?,?,?,?,?)",
        (sid, kind, body, card_id, tap),
    ).lastrowid


def _pick_single(conn, sid, card_id) -> int | None:
    """Part of the caller's transaction. A single session's one review: `card_id` if it
    can be served now, else the next due one, within the daily cap, and never a card he
    has yet to be shown (_askable). Once that is answered the session is over, and ends, so
    a later session can take the retry of a miss at once. A card taken back unanswered
    doesn't count as served: the session, unless it was ended, serves it again if it can."""
    if _serial(conn, sid):
        conn.execute(
            "UPDATE sessions SET ended_at = ? WHERE id = ?",
            (store.now().isoformat(), sid),
        )
        return None
    due = [c["id"] for c in _askable(conn, _due_in(conn, sid))]
    if not due or _reviews_served_today(conn) >= DAILY_REVIEW_CAP:
        return None
    if card_id not in due:
        card_id = due[0]
        conn.execute(
            "UPDATE single_sessions SET card_id = ? WHERE session_id = ?",
            (card_id, sid),
        )
    return _add_review(conn, sid, card_id)


def _open_retries(conn, sid, serial, rows) -> tuple[list, list[int]]:
    """Of these waiting retries, the ones session `sid` may take, and of those the ones
    ready now. A retry waits RETRY_GAP cards in the session that missed it. Another session
    may take it only once that gap has passed or the owner ended or went idle. None that
    the serving rule holds back (reading.held_back): it waits for the cards it reveals to
    be answered, then comes back. Nor one this session left as a tap (taps.unsent)."""
    idle = {
        r[0]
        for r in conn.execute(
            "SELECT id FROM sessions WHERE ended_at IS NOT NULL OR coalesce(last_seen_at,"
            " created_at) <= ?",
            (_cutoff(),),
        )
    }
    held = reading.held_back(conn) | taps.unsent(conn, sid)
    retries = [
        r
        for r in rows
        if r["card_id"] not in held
        and (
            r["session_id"] == sid
            or r["session_id"] in idle
            or _serial(conn, r["session_id"]) - r["queued_at_serial"] >= RETRY_GAP
        )
    ]
    return retries, [
        r["id"]
        for r in retries
        if r["session_id"] != sid or serial - r["queued_at_serial"] >= RETRY_GAP
    ]


def _old_guess(conn, step) -> bool:
    """A guess from a lesson built before guesses had options (issue #17): a free-recall
    ask of a card the lesson asks again later, right before its item's explanation card.
    It isn't shown; the later ask is."""
    if step["kind"] != "question" or step["body"] or step["final_block"]:
        return False
    after = conn.execute(
        "SELECT kind, item_id FROM steps WHERE lesson_id = ? AND pos > ?"
        " ORDER BY pos LIMIT 1",
        (step["lesson_id"], step["pos"]),
    ).fetchone()
    return bool(
        after
        and after["kind"] == "explain"
        and after["item_id"] == step["item_id"]
        and conn.execute(
            "SELECT 1 FROM steps WHERE lesson_id = ? AND card_id = ? AND pos > ?",
            (step["lesson_id"], step["card_id"], step["pos"]),
        ).fetchone()
    )


def _guess(step) -> dict | None:
    """A lesson's guess step holds its options as JSON in the body (lessons.assemble):
    {options, answer}. None for any other step."""
    return (
        json.loads(step["body"])
        if step["kind"] == "question" and step["body"]
        else None
    )


def _question(card) -> dict:
    """What the client may see before answering: never the answer or explanation."""
    out = {"card_id": card["id"], "prompt": card["prompt"], "type": card["kind"]}
    if card["kind"] == "mc":
        out["options"] = json.loads(card["options"])
    return out


def _ended(conn, sid) -> bool:
    return bool(
        conn.execute("SELECT ended_at FROM sessions WHERE id = ?", (sid,)).fetchone()[0]
    )


def _take_back(conn, sid, step) -> tuple[int | None, int]:
    """Part of the caller's transaction, under the write lock: the held open step `step`,
    as read before the lock. Returns the step to serve (None: pick one), and 1 if `step` is
    no longer served in this session, taken back here or by a concurrent call, else 0.
    Answered meanwhile, or no longer held, it is served again (a resent answer gets
    Answered). Taken back, a review step is put aside with its id kept (TAKEN_BACK), so a
    late answer to it finds no open question rather than another card on a reused id."""
    still = conn.execute(
        "SELECT 1 FROM steps WHERE id = ? AND card_id = ? AND session_id = ?"
        " AND served_at IS NOT NULL",
        (step["id"], step["card_id"], sid),
    ).fetchone()
    row = conn.execute(
        "SELECT * FROM steps WHERE session_id = ? AND served_at IS NOT NULL"
        " AND done_at IS NULL",
        (sid,),
    ).fetchone()
    if row is None or (row["id"], row["card_id"]) != (step["id"], step["card_id"]):
        return row and row[
            "id"
        ], 0 if still else 1  # a concurrent call moved on from it
    if conn.execute(
        "SELECT 1 FROM attempts WHERE step_id = ?", (row["id"],)
    ).fetchone() or (row["card_id"] not in reading.held_back(conn)):
        return row["id"], 0
    if row["lesson_id"] is None and not row["retry"]:
        conn.execute(
            f"UPDATE steps SET {TAKEN_BACK} WHERE id = ?",
            (store.now().isoformat(), row["id"]),
        )
    else:  # served again later, by its lesson or as a retry
        conn.execute(
            "UPDATE steps SET served_at = NULL, session_id = CASE WHEN retry = 1 THEN"
            " session_id END WHERE id = ?",
            (row["id"],),
        )
    return None, 1


def _latest(conn, sid):
    """The step this session served last, or None."""
    return conn.execute(
        "SELECT * FROM steps WHERE session_id = ? AND served_at IS NOT NULL"
        " ORDER BY served_at DESC, id DESC LIMIT 1",
        (sid,),
    ).fetchone()


def _missed(conn, sid, leaving) -> int | None:
    """The step this session served since `leaving`, which a client still leaving that one
    never got: its reply was lost, or this call is a late duplicate. None when there is
    none, so the client moves on. `leaving` is as in next_step."""
    last = _latest(conn, sid)
    if leaving is None or last is None or last["id"] == leaving:
        return None
    left = conn.execute(
        "SELECT coalesce(served_at, done_at) FROM steps WHERE id = ?", (leaving,)
    ).fetchone()
    if left and left[0]:
        return last["id"] if last["served_at"] >= left[0] else None
    # The client holds no card (a page just loaded), or one put back to be served again,
    # which has no time to compare. An answer shows the last step did reach him.
    answered = conn.execute(
        "SELECT 1 FROM attempts WHERE step_id = ?", (last["id"],)
    ).fetchone()
    return None if answered else last["id"]


def next_step(conn, sid: int, leaving: int | None = None) -> dict | None:
    """Move on from the current card and serve the next; None when nothing is left now.

    An unanswered question is served again: every question needs an attempt.
    Explanation-type steps count as seen once served.

    `leaving` is the step the client has on screen, 0 when it has none yet. If a later one
    was already served, the client gets that one and nothing moves on (_missed). None: a
    client that doesn't say. A call from one within SHOWN_AGAIN of a never-answered card
    being shown gets it again: it overlapped the call that showed it, or its reply was
    lost, and that card is never shown later.
    """
    called = store.now()
    served = _serial(conn, sid)  # a concurrent call that serves first changes this
    _touch(conn, sid)
    now = store.now().isoformat()
    current = conn.execute(
        "SELECT * FROM steps WHERE session_id = ? AND served_at IS NOT NULL"
        " AND done_at IS NULL",
        (sid,),
    ).fetchone()
    # After reading `current`: a step served in between is then missed, not moved on from.
    missed = _missed(conn, sid, leaving)
    if _ended(conn, sid):  # replaced or ended: its open card went back for others
        return None
    if (
        not served
        and conn.execute(
            "SELECT 1 FROM single_sessions WHERE session_id = ?", (sid,)
        ).fetchone()
    ):
        recover(conn)  # its card may be left open in a session that has since stopped
    step_id, held, new = missed, None, False
    if not current and leaving is None:
        last = _latest(conn, sid)
        if (
            last
            and (last["kind"], last["lesson_id"]) == ("explain", None)
            and abs(called - datetime.fromisoformat(last["served_at"])) < SHOWN_AGAIN
        ):
            step_id = last["id"]
    if current and missed in (None, current["id"]):
        att = conn.execute(
            "SELECT * FROM attempts WHERE step_id = ?", (current["id"],)
        ).fetchone()
        if missed and (att or current["kind"] != "question"):
            pass  # served again as it is
        elif att is None and current["kind"] in ("guesses", "words"):  # moving on: seen
            with conn:
                conn.execute(
                    "UPDATE steps SET done_at = ? WHERE id = ?", (now, current["id"])
                )
        elif att is None and current["card_id"] in reading.held_back(conn):
            # Left open, and now the serving rule holds it (a card it reveals came due
            # since): taken back and served again once that is answered. Decided below,
            # with the pick, under the write lock: another next call or a submit may act
            # first.
            step_id, held = None, current
        elif att is None:
            step_id = current["id"]
        elif att["grade_status"] == "failed" and att["final"] is None:
            raise NeedsGrade(att["id"])
        else:
            with conn:
                conn.execute(
                    "UPDATE steps SET done_at = ? WHERE id = ?", (now, current["id"])
                )
                conn.execute(
                    "UPDATE attempts SET moved_on_at = ? WHERE id = ?", (now, att["id"])
                )
    # Apply every grade in this session that can: the one just left, and any whose
    # apply failed before.
    for (aid,) in conn.execute(
        "SELECT id FROM attempts WHERE session_id = ? AND settled = 0"
        " AND moved_on_at IS NOT NULL AND final IS NOT NULL",
        (sid,),
    ).fetchall():
        _try_settle(conn, aid)
    if step_id is None:
        # Two sessions must not pick the same card: in this process the lock, across
        # processes (CLI and server) the immediate write lock taken before reading.
        with _lock:
            conn.execute("BEGIN IMMEDIATE")
            with conn:
                if _ended(conn, sid):  # ended meanwhile, say replaced by a new session
                    return None
                if held is not None:
                    step_id, taken = _take_back(conn, sid, held)
                    served -= taken  # taken back here or by a concurrent call: one less
                if step_id is not None:
                    pass
                elif (
                    _serial(conn, sid) != served
                ):  # a concurrent move served one: the same card
                    step_id = _latest(conn, sid)["id"]
                else:
                    step_id = _pick(conn, sid)
                if step_id is not None and _serial(conn, sid) == served:
                    at = store.now()  # not `now`: the lock can take a while
                    if last := _latest(conn, sid):  # later, even if the clock went back
                        before = datetime.fromisoformat(last["served_at"])
                        at = max(at, before + timedelta(microseconds=1))
                    at = at.isoformat()
                    conn.execute(
                        "UPDATE steps SET session_id = ?, served_at = ?, done_at = CASE"
                        " WHEN kind IN ('question', 'guesses', 'words') THEN NULL ELSE ? END"
                        " WHERE id = ?",
                        (sid, at, at, step_id),
                    )
                    new = True
            if step_id is None:
                return None
    step = _step(conn, step_id)
    if new and taps.wanted(conn, step):
        _spawn_options(conn, step_id)
    out = {"session_id": sid, "step_id": step["id"], "kind": step["kind"]} | estimate(
        conn
    )
    if diagram := step_diagram(conn, step):
        out["diagram"] = diagram
    if step["kind"] == "guesses":  # a section break's guesses, beside their answers
        return out | {"guesses": json.loads(step["body"])}
    if step["kind"] == "explain" and step["lesson_id"] is None:  # a shown card
        return out | {"body": step["body"], "lesson": False}
    if step["kind"] != "question":
        return out | {"body": step["body"]}
    return out | _served_question(conn, sid, step)


def _spawn_options(conn, step_id):
    """Write a shown card's options while he reads it and the next cards."""
    job = threading.Thread(
        target=taps.write, args=(store.db_path_of(conn), step_id), daemon=True
    )
    _writers.append(job)
    job.start()


def _scheduled_recall(card, step):
    return (
        card["kind"] == "free"
        and card["fsrs_card"] is not None
        and step["lesson_id"] is None
        and not step["retry"]
    )


def _served_question(conn, sid, step) -> dict:
    """A served question step's fields beyond the step's own."""
    card = taps.asked(conn, step["card_id"], step)
    q = _question(card)
    if title := reading.book_title(
        conn, step["card_id"]
    ):  # a cold review needs its context
        q["book"] = title
    if guess := _guess(step):  # its card's question, as a pick among the guess options
        q |= {"type": "mc", "options": guess["options"]}
    is_guess = guess is not None or reading.is_guess(conn, step)
    if not is_guess and _scheduled_recall(card, step):
        corrections.warm()
    # Shared glossary terms whose tooltip would give the answer away: hidden until it shows.
    # The terms go along, so a page open since before a term's edit shows what was judged.
    terms = store.glossary(conn)
    q |= {
        "glossary": terms,
        "spoilers": store.spoilers(
            conn, guess["answer"] if guess else card["answer"], terms
        ),
    }
    if role := reading.section_of(conn, sid) and reading.role(conn, step["card_id"]):
        # A section break's part, and whether its answer waits until its section is passed.
        q |= {"role": role, "held": reading.held(conn, step)}
    return q | {
        "lesson": step["lesson_id"] is not None,
        "final_block": bool(step["final_block"]),
        "retry": bool(step["retry"]),
        "guess": is_guess,
    }


def step_diagram(conn, step) -> str | None:
    """The SVG shown beside a served step: its own; for a card asked again (a retry or a
    review), its lesson step's; else its item's, except in a lesson's final block."""
    if step["diagram"]:
        return step["diagram"]
    item_id, final = step["item_id"], step["final_block"]
    if step["card_id"]:  # a retry or review takes its lesson step's diagram and block
        row = conn.execute(
            "SELECT diagram, final_block FROM steps WHERE card_id = ? AND"
            " lesson_id IS NOT NULL ORDER BY diagram IS NULL, pos LIMIT 1",
            (step["card_id"],),
        ).fetchone()
        if row and row["diagram"]:
            return row["diagram"]
        final = final or (row and row["final_block"])
        item_id = item_id or store.get_card(conn, step["card_id"])["item_id"]
    if final or not item_id:
        return None
    row = conn.execute("SELECT diagram FROM items WHERE id = ?", (item_id,)).fetchone()
    return row and row[0]


def submit(
    conn, sid: int, step_id: int, answer: str, client: dict | None = None
) -> dict:
    """Record an answer and start grading it in the background.

    Returns the attempt id with the reference answer and explanation right away. A guess
    isn't graded: it is right or not, and its reference is the right option.
    """
    if not answer.strip():
        raise ValueError("an answer is required")
    _touch(conn, sid)
    client = _check_client(client)
    # One answer per question: the check and the insert hold the write lock together.
    with _lock:
        conn.execute("BEGIN IMMEDIATE")
        with conn:
            aid, card, guess = _record(conn, sid, step_id, answer, client)
    if guess == "held":
        return {"attempt_id": aid, "reference": None, "explanation": "", "held": True}
    if guess:
        return {"attempt_id": aid, "reference": guess["answer"], "explanation": ""}
    _spawn_grade(conn, aid)
    return {
        "attempt_id": aid,
        "reference": card["answer"],
        "explanation": card["explanation"],
    }


DONT_KNOW = "I don't know"  # the answer recorded for "I don't know the answer"


def dont_know(conn, step_id: int) -> dict | None:
    """ "I don't know the answer" before answering: a miss, recorded like an answer graded
    Again, so it is asked again later and counts as a lapse once he moves on. He can still
    change the grade. Returns what submit does, or None once the step has an attempt."""
    step = conn.execute("SELECT * FROM steps WHERE id = ?", (step_id,)).fetchone()
    if step is None:
        raise KeyError(step_id)
    if conn.execute("SELECT 1 FROM attempts WHERE step_id = ?", (step_id,)).fetchone():
        return None
    if step["body"] or reading.is_guess(conn, step):
        raise ValueError("a guess isn't scored: give your best guess")
    with _lock:
        conn.execute("BEGIN IMMEDIATE")
        with conn:
            aid, card, _ = _record(conn, step["session_id"], step_id, DONT_KNOW, {})
            practice = _repeated_miss(conn, card, _attempt(conn, aid))
            conn.execute(
                "UPDATE attempts SET grade_status = 'done', proposed = ?, final = ?,"
                " tutor_question = ?,"
                " reason = 'You said you didn''t know it.', grader_model = 'rule'"
                " WHERE id = ?",
                (int(Rating.Again), int(Rating.Again), practice, aid),
            )
    return {
        "attempt_id": aid,
        "reference": card["answer"],
        "explanation": card["explanation"],
    }


def _record(conn, sid, step_id, answer, client):
    """Part of the caller's transaction: (attempt id, the card as asked, the step's guess or
    None, or "held" for a section break's guess)."""
    step = conn.execute(
        "SELECT * FROM steps WHERE id = ? AND session_id = ?", (step_id, sid)
    ).fetchone()
    # A resend first: recovery may have closed the step it answered since.
    if step and (
        done := conn.execute(
            "SELECT id FROM attempts WHERE step_id = ?", (step_id,)
        ).fetchone()
    ):
        raise Answered(done[0])
    if (
        step is None
        or step["kind"] != "question"
        or step["done_at"]
        or not step["served_at"]
    ):
        raise LookupError("no open question with that id in this session")
    card, tap = store.get_card(conn, step["card_id"]), taps.of(step)
    aid = conn.execute(
        "INSERT INTO attempts (session_id, step_id, card_id, card_version, answer,"
        f" prompt_len, answer_len, events, client, received_at, {', '.join(SIGNALS)})"
        f" VALUES ({','.join('?' * (10 + len(SIGNALS)))})",
        (
            sid,
            step_id,
            card["id"],
            tap["version"] if tap else card["version"],  # the wording he answered
            answer,
            len(card["prompt"]),
            len(answer),
            json.dumps(client.get("events", [])),
            json.dumps([client]),
            store.now().isoformat(),
            *(client.get(k) for k in SIGNALS),
        ),
    ).lastrowid
    if guess := _guess(step):  # no grader; the grade is unscored (_apply)
        rating = int(
            Rating.Good if answer.strip() == guess["answer"].strip() else Rating.Again
        )
        conn.execute(
            "UPDATE attempts SET grade_status = 'done', proposed = ?, final = ?,"
            " reason = 'A guess, not scored.', grader_model = 'rule' WHERE id = ?",
            (rating, rating, aid),
        )
    elif reading.is_guess(
        conn, step
    ):  # kept to show at the section's break, never graded
        conn.execute(
            "UPDATE attempts SET grade_status = 'done', settled = 1, reason = 'A"
            " guess, checked at the next section break.', grader_model = 'rule'"
            " WHERE id = ?",
            (aid,),
        )
        guess = "held"
    return aid, taps.asked(conn, card["id"], step), guess


def _spawn_grade(conn, aid) -> bool:
    """Start grading `aid` unless it is being graded or no longer needs it."""
    with _lock:
        if aid in _inflight:
            return False
        with conn:
            claimed = conn.execute(
                "UPDATE attempts SET grade_status = 'pending', grade_tries = grade_tries + 1"
                " WHERE id = ? AND (grade_status = 'pending' OR grade_status = 'failed'"
                " AND final IS NULL)",
                (aid,),
            ).rowcount
        if not claimed:
            return False
        with _feedback_changed:
            _inflight.add(aid)
    job = threading.Thread(
        target=_grade_job, args=(store.db_path_of(conn), aid), daemon=True
    )
    _jobs.append(job)
    job.start()
    return True


def _complete_marks(units, marks):
    """Every listed idea exactly once per occurrence, in any order, and present unless it's
    a detail the question doesn't ask for."""
    if not units or not isinstance(marks, list) or len(marks) != len(units):
        return False
    if not all(
        isinstance(m, dict)
        and isinstance(m.get("unit"), str)
        and isinstance(m.get("present"), bool)
        for m in marks
    ):
        return False
    return sorted(m["unit"] for m in marks) == sorted(units) and not grading._unmarked(
        grading._required(units, marks), marks
    )


def _repeat_grade(conn, card, att):
    """Reuse the last complete Good on identical text. A later override of the original
    also disqualifies its copies. Book wording can change without a new card version."""
    if card["kind"] != "free" or card["version"] != att["card_version"]:
        return None
    previous = conn.execute(
        "SELECT * FROM attempts a WHERE id = (SELECT max(id) FROM attempts"
        " WHERE card_id = ? AND id != ?) AND id < ? AND card_version = ? AND answer = ?"
        " AND settled = 1 AND review_log_id IS NOT NULL AND grade_status = 'done'"
        " AND final = proposed AND ((proposed = ? AND prompt_version = ?)"
        " OR (proposed = ? AND prompt_version = ?))"
        " AND grader_model NOT IN ('rule', '', 'unknown') AND other_reading IS NULL"
        " AND probe IS NULL AND json_valid(idea_units)"
        " AND NOT EXISTS (SELECT 1 FROM book_cards WHERE card_id = a.card_id)"
        " AND NOT EXISTS (SELECT 1 FROM attempts WHERE card_id = a.card_id"
        " AND card_version = a.card_version AND answer = a.answer AND overridden_at IS NOT NULL)",
        (
            card["id"],
            att["id"],
            att["id"],
            card["version"],
            att["answer"],
            Rating.Good,
            grading.PROMPT_VERSION,
            Rating.Easy,
            grading.PROMPT_VERSION + ":from-good",
        ),
    ).fetchone()
    if previous is None:
        return None
    marks = json.loads(previous["idea_units"])
    if not _complete_marks(json.loads(card["idea_units"]), marks):
        return None
    return {
        "proposed": Rating.Good,
        "idea_units": marks,
        "reason": previous["reason"],
        "clarity": _clarity(previous),
        "model": previous["grader_model"],
        "prompt_version": grading.PROMPT_VERSION,
    }


def _trial_review(conn, card, att):
    """Only the first grading run on a scheduled review, never a retry or lesson step."""
    if (
        card["kind"] != "free"
        or not card["fsrs_card"]
        or card["version"] != att["card_version"]
        or att["grade_tries"] != 1
        or att["final"] is not None
    ):
        return False
    # A split card retains the source even when it loses its item or book link.
    if card["item_id"] is not None or card["source"].startswith("lesson "):
        return False
    return (
        conn.execute(
            "SELECT 1 FROM steps s WHERE s.id = ? AND s.card_id = ? AND s.lesson_id IS NULL"
            " AND NOT EXISTS (SELECT 1 FROM books WHERE title = ?)"
            " AND s.retry = 0 AND NOT EXISTS (SELECT 1 FROM book_cards WHERE card_id = s.card_id)"
            " AND NOT EXISTS (SELECT 1 FROM book_card_state WHERE card_id = s.card_id)",
            (att["step_id"], card["id"], card["source"]),
        ).fetchone()
        is not None
    )


def _quick_recall(client):
    """Compare times from one client clock. Only speech can finish before submission."""
    mode = client.get("input_mode")
    if mode not in ("typed", "keyboard", "voice", "whisper"):
        return False
    if (
        client.get("events")
        or client.get("hints")
        or client.get("revealed_at") is not None
    ):
        return False
    times = [
        client.get(k)
        for k in ("rendered_at", "first_input_at", "recall_end_at", "submitted_at")
    ]
    if any(type(t) not in (int, float) or not 0 <= t < math.inf for t in times):
        return False
    shown, first, finished, sent = times
    if mode in ("typed", "keyboard") and finished != sent:
        return False
    return (
        shown <= first <= finished <= sent
        and first - shown <= EASY_START_SECONDS
        and finished - shown <= EASY_FINISH_SECONDS
    )


def _rate_recall(conn, card, att, grade):
    """Time only distinguishes Good from Easy on an already correct review.
    Read the original submission, even if later requests added more client signals."""
    if grade["proposed"] not in (Rating.Good, Rating.Easy) or not card["fsrs_card"]:
        return grade
    signals = json.loads(att["client"])
    if not signals or "recall_end_at" not in signals[0]:
        return grade  # older clients
    if not conn.execute(
        "SELECT 1 FROM steps WHERE id = ? AND lesson_id IS NULL AND retry = 0",
        (att["step_id"],),
    ).fetchone():
        return grade
    complete = card["kind"] == "exact" or _complete_marks(
        json.loads(card["idea_units"]), grade["idea_units"]
    )
    easy = complete and _quick_recall(signals[0])
    rating = Rating.Easy if easy else Rating.Good
    # Reuse only a Good from the original grader. A timed promotion is still
    # reusable as Good, and a demoted Easy must never enter the Good cache.
    version = grade["prompt_version"]
    if rating != grade["proposed"] and version == grading.PROMPT_VERSION:
        version += ":from-" + grade["proposed"].name.lower()
    return grade | {"proposed": rating, "reason": "", "prompt_version": version}


def _review_note(conn, card, att, grade, probe):
    note = grade["reason"]
    if (
        grade["proposed"] not in (Rating.Again, Rating.Hard)
        or grade.get("other_reading")
        or probe
        or not grade["idea_units"]
        or att["grade_tries"] != 1
        or att["final"] is not None
        or card["version"] != att["card_version"]
    ):
        return note
    step = conn.execute(
        "SELECT * FROM steps WHERE id = ?", (att["step_id"],)
    ).fetchone()
    if not step or not _scheduled_recall(card, step):
        return note
    marks = grade["idea_units"]
    required = grading._required(json.loads(card["idea_units"]), marks)
    missing = grading._unmarked(required, marks)
    if any(unit.strip() for unit in missing):
        return (
            corrections.correct(card["prompt"], card["answer"], att["answer"], missing)
            or note
        )
    return note


def _practice_question(conn, card, att, grade, probe):
    """Use the grader's example first. Two misses in a row also merit practice."""
    rating = grade["proposed"]
    if (
        rating not in (Rating.Again, Rating.Hard)
        or grade.get("other_reading")
        or card["version"] != att["card_version"]
    ):
        return None
    if rating == Rating.Hard:
        marks = grade["idea_units"]
        if (
            card["kind"] != "free"
            or marks is None
            or not grading._unmarked(
                grading._required(json.loads(card["idea_units"]), marks), marks
            )
        ):
            return None  # a correct but hesitant answer
    question = grade.get("tutor_question")
    if question and (
        not probe or grading._norm(question) != grading._norm(probe["question"])
    ):
        return question
    # The optional classifier detects contradictions but can't write an example.
    if (
        grade["model"] == jev.MODEL
        and rating == Rating.Again
        and grading._norm(card["prompt"]).startswith(("why ", "how "))
        and len(att["answer"].split()) >= 4
    ):
        return "Where does your explanation first differ from the correction?"
    return _repeated_miss(conn, card, att)


def _repeated_miss(conn, card, att):
    previous = conn.execute(
        "SELECT a.* FROM attempts a JOIN steps s ON s.id = a.step_id"
        " WHERE a.card_id = ? AND a.id < ? AND s.body = '' ORDER BY a.id DESC LIMIT 1",
        (card["id"], att["id"]),
    ).fetchone()
    if (
        previous is None
        or previous["card_version"] != att["card_version"]
        or previous["grade_status"] != "done"
        or json.loads(previous["repair"] or "{}").get("state") == "slip"
        or previous["other_reading"]
        or (previous["probe"] and previous["probe_result"] not in ("wrong", "right"))
        or lessons._tutor_grade(conn, card, previous) != "failed"
    ):
        return None
    if not att["answer"].strip() or att["answer"] == DONT_KNOW:
        return (
            "Which part of the explanation could help you recall the answer next time?"
        )
    if card["kind"] == "mc":
        return "Which detail in the question rules out the option you picked?"
    if card["kind"] == "exact":
        return "What would help you remember the part that differs from your answer?"
    return "What clue in the question points to the idea you missed?"


def _grade_job(path, aid):
    conn = None
    try:
        conn = store.connect(path)
        with conn:
            # No edit or override between checking eligibility and saving a repeat.
            conn.execute("BEGIN IMMEDIATE")
            att = _attempt(conn, aid)
            card = taps.asked(conn, att["card_id"], _step(conn, att["step_id"]))
            g = _repeat_grade(conn, card, att)
            if g is None:
                trial = _trial_review(conn, card, att)
                conn.commit()  # never hold the write lock while asking the model
                if trial:
                    g = jev.grade(card, att["answer"])
                if g is None:
                    g = grading.grade(card, att["answer"])
            g = _rate_recall(conn, card, att, g)
            proposed = g["proposed"] and int(g["proposed"])
            probe = grading.probe(card, att["answer"], g)
            if probe:
                # A later edit must not erase requirements the first grader skipped.
                probe["required"] = json.loads(card["idea_units"])
            note = _review_note(conn, card, att, g, probe)
            question = _practice_question(conn, card, att, g, probe)
            # The first proposal stands: a late duplicate run doesn't replace it. An
            # override that arrived first wins over the proposal as the final grade, and
            # then a follow-up is moot. With a follow-up, the proposal is the grade that
            # stands if it goes unanswered (answer_probe).
            first = conn.execute(
                "UPDATE attempts SET grade_status = ?, idea_units = ?, proposed = ?,"
                " final = coalesce(final, ?), reason = ?, other_reading = ?, result = ?, grader_model = ?,"
                " prompt_version = ?, clarity = ?, tutor_question = ?,"
                " probe = CASE WHEN final IS NULL THEN ? END"
                " WHERE id = ? AND proposed IS NULL",
                (
                    "done" if proposed else "failed",
                    json.dumps(g["idea_units"]),
                    proposed,
                    proposed,
                    note,
                    g.get("other_reading"),
                    g.get("result"),
                    g["model"],
                    g["prompt_version"],
                    json.dumps(g["clarity"]) if g.get("clarity") else None,
                    question,
                    probe and json.dumps(probe),
                    aid,
                ),
            ).rowcount
            if first and g.get(
                "other_reading"
            ):  # it reads two ways: flagged to rewrite
                lessons.flag_for_rewrite(
                    conn,
                    att["session_id"],
                    None,
                    att["card_id"],
                    grading.SECOND_READING + g["other_reading"],
                )
        _try_settle(conn, aid)
    except Exception as e:  # never leave an attempt pending: ask for a manual grade
        if (
            conn is None
        ):  # no database to mark it in; still pending, so recover() redoes it
            raise
        with conn:
            conn.execute(
                "UPDATE attempts SET grade_status = 'failed', reason = ? WHERE id = ?"
                " AND grade_status = 'pending'",
                (f"(grading failed: {e})", aid),
            )
    finally:  # even when marking it failed fails: then it stays pending for recover()
        with _lock, _feedback_changed:
            _inflight.discard(aid)
            _feedback_changed.notify_all()
        if conn is not None:
            conn.close()


_probing: set[int] = set()  # attempts whose follow-up reply this process is checking


def answer_probe(conn, aid: int, answer: str) -> dict:
    """His reply to the attempt's follow-up question, checked in the background like a
    grade: poll feedback() until the follow-up's status is no longer "checking".

    One reply per follow-up. A follow-up is open until he answers it or moves on; moved on
    unanswered, the grade proposed with the unit missing stands (_apply), so a client that
    never answers one still gets a final grade. A reply to a closed or answered follow-up
    is refused (LookupError), and the client reads where it stands from feedback().
    """
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("an answer is required")
    with _lock, conn:
        att = _attempt(conn, aid)
        if not conn.execute(
            "UPDATE attempts SET probe_answer = ? WHERE id = ? AND probe IS NOT"
            " NULL AND probe_answer IS NULL AND probe_result IS NULL AND"
            " moved_on_at IS NULL",
            (answer.strip(), aid),
        ).rowcount:
            raise LookupError(
                "this answer has no follow-up question"
                if att["probe"] is None
                else "the follow-up already has an answer"
                if att["probe_answer"]
                else "the follow-up closed when you moved on; the grade stands"
            )
    _spawn_probe(conn, aid)
    return feedback(conn, aid)


def _spawn_probe(conn, aid):
    with _lock, _feedback_changed:
        if aid in _probing:
            return
        _probing.add(aid)
    job = threading.Thread(
        target=_probe_job, args=(store.db_path_of(conn), aid), daemon=True
    )
    _jobs.append(job)
    job.start()


def _probe_job(path, aid):
    """A right reply counts the unit: the grade becomes what the marks then earn, unless
    he already overrode it. A wrong one leaves it missing. A failed check leaves the grade
    as it was. Then the grade can apply."""
    conn = None
    try:
        conn = store.connect(path)
        try:
            _check_probe(conn, aid)
        except Exception:  # noqa: BLE001 -- say a locked write: close it as failed, so the
            # card isn't stuck on "checking" until a restart; the grade stands
            _record_probe(conn, aid, "failed")
        _try_settle(conn, aid)
    except Exception:  # noqa: BLE001, S110 -- still open: recover() checks it again
        pass
    finally:
        with _lock, _feedback_changed:
            _probing.discard(aid)
            _feedback_changed.notify_all()
        if conn is not None:
            conn.close()


def _check_probe(conn, aid):
    att = _attempt(conn, aid)
    card = reading.shown(conn, store.get_card(conn, att["card_id"]))
    p = json.loads(att["probe"])
    p["given"] = att["answer"]
    p["marks"], p["required"], *_ = _attempt_ideas(conn, card, att)
    grade = None
    try:
        if shown := grading.check_probe(card, p, att["probe_answer"]):
            grade = grading.probed(p["required"], p["marks"], *shown)
            result = "right"
        else:
            result = "wrong"
    except Exception:  # noqa: BLE001 -- not his fault: the grade stands
        result = "failed"
    _record_probe(conn, aid, result, grade)


def _record_probe(conn, aid, result, grade=None):
    """Store the check's result, once: a right reply counts the ideas shown (the grade becomes
    what the marks earn unless he overrode it); wrong or failed leaves the grade."""
    with _lock, conn:
        att = _attempt(conn, aid)
        if att["probe_result"] is not None:  # a duplicate check finished first
            return
        updates = {"probe_result": result}
        if result == "right":
            marks, proposed, reason = grade
            updates |= {
                "idea_units": json.dumps(marks),
                "proposed": int(proposed),
                "reason": reason,
                # A right follow-up gives some of what the question asks for.
                "result": "almost" if proposed == Rating.Hard else None,
            }
            if att["overridden_at"] is None:
                updates["final"] = int(proposed)
        else:
            p = json.loads(att["probe"])
            updates["reason"] = f"{att['reason']} " + (
                f'Your follow-up didn\'t show "{p["unit"]}", so it stays missing.'
                if result == "wrong"
                else "(The follow-up couldn't be checked; the grade stands.)"
            )
        conn.execute(
            f"UPDATE attempts SET {', '.join(f'{k} = ?' for k in updates)}"
            " WHERE id = ?",
            (*updates.values(), aid),
        )


def _attempt(conn, aid):
    att = conn.execute("SELECT * FROM attempts WHERE id = ?", (aid,)).fetchone()
    if att is None:
        raise KeyError(aid)
    return att


def _try_settle(conn, aid):
    """Apply the final grade once he has moved on and a grade exists.

    A card not yet in FSRS graduates on a pass (one Good review, Hard for a multiple-choice
    pick), but not on one right only under another reading. A card in FSRS gets an FSRS review on its first attempt, not on retries.
    A repair replaces the original review if still due. A miss queues a retry.
    The claim and every effect commit together or not at all.
    """
    with _lock, conn:
        _apply(conn, aid)


def _apply(conn, aid, overriding=False):
    """Part of the caller's transaction. Not while a follow-up reply is being checked: its
    result may change the grade (_probe_job applies it after). A retry's gap starts at the
    miss, however late its grade, but at the override with `overriding`."""
    claimed = conn.execute(
        "UPDATE attempts SET settled = 1 WHERE id = ? AND settled = 0"
        " AND moved_on_at IS NOT NULL AND final IS NOT NULL AND"
        " (probe_answer IS NULL OR probe_result IS NOT NULL)",
        (aid,),
    ).rowcount
    if not claimed:
        return
    # Moved on with a follow-up unanswered: it closes, and the grade stands.
    conn.execute(
        "UPDATE attempts SET probe_result = 'skipped' WHERE id = ? AND probe IS NOT"
        " NULL AND probe_answer IS NULL AND probe_result IS NULL",
        (aid,),
    )
    att = _attempt(conn, aid)
    at = datetime.fromisoformat(att["received_at"])
    step = conn.execute(
        "SELECT * FROM steps WHERE id = ?", (att["step_id"],)
    ).fetchone()
    card = store.get_card(conn, att["card_id"])
    final = Rating(att["final"])
    proposed = Rating(att["proposed"]) if att["proposed"] else None
    # Right only under another reading of its question is Hard, the question's fault, but a
    # card not yet learned isn't learned from it: it is asked again, not graduated.
    passed = final != Rating.Again and not (
        card["fsrs_card"] is None and att["other_reading"] and final == Rating.Hard
    )
    log_id, retry_id = (
        None,
        att["retry_step_id"],
    )  # set: an earlier miss's, already served
    # Re-applying an old attempt's grade must not review a card a later attempt already did.
    later = conn.execute(
        "SELECT 1 FROM review_logs WHERE card_id = ? AND attempt_id > ?",
        (card["id"], aid),
    ).fetchone()
    # An answer to wording the card no longer has (a reset edit since) can't count for the
    # new question: no review or graduation, and the new wording is asked again later.
    # A tap keeps the wording it was served with, so there an audit's or a repair's edit,
    # which resets nothing, counts too.
    outdated = conn.execute(
        "SELECT 1 FROM card_versions WHERE card_id = ? AND reset = 1 AND version > ?",
        (card["id"], att["card_version"]),
    ).fetchone() or (
        taps.of(step) and store.asked_changed(conn, card["id"], att["card_version"])
    )
    # A prequestion's guess, made before the card that teaches it: the same card is asked
    # again, scored, later in the lesson, so the guess neither graduates nor retries.
    guess = (
        step["lesson_id"] is not None
        and conn.execute(
            "SELECT 1 FROM steps WHERE lesson_id = ? AND card_id = ? AND pos > ?",
            (step["lesson_id"], card["id"], step["pos"]),
        ).fetchone()
    )
    guess = guess or reading.is_guess(
        conn, step
    )  # a section break's guess: never scheduled
    if outdated:
        passed = False
    elif guess:
        pass
    elif card["fsrs_card"] is None:
        if passed:
            rating = Rating.Hard if card["kind"] == "mc" else Rating.Good
            _, log_id = store.record_review(
                conn,
                card["id"],
                rating,
                att["answer"],
                proposed,
                att["reason"],
                at,
                origin="lesson",
                attempt_id=aid,
                commit=False,
            )
    elif not later and (
        not step["retry"]
        # The old attempt was retired on approval. Only a still-due card needs
        # a replacement scheduled review. New split cards already have an interval.
        or step["repair_after"]
        and card["due"]
        and card["due"] <= att["received_at"]
    ):
        _, log_id = store.record_review(
            conn,
            card["id"],
            final,
            att["answer"],
            proposed,
            att["reason"],
            at,
            origin="review",
            attempt_id=aid,
            commit=False,
        )
    if not passed and not guess and retry_id:
        _reapply_last_retry(conn, att, overriding)
    elif not passed and not guess and not _miss_overridden(conn, att, card):
        retry_id = conn.execute(
            "INSERT INTO steps (session_id, kind, card_id, item_id, retry, queued_at_serial)"
            " VALUES (?,?,?,?,1,?)",
            (
                att["session_id"],
                "question",
                card["id"],
                step["item_id"],
                _serial(conn, att["session_id"])
                if overriding or reading.section_of(conn, att["session_id"])
                else _place(conn, step),
            ),
        ).lastrowid
    conn.execute(
        "UPDATE attempts SET review_log_id = ?, retry_step_id = ? WHERE id = ?",
        (log_id, retry_id, aid),
    )
    if log_id and card["fsrs_card"] is None and card["item_id"]:
        _maybe_complete_item(conn, card["item_id"])
    if log_id:
        reading.after_review(conn, card["id"], at)


def _miss_overridden(conn, att, card) -> bool:
    """Whether `att` answers a retry whose first miss, or an earlier retry's, was since
    given a pass that scheduled the card: missing this retry then queues no other."""
    if card["fsrs_card"] is None:
        return False
    while att := conn.execute(
        "SELECT * FROM attempts WHERE retry_step_id = ?", (att["step_id"],)
    ).fetchone():
        if Rating(att["final"]) != Rating.Again:
            return True
    return False


def _last_retry(conn, att):
    """Follow a miss through its answered retries: the last attempt, and the retry step
    that attempt queued if it is still unanswered."""
    while att["retry_step_id"]:
        answered = conn.execute(
            "SELECT * FROM attempts WHERE step_id = ?", (att["retry_step_id"],)
        ).fetchone()
        if answered is None:
            return att, conn.execute(
                "SELECT * FROM steps WHERE id = ?", (att["retry_step_id"],)
            ).fetchone()
        att = answered
    return att, None


def _reapply_last_retry(conn, att, overriding):
    """Part of the caller's transaction. A miss whose retry was already served is a miss
    again: its last answered retry decides what follows, a graduation or another retry,
    unless that is already in place."""
    last, waiting = _last_retry(conn, att)
    if waiting is None and last["settled"] and last["review_log_id"] is None:
        conn.execute("UPDATE attempts SET settled = 0 WHERE id = ?", (last["id"],))
        _apply(conn, last["id"], overriding)


def _maybe_complete_item(conn, item_id):
    """Part of the caller's transaction. The item is dated at its latest graduation: the
    answer that finished it, however its grades were applied."""
    open_cards = conn.execute(
        "SELECT count(*) FROM cards WHERE item_id = ? AND fsrs_card IS NULL", (item_id,)
    ).fetchone()[0]
    if open_cards:
        return
    at = datetime.fromisoformat(
        conn.execute(
            "SELECT max(l.reviewed_at) FROM review_logs l JOIN cards c ON c.id = l.card_id"
            " WHERE c.item_id = ? AND l.origin = 'lesson'",
            (item_id,),
        ).fetchone()[0]
    )
    conn.execute(
        "UPDATE items SET completed_at = ? WHERE id = ? AND completed_at IS NULL",
        (at.isoformat(), item_id),
    )


def _reopen_item(conn, card_id):
    """Part of the caller's transaction. An item that is no longer fully graduated is no
    longer complete."""
    item = conn.execute(
        "SELECT i.* FROM items i JOIN cards c ON c.item_id = i.id WHERE c.id = ?",
        (card_id,),
    ).fetchone()
    if item and item["completed_at"]:
        conn.execute("UPDATE items SET completed_at = NULL WHERE id = ?", (item["id"],))


def _unsettle(conn, att) -> bool:
    """Part of the caller's transaction. Undo an applied grade's effects, if nothing has
    built on them since."""
    log = (
        att["review_log_id"]
        and conn.execute(
            "SELECT origin FROM review_logs WHERE id = ?", (att["review_log_id"],)
        ).fetchone()
    )
    if log and not store.undo_review(conn, att["review_log_id"], commit=False):
        return False
    if log and log["origin"] == "lesson":
        _reopen_item(conn, att["card_id"])
        reading.reopen(conn, att["card_id"])
    # Drop the retry still waiting, whether this miss or a later miss of its retry queued
    # it. Its id is kept: it may have been served and released. A served retry stays linked,
    # so setting the miss back doesn't queue it twice.
    last, waiting = _last_retry(conn, att)
    if waiting and waiting["served_at"] is None:
        conn.execute(
            f"UPDATE steps SET {TAKEN_BACK}, retry = 0 WHERE id = ?",
            (store.now().isoformat(), waiting["id"]),
        )
        conn.execute(
            "UPDATE attempts SET retry_step_id = NULL WHERE id = ?", (last["id"],)
        )
    conn.execute(
        "UPDATE attempts SET settled = 0, review_log_id = NULL WHERE id = ?",
        (att["id"],),
    )
    return True


def feedback(conn, aid: int) -> dict:
    """The attempt's grade (filled in when grading finishes) and feedback."""
    return _view(conn, _attempt(conn, aid))


def poll_feedback(conn, aid: int) -> dict:
    """Hold one HTTP poll until this process finishes grading or the learner overrides it.
    A slow job still returns pending. Other requests can proceed while the poll sleeps."""

    def ready():
        if aid not in _inflight and aid not in _probing:
            return True
        att = _attempt(conn, aid)
        if att["overridden_at"] is not None:
            return True
        checking = att["probe_answer"] is not None and att["probe_result"] is None
        return att["grade_status"] != "pending" and not checking

    with _feedback_changed:
        _feedback_changed.wait_for(ready, timeout=FEEDBACK_WAIT_SECONDS)
    return feedback(conn, aid)


def set_grade(
    conn, aid: int, grade: str | None = None, client: dict | None = None
) -> dict:
    """Override the grade, now or later from history, and log any client signals sent along.

    An applied grade is undone and re-applied when nothing has built on it since;
    otherwise only the final grade changes and `rescheduled` is false.
    """
    client = _check_client(client)
    if grade is not None and (
        not isinstance(grade, str) or grade.lower() not in GRADES
    ):
        raise ValueError(f"grade must be one of {sorted(GRADES)}")
    with _lock, conn:  # one transaction: the override, the undo and the re-apply
        out = _set_grade(conn, aid, grade, client)
    if grade is not None:
        with _feedback_changed:
            _feedback_changed.notify_all()
    return feedback(conn, aid) | out


def _set_grade(conn, aid, grade, client):
    att = _attempt(conn, aid)  # re-read under the lock
    # An answer to a question the card no longer asks (its prompt, answer or options edited
    # since) can't move the schedule of the card as it reads now: the grade is recorded,
    # nothing is re-applied. Idea-unit or explanation edits leave overrides working.
    stale = store.asked_changed(conn, att["card_id"], att["card_version"])
    updates = {k: client[k] for k in SIGNALS if client and k in client}
    if client:
        updates["client"] = json.dumps(json.loads(att["client"]) + [client])
    rescheduled = None
    if grade is not None:
        rating = GRADES[grade.lower()]
        if (
            att["final"] is not None
            and rating == Rating(att["final"])
            and att["probe"]
            and att["probe_result"] is None
        ):
            # Picking the grade it has while a follow-up is open: keep it over the check.
            updates["overridden_at"] = store.now().isoformat()
        elif att["final"] is None or rating != Rating(att["final"]):
            updates |= {"final": int(rating), "overridden_at": store.now().isoformat()}
            log = (
                att["review_log_id"]
                and conn.execute(
                    "SELECT origin FROM review_logs WHERE id = ?",
                    (att["review_log_id"],),
                ).fetchone()
            )
            # One pass for another changes nothing applied, unless it was an FSRS review:
            # a graduation always uses Good, and a passing retry has no effect. Hard right
            # only under another reading isn't a pass for a card not yet scheduled (_apply).
            passes = lambda r: (
                r != Rating.Again and not (att["other_reading"] and r == Rating.Hard)
            )
            same_effect = (
                att["final"] is not None
                and passes(Rating(att["final"]))
                and passes(rating)
                and not (log and log["origin"] == "review")
            )
            if stale:
                rescheduled = False
            elif att["settled"] and not same_effect:
                rescheduled = _unsettle(conn, att)
    if updates:
        conn.execute(
            f"UPDATE attempts SET {', '.join(f'{k} = ?' for k in updates)}"
            " WHERE id = ?",
            (*updates.values(), aid),
        )
    if rescheduled is not False:
        _apply(conn, aid, overriding=grade is not None)
    return {"rescheduled": rescheduled} if rescheduled is not None else {}


def _feedback_marks(conn, card, att):
    """The marks to show, whether a required idea is missing, and the details left out.
    A left-out detail isn't among the marks, so no client can show it as missing."""
    marks, _, incomplete, details = _attempt_ideas(conn, card, att)
    names = {grading._norm(d) for d in details}
    if names:
        marks = [m for m in marks if grading._norm(m["unit"]) not in names]
    return marks, incomplete, details


def _result(conn, card, att):
    """The one result every client shows. Hard alone can be a hesitant pass, a right pick or
    a near miss, so the grader's result for a close answer decides. Grades recorded without
    one are Almost when they state some of the required ideas, but not all."""
    if att["final"] is None:
        return None
    if att["final"] == Rating.Again:
        return "incorrect"
    if att["final"] != Rating.Hard:
        return "correct"
    if att["result"]:
        return att["result"]
    marks, required, incomplete, _ = _attempt_ideas(conn, card, att)
    if not incomplete:
        return "correct"
    stated = len(grading._unmarked(required, marks)) < len(required)
    return "almost" if stated else "incorrect"


def _attempt_ideas(conn, card, att):
    """Include required ideas the grader skipped, without changing the stored marks.
    Returns the marks, the required ideas, whether one is missing, and the details left out."""
    marks = json.loads(att["idea_units"] or "null")
    if att["other_reading"] or card["kind"] != "free" or marks is None:
        return marks, [], False, []
    # An explanation edit leaves the original requirements intact. If the
    # requirements changed, use only the ideas recorded with this attempt.
    probe = json.loads(att["probe"] or "{}")
    units = json.loads(card["idea_units"])
    if "required" in probe:
        units = probe["required"]
    elif (
        card["version"] != att["card_version"]
        and conn.execute(
            "SELECT 1 FROM card_versions WHERE card_id = ? AND version > ?"
            " AND json_type(content, '$.idea_units') IS NOT NULL LIMIT 1",
            (att["card_id"], att["card_version"]),
        ).fetchone()
    ):
        units = []
    required = grading._required(units, marks)
    details = grading.missing_details(units, marks)
    if att["proposed"] != Rating.Hard:
        return marks, required, False, details
    missing = grading._unmarked(required, marks)
    named = {grading._norm(m["unit"]) for m in marks}
    for unit in missing:
        if grading._norm(unit) not in named:
            marks.append({"unit": unit, "present": False})
    return marks, required, bool(missing), details


def _clarity(att, guess=None):
    """Repeat the original wording advice only after questions have closed."""
    if guess or not att["clarity"] or (att["probe"] and not att["probe_result"]):
        return None
    try:
        value = json.loads(att["clarity"])
    except (ValueError, TypeError):
        return None
    return grading.clarity_feedback(value, att["answer"], "")


def _view(conn, att) -> dict:
    from learn import repairs

    step = _step(conn, att["step_id"])
    card = taps.asked(conn, att["card_id"], step)
    guess = step and _guess(step)
    if step and reading.held(
        conn, step
    ):  # its answer waits for the section to be passed
        guess = {"answer": None}
    log = (
        att["review_log_id"]
        and conn.execute(
            "SELECT * FROM review_logs WHERE id = ?", (att["review_log_id"],)
        ).fetchone()
    )
    marks, incomplete, details = _feedback_marks(conn, card, att)
    name = lambda r: r is not None and Rating(r).name.lower() or None
    return {
        "attempt_id": att["id"],
        "grade_status": att["grade_status"],
        "proposed": name(att["proposed"]),
        "final": name(att["final"]),
        # correct, almost or incorrect; null until there is a grade.
        "result": _result(conn, card, att),
        "needs_grade": att["grade_status"] == "failed" and att["final"] is None,
        "applied": bool(att["settled"]),
        "note": att["reason"],
        "clarity": _clarity(att, guess),
        "tutor_question": None if guess else lessons.tutor_question(card, att),
        "repair_available": not guess and repairs.available(conn, card, att, step),
        "idea_units": marks,
        "details": details,  # left out, but not asked for: an addition, not a correction
        "incomplete": incomplete,
        "other_reading": att["other_reading"],
        "answer": att["answer"],
        "reference": guess["answer"] if guess else card["answer"],
        "explanation": "" if guess else card["explanation"],
        "held": bool(step) and reading.held(conn, step),  # as submit says it
        "graduated": bool(log and log["origin"] == "lesson"),
        "next_review": log and json.loads(card["fsrs_card"])["due"],
        # A follow-up question on a close answer (answer_probe). Status: open (waiting for
        # his reply), checking, right, wrong, failed (couldn't check), skipped (moved on).
        "probe": att["probe"]
        and {
            "question": json.loads(att["probe"])["question"],
            "answer": att["probe_answer"],
            "status": att["probe_result"]
            or ("checking" if att["probe_answer"] else "open"),
        },
    }


CLOSING = "Closing questions"


def lesson_bar(conn, lesson_id: int | None = None) -> dict | None:
    """A lesson's progress bar for the client: its target, and per item, then the closing
    block, the share of its scripted steps already served. Shares, never counts.
    Without an id, the lesson a session serves next (lesson_ahead), with `opens`: "now"
    or "tomorrow", and `budget`: the gate's forecast and budget (fits); None when there is
    none."""
    if lesson_id is None:
        lesson_id, today = lesson_ahead(conn)
        if (
            lesson_id is None
        ):  # only a lesson card's retry left: _pick serves those any time
            row = conn.execute(
                "SELECT i.lesson_id FROM steps s JOIN items i ON i.id = s.item_id"
                " WHERE s.retry = 1 AND s.served_at IS NULL ORDER BY s.id"
                " LIMIT 1"
            ).fetchone()
            lesson_id, today = (row[0], True) if row else (None, False)
        if lesson_id is None:
            return None
        gate = fits(conn, _new_cards(conn, lesson_id))
        del gate["fits"]
        return lesson_bar(conn, lesson_id) | {
            "opens": "now" if today else "tomorrow",
            "budget": gate,
        }
    target = conn.execute(
        "SELECT target FROM lessons WHERE id = ?", (lesson_id,)
    ).fetchone()
    if target is None:
        raise KeyError(lesson_id)
    segments = [
        {"title": CLOSING if r["final_block"] else r["title"], "share": r["share"]}
        for r in conn.execute(
            "SELECT s.final_block, min(i.title) AS title, avg(s.served_at IS NOT NULL)"
            " AS share FROM steps s JOIN items i ON i.id = s.item_id"
            " WHERE s.lesson_id = ? GROUP BY s.final_block,"
            " CASE WHEN s.final_block THEN 0 ELSE i.idx END"
            " ORDER BY s.final_block, min(i.idx)",
            (lesson_id,),
        )
    ]
    return {"lesson_id": lesson_id, "title": target[0], "segments": segments}


def step_lesson_bar(conn, step_id: int) -> dict | None:
    """The bar of the lesson a step belongs to: its own or, for a retry of a lesson
    question, its item's lesson. None for reviews."""
    row = conn.execute(
        "SELECT coalesce(s.lesson_id, i.lesson_id) FROM steps s LEFT JOIN items i"
        " ON i.id = s.item_id WHERE s.id = ?",
        (step_id,),
    ).fetchone()
    return lesson_bar(conn, row[0]) if row and row[0] else None
