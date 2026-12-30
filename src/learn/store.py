"""SQLite storage for cards, lessons, sessions, attempts and reviews, scheduled with py-fsrs."""

import contextlib
import json
import os
import re
import sqlite3
from collections import Counter
from datetime import UTC, date, datetime, time, timedelta
from itertools import pairwise
from pathlib import Path
from xml.etree import ElementTree
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fsrs import Card, Rating, Scheduler

# Day-scale only. Same-session retries are learning steps handled by the session
# queue, not FSRS reviews, so FSRS gets no minute-long learning or relearning steps.
scheduler = Scheduler(desired_retention=0.9, learning_steps=(), relearning_steps=())

SCHEMA = """
CREATE TABLE IF NOT EXISTS lessons (
    id INTEGER PRIMARY KEY,
    target TEXT NOT NULL,
    context TEXT NOT NULL,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'generating',  -- generating | ready | failed
    error TEXT
);
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY,
    lesson_id INTEGER NOT NULL REFERENCES lessons (id),
    idx INTEGER NOT NULL,
    title TEXT NOT NULL,
    kind TEXT NOT NULL,
    completed_at TEXT,
    diagram TEXT                            -- SVG shown beside the item's cards
);
CREATE TABLE IF NOT EXISTS pieces (       -- a lesson's essential pieces (its intrinsic load)
    lesson_id INTEGER NOT NULL REFERENCES lessons (id),
    idx INTEGER NOT NULL,
    name TEXT NOT NULL,
    item_id INTEGER REFERENCES items (id),  -- the first item that teaches it; NULL: left
                                            -- for a follow-up lesson (past MAX_PIECES)
    PRIMARY KEY (lesson_id, idx)
);
CREATE TABLE IF NOT EXISTS lesson_requests (  -- a client's token for one lesson request
    token TEXT PRIMARY KEY,
    lesson_id INTEGER NOT NULL REFERENCES lessons (id)
);
CREATE TABLE IF NOT EXISTS follow_ups (   -- a lesson teaching another's leftover pieces
    lesson_id INTEGER PRIMARY KEY REFERENCES lessons (id),
    from_lesson_id INTEGER NOT NULL REFERENCES lessons (id)
);
CREATE TABLE IF NOT EXISTS cards (
    id INTEGER PRIMARY KEY,
    prompt TEXT NOT NULL,
    answer TEXT NOT NULL,
    source TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'free',      -- free | exact | mc
    options TEXT,                           -- JSON list, mc only
    explanation TEXT NOT NULL DEFAULT '',
    idea_units TEXT NOT NULL DEFAULT '[]',  -- JSON list of required idea units
    source_span TEXT NOT NULL DEFAULT '',   -- quoted text the card is grounded in
    source_url TEXT NOT NULL DEFAULT '',
    grounded INTEGER,                       -- lesson cards: 0 when the span wasn't found
    version INTEGER NOT NULL DEFAULT 1,
    item_id INTEGER REFERENCES items (id),
    fsrs_card TEXT,                         -- NULL until the card enters reviews
    due TEXT,
    created_at TEXT NOT NULL,
    UNIQUE (source, prompt)
);
CREATE INDEX IF NOT EXISTS cards_due ON cards (due);
CREATE TABLE IF NOT EXISTS card_versions (
    card_id INTEGER NOT NULL REFERENCES cards (id),
    version INTEGER NOT NULL,
    content TEXT NOT NULL,                  -- JSON of the edited fields' new values, and
                                            -- under "was" the asked fields' old ones
    reset INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (card_id, version)
);
CREATE TABLE IF NOT EXISTS review_logs (
    id INTEGER PRIMARY KEY,
    card_id INTEGER NOT NULL REFERENCES cards (id),
    card_version INTEGER NOT NULL,
    origin TEXT NOT NULL,                   -- lesson (graduation) | review | import | drill
                                            -- | port (the old app's last review)
    attempt_id INTEGER,
    reviewed_at TEXT NOT NULL,
    answer TEXT NOT NULL,
    proposed_rating INTEGER,
    proposed_reason TEXT,
    rating INTEGER NOT NULL,
    prev_card TEXT,                         -- FSRS state before this review, for overrides
    fsrs_log TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS dropped_questions (
    id INTEGER PRIMARY KEY,
    lesson_id INTEGER,
    question TEXT NOT NULL,
    reasons TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY,
    created_at TEXT NOT NULL,
    last_seen_at TEXT,                      -- recovery leaves sessions active recently alone
    ended_at TEXT
);
CREATE TABLE IF NOT EXISTS steps (
    id INTEGER PRIMARY KEY,
    lesson_id INTEGER REFERENCES lessons (id),   -- set on a lesson's scripted steps
    session_id INTEGER REFERENCES sessions (id), -- the session that served (or queued) it
    pos INTEGER NOT NULL DEFAULT 0,              -- order within the lesson
    kind TEXT NOT NULL,                     -- explain | example | synthesis | question
    body TEXT NOT NULL DEFAULT '',
    card_id INTEGER REFERENCES cards (id),
    item_id INTEGER REFERENCES items (id),
    final_block INTEGER NOT NULL DEFAULT 0,
    diagram TEXT,                           -- SVG for this card, over its item's
    retry INTEGER NOT NULL DEFAULT 0,
    queued_at_serial INTEGER,               -- retries wait until RETRY_GAP more steps served
    repair_after INTEGER,                   -- step whose answer starts a repair's practice gap
    tap TEXT,                               -- a free-recall card asked by options (taps.py):
                                            -- JSON {prompt, answer, options, version}, on the
                                            -- step that showed it, then on its question,
                                            -- with the session that asked it
    served_at TEXT,
    done_at TEXT
);
CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES sessions (id),
    step_id INTEGER NOT NULL REFERENCES steps (id),
    card_id INTEGER NOT NULL REFERENCES cards (id),
    card_version INTEGER NOT NULL,
    answer TEXT NOT NULL,
    prompt_len INTEGER NOT NULL,
    answer_len INTEGER NOT NULL,
    -- Client-reported signals, stored as given (monotonic clock values, seconds).
    rendered_at, first_input_at, submitted_at, revealed_at, graded_at,
    events TEXT,                            -- JSON list of background/foreground events
    input_mode TEXT, device TEXT, edits INTEGER, hints INTEGER, confidence,
    client TEXT NOT NULL,                   -- every client payload, verbatim, as JSON list
    received_at TEXT NOT NULL,              -- server time the attempt arrived
    -- Grading, filled in by the background grader.
    grade_status TEXT NOT NULL DEFAULT 'pending',  -- pending | done | failed
    grade_tries INTEGER NOT NULL DEFAULT 0,
    idea_units TEXT,                        -- JSON: grader's present/absent marks
    proposed INTEGER, final INTEGER, reason TEXT,
    other_reading TEXT,                     -- the reading it was right under (grading.grade)
    result TEXT,                            -- unused: almost | incorrect in rows from before pass/fail
    clarity TEXT,                           -- optional JSON {rewrite, tip} for this answer
    tutor_question TEXT,                    -- optional practice after grading, never scored
    repair TEXT,                            -- JSON diagnosis, practice and decision for this attempt
    grader_model TEXT, prompt_version TEXT, overridden_at TEXT,
    moved_on_at TEXT,                       -- the grade applies once he has moved on
    -- Effects of applying the grade, so an override can undo them.
    review_log_id INTEGER, retry_step_id INTEGER, settled INTEGER NOT NULL DEFAULT 0,
    -- A follow-up on an unclear answer (session.answer_probe).
    probe TEXT,                             -- JSON {unit, question, expects, prompt_version}
    probe_answer TEXT,                      -- his reply, set once
    probe_result TEXT                       -- right | wrong | failed | skipped (left unanswered)
);
CREATE TABLE IF NOT EXISTS rewrite_flags (  -- cards flagged for rewrite: "I don't get
    id INTEGER PRIMARY KEY,                   -- this", one flag per card per session
    session_id INTEGER REFERENCES sessions (id),
    -- One of the two. Not a question's step: one card is asked on many steps (retries,
    -- later reviews), and a step taken back loses its session (session.TAKEN_BACK).
    step_id INTEGER REFERENCES steps (id),  -- an explanation card
    card_id INTEGER REFERENCES cards (id),  -- a question card
    created_at TEXT NOT NULL,
    reason TEXT                             -- its marks, one per line: unclear (he said the
                                            -- question is unclear, alone), two-part, or
                                            -- second reading: ... (lessons.flag_for_rewrite)
);
CREATE UNIQUE INDEX IF NOT EXISTS rewrite_flags_step ON rewrite_flags (session_id, step_id);
CREATE UNIQUE INDEX IF NOT EXISTS rewrite_flags_card ON rewrite_flags (session_id, card_id);
CREATE TABLE IF NOT EXISTS confusions (   -- every tap on a flag, and what it brought
    id INTEGER PRIMARY KEY,
    flag_id INTEGER NOT NULL REFERENCES rewrite_flags (id),
    step_id INTEGER NOT NULL REFERENCES steps (id),  -- as asked; steps are never deleted
    attempt_id INTEGER REFERENCES attempts (id),  -- set after grading
    mode TEXT NOT NULL,                     -- explain | deeper | ask, or a question's reason:
                                            -- unknown | unclear | obvious (before 2026-11:
                                            -- question | feedback, the rephrasings)
    asked TEXT,                             -- deeper: the text built on; ask: his question
    reply TEXT,                             -- JSON titled sections; NULL if generation failed
    model TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS helped (       -- a version he marked "This helped": where a
    confusion_id INTEGER NOT NULL REFERENCES confusions (id),  -- rewrite can start
    idx INTEGER NOT NULL,                   -- its place in the reply
    step_id INTEGER REFERENCES steps (id),  -- its flag's card: an explanation step
    card_id INTEGER REFERENCES cards (id),  -- or a question card
    kind TEXT NOT NULL,                     -- scenario | analogy | prerequisite | why |
    text TEXT NOT NULL,                     -- wrong | rewrite | background | contrast |
                                            -- deeper | answer
    created_at TEXT NOT NULL,
    PRIMARY KEY (confusion_id, idx)
);
CREATE TABLE IF NOT EXISTS concepts (
    name TEXT PRIMARY KEY COLLATE NOCASE,
    state TEXT NOT NULL,                    -- unprobed | learnable | known
    imported_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pauses (
    id INTEGER PRIMARY KEY,
    start TEXT NOT NULL,
    end TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS books (
    id INTEGER PRIMARY KEY,
    slug TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    author TEXT NOT NULL,
    source_url TEXT NOT NULL,
    numbering TEXT NOT NULL,                -- straight | volumes: how the reader's copy numbers
    volumes TEXT NOT NULL DEFAULT '[]',     -- chapters; JSON list of chapters per volume
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS book_sections (  -- chapters are the source text's, 1 to n
    id INTEGER PRIMARY KEY,
    book_id INTEGER NOT NULL REFERENCES books (id),
    key TEXT NOT NULL,                      -- the content's id for it, kept across re-imports
    idx INTEGER NOT NULL,
    first_ch INTEGER NOT NULL,
    last_ch INTEGER NOT NULL,
    summary TEXT NOT NULL,                  -- chapter references as {ch:N} tokens
    UNIQUE (book_id, key),
    UNIQUE (book_id, idx)
);
CREATE TABLE IF NOT EXISTS book_card_reveals (  -- the card gives away the other's answer
    card_id INTEGER NOT NULL REFERENCES cards (id),      -- (a finish card's: its line's
    revealed_id INTEGER NOT NULL REFERENCES cards (id),  -- ending): ask that one first
    PRIMARY KEY (card_id, revealed_id)
);
CREATE TABLE IF NOT EXISTS book_card_state (  -- what the last import wrote to a book card
    card_id INTEGER PRIMARY KEY REFERENCES cards (id),
    book_id INTEGER NOT NULL REFERENCES books (id),
    imported TEXT NOT NULL,                 -- JSON of the content's fields: a field that
                                            -- differs from it now is his own edit
    removed_at TEXT                         -- its question left the content: kept out of
                                            -- reviews until it comes back
);
CREATE TABLE IF NOT EXISTS book_cards (     -- a book's questions are ordinary cards
    card_id INTEGER PRIMARY KEY REFERENCES cards (id),
    section_id INTEGER NOT NULL REFERENCES book_sections (id),
    item TEXT NOT NULL,                     -- names it within the book, so a re-import of
                                            -- corrected or moved content updates it in place
    role TEXT NOT NULL,                     -- preview | recall | line_finish | line_who |
                                            -- line_why | concept | vocab
    ch INTEGER NOT NULL,                    -- the chapter its quote is from
    quote_key TEXT,                         -- ties a key line's three cards together
    UNIQUE (section_id, item)
);
CREATE TABLE IF NOT EXISTS bookmarks (      -- the last chapter he finished, 0 for none
    book_id INTEGER PRIMARY KEY REFERENCES books (id),
    ch INTEGER NOT NULL,                    -- the source text's numbering, 1 to n
    moved_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS passed_sections (  -- the bookmark reached its last chapter;
    section_id INTEGER PRIMARY KEY REFERENCES book_sections (id),  -- moving back keeps it
    joined INTEGER NOT NULL,                -- 1: passed joining mid-book: no break, its
    passed_at TEXT NOT NULL,                -- cards made due reviews
    finished_at TEXT                        -- its break's last card graduated: a learning day
);
CREATE TABLE IF NOT EXISTS book_sessions (  -- a section's break, run as its own session
    session_id INTEGER PRIMARY KEY REFERENCES sessions (id),
    section_id INTEGER NOT NULL REFERENCES book_sections (id)
);
CREATE TABLE IF NOT EXISTS single_sessions (  -- a session of one review, then done
    session_id INTEGER PRIMARY KEY REFERENCES sessions (id),
    card_id INTEGER                         -- the card to serve if it can be: the one asked
                                            -- for (NULL for any), then the one served
);
CREATE TABLE IF NOT EXISTS lookups (        -- a word he looked up while reading a book
    id INTEGER PRIMARY KEY,
    book_id INTEGER NOT NULL REFERENCES books (id),
    section_id INTEGER NOT NULL REFERENCES book_sections (id),  -- ch's
    word TEXT NOT NULL,
    sentence TEXT,                          -- the book's, read by then; NULL: none uses it
    ch INTEGER NOT NULL,                    -- the sentence's chapter, else the one he was
                                            -- reading
    meaning TEXT,                           -- the model's; NULL if generation failed
    model TEXT,
    card_id INTEGER REFERENCES cards (id),  -- the vocab card, once he accepts it
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS glossary (       -- deck-wide terms; flash cards tooltip them
    id INTEGER PRIMARY KEY,
    term TEXT NOT NULL UNIQUE COLLATE NOCASE,
    aliases TEXT NOT NULL DEFAULT '[]',     -- JSON list of other spellings
    definition TEXT NOT NULL,
    example TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);
-- The first day the review-time budget (session.budget) learns from; earlier days don't count.
INSERT OR IGNORE INTO settings VALUES ('budget_start', date('now'));
"""


