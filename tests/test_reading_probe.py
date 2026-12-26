"""The reviewer's adversarial probe from PR #44 (independent of test_reading's simulations),
extended to the import's full reveals graph (#47): months of messy reading, checking every
served card against every pair in book_card_reveals.

    PROBE_SEEDS=50 PROBE_FROM=1 PROBE_DAYS=60 uv run pytest tests/test_reading_probe.py

PROBE_MUTATE=order|noheld|noretryfilter breaks the code under test, to show the probe
catches it."""

import os
import random
import re
from datetime import datetime, timedelta, timezone

import pytest

from learn import books, grading, reading, session, store
from test_books import CONTENT

TOKEN = re.compile(r"\{(ch|vol):")
SEEDS = int(os.environ.get("PROBE_SEEDS", "3"))
DAYS = int(os.environ.get("PROBE_DAYS", "60"))


def walk_strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from walk_strings(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from walk_strings(v)


@pytest.mark.parametrize(
    "seed",
    range(
        int(os.environ.get("PROBE_FROM", "1")),
        int(os.environ.get("PROBE_FROM", "1")) + SEEDS,
    ),
)
def test_probe(conn, fake, monkeypatch, seed):
    books.import_book(conn, CONTENT)
    book = conn.execute("SELECT * FROM books").fetchone()
    rng = random.Random(seed)
    t0 = datetime(2026, 11, 1, 3, tzinfo=timezone.utc)
    clock = [t0]
    monkeypatch.setattr(store, "now", lambda: clock[0])
    real_grade = grading.grade
    if os.environ.get("PROBE_MUTATE") == "order":
        monkeypatch.setattr(
            reading,
            "ORDER",
            ("line_finish", "recall", "concept", "line_who", "line_why"),
        )
    if os.environ.get("PROBE_MUTATE") == "noheld":
        monkeypatch.setattr(reading, "held_back", lambda conn: set())
    if os.environ.get("PROBE_MUTATE") == "noretryfilter":
        orig_open = session._open_retries

        def no_held_retries(c, sid, serial, rows):
            real = reading.held_back
            reading.held_back = lambda conn: set()
            try:
                return orig_open(c, sid, serial, rows)
            finally:
                reading.held_back = real

        monkeypatch.setattr(session, "_open_retries", no_held_retries)

    def flaky_grade(card, given):  # sometimes grading gives up: a late manual grade
        if random.Random(f"{seed}-{card['id']}-{given}-{clock[0]}").random() < 0.08:
            return {
                "proposed": None,
                "reason": "gave up",
                "idea_units": [],
                "model": "x",
                "prompt_version": "x",
            }
        return real_grade(card, given)

    monkeypatch.setattr(grading, "grade", flaky_grade)

    # Independent view of the data: which card reveals which, roles, kinds, sections.
    rows = conn.execute(
        "SELECT b.card_id, b.section_id, b.role, c.kind FROM book_cards b"
        " JOIN cards c ON c.id = b.card_id"
    ).fetchall()
    role = {r["card_id"]: r["role"] for r in rows}
    kind = {r["card_id"]: r["kind"] for r in rows}
    sec_of = {r["card_id"]: r["section_id"] for r in rows}
    reveals = {}
    for a, b in conn.execute("SELECT card_id, revealed_id FROM book_card_reveals"):
        reveals.setdefault(a, []).append(b)
    assert sum(map(len, reveals.values())) > 2 * sum(
        r == "line_finish" for r in role.values()
    )
    answered = {}  # card -> times I submitted an answer (my own record)
    problems = []
    live = {}  # sid -> {"section": id|None, "open": step|None}
    pending_manual = set()
    answers_by_card = {}  # preview card -> raw answer (for leak checks)
    for r in conn.execute(
        "SELECT c.id, c.answer FROM cards c JOIN book_cards b ON"
        " b.card_id = c.id WHERE b.role = 'preview'"
    ):
        answers_by_card[r[0]] = books.render(book, r[1])
    my_attempts = []

    def passed(section_id):
        return bool(
            conn.execute(
                "SELECT 1 FROM passed_sections WHERE section_id = ?", (section_id,)
            ).fetchone()
        )

    def check_tokens(where, obj):
        for s in walk_strings(obj):
            if TOKEN.search(s):
                problems.append(("raw token", where, s[:80]))

    def check_leak(where, card_id, obj):
        if card_id in answers_by_card and not passed(sec_of[card_id]):
            ans = answers_by_card[card_id]
            for k in ("reference", "explanation"):
                if isinstance(obj, dict) and obj.get(k) and ans.strip() in obj[k]:
                    problems.append(("held answer leaked", where, card_id))

    def check_rule(sid, step):
        """Every card a served card reveals was answered since it last came due. A guess
        question is asked before reading, so its answer waits: the guesses step showing
        it. A multiple-choice recall card not in reviews yet holds nothing (its break never
        asks it; #47's comment for the learner)."""
        if step["kind"] == "guesses":
            sec = reading.section_of(conn, sid)
            cards = [
                c for c in reveals if role.get(c) == "preview" and sec_of[c] == sec
            ]
        elif role.get(step.get("card_id")) == "preview":
            return
        else:
            cards = [step.get("card_id")]
        now = clock[0].isoformat()
        for cid in cards:
            for f in reveals.get(cid, []):
                fc = store.get_card(conn, f)
                if role[f] == "recall" and kind[f] == "mc" and fc["fsrs_card"] is None:
                    continue
                got = answered.get(f, [])
                if not got:
                    problems.append(
                        ("reveal before revealed ever answered", sid, cid, f, now)
                    )
                elif (
                    fc["due"] is not None and fc["due"] <= now and max(got) < fc["due"]
                ):
                    problems.append(
                        (
                            "reveal while revealed due unanswered",
                            sid,
                            cid,
                            f,
                            now,
                            fc["due"],
                        )
                    )

    def check_dupe(sid, step):
        cid = step.get("card_id")
        if cid is None:
            return
        other = conn.execute(
            "SELECT session_id FROM steps WHERE card_id = ? AND served_at IS"
            " NOT NULL AND done_at IS NULL AND session_id != ? AND id NOT IN"
            " (SELECT step_id FROM attempts)",
            (cid, sid),
        ).fetchall()
        is_retry = conn.execute(
            "SELECT retry FROM steps WHERE id = ?", (step["step_id"],)
        ).fetchone()[0]
        if (
            other
            and not (live[sid]["section"] is None and is_retry)
            and (
                live[sid]["section"]
                or any(reading.section_of(conn, o[0]) for o in other)
            )
        ):
            problems.append(
                (
                    "card open unanswered in two sessions",
                    sid,
                    cid,
                    [o[0] for o in other],
                    role.get(cid),
                    [
                        dict(r)
                        for r in conn.execute(
                            "SELECT s.id, s.session_id, s.kind, s.retry, s.served_at, s.done_at,"
                            " s.lesson_id, b.section_id AS brk, x.ended_at, x.last_seen_at"
                            " FROM steps s LEFT JOIN book_sessions b ON b.session_id ="
                            " s.session_id LEFT JOIN sessions x ON x.id = s.session_id"
                            " WHERE s.card_id = ? ORDER BY s.id",
                            (cid,),
                        )
                    ],
                    clock[0].isoformat(),
                    store.get_card(conn, cid)["fsrs_card"] is None,
                )
            )

    def check_offered():
        v = reading.view(conn, book["id"])
        for s in v["sections"]:
            if s["passed"] and not s["joined"]:
                unf = conn.execute(
                    "SELECT count(*) FROM book_cards b JOIN cards c ON c.id = b.card_id WHERE"
                    " b.section_id = ? AND b.role IN ('line_finish','recall','line_who',"
                    "'line_why','concept') AND c.fsrs_card IS NULL AND NOT (b.role='recall'"
                    " AND c.kind='mc')",
                    (s["section_id"],),
                ).fetchone()[0]
                if unf and not s["break"]:
                    problems.append(
                        (
                            "unfinished break not offered",
                            s["section_id"],
                            unf,
                            clock[0].isoformat(),
                        )
                    )
            # The summary paraphrases its section: only once each card of it is answered.
            unanswered = [
                c
                for c, sec in sec_of.items()
                if sec == s["section_id"]
                and role[c] not in ("preview", "vocab")
                and c not in answered
            ]
            if s["summary"] and unanswered:
                problems.append(
                    (
                        "summary before its cards were answered",
                        s["section_id"],
                        unanswered[:3],
                        clock[0].isoformat(),
                    )
                )
        check_tokens("view", v)
        return v

    def serve(sid):
        st = live[sid]
        try:
            step = session.next_step(conn, sid)
        except session.NeedsGrade as e:
            pending_manual.add(e.attempt_id)
            return "needs"
        if step is None:
            st["open"] = None
            return None
        check_tokens("next", step)
        check_rule(sid, step)
        if step["kind"] == "question":
            check_leak("next", step["card_id"], step)
            check_dupe(sid, step)
            if st["section"] is None and role.get(step["card_id"]) == "preview":
                problems.append(("normal session served a guess", sid, step["card_id"]))
        if (
            st["section"] is not None
            and st["was_passed"]
            and step.get("step_id") not in st.setdefault("seen", set())
        ):
            st["seen"].add(step.get("step_id"))
            rank = {
                "line_finish": 0,
                "recall": 1,
                "guesses": 1.5,
                "line_who": 2,
                "line_why": 3,
                "concept": 4,
                "preview": 5,
            }
            r = (
                "guesses"
                if step["kind"] == "guesses"
                else role.get(step.get("card_id"))
            )
            row = conn.execute(
                "SELECT retry FROM steps WHERE id = ?", (step["step_id"],)
            ).fetchone()
            # A card in reviews asked again first (a resumed break), and a card that waited
            # for the cards it reveals (or guesses whose answers do), may come out of order.
            refresh = (
                step.get("card_id")
                and conn.execute(
                    "SELECT 1 FROM review_logs WHERE card_id = ?",
                    (step.get("card_id"),),
                ).fetchone()
            )
            waited = (
                step.get("card_id") in reveals
                or r == "guesses"
                and any(
                    role.get(c) == "preview" and sec_of[c] == st["section"]
                    for c in reveals
                )
            )
            if not row[0] and not refresh and not waited and r is not None:
                if rank[r] < st.get("rank", -1):
                    problems.append(
                        (
                            "break order",
                            sid,
                            r,
                            st.get("last"),
                            clock[0].isoformat(),
                            step.get("card_id"),
                        )
                    )
                st["rank"], st["last"] = max(rank[r], st.get("rank", -1)), r
        st["open"] = step
        return step

    def answer(sid, miss):
        step = live[sid]["open"]
        if not step or step["kind"] != "question":
            return
        card = reading.shown(conn, store.get_card(conn, step["card_id"]))
        if miss:
            text = "no idea"
        elif step.get("type") == "mc":
            text = (
                step["options"][0]
                if step.get("guess") and not step.get("role")
                else card["answer"]
            )
            if text not in step["options"]:
                text = step["options"][0]
        else:
            text = "right"
        try:
            fb = session.submit(conn, sid, step["step_id"], text)
        except session.Answered:
            return
        answered.setdefault(step["card_id"], []).append(clock[0].isoformat())
        check_tokens("submit", fb)
        check_leak("submit", step["card_id"], fb)
        my_attempts.append(fb["attempt_id"])
        if step["card_id"] in answers_by_card:
            check_leak(
                "feedback", step["card_id"], session.feedback(conn, fb["attempt_id"])
            )
        if rng.random() < 0.6:
            session.drain()
        live[sid]["open"] = None

    def start(section=None):
        replaces = rng.choice(list(live)) if live and rng.random() < 0.3 else None
        try:
            sid = session.start(conn, replaces=replaces, section=section)
        except LookupError:
            return None
        if replaces is not None:
            live.pop(replaces, None)
        live[sid] = {
            "section": section,
            "open": None,
            "was_passed": section is not None and passed(section),
        }
        return sid

    def drive(sid, careless):
        for _ in range(rng.randint(1, 40) if careless else 10_000):
            step = serve(sid)
            if step == "needs":
                session.drain()
                for aid in list(pending_manual):
                    session.set_grade(conn, aid, rng.choice(["again", "good", "hard"]))
                    pending_manual.discard(aid)
                continue
            if step is None:
                return
            if step["kind"] != "question":
                continue
            if careless and rng.random() < 0.06:
                return  # killed with a question open
            answer(sid, careless and rng.random() < 0.3)
            if (
                careless
                and live[sid]["section"]
                and role.get(step["card_id"]) == "recall"
                and rng.random() < 0.3
            ):
                return  # quits a break after its finish cards
            if careless and rng.random() < 0.04 and my_attempts:
                session.drain()
                try:
                    session.set_grade(
                        conn, rng.choice(my_attempts), rng.choice(["again", "good"])
                    )
                except Exception as e:  # noqa: BLE001
                    problems.append(("override raised", repr(e)))
            if careless and rng.random() < 0.05:
                clock[0] += timedelta(minutes=rng.choice([1, 5, 31, 90]))

    def day(d, careless):
        cap = rng.choice([100, 100, 10, 3, 1]) if careless else 100
        monkeypatch.setattr(session, "DAILY_REVIEW_CAP", cap)
        monkeypatch.setattr(session, "BUDGET_START", max(1, cap // 10))
        for hour in sorted(
            rng.uniform(0, 24) for _ in range(rng.randint(1, 4) if careless else 1)
        ):
            clock[0] = t0 + timedelta(days=d, hours=hour if careless else 12)
            if careless and rng.random() < 0.2:
                ch = reading.view(conn, book["id"])["bookmark"]
                target = (
                    ch + rng.choice([-3, 2, 6, 6, 12, 20])
                    if ch
                    else (rng.choice([20, 30, 40]) if seed % 2 == 0 else 6)
                )
                try:
                    reading.move_bookmark(conn, book["id"], max(0, min(target, 61)))
                except ValueError:
                    pass
            v = check_offered()
            secs = [s["section_id"] for s in v["sections"] if s["break"]]
            # sometimes start two breaks of one section at once and interleave them
            if secs and careless and rng.random() < 0.3:
                a, b = start(secs[0]), start(secs[0])
                for _ in range(rng.randint(2, 12)):
                    sid = rng.choice([x for x in (a, b) if x in live] or [None])
                    if sid is None:
                        break
                    st = serve(sid)
                    if st and st != "needs" and st["kind"] == "question":
                        answer(sid, rng.random() < 0.3)
            # a normal session running alongside a break
            if careless and rng.random() < 0.3:
                n = start()
                if secs:
                    b = start(rng.choice(secs))
                    for _ in range(rng.randint(2, 15)):
                        sid = rng.choice([x for x in (n, b) if x in live])
                        st = serve(sid)
                        if st and st != "needs" and st["kind"] == "question":
                            answer(sid, rng.random() < 0.3)
            # resume an old (maybe abandoned, maybe idle) session
            if careless and live and rng.random() < 0.3:
                drive(rng.choice(list(live)), careless)
            for s in secs:
                if not careless or rng.random() < 0.8:
                    drive(start(s) or 0, careless) if s else None
            n = start()
            drive(n, careless)
            if careless and rng.random() < 0.3 and n in live:
                session.end(conn, n)
                live.pop(n, None)
            # a random section id: sections without a break must refuse
            if careless and rng.random() < 0.1:
                start(rng.choice(list(sec_of.values())))

    live_drive = drive

    def safe_drive(sid, careless):
        if sid in live:
            live_drive(sid, careless)

    drive = safe_drive  # noqa: F811

    away = 0
    for d in range(DAYS):
        if away:
            away -= 1
            continue
        if rng.random() < 0.08:
            away = rng.randint(2, 12)
        day(d, True)
    session.drain()
    for aid in [
        r[0]
        for r in conn.execute(
            "SELECT id FROM attempts WHERE grade_status = 'failed' AND final IS NULL"
        )
    ]:
        session.set_grade(conn, aid, "good")
    for sid in list(live):
        session.end(conn, sid)
    live.clear()
    monkeypatch.setattr(grading, "grade", real_grade)
    reading.move_bookmark(conn, book["id"], 61)
    for d in range(DAYS, DAYS + 45):
        day(d, False)
        for sid in list(live):
            session.end(conn, sid)
        live.clear()
    session.drain()
    v = check_offered()
    stranded = conn.execute(
        "SELECT count(*) FROM steps WHERE retry = 1 AND served_at IS NULL"
    ).fetchone()[0]
    if stranded:
        problems.append(("retries stranded", stranded))
    if any(s["break"] for s in v["sections"]):
        problems.append(
            (
                "break still offered",
                [s["section_id"] for s in v["sections"] if s["break"]],
            )
        )
    left = conn.execute(
        "SELECT b.section_id, b.role, count(*) FROM book_cards b JOIN cards c ON c.id ="
        " b.card_id JOIN passed_sections p ON p.section_id = b.section_id WHERE"
        " c.fsrs_card IS NULL AND b.role IN ('line_finish','recall','line_who','line_why',"
        "'concept') GROUP BY 1, 2"
    ).fetchall()
    if left:
        problems.append(("cards never in FSRS", [tuple(r) for r in left]))
    fin = conn.execute(
        "SELECT count(*) FROM passed_sections WHERE joined = 0 AND finished_at"
        " IS NOT NULL"
    ).fetchone()[0]
    nj = conn.execute(
        "SELECT count(*) FROM passed_sections WHERE joined = 0"
    ).fetchone()[0]
    if fin != nj:
        problems.append(("breaks unfinished", fin, nj))
    stats = dict(
        served=conn.execute(
            "SELECT count(*) FROM steps WHERE served_at IS NOT NULL"
        ).fetchone()[0],
        break_sessions=conn.execute("SELECT count(*) FROM book_sessions").fetchone()[0],
        revealers_served=conn.execute(
            "SELECT count(*) FROM steps s WHERE s.served_at IS NOT NULL AND s.card_id IN (SELECT card_id FROM book_card_reveals)"
        ).fetchone()[0],
        retries=conn.execute("SELECT count(*) FROM steps WHERE retry = 1").fetchone()[
            0
        ],
        joined=conn.execute(
            "SELECT count(*) FROM passed_sections WHERE joined = 1"
        ).fetchone()[0],
        finished=fin,
        overrides=conn.execute(
            "SELECT count(*) FROM attempts WHERE overridden_at IS NOT NULL"
        ).fetchone()[0],
        manual=conn.execute(
            "SELECT count(*) FROM attempts WHERE reason = 'gave up'"
        ).fetchone()[0],
        refresh=conn.execute(
            "SELECT count(*) FROM steps s JOIN book_sessions k ON k.session_id = s.session_id JOIN review_logs l ON l.attempt_id IN (SELECT id FROM attempts WHERE step_id = s.id) WHERE l.origin = 'review'"
        ).fetchone()[0],
    )
    print("STATS", seed, stats)
    assert stats["revealers_served"] > 100
    assert problems == [], problems[:20]
