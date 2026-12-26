import json
import sqlite3
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fsrs import Card, Rating, State

from learn import store, streak


def test_db_path_from_env(tmp_path, monkeypatch):
    monkeypatch.setenv("LEARN_DB", str(tmp_path / "x" / "y.db"))
    assert store.db_path() == tmp_path / "x" / "y.db"
    store.connect()
    assert (tmp_path / "x" / "y.db").exists()


def test_connect_closes_what_it_opened_when_setup_fails(monkeypatch):
    opened, real = [], sqlite3.connect
    monkeypatch.setattr(
        sqlite3, "connect", lambda *a, **kw: opened.append(real(*a, **kw)) or opened[-1]
    )
    monkeypatch.setattr(
        store, "SCHEMA", "not sql"
    )  # as a lock timeout would, after the open
    with pytest.raises(sqlite3.OperationalError):
        store.connect()
    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        opened[0].execute("SELECT 1")


def test_connect_raises_a_lock_held_while_it_adds_a_column(tmp_path, monkeypatch):
    """#55: only "another connection added it first" is swallowed, not "database is locked"."""
    path = tmp_path / "old.db"
    store.connect(path).close()
    monkeypatch.setattr(
        store, "ADDED_COLUMNS", store.ADDED_COLUMNS + [("settings", "extra")]
    )
    real, other, before_alter = sqlite3.connect, sqlite3.connect(path), []

    class Conn(sqlite3.Connection):
        def execute(self, sql, *a):
            if sql.startswith("ALTER TABLE"):
                before_alter.pop()()
            return super().execute(sql, *a)

    monkeypatch.setattr(
        sqlite3,
        "connect",
        lambda p, **kw: real(p, **kw | {"timeout": 0.1}, factory=Conn),
    )
    # Another writer holds the lock past the timeout: connect() fails, never a half schema.
    before_alter.append(lambda: other.execute("BEGIN IMMEDIATE"))
    with pytest.raises(sqlite3.OperationalError, match="locked"):
        store.connect(path)
    other.rollback()
    # Another connection added it first: that one is fine.
    before_alter.append(
        lambda: other.execute("ALTER TABLE settings ADD COLUMN extra TEXT")
    )
    conn = store.connect(path)
    assert "extra" in {r[1] for r in conn.execute("PRAGMA table_info(settings)")}


def test_added_card_waits_outside_reviews(conn):
    cid = store.add_card(conn, "Q", "A", "src", idea_units=["u"], source_span="span")
    assert store.due_cards(conn, store.now() + timedelta(days=365)) == []
    card = store.get_card(conn, cid)
    assert (json.loads(card["idea_units"]), card["source_span"], card["version"]) == (
        ["u"],
        "span",
        1,
    )


def test_first_review_lets_fsrs_set_interval(conn):
    t0 = store.now()
    cid = store.add_card(conn, "Q", "A", "src")
    card, log_id = store.record_review(
        conn, cid, Rating.Good, "", at=t0, origin="lesson"
    )
    # FSRS's own first Good interval, with no minute-long learning steps.
    assert card.state == State.Review and card.due - t0 == timedelta(days=2)
    log = conn.execute("SELECT * FROM review_logs WHERE id = ?", (log_id,)).fetchone()
    assert (log["origin"], log["prev_card"], log["card_version"]) == ("lesson", None, 1)
    assert store.due_cards(conn, t0 + timedelta(days=1)) == []
    assert len(store.due_cards(conn, t0 + timedelta(days=2))) == 1


def test_same_source_and_prompt_is_not_duplicated(conn):
    assert store.add_card(conn, "Q", "A", "src")
    assert store.add_card(conn, "Q", "A2", "src") is None
    assert store.add_card(conn, "Q", "A", "other")


def test_a_review_is_a_pass_or_a_fail(conn):
    t1 = store.now()
    dues = {}
    for rating in (Rating.Again, Rating.Good):
        cid = store.add_card(conn, rating.name, "A", "src")
        dues[rating] = store.record_review(conn, cid, rating, "", at=t1)[0].due
    assert t1 + timedelta(days=1) <= dues[Rating.Again] < dues[Rating.Good]
    # Nothing else is saved, whoever calls it.
    before = [tuple(r) for r in conn.execute("SELECT * FROM cards")]
    for rating in (Rating.Hard, Rating.Easy):
        with pytest.raises(ValueError, match="Again or Good"):
            store.record_review(conn, cid, rating, "")
    assert [tuple(r) for r in conn.execute("SELECT * FROM cards")] == before
    assert conn.execute("SELECT count(*) FROM review_logs").fetchone()[0] == 2