# Columns added after their table, as (table, column): connect() adds them to older databases.
ADDED_COLUMNS = [
    ("rewrite_flags", "reason"),
    ("items", "diagram"),
    ("steps", "diagram"),
    ("attempts", "other_reading"),
    ("attempts", "result"),
    ("attempts", "probe"),
    ("attempts", "probe_answer"),
    ("attempts", "probe_result"),
    ("attempts", "clarity"),
    ("attempts", "tutor_question"),
    ("attempts", "repair"),
    ("steps", "repair_after"),
    ("steps", "tap"),
]


def db_path() -> Path:
    return Path(
        os.environ.get("LEARN_DB", "~/.local/share/learn/learn.db")
    ).expanduser()


def _tx(conn, commit):
    """A transaction of its own, or (commit=False) part of the caller's."""
    return conn if commit else contextlib.nullcontext()


def db_path_of(conn) -> Path:
    return Path(conn.execute("PRAGMA database_list").fetchone()["file"])


def connect(path: Path | None = None) -> sqlite3.Connection:
    path = path or db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False, timeout=30)
    try:  # the open takes no lock; these can time out on one ("database is locked")
        conn.row_factory = sqlite3.Row
        conn.execute(
            "PRAGMA journal_mode=WAL"
        )  # Litestream backs the DB up from its WAL
        conn.executescript(SCHEMA)
        for table, column in ADDED_COLUMNS:
            if column not in {
                r[1] for r in conn.execute(f"PRAGMA table_info({table})")
            }:
                try:  # a database from before the column
                    kind = "INTEGER" if column == "repair_after" else "TEXT"
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")
                except (
                    sqlite3.OperationalError
                ):  # fine if another connection added it first
                    if column not in {
                        r[1] for r in conn.execute(f"PRAGMA table_info({table})")
                    }:
                        raise  # "database is locked": no connection without the column
    except BaseException:
        conn.close()
        raise
    return conn


def now() -> datetime:
    return datetime.now(UTC)


def set_diagram(conn, table: str, row_id: int, svg: str) -> None:
    """Attach an SVG diagram to a step (one card) or an item (all its cards)."""
    if table not in ("steps", "items"):
        raise ValueError(f"no diagrams on {table}")
    try:
        root = ElementTree.fromstring(svg)
    except ElementTree.ParseError as e:
        raise ValueError(f"not an SVG file: {e}") from None
    if (
        root.tag != "{http://www.w3.org/2000/svg}svg"
    ):  # browsers show nothing for any other
        raise ValueError(
            f"not an SVG file: its root is <{root.tag}>, not <svg"
            f' xmlns="http://www.w3.org/2000/svg">'
        )
    with conn:
        if not conn.execute(
            f"UPDATE {table} SET diagram = ? WHERE id = ?", (svg, row_id)
        ).rowcount:
            raise KeyError(f"no {table[:-1]} {row_id}")


def set_timezone(conn, name: str) -> None:
    """Use the client's IANA timezone for day and week boundaries."""
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError(f"unknown timezone {name!r}") from None
    with conn:
        conn.execute("INSERT OR REPLACE INTO settings VALUES ('timezone', ?)", (name,))


def _zone(conn):
    row = (
        conn
        and conn.execute("SELECT value FROM settings WHERE key = 'timezone'").fetchone()
    )
    return ZoneInfo(row[0]) if row else None  # None: the server's own zone