def test_due_cards_lowest_retrievability_first(conn):
    t0 = store.now() - timedelta(days=30)
    weak = store.add_card(conn, "weak", "A", "s")
    strong = store.add_card(conn, "strong", "A", "s")
    store.record_review(conn, strong, Rating.Good, "", at=t0)
    store.record_review(conn, weak, Rating.Again, "", at=t0)
    assert [r["prompt"] for r in store.due_cards(conn)] == ["weak", "strong"]
    assert [r["prompt"] for r in store.due_cards(conn, limit=1)] == ["weak"]


def test_undo_review_only_latest(conn):
    cid = store.add_card(conn, "Q", "A", "src")
    _, first = store.record_review(conn, cid, Rating.Good, "")
    before = store.get_card(conn, cid)["fsrs_card"]
    _, second = store.record_review(conn, cid, Rating.Again, "")
    assert not store.undo_review(conn, first)
    assert store.undo_review(conn, second)
    assert store.get_card(conn, cid)["fsrs_card"] == before
    assert store.undo_review(conn, first)
    assert store.get_card(conn, cid)["fsrs_card"] is None


def test_cosmetic_edit_keeps_state_content_edit_resets(conn):
    cid = store.add_card(conn, "What is X?", "It is Y.", "src")
    store.record_review(conn, cid, Rating.Good, "")
    state = store.get_card(conn, cid)["fsrs_card"]

    assert not store.edit_card(conn, cid, prompt="what is  x?", explanation="new words")
    card = store.get_card(conn, cid)
    assert (card["fsrs_card"], card["version"], card["prompt"]) == (
        state,
        2,
        "what is  x?",
    )

    assert store.edit_card(conn, cid, answer="It is Z.")
    card = store.get_card(conn, cid)
    assert card["version"] == 3 and json.loads(card["fsrs_card"])["stability"] is None
    versions = conn.execute("SELECT version, reset FROM card_versions ORDER BY version")
    assert [tuple(r) for r in versions] == [(2, 0), (3, 1)]
    _, log_id = store.record_review(conn, cid, Rating.Good, "")
    assert (
        conn.execute(
            "SELECT card_version FROM review_logs WHERE id = ?", (log_id,)
        ).fetchone()[0]
        == 3
    )


def test_state_persists_across_connections(conn):
    cid = store.add_card(conn, "Q", "A", "src")
    store.record_review(conn, cid, Rating.Good, "")
    conn.close()
    row = store.connect().execute("SELECT fsrs_card FROM cards").fetchone()
    assert json.loads(row["fsrs_card"])["stability"] is not None


def test_import_concepts_read_only_and_upserts(tmp_path, conn, monkeypatch):
    srs = tmp_path / "srs.db"
    src = sqlite3.connect(srs)
    src.executescript("""CREATE TABLE concepts (id INTEGER PRIMARY KEY, name TEXT NOT NULL
        COLLATE NOCASE UNIQUE, state TEXT NOT NULL, created_at TEXT NOT NULL,
        dismissed_at TEXT, dismissed_reason TEXT);
        INSERT INTO concepts (name, state, created_at, dismissed_at) VALUES
        ('Closures', 'known', 'x', NULL), ('Monads', 'learnable', 'x', NULL),
        ('Gone', 'known', 'x', '2026-01-01');""")
    src.commit()
    src.close()
    opened = []
    real = sqlite3.connect
    monkeypatch.setattr(
        sqlite3, "connect", lambda *a, **k: opened.append(a[0]) or real(*a, **k)
    )
    assert store.import_concepts(conn, srs) == 2
    assert opened == [f"file:{srs}?mode=ro"]
    assert store.known_concepts(conn) == ["Closures"]

    src = real(srs)
    src.execute("UPDATE concepts SET state = 'known' WHERE name = 'Monads'")
    src.commit()
    src.close()
    store.import_concepts(conn, srs)
    assert store.known_concepts(conn) == ["Closures", "Monads"]
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == 0