def local_day(at: datetime, conn=None) -> date:
    return at.astimezone(_zone(conn)).date()


def today(conn) -> date:
    return local_day(now(), conn)


def add_card(
    conn,
    prompt: str,
    answer: str,
    source: str,
    at: datetime | None = None,
    *,
    kind="free",
    options=None,
    explanation="",
    idea_units=(),
    source_span="",
    source_url="",
    grounded=None,
    item_id=None,
    commit: bool = True,
) -> int | None:
    """Store a card outside the review queue. Returns its id, or None if a card
    with the same source and prompt already exists."""
    at = at or now()
    with _tx(conn, commit):
        cur = conn.execute(
            "INSERT OR IGNORE INTO cards (prompt, answer, source, kind, options, explanation,"
            " idea_units, source_span, source_url, grounded, item_id, created_at)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                prompt,
                answer,
                source,
                kind,
                json.dumps(options) if options else None,
                explanation,
                json.dumps(list(idea_units)),
                source_span,
                source_url,
                None if grounded is None else int(grounded),
                item_id,
                at.isoformat(),
            ),
        )
    return cur.lastrowid if cur.rowcount == 1 else None


def add_approved_card(
    conn, prompt: str, answer: str, source: str, idea_units=(), notes: str = ""
) -> int | None:
    """A finished card the learner approved after seeing it taught (an agent's draft): it
    enters reviews now, with an FSRS-set first interval. None if it already exists."""
    cid = add_card(
        conn, prompt, answer, source, idea_units=idea_units, explanation=notes
    )
    if cid:
        record_review(conn, cid, Rating.Good, "", origin="import")
    return cid


def get_card(conn, card_id: int) -> sqlite3.Row:
    return conn.execute("SELECT * FROM cards WHERE id = ?", (card_id,)).fetchone()


def record_review(
    conn,
    card_id: int,
    rating: Rating,
    answer: str,
    proposed: Rating | None = None,
    reason: str | None = None,
    at: datetime | None = None,
    origin: str = "review",
    attempt_id: int | None = None,
    commit: bool = True,
    next_day: bool = False,
) -> tuple[Card, int]:
    """Apply one FSRS review: a pass (Good) or a fail (Again), nothing else (#159). With
    `next_day` the card is due within a day, whatever FSRS says. A card not yet in the queue
    starts as a new FSRS card, so its first review (a graduation, an import) lets FSRS set
    the first interval. So does a never-answered card: the Good its import made up has no
    effect on the interval."""
    if rating not in (Rating.Again, Rating.Good):
        raise ValueError(f"a review is Again or Good, not {rating!r}")
    at = at or now()
    row = get_card(conn, card_id)
    prev = row["fsrs_card"]
    new = not prev or card_id in never_answered(conn)
    card = Card(due=at) if new else Card.from_json(prev)
    card, log = scheduler.review_card(card, rating, at)
    if next_day:
        card.due = min(card.due, at + timedelta(days=1))
    with _tx(conn, commit):
        conn.execute(
            "UPDATE cards SET fsrs_card = ?, due = ? WHERE id = ?",
            (card.to_json(), card.due.isoformat(), card_id),
        )
        cur = conn.execute(
            "INSERT INTO review_logs (card_id, card_version, origin, attempt_id, reviewed_at,"
            " answer, proposed_rating, proposed_reason, rating, prev_card, fsrs_log)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                card_id,
                row["version"],
                origin,
                attempt_id,
                at.isoformat(),
                answer,
                proposed and int(proposed),
                reason,
                int(rating),
                prev,
                log.to_json(),
            ),
        )
    return card, cur.lastrowid


def undo_review(conn, log_id: int, commit: bool = True) -> bool:
    """Restore the FSRS state from before a review, if it is still the card's latest
    and no content edit has reset the card since."""
    log = conn.execute("SELECT * FROM review_logs WHERE id = ?", (log_id,)).fetchone()
    latest = conn.execute(
        "SELECT max(id) FROM review_logs WHERE card_id = ?", (log["card_id"],)
    ).fetchone()[0]
    reset = conn.execute(
        "SELECT 1 FROM card_versions WHERE card_id = ? AND reset = 1 AND version > ?",
        (log["card_id"], log["card_version"]),
    ).fetchone()
    if latest != log_id or reset:
        return False
    prev = log["prev_card"]
    due = prev and Card.from_json(prev).due.isoformat()
    with _tx(conn, commit):
        conn.execute(
            "UPDATE cards SET fsrs_card = ?, due = ? WHERE id = ?",
            (prev, due, log["card_id"]),
        )
        conn.execute("DELETE FROM review_logs WHERE id = ?", (log_id,))
    return True


def _norm(text: str) -> str:
    # Case and spacing only: punctuation carries meaning in code (-= vs +=, < vs >).
    return " ".join(text.casefold().split())


EDITABLE = (
    "prompt",
    "answer",
    "kind",
    "options",
    "explanation",
    "idea_units",
    "source_span",
    "source_url",
)


def edit_card(
    conn,
    card_id: int,
    at: datetime | None = None,
    keep_state: bool = False,
    commit: bool = True,
    **changes,
) -> bool:
    """Save a new content version. Returns True if FSRS state was reset.

    Changing the question, the reference answer (beyond case and spacing), the card kind
    or a multiple-choice card's options resets FSRS state: the question is a different
    one. Any other edit is cosmetic and keeps it. `keep_state` keeps it anyway: a repair
    that makes the same question clearer.
    """
    at = at or now()
    row = get_card(conn, card_id)
    old_options = [_norm(o) for o in json.loads(row["options"] or "[]")]
    reset = not keep_state and (
        any(
            f in changes and _norm(changes[f]) != _norm(row[f])
            for f in ("prompt", "answer")
        )
        or "kind" in changes
        and changes["kind"] != row["kind"]
        or "options" in changes
        and [_norm(o) for o in changes["options"] or []] != old_options
    )
    # Cleared options are NULL, as add_card stores them, not the JSON string "null".
    values = {
        f: json.dumps(v) if f in ("options", "idea_units") and v is not None else v
        for f, v in changes.items()
        if f in EDITABLE
    }
    version = row["version"] + 1
    sets = ", ".join(f"{f} = ?" for f in values)
    fsrs_card, due = row["fsrs_card"], row["due"]
    if reset and fsrs_card:
        fresh = Card(due=at)
        fsrs_card, due = fresh.to_json(), fresh.due.isoformat()
    was = {
        f: json.loads(row[f] or "null") if f == "options" else row[f]
        for f in ASKED
        if f in changes
    }
    with _tx(conn, commit):
        conn.execute(
            f"UPDATE cards SET {sets}{', ' if sets else ''}version = ?, fsrs_card = ?,"
            " due = ? WHERE id = ?",
            (*values.values(), version, fsrs_card, due, card_id),
        )
        conn.execute(
            "INSERT INTO card_versions VALUES (?,?,?,?,?)",
            (
                card_id,
                version,
                json.dumps(changes | ({"was": was} if was else {})),
                int(reset),
                at.isoformat(),
            ),
        )
    return reset