def old_app_db(path):
    """The old app's cards and reviews tables, as much of them as the port reads."""
    src = sqlite3.connect(path)
    src.executescript("""CREATE TABLE cards (id INTEGER PRIMARY KEY, prompt TEXT NOT NULL,
        reference TEXT NOT NULL, source TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL,
        fsrs_state TEXT NOT NULL, due TEXT NOT NULL, retired_at TEXT,
        clarification TEXT NOT NULL DEFAULT '');
        CREATE TABLE reviews (id INTEGER PRIMARY KEY, card_id INTEGER NOT NULL, ts TEXT NOT NULL,
        rating INTEGER NOT NULL, answer_text TEXT NOT NULL DEFAULT '', latency_ms INTEGER);""")
    state = Card(due=datetime(2026, 10, 1, tzinfo=UTC))
    state, _ = store.scheduler.review_card(
        state, Rating.Good, datetime(2026, 9, 1, tzinfo=UTC)
    )
    fresh = Card(due=datetime(2026, 9, 27, tzinfo=UTC))  # Learning, never reviewed
    rows = [
        ("Due?", "yes", "lesson: X", "2026-10-01T00:00:00+00:00", None, "why", state),
        ("Retired?", "yes", "x", "2026-10-01T00:00:00+00:00", "2026-10-02", "", state),
        ("Later?", "yes", "x", "2027-01-01T00:00:00+00:00", None, "", state),
        ("  due? ", "dup", "y", "2026-10-02T00:00:00+00:00", None, "", state),
        ("Already here", "yes", "x", "2026-10-03T00:00:00+00:00", None, "", state),
        ("Never reviewed?", "yes", "x", "2026-09-27T00:00:00+00:00", None, "", fresh),
        ("Next month?", "yes", "x", "2026-12-01T00:00:00+00:00", None, "", state),
    ]
    src.executemany(
        "INSERT INTO cards (prompt, reference, source, created_at, fsrs_state, due,"
        " retired_at, clarification) VALUES (?,?,?,'2026-08-01',?,?,?,?)",
        [(p, a, s, st.to_json(), d, r, c) for p, a, s, d, r, c, st in rows],
    )
    # "Due?" (1) was reviewed twice and "Next month?" (7) once; "Later?" (3) and "Already
    # here" (5) have only their FSRS state's last_review.
    src.executemany(
        "INSERT INTO reviews (card_id, ts, rating, answer_text, latency_ms)"
        " VALUES (?,?,?,?,?)",
        [
            (1, "2026-09-01T00:00:00+00:00", 1, "no idea", 900),
            (1, "2026-09-02T00:00:00+00:00", 3, "yes it is", 1200),
            (7, "2026-09-03T00:00:00+00:00", 4, "sure", None),
        ],
    )
    src.commit()
    src.close()
    return state


def ported(conn, prompt):
    return conn.execute("SELECT * FROM cards WHERE prompt = ?", (prompt,)).fetchone()


def port_logs(conn, prompt):
    return conn.execute(
        "SELECT l.* FROM review_logs l JOIN cards c ON c.id = l.card_id"
        " WHERE c.prompt = ?",
        (prompt,),
    ).fetchall()


AT = datetime(2026, 11, 4, 15, tzinfo=UTC)  # 09:00 in Chicago: review day Nov 4
TODAY_4AM = "2026-11-04T10:00:00+00:00"  # 04:00 Chicago, when review day Nov 4 starts


def port(conn, srs, dry_run=False):
    store.set_timezone(conn, "America/Chicago")
    return store.port_old_cards(conn, srs, dry_run=dry_run, at=AT)


def test_port_old_cards_brings_reviewed_ones_with_their_schedule(
    tmp_path, conn, monkeypatch
):
    srs = tmp_path / "srs.db"
    state = old_app_db(srs)
    store.add_card(conn, "already HERE", "A", "agent draft")
    opened = []
    real = sqlite3.connect
    monkeypatch.setattr(
        sqlite3, "connect", lambda *a, **k: opened.append(a[0]) or real(*a, **k)
    )
    cards, skipped = port(conn, srs, dry_run=True)
    assert [c["prompt"] for c in cards] == [
        "Never reviewed?",
        "Due?",
        "Next month?",
        "Later?",
    ]
    assert skipped == 2
    assert opened == [f"file:{srs}?mode=ro"]
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == 1
    assert conn.execute("SELECT count(*) FROM review_logs").fetchone()[0] == 0
    port(conn, srs)
    row = ported(conn, "Due?")
    assert (row["answer"], row["source"], row["explanation"]) == (
        "yes",
        "old app: lesson: X",
        "why",
    )
    assert (
        row["due"] == TODAY_4AM
    )  # overdue since Oct 1: spread, and first in line, so today
    assert Card.from_json(row["fsrs_card"]).stability == state.stability
    assert [r["id"] for r in store.due_cards(conn, AT)] == [row["id"]]