ASKED = (
    "prompt",
    "answer",
    "options",
)  # what makes an answer one to a different question


def _same(field, a, b) -> bool:
    """Equal but for case and spacing, as edit_card judges a reset."""
    if field == "options":
        return [_norm(o) for o in a or []] == [_norm(o) for o in b or []]
    return _norm(a) == _norm(b)


def asked_changed(conn, card_id: int, since_version: int) -> bool:
    """Whether an edit after `since_version` changed what the card asks or expects, beyond
    case and spacing. Idea units and explanations don't count: an answer to the same
    question still stands. Each asked field is compared as it was then (the first later
    edit's "was") with how it reads now; an edit that recorded no "was" counts."""
    row, then = get_card(conn, card_id), {}
    for (c,) in conn.execute(
        "SELECT content FROM card_versions WHERE card_id = ? AND"
        " version > ? ORDER BY version",
        (card_id, since_version),
    ):
        content = json.loads(c)
        for f in set(content) & set(ASKED):
            if f not in content.get("was", {}):
                return True
            then.setdefault(f, content["was"][f])
    now = {f: json.loads(row[f] or "null") if f == "options" else row[f] for f in then}
    return any(not _same(f, then[f], now[f]) for f in then)


def never_answered(conn) -> set[int]:
    """Cards whose only review logs are their import's: he never answered them in Learn."""
    return {
        r[0]
        for r in conn.execute(
            "SELECT card_id FROM review_logs GROUP BY card_id HAVING min(origin = 'import')"
        )
    }


def paused_cards(conn, at: datetime | None = None) -> set[int]:
    """The cards a card pause keeps out of reviews at `at`: those in reviews that he has
    never answered in Learn, with or without a log. An answer counts once it arrives, its
    grade pending or not, but not a book's guess, which is never graded. never_answered
    is narrower: it leaves out ported cards and those with no log."""
    if cards_paused_until(conn, at) is None:
        return set()
    return {
        r[0]
        for r in conn.execute(
            "SELECT id FROM cards WHERE due IS NOT NULL"
            " EXCEPT SELECT card_id FROM review_logs WHERE origin NOT IN ('import', 'port')"
            " EXCEPT SELECT card_id FROM attempts"
            " WHERE final IS NOT NULL OR grade_status != 'done'"
        )
    }


def set_card_pause(conn, until: date | None) -> None:
    """Keep cards with no answer in Learn out of reviews through `until`; None ends it now.
    Only this setting changes, so a card's history and schedule stay as they are."""
    if until and until < today(conn):
        raise ValueError("a card pause can't end in the past")
    with conn:
        if until:
            conn.execute(
                "INSERT OR REPLACE INTO settings VALUES ('cards_paused_until', ?)",
                (until.isoformat(),),
            )
        else:
            conn.execute("DELETE FROM settings WHERE key = 'cards_paused_until'")


def cards_paused_until(conn, at: datetime | None = None) -> str | None:
    """The card pause's last day (ISO date), or None when it is off or over by `at`."""
    row = conn.execute(
        "SELECT value FROM settings WHERE key = 'cards_paused_until'"
    ).fetchone()
    day = local_day(at or now(), conn).isoformat()
    return row[0] if row and row[0] >= day else None


def due_cards(
    conn, at: datetime | None = None, limit: int | None = None
) -> list[sqlite3.Row]:
    """Cards due now, lowest retrievability first."""
    at = at or now()
    rows = conn.execute(
        "SELECT * FROM cards WHERE due IS NOT NULL AND due <= ?", (at.isoformat(),)
    ).fetchall()
    rows.sort(
        key=lambda r: scheduler.get_card_retrievability(
            Card.from_json(r["fsrs_card"]), at
        )
    )
    return rows[:limit] if limit is not None else rows


def midnight(conn, at: datetime | None = None) -> str:
    """Local midnight of `at`'s day, as a UTC ISO string comparable with stored times."""
    return day_begins(conn, local_day(at or now(), conn))


def day_begins(conn, day: date) -> str:
    """Local midnight starting `day`, as midnight() gives it."""
    zone = _zone(conn)
    start = (
        datetime.combine(day, datetime.min.time(), zone)
        if zone
        else datetime.combine(day, datetime.min.time()).astimezone()
    )
    return start.astimezone(UTC).isoformat()