def test_port_writes_the_old_last_review_as_evidence(tmp_path, conn):
    srs = tmp_path / "srs.db"
    old_app_db(srs)
    port(conn, srs)
    (log,) = port_logs(conn, "Due?")
    assert (log["origin"], log["reviewed_at"], log["rating"], log["answer"]) == (
        "port",
        "2026-09-02T00:00:00+00:00",
        3,
        "yes it is",
    )
    assert log["prev_card"] is None and log["card_version"] == 1
    assert json.loads(log["fsrs_log"]) == {
        "card_id": log["card_id"],
        "rating": 3,
        "review_datetime": "2026-09-02T00:00:00+00:00",
        "review_duration": 1200,
        "original_due": "2026-10-01T00:00:00+00:00",
    }
    (log,) = port_logs(
        conn, "Later?"
    )  # no reviews row: the FSRS state's last_review, no rating
    assert (log["origin"], log["reviewed_at"], log["rating"]) == (
        "port",
        "2026-09-01T00:00:00+00:00",
        0,
    )
    assert json.loads(log["fsrs_log"])["rating"] is None
    assert "original_due" not in json.loads(log["fsrs_log"])  # not due yet: not moved
    assert conn.execute("SELECT count(*) FROM review_logs").fetchone()[0] == 4


def test_port_brings_never_reviewed_cards_as_pending(tmp_path, conn):
    srs = tmp_path / "srs.db"
    old_app_db(srs)
    cards, _ = port(conn, srs)
    assert next(c for c in cards if c["prompt"] == "Never reviewed?")["due"] is None
    row = ported(conn, "Never reviewed?")
    assert (row["fsrs_card"], row["due"]) == (None, None)
    assert port_logs(conn, "Never reviewed?") == []
    assert row["id"] not in [r["id"] for r in store.due_cards(conn, AT)]


def test_port_brings_reviewed_cards_due_later_with_their_due(tmp_path, conn):
    srs = tmp_path / "srs.db"
    old_app_db(srs)
    port(conn, srs)
    assert ported(conn, "Next month?")["due"] == "2026-12-01T00:00:00+00:00"
    assert ported(conn, "Later?")["due"] == "2027-01-01T00:00:00+00:00"
    assert ported(conn, "Retired?") is None
    due = [
        r["prompt"] for r in store.due_cards(conn, datetime(2026, 12, 2, tzinfo=UTC))
    ]
    assert "Next month?" in due and "Later?" not in due


def overdue_db(path, n):
    """old_app_db plus `n` reviewed cards long overdue, inserted newest-due first."""
    state = old_app_db(path)
    src = sqlite3.connect(path)
    dues = [
        (datetime(2026, 8, 1, tzinfo=UTC) + timedelta(hours=7 * i)).isoformat()
        for i in range(n)
    ]
    src.executemany(
        "INSERT INTO cards (prompt, reference, source, created_at, fsrs_state, due)"
        " VALUES (?, 'a', 'x', '2026-07-01', ?, ?)",
        [(f"Overdue {d}?", state.to_json(), d) for d in reversed(dues)],
    )
    src.commit()
    src.close()


def test_port_spreads_overdue_cards_a_few_a_day_oldest_first(tmp_path, conn):
    srs = tmp_path / "srs.db"
    overdue_db(srs, 56)  # with "Due?" and "Already here", 58 overdue, as live
    old = {
        r[0]: r[1:]
        for r in sqlite3.connect(srs).execute(
            "SELECT prompt, due, fsrs_state FROM cards"
        )
    }
    cards, _ = port(conn, srs)
    moved = [c for c in cards if c.get("original_due")]
    assert len(moved) == 58
    assert [c["original_due"] for c in moved] == sorted(
        old[c["prompt"]][0] for c in moved
    )
    days = [streak.review_day(datetime.fromisoformat(c["due"]), conn) for c in moved]
    assert days == sorted(days)  # oldest due, earliest new day
    per_day = Counter(days)
    assert sorted(per_day) == [date(2026, 11, 4) + timedelta(days=k) for k in range(21)]
    assert set(per_day.values()) == {2, 3} and per_day[date(2026, 11, 4)] == 3
    for c in moved:  # each lands at 04:00 local, when its review day starts
        assert (
            datetime.fromisoformat(c["due"])
            .astimezone(ZoneInfo("America/Chicago"))
            .hour
            == 4
        )
        row = ported(conn, c["prompt"])
        assert row["due"] == c["due"]
        stored, before = json.loads(row["fsrs_card"]), json.loads(old[c["prompt"]][1])
        assert stored == before | {"due": c["due"]}  # only due moves
        (log,) = port_logs(conn, c["prompt"])
        assert json.loads(log["fsrs_log"])["original_due"] == old[c["prompt"]][0]


def test_port_evens_out_old_cards_per_day_counting_ones_already_due(tmp_path, conn):
    srs = tmp_path / "srs.db"
    overdue_db(srs, 56)  # 58 overdue
    src = sqlite3.connect(srs)  # and 4 not yet due, all on Nov 10's review day
    state = src.execute(
        "SELECT fsrs_state FROM cards WHERE prompt = 'Due?'"
    ).fetchone()[0]
    src.executemany(
        "INSERT INTO cards (prompt, reference, source, created_at, fsrs_state, due)"
        " VALUES (?, 'a', 'x', '2026-07-01', ?, '2026-11-10T18:00:00+00:00')",
        [(f"Nov 10 #{i}?", state) for i in range(4)],
    )
    src.commit()
    src.close()
    cards, _ = port(conn, srs)
    day = {
        c["prompt"]: streak.review_day(datetime.fromisoformat(c["due"]), conn)
        for c in cards
        if c["due"]
    }
    moved = [day[c["prompt"]] for c in cards if c["original_due"]]
    assert moved == sorted(moved)  # still oldest first
    window = [date(2026, 11, 4) + timedelta(days=k) for k in range(21)]
    total = Counter(d for d in day.values() if d in window)
    assert sum(total.values()) == 62 and set(total.values()) == {2, 3, 4}
    assert total[date(2026, 11, 10)] == 4 and date(2026, 11, 10) not in moved
    assert max(total[d] for d in window if d != date(2026, 11, 10)) == 3
    assert all(
        ported(conn, f"Nov 10 #{i}?")["due"] == "2026-11-10T18:00:00+00:00"
        for i in range(4)
    )


def test_port_spreads_a_short_backlog_one_a_day_from_today(tmp_path, conn):
    srs = tmp_path / "srs.db"
    old_app_db(srs)  # "Due?" (Oct 1) and "Already here" (Oct 3) are overdue
    port(conn, srs)
    assert ported(conn, "Due?")["due"] == TODAY_4AM
    assert ported(conn, "Already here")["due"] == "2026-11-05T10:00:00+00:00"


def test_port_leaves_cards_not_yet_due_exactly_as_they_were(tmp_path, conn):
    srs = tmp_path / "srs.db"
    overdue_db(srs, 30)
    old = {
        r[0]: r[1:]
        for r in sqlite3.connect(srs).execute(
            "SELECT prompt, due, fsrs_state FROM cards"
        )
    }
    cards, _ = port(conn, srs)
    for prompt in ("Next month?", "Later?"):
        row = ported(conn, prompt)
        assert (row["due"], row["fsrs_card"]) == old[prompt]
        assert not next(c for c in cards if c["prompt"] == prompt).get("original_due")


def test_port_dry_run_spreads_the_same_and_writes_nothing(tmp_path, conn):
    srs = tmp_path / "srs.db"
    overdue_db(srs, 56)
    before = srs.read_bytes()
    planned, _ = port(conn, srs, dry_run=True)
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == 0
    assert port(conn, srs)[0] == planned
    assert port(conn, srs) == ([], 62)  # a second run adds nothing
    assert srs.read_bytes() == before
    assert sorted(
        p.name for p in tmp_path.iterdir() if p.name.startswith("srs.db")
    ) == ["srs.db"]


def test_port_again_adds_nothing_and_leaves_the_source_alone(tmp_path, conn):
    srs = tmp_path / "srs.db"
    old_app_db(srs)
    before = srs.read_bytes()
    cards, skipped = port(conn, srs)
    assert (len(cards), skipped) == (5, 1)
    counts = [
        conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        for t in ("cards", "review_logs")
    ]
    assert port(conn, srs) == ([], 6)
    assert [
        conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        for t in ("cards", "review_logs")
    ] == counts
    assert srs.read_bytes() == before
    assert sorted(
        p.name for p in tmp_path.iterdir() if p.name.startswith("srs.db")
    ) == ["srs.db"]