def import_concepts(conn, srs_db: Path) -> int:
    """Copy concept names and states from the SRS database, read-only. Returns rows copied."""
    src = sqlite3.connect(f"file:{srs_db}?mode=ro", uri=True)
    rows = src.execute(
        "SELECT name, state FROM concepts WHERE dismissed_at IS NULL"
    ).fetchall()
    src.close()
    at = now().isoformat()
    with conn:
        conn.executemany(
            "INSERT INTO concepts (name, state, imported_at) VALUES (?,?,?)"
            " ON CONFLICT (name) DO UPDATE SET state = excluded.state,"
            " imported_at = excluded.imported_at",
            [(n, st, at) for n, st in rows],
        )
    return len(rows)


OLD_APP = "old app: "  # the source prefix of cards ported from the old app's database
SPREAD_DAYS = 21  # the most review days a port spreads its overdue cards over


def port_old_cards(
    conn, srs_db: Path, dry_run: bool = False, at: datetime | None = None
) -> tuple[list[dict], int]:
    """Copy the old app's active cards from its database, read-only. A card with recall
    history there (a reviews row, or a last_review in its FSRS state) keeps its FSRS state
    and gets one `port` review log holding the old app's last review as the evidence of
    that recall. A card not yet due keeps its due date. Overdue cards would all land
    today, so they are spread, oldest due first, over the next SPREAD_DAYS review days
    (one day each if fewer), starting today, so that each day's old cards, counting the
    ones already due that day, come out as even as they go: each becomes due at the
    start of its review day, and only that due moves. The port log keeps the old due as
    `original_due`. A card never reviewed there arrives pending,
    with no FSRS state, so it takes the new-card path. A card whose prompt (case and
    spacing aside) is already here, or earlier in the batch, is skipped, so running it
    again adds nothing. Returns the cards added (with `dry_run`, the ones it would add)
    and how many it skipped."""
    src = sqlite3.connect(f"file:{srs_db}?mode=ro", uri=True)
    src.row_factory = sqlite3.Row
    rows = src.execute(
        "SELECT c.*, r.ts, r.rating, r.answer_text, r.latency_ms FROM cards c LEFT JOIN reviews r"
        " ON r.id = (SELECT id FROM reviews WHERE card_id = c.id ORDER BY ts DESC, id DESC"
        " LIMIT 1) WHERE c.retired_at IS NULL ORDER BY c.due, c.id"
    ).fetchall()
    src.close()
    seen = {_norm(r[0]) for r in conn.execute("SELECT prompt FROM cards")}
    cards, skipped = [], 0
    for r in rows:
        if _norm(r["prompt"]) in seen:
            skipped += 1
            continue
        seen.add(_norm(r["prompt"]))
        last = r["ts"] or json.loads(r["fsrs_state"])["last_review"]
        cards.append(
            {
                "prompt": r["prompt"],
                "answer": r["reference"],
                "source": OLD_APP + r["source"],
                "explanation": r["clarification"],
                "fsrs_card": last and r["fsrs_state"],
                "due": last and r["due"],
                "created_at": r["created_at"],
                "reviewed_at": last,
                "rating": r["rating"],
                "old_answer": r["answer_text"] or "",
                "duration": r["latency_ms"],
                "original_due": None,
            }
        )
    from learn import streak  # streak imports store

    at = at or now()
    late = [c for c in cards if c["due"] and datetime.fromisoformat(c["due"]) <= at]
    today, zone = streak.review_day(at, conn), _zone(conn)
    window = [today + timedelta(days=k) for k in range(min(len(late), SPREAD_DAYS))]
    load = Counter(
        streak.review_day(datetime.fromisoformat(c["due"]), conn)
        for c in cards
        if c["due"] and datetime.fromisoformat(c["due"]) > at
    )  # due anyway that day
    taken = Counter()
    for _ in late:  # each to the least loaded day, the earliest on a tie
        taken[min(window, key=lambda d: load[d] + taken[d])] += 1
    slots = [d for d in window for _ in range(taken[d])]
    for d, c in zip(
        slots, late
    ):  # late is in due order, so the oldest get the earliest days
        day = datetime.combine(d, time(streak.DAY_STARTS))
        day = day.replace(tzinfo=zone) if zone else day.astimezone()
        c["original_due"], c["due"] = c["due"], day.astimezone(UTC).isoformat()
        c["fsrs_card"] = json.dumps(json.loads(c["fsrs_card"]) | {"due": c["due"]})
    if not dry_run:
        with conn:
            for c in cards:
                cid = conn.execute(
                    "INSERT INTO cards (prompt, answer, source, explanation, fsrs_card, due,"
                    " created_at) VALUES (:prompt, :answer, :source, :explanation, :fsrs_card,"
                    " :due, :created_at)",
                    c,
                ).lastrowid
                if c[
                    "reviewed_at"
                ]:  # rating 0: the old app kept only the review's time
                    conn.execute(
                        "INSERT INTO review_logs (card_id, card_version, origin, reviewed_at,"
                        " answer, rating, fsrs_log) VALUES (?, 1, 'port', ?, ?, ?, ?)",
                        (
                            cid,
                            c["reviewed_at"],
                            c["old_answer"],
                            c["rating"] or 0,
                            json.dumps(
                                {
                                    "card_id": cid,
                                    "rating": c["rating"],
                                    "review_datetime": c["reviewed_at"],
                                    "review_duration": c["duration"],
                                }
                                | (
                                    {"original_due": c["original_due"]}
                                    if c["original_due"]
                                    else {}
                                )
                            ),
                        ),
                    )
    return cards, skipped