def test_empty_options_list_is_stored_as_none(conn):
    # Seen live: the model sent "options": [] on a free-recall question.
    cid = store.add_card(conn, "Q", "A", "src", options=[])
    assert store.get_card(conn, cid)["options"] is None


@pytest.mark.parametrize(
    "old, new",
    [
        ("x = x - 1", "x = x + 1"),
        ("n -= 1", "n += 1"),
        ("a < b", "a > b"),
        ("a == b", "a != b"),
    ],
)
def test_operator_changes_are_not_cosmetic(conn, old, new):
    cid = store.add_card(conn, f"What does {old} do?", old, "src")
    store.record_review(conn, cid, Rating.Good, "")
    assert store.edit_card(conn, cid, answer=new)


def test_undo_stops_at_an_edit_reset(conn):
    cid = store.add_card(conn, "Q", "A", "src")
    _, log_id = store.record_review(conn, cid, Rating.Good, "")
    store.edit_card(conn, cid, answer="B")
    fresh = store.get_card(conn, cid)["fsrs_card"]
    assert not store.undo_review(conn, log_id)
    assert store.get_card(conn, cid)["fsrs_card"] == fresh


def test_changing_choices_or_kind_resets(conn):
    cid = store.add_card(conn, "Which?", "a", "src", kind="mc", options=["a", "b", "c"])
    store.record_review(conn, cid, Rating.Good, "")
    assert not store.edit_card(conn, cid, options=["a", "b", "c"])
    assert store.edit_card(conn, cid, options=["a", "b", "d"])
    store.record_review(conn, cid, Rating.Good, "")
    assert store.edit_card(conn, cid, kind="free")


def test_asked_changed_compares_values_not_the_fields_sent(conn):
    """#83: re-sending a field unchanged, or changing only its case or spacing, is cosmetic,
    as edit_card judges it; a real change, even one later undone in part, counts."""
    cid = store.add_card(
        conn,
        "What is X?",
        "It is Y.",
        "src",
        kind="mc",
        options=["It is Y.", "It is Z."],
    )
    store.edit_card(
        conn,
        cid,
        keep_state=True,
        prompt="what is  x?",
        answer="It is Y.",
        options=["it is y.", "It is Z."],
    )
    assert not store.asked_changed(conn, cid, 1)
    store.edit_card(conn, cid, keep_state=True, options=["It is Y.", "It is W."])
    assert store.asked_changed(conn, cid, 1) and store.asked_changed(conn, cid, 2)
    store.edit_card(conn, cid, keep_state=True, prompt="What is X now?")
    store.edit_card(conn, cid, keep_state=True, prompt="What is X?")
    assert not store.asked_changed(conn, cid, 3)  # changed and changed back
    # A version recorded without the old values (an import's) counts as a change.
    with conn:
        conn.execute(
            "INSERT INTO card_versions VALUES (?, 6, ?, 0, 'x')",
            (cid, json.dumps({"prompt": "What is X?"})),
        )
    assert store.asked_changed(conn, cid, 5)


def test_spoilers_hide_terms_that_give_the_answer_away(conn):
    closure = store.save_term(
        conn,
        term="Closure",
        aliases=["closures"],
        definition="A function that keeps the variables of the scope it was made in.",
    )
    decorator = store.save_term(
        conn,
        term="Decorator",
        definition="A callable that takes a function and returns one.",
    )
    late = store.save_term(
        conn, term="Late binding", definition="Names are looked up when the code runs."
    )

    def hidden(answer):
        return {int(k[1:]) for k in store.spoilers(conn, answer)}

    assert hidden("Closures") == {closure}  # the term itself, by an alias
    assert hidden("when the code runs") == {
        late
    }  # the whole answer is in the definition
    assert hidden("It keeps the variables of its scope") == {
        closure
    }  # most of its words
    assert hidden("A list of numbers") == set()
    assert hidden("disclosure") == set()  # whole words only
    mutex = store.save_term(
        conn, term="Mutex", definition="A lock one thread can hold; not reentrant."
    )
    callback = store.save_term(
        conn, term="Callback", definition="A function you pass that gets called later."
    )
    thread = store.save_term(
        conn,
        term="Thread",
        definition="An independent path of execution within a process.",
    )
    assert hidden("No") == set()  # "no" inside "not" doesn't count
    udp = store.save_term(
        conn,
        term="Connectionless protocol",
        definition="Like UDP: sends datagrams with no handshake.",
    )
    assert (
        hidden("UDP.")
        == hidden("`udp`")
        == hidden("**UDP**")
        == hidden("(UDP)")
        == {udp}
    )
    linker = store.save_term(
        conn, term="Fixed scheduling", definition=f"See [[g{mutex}]]."
    )
    assert linker in hidden("Mutex")  # a [[key]] link shows the linked term's name
    assert hidden("Process isolation") == set()  # one shared word is not enough
    assert hidden("An independent path of execution") == {thread}
    assert hidden("Mutexes and callbacks") == {mutex, callback}  # plurals name the term
    store.save_term(
        conn, decorator, definition="Wraps a function.", aliases=["wrapper"]
    )
    assert [g["aliases"] for g in store.glossary(conn) if g["id"] == decorator] == [
        ["wrapper"]
    ]
    with pytest.raises(KeyError):
        store.save_term(conn, 999, definition="x")