def known_concepts(conn, state: str = "known") -> list[str]:
    """The names of his concepts in `state` (known, learnable or unprobed)."""
    return [
        r[0]
        for r in conn.execute(
            "SELECT name FROM concepts WHERE state = ? ORDER BY name", (state,)
        )
    ]


GLOSSARY_FIELDS = ("term", "aliases", "definition", "example")


def glossary(conn) -> list[dict]:
    """The shared glossary in the lesson page's entry shape, {key, term, aliases,
    definition, example}, keyed "g<id>" so keys never clash with an item's own."""
    return [
        {
            "key": f"g{r['id']}",
            "id": r["id"],
            "term": r["term"],
            "aliases": json.loads(r["aliases"]),
            "definition": r["definition"],
            "example": r["example"],
        }
        for r in conn.execute("SELECT * FROM glossary ORDER BY term")
    ]


def save_term(conn, term_id: int | None = None, **fields) -> int:
    """Add a glossary term (term_id None) or change the fields given; returns its id."""
    if "aliases" in fields:
        fields["aliases"] = json.dumps(fields["aliases"])
    with conn:
        if term_id is None:
            return conn.execute(
                "INSERT INTO glossary (term, aliases, definition, example,"
                " updated_at) VALUES (?, ?, ?, ?, ?)",
                (
                    fields["term"],
                    fields.get("aliases", "[]"),
                    fields["definition"],
                    fields.get("example", ""),
                    now().isoformat(),
                ),
            ).lastrowid
        sets = "".join(f"{k} = ?, " for k in fields)
        cur = conn.execute(
            f"UPDATE glossary SET {sets}updated_at = ? WHERE id = ?",
            (*fields.values(), now().isoformat(), term_id),
        )
        if not cur.rowcount:
            raise KeyError(term_id)
        return term_id


# Words that say nothing about an answer, left out when comparing an answer's words.
FILLER = {
    "about",
    "after",
    "also",
    "been",
    "before",
    "being",
    "because",
    "both",
    "cannot",
    "could",
    "does",
    "doing",
    "done",
    "each",
    "even",
    "every",
    "from",
    "have",
    "having",
    "here",
    "into",
    "just",
    "like",
    "made",
    "make",
    "many",
    "more",
    "most",
    "much",
    "must",
    "need",
    "only",
    "other",
    "over",
    "same",
    "should",
    "some",
    "such",
    "than",
    "that",
    "their",
    "them",
    "then",
    "there",
    "these",
    "they",
    "this",
    "those",
    "through",
    "under",
    "until",
    "upon",
    "very",
    "what",
    "when",
    "where",
    "which",
    "while",
    "will",
    "with",
    "within",
    "without",
    "would",
    "your",
}


def _seq(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9_]{4,}", text.lower()) if w not in FILLER]


def _has(text: str, phrase: str) -> bool:
    """`phrase` is in `text` as whole words; a trailing s or es also counts. Word characters
    are ASCII, as in the page's term regex (no u flag): a Korean term counts before its
    particle, as the page tooltips it there."""
    return bool(re.search(rf"(?<!\w){re.escape(phrase)}(?:e?s)?(?!\w)", text, re.ASCII))


def spoilers(conn, answer: str, terms: list[dict] | None = None) -> list[str]:
    """Keys of glossary terms (`terms`, else the stored glossary) whose tooltip would give
    `answer` away before it shows: the term or an alias is in the answer, or the definition
    and example hold the whole answer, or at least two and more than half of its meaningful
    longer words: all of them, three or more, or two side by side."""
    low = answer.lower().strip(" \t\n.,;:!?`*'\"")
    whole = {s for s in (low, low.strip("()[]{} ")) if s}  # "map()" also as "map"
    words, out = set(_seq(answer)), []
    terms = glossary(conn) if terms is None else terms
    names = {g["key"]: g["term"] for g in terms}
    for g in terms:
        told = f"{g['definition']} {g['example']}".lower()
        # A [[key]] link shows its term's name, a [[key|words]] link its words.
        told = re.sub(
            r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]",
            lambda m: (m[2] or names.get(m[1], m[1])).lower(),
            told,
        )
        seq = _seq(told)
        shared = len(words & set(seq))
        # Two shared words scattered through the definition, like "function" and "called",
        # are generic; a paraphrase of the answer has them all, three, or two side by side.
        near = any(a != b and {a, b} <= words for a, b in pairwise(seq))
        # The unstripped answer: a term ending in punctuation, like "U.S.", may end it.
        if (
            any(
                _has(answer.lower(), n.lower())
                for n in [g["term"], *g["aliases"]]
                if n.strip()
            )
            or any(_has(told, s) for s in whole)
            or shared >= 2
            and 2 * shared > len(words)
            and (shared == len(words) or shared >= 3 or near)
        ):
            out.append(g["key"])
    return out