def test_spoilers_find_a_term_where_the_page_tooltips_it(conn):
    """The page's term regex has ASCII word characters (no u flag), so it tooltips a
    Korean term before its particle; the spoiler rule must see the term there too."""
    apple = store.save_term(conn, term="사과", definition="Apple.")
    assert store.spoilers(conn, "사과를 먹었어요") == [f"g{apple}"]


def test_spoilers_find_a_term_ending_in_punctuation_at_the_answers_end(conn):
    """The page tooltips "U.S." with its period; the answer's own trailing period is the
    term's, so the term is in the answer and stays hidden."""
    us = store.save_term(conn, term="U.S.", definition="A country.")
    inc = store.save_term(
        conn, term="Incorporated", aliases=["Inc."], definition="A company."
    )
    assert store.spoilers(conn, "The U.S.") == [f"g{us}"]
    assert store.spoilers(conn, "the u.s.!") == [f"g{us}"]
    assert store.spoilers(conn, "Acme Inc.") == [f"g{inc}"]
    assert store.spoilers(conn, "The US") == []


def test_spoilers_skip_a_definition_that_only_shares_scattered_words(conn):
    callback = store.save_term(
        conn, term="Callback", definition="A function you pass that gets called later."
    )
    closure = store.save_term(
        conn,
        term="Closure",
        definition="A function that keeps the variables of the scope it was made in.",
    )
    # "function" and "called" are far apart in the definition: it says nothing of the answer.
    assert store.spoilers(conn, "It runs when the function is called") == []
    # Two of the answer's words side by side in the definition, in any order, still hide it.
    assert store.spoilers(conn, "Its scope's variables, kept") == [f"g{closure}"]
    assert f"g{callback}" in store.spoilers(conn, "A function you pass")


@pytest.mark.parametrize(
    ("answer", "definition"),
    [
        # Every meaningful word of the answer, with other words between or in another order.
        ("Shared state", "A lock that guards state several threads have shared."),
        ("Shared state", "A lock guarding shared mutable state."),
        (
            "Blocks other threads",
            (
                "Threads that try to take it while it is held are blocked:"
                " it blocks them."
            ),
        ),
        ("Rebinding the name", "A name is changed at runtime by rebinding it."),
        ("Requests per second", "How many requests a server handles each second."),
        ("Binary search", "Python's module to search sorted lists, binary style."),
        (
            "Garbage collection",
            "Collection of unreachable heap garbage by tracing roots.",
        ),
        ("Immutable strings", "Reusing one copy of immutable Python strings."),
        ("Hash table", "Python's built-in hash-based lookup table."),
        ("Cache invalidation", "Time after which a cache entry needs invalidation."),
        # Three or more scattered words, more than half of the answer's.
        (
            "Garbage collection frees unreachable memory",
            "Memory that nothing references is unreachable; the collector frees it.",
        ),
        (
            "It caches results of earlier calls",
            "Keep the results of a function's calls in a cache, keyed by earlier arguments.",
        ),
    ],
)
def test_spoilers_hide_a_paraphrase_whose_shared_words_are_apart(
    conn, answer, definition
):
    term = store.save_term(conn, term="Thing", definition=definition)
    assert store.spoilers(conn, answer) == [f"g{term}"]
