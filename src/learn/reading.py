"""Reading a book: the bookmark (the last chapter he finished) and each section's break,
run as a session of its own.

Passing a section (the bookmark reaches its last chapter) opens its break: its key lines'
"finish the line" cards, free recall, his guesses for it beside their answers, the rest of
its key-line cards and its concepts, all quizzed straight away, then "any words you
marked?" (a words step: the app's lookups show the book's sentences, which could give
those cards' answers away), then the next section's guess questions, their answers held until that section is passed. Cards answered at a
break enter FSRS through the normal lesson path (session._apply); guesses are never
scheduled. Moving the bookmark back undoes nothing.

One serving rule guards the cards everywhere (held_back): a card that gives away another
card's answer (the import's reveals graph) is served only once that card has been answered
since it last came due."""

import json
import re

from fsrs import Card

from learn import books, store

# A break asks its section's cards in this order, with the guesses step once every recall
# card is answered, held ones too, since a guess's answer may give one away:
# finish-the-line first, since recall answers and guesses may paraphrase a line's ending.
# A card the serving rule holds waits for the cards it reveals, then comes next. Recall
# only as free text, never a pick.
ORDER = ("line_finish", "recall", "line_who", "line_why", "concept")
# Steps outside section breaks: every query on steps that serves or counts normal
# sessions keeps to these.
NOT_BOOK = "coalesce(session_id, 0) NOT IN (SELECT session_id FROM book_sessions)"


def _book(conn, book_id):
    book = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
    if book is None:
        raise KeyError(book_id)
    return book


def _sections(conn, book_id):
    return conn.execute(
        "SELECT s.*, p.joined, p.section_id IS NOT NULL AS passed"
        " FROM book_sections s LEFT JOIN passed_sections p"
        " ON p.section_id = s.id WHERE s.book_id = ? ORDER BY s.idx",
        (book_id,),
    ).fetchall()


def view(conn, book_id) -> dict:
    """A book as the reader sees it: chapters in his copy's numbering, the bookmark, and
    per section whether it is passed and whether its break has anything left."""
    book = _book(conn, book_id)
    mark = conn.execute(
        "SELECT ch FROM bookmarks WHERE book_id = ?", (book_id,)
    ).fetchone()
    ch = mark[0] if mark else 0
    sections = _sections(conn, book_id)
    return {
        "book_id": book["id"],
        "slug": book["slug"],
        "title": book["title"],
        "author": book["author"],
        "numbering": book["numbering"],
        "volumes": json.loads(book["volumes"]),
        "chapters": sections[-1]["last_ch"],
        "bookmark": ch,
        "bookmark_label": books.chapter(book, ch) if ch else None,
        "started": mark is not None,  # a bookmark was ever set, even if now back at 0
        "sections": [
            {
                "section_id": s["id"],
                "first_ch": s["first_ch"],
                "last_ch": s["last_ch"],
                "label": f"{books.chapter(book, s['first_ch'])} to"
                f" {books.chapter(book, s['last_ch'])}",
                "passed": bool(s["passed"]),
                "joined": bool(s["joined"]),
                # A summary spoils a section not yet read, and paraphrases its
                # answers: shown once every card of it has been answered.
                "summary": books.render(book, s["summary"])
                if s["passed"] and not _unanswered(conn, s["id"])
                else None,
                "break": bool(
                    _has_break(conn, s["id"])
                    and (
                        _left(conn, s["id"])
                        or retries(conn, s["id"])
                        or s["passed"]
                        and _unfinished(conn, s["id"])
                    )
                ),
                # "later" or "tomorrow" with the budget it waits on (waits);
                # else "now".
                **(
                    (s["passed"] and _has_break(conn, s["id"]) and waits(conn, s["id"]))
                    or {"opens": "now"}
                ),
                "parts": _parts(conn, s["id"]),
            }
            for s in sections
        ],
    }


def _parts(conn, section_id) -> list[str]:
    """What the section's break has left, for its offer, in ORDER: the roles of its cards
    not yet graduated, then "guesses" (his guesses beside their answers), "words" (any
    words he marked), and "preview" for guess questions, its own before it is read or else
    the next section's."""
    if not _has_break(conn, section_id):
        return []
    if not _passed(conn, section_id):
        return ["preview"] if _previews(conn, section_id, 0) else []
    roles = {
        r[0]
        for r in conn.execute(
            "SELECT b.role FROM book_cards b JOIN cards c ON c.id = b.card_id WHERE b.section_id"
            " = ? AND c.fsrs_card IS NULL AND NOT (b.role = 'recall' AND c.kind = 'mc')",
            (section_id,),
        )
    }
    out = [r for r in ORDER if r in roles]
    if not _shown(conn, section_id, "guesses") and _guesses(conn, section_id):
        out.append("guesses")
    if not _shown(conn, section_id, "words"):
        return out + ["words"]
    nxt = conn.execute(
        "SELECT n.id FROM book_sections s JOIN book_sections n ON n.book_id ="
        " s.book_id AND n.idx = s.idx + 1 WHERE s.id = ?",
        (section_id,),
    ).fetchone()
    return out + (
        ["preview"]
        if nxt and not _passed(conn, nxt[0]) and _previews(conn, nxt[0], 0)
        else []
    )


def waiting(conn, sid) -> bool:
    """A read section's break whose words step is still to come: when it serves nothing,
    it is waiting on a grade, a retry or another live break, not done."""
    section = section_of(conn, sid)
    return bool(
        section
        and _passed(conn, section)
        and _has_break(conn, section)
        and not _shown(conn, section, "words")
    )


def all_books(conn) -> list[dict]:
    return [view(conn, r[0]) for r in conn.execute("SELECT id FROM books ORDER BY id")]


def move_bookmark(conn, book_id, ch: int, join: bool = False) -> dict:
    """Set the last chapter finished. Sections it reaches the end of are passed; moving
    back passes nothing back. A move past several sections before any is passed joins the
    book there: those sections skip their breaks and their cards become due reviews, with
    no review log, since he answered nothing. `join` (the app's first "where are you?"
    pick) joins there even past one section; once a section is passed it changes nothing."""
    _book(conn, book_id)
    last = _sections(conn, book_id)[-1]["last_ch"]
    if isinstance(ch, bool) or not isinstance(ch, int) or not 0 <= ch <= last:
        raise ValueError(f"chapter must be a whole number from 0 to {last}")
    now = store.now()
    conn.execute(
        "BEGIN IMMEDIATE"
    )  # two moves at once: the second sees the first's passes
    with conn:
        sections = _sections(conn, book_id)
        conn.execute(
            "INSERT INTO bookmarks VALUES (?,?,?) ON CONFLICT (book_id) DO UPDATE"
            " SET ch = excluded.ch, moved_at = excluded.moved_at",
            (book_id, ch, now.isoformat()),
        )
        newly = [s["id"] for s in sections if not s["passed"] and s["last_ch"] <= ch]
        joined = not any(s["passed"] for s in sections) and len(newly) > (
            0 if join else 1
        )
        for sid in newly:
            conn.execute(
                "INSERT INTO passed_sections (section_id, joined, passed_at)"
                " VALUES (?,?,?)",
                (sid, int(joined), now.isoformat()),
            )
        if joined:
            _make_due(conn, newly, ORDER, now)
    return view(conn, book_id) | {"passed": newly}


def _make_due(conn, section_ids, roles, at):
    """Part of the caller's transaction: the sections' cards in `roles` not yet in FSRS
    become due now, as new FSRS cards with no review log."""
    conn.execute(
        "UPDATE cards SET fsrs_card = ?, due = ? WHERE fsrs_card IS NULL AND id IN (SELECT"
        f" card_id FROM book_cards WHERE section_id IN ({','.join('?' * len(section_ids))})"
        f" AND role IN ({','.join('?' * len(roles))}))",
        (Card(due=at).to_json(), at.isoformat(), *section_ids, *roles),
    )


def check_section(conn, section_id) -> None:
    """LookupError unless the section has a break (_has_break); KeyError if there is no
    such section."""
    if not conn.execute(
        "SELECT 1 FROM book_sections WHERE id = ?", (section_id,)
    ).fetchone():
        raise KeyError(section_id)
    if not _has_break(conn, section_id):
        raise LookupError(
            "that section has no break: it is ahead of the bookmark, or was"
            " passed joining the book"
        )


def _has_break(conn, section_id) -> bool:
    """A passed section has a break, unless it was passed joining the book. A section not
    yet read has one for its guess questions only when no break before it asks them: the
    book's first section, or the one after a join."""
    row = conn.execute(
        "SELECT s.idx, s.book_id, p.joined, p.section_id IS NOT NULL AS passed"
        " FROM book_sections s LEFT JOIN passed_sections p ON p.section_id ="
        " s.id WHERE s.id = ?",
        (section_id,),
    ).fetchone()
    if row["passed"]:
        return not row["joined"]
    if row["idx"] == 0:
        return True
    prev = conn.execute(
        "SELECT p.joined FROM book_sections s JOIN passed_sections p ON"
        " p.section_id = s.id WHERE s.book_id = ? AND s.idx = ?",
        (row["book_id"], row["idx"] - 1),
    ).fetchone()
    return bool(prev and prev["joined"])


def section_of(conn, sid) -> int | None:
    """The section a session is the break of; None for a normal session."""
    row = conn.execute(
        "SELECT section_id FROM book_sessions WHERE session_id = ?", (sid,)
    ).fetchone()
    return row and row[0]


def _passed(conn, section_id) -> bool:
    return bool(
        conn.execute(
            "SELECT 1 FROM passed_sections WHERE section_id = ?", (section_id,)
        ).fetchone()
    )


def _to_ask(conn, section_id, roles, sid):
    """The section's cards in `roles`, in ORDER, still to ask: never in FSRS, not asked in
    this session nor open in another, with no grade waiting to apply and no retry waiting.
    None the serving rule holds back."""
    order = " ".join(f"WHEN '{r}' THEN {i}" for i, r in enumerate(ORDER))
    held = held_back(conn)
    return [
        r[0]
        for r in conn.execute(
            "SELECT c.id FROM book_cards b JOIN cards c ON c.id = b.card_id WHERE b.section_id = ?"
            f" AND b.role IN ({','.join('?' * len(roles))}) AND c.fsrs_card IS NULL"
            " AND NOT (b.role = 'recall' AND c.kind = 'mc')"
            f" AND NOT EXISTS ({_ASKED})"
            " AND NOT EXISTS (SELECT 1 FROM attempts a WHERE a.card_id = c.id AND a.settled = 0)"
            f" ORDER BY CASE b.role {order} END, c.id",
            (section_id, *roles, sid),
        )
        if r[0] not in held
    ]


def _refresh(conn, section_id, guesses):
    """The section's cards in reviews that came due again while a card revealing them is
    still to ask here (a break resumed days later), and in turn the cards those reveal:
    asked first, as reviews, so the serving rule lets the waiting cards follow. Also when
    this session asked them before, or a retry of one waits elsewhere, say in a normal
    session at its daily cap: the break mustn't wait on that. `guesses`: the guesses step
    is still to show."""
    edges = reveals(conn)
    waiting = _waiting(conn, edges)
    held = {card for card, other in edges if other in waiting}
    todo = [
        r[0]
        for r in conn.execute(
            "SELECT c.id FROM book_cards b JOIN cards c ON c.id = b.card_id WHERE b.section_id = ?"
            f" AND c.fsrs_card IS NULL AND (b.role IN ({','.join('?' * len(ORDER))}) AND NOT"
            " (b.role = 'recall' AND c.kind = 'mc') OR b.role = 'preview' AND ?)",
            (section_id, *ORDER, guesses),
        )
    ]
    need = set()
    while todo:
        card = todo.pop()
        for other in {o for c, o in edges if c == card and o in waiting} - need:
            need.add(other)
            todo.append(other)
    return [
        r[0]
        for r in conn.execute(
            "SELECT c.id FROM book_cards b JOIN cards c ON c.id = b.card_id WHERE b.section_id = ?"
            " AND c.fsrs_card IS NOT NULL AND c.due <= ?"
            " AND NOT EXISTS (SELECT 1 FROM steps s WHERE s.card_id = b.card_id AND"
            " s.served_at IS NOT NULL AND s.done_at IS NULL)"
            " AND NOT EXISTS (SELECT 1 FROM attempts a WHERE a.card_id = c.id AND a.settled = 0)"
            " ORDER BY c.id",
            (section_id, store.now().isoformat()),
        )
        if r[0] in need and r[0] not in held
    ]


# A card asked in this session, shown and still open in another, or waiting as a retry.
_ASKED = (
    "SELECT 1 FROM steps s WHERE s.card_id = b.card_id AND (s.session_id = ? OR"
    " s.served_at IS NOT NULL AND s.done_at IS NULL OR s.retry = 1 AND s.served_at IS NULL)"
)


def _previews(conn, section_id, sid):
    """The section's guess questions he hasn't answered."""
    return [
        r[0]
        for r in conn.execute(
            "SELECT b.card_id FROM book_cards b WHERE b.section_id = ? AND b.role = 'preview'"
            " AND NOT EXISTS (SELECT 1 FROM attempts a WHERE a.card_id = b.card_id)"
            f" AND NOT EXISTS ({_ASKED}) ORDER BY b.card_id",
            (section_id, sid),
        )
    ]


def retries(conn, section_id):
    """Retries waiting for the section's break cards that haven't graduated yet, in any
    session, oldest first: missed at its break, or taken by a normal session and missed
    again. session._open_retries decides which a session may take now."""
    return conn.execute(
        "SELECT s.id, s.session_id, s.queued_at_serial, s.card_id FROM steps s JOIN book_cards"
        " b ON b.card_id = s.card_id JOIN cards c ON c.id = s.card_id WHERE b.section_id = ?"
        " AND s.retry = 1 AND s.served_at IS NULL AND c.fsrs_card IS NULL ORDER BY s.id",
        (section_id,),
    ).fetchall()


def _guesses(conn, section_id) -> list[dict]:
    """His latest guess at each of the section's guess questions, beside its answer."""
    book = conn.execute(
        "SELECT b.* FROM books b JOIN book_sections s ON s.book_id = b.id"
        " WHERE s.id = ?",
        (section_id,),
    ).fetchone()
    out = []
    for r in conn.execute(
        "SELECT c.prompt, c.answer, c.kind, a.answer AS guess FROM book_cards b JOIN cards c"
        " ON c.id = b.card_id JOIN attempts a ON a.card_id = c.id WHERE b.section_id = ?"
        " AND b.role = 'preview' AND a.id = (SELECT max(id) FROM attempts WHERE card_id"
        " = c.id) ORDER BY c.id",
        (section_id,),
    ):
        answer = books.render(book, r["answer"])
        out.append(
            {
                "prompt": books.render(book, r["prompt"]),
                "guess": r["guess"],
                "answer": answer,
                "right": r["guess"].strip() == answer.strip()
                if r["kind"] == "mc"
                else None,
            }
        )
    return out


def _shown(conn, section_id, kind):
    """A break of the section showed a step of this kind and he moved on from it. One left
    open by a killed app is served again; one taken back from an ended session has no
    session, so it isn't shown."""
    return conn.execute(
        "SELECT 1 FROM steps s JOIN book_sessions b ON b.session_id ="
        " s.session_id WHERE b.section_id = ? AND s.kind = ?"
        " AND s.done_at IS NOT NULL",
        (section_id, kind),
    ).fetchone()


def _left(conn, section_id, sid=0) -> list:
    """What the section's break still has to serve, in order: card ids, "guesses" for the
    step that shows his guesses beside their answers, "words" for the words step, then the
    next section's guess questions. The words step comes only once every card of the
    section's own is finished (none unasked, held, waiting for its grade or as a retry) and
    its guesses step is seen, and the next section's guesses only after it: until then the
    break serves its retries, or waits. It is due until he moves on from it, one at a time:
    one open in another live break counts as taken, one left by an ended or idle session
    doesn't."""
    from learn.session import STALE_AFTER  # session imports this module

    if not _has_break(conn, section_id):
        return []
    if not _passed(conn, section_id):  # before reading: its guesses
        return _previews(conn, section_id, sid)
    if waits(conn, section_id):
        return []
    finish, recall, *rest = ORDER
    nxt = conn.execute(
        "SELECT n.id FROM book_sections s JOIN book_sections n ON n.book_id ="
        " s.book_id AND n.idx = s.idx + 1 WHERE s.id = ?",
        (section_id,),
    ).fetchone()
    guesses = not _shown(conn, section_id, "guesses") and bool(
        _guesses(conn, section_id)
    )
    recall_left = conn.execute(
        "SELECT 1 FROM book_cards b JOIN cards c ON c.id = b.card_id WHERE b.section_id = ?"
        " AND b.role = 'recall' AND c.kind != 'mc' AND NOT EXISTS (SELECT 1 FROM attempts a"
        " WHERE a.card_id = c.id)",
        (section_id,),
    ).fetchone()
    if _shown(conn, section_id, "words"):
        tail = _previews(conn, nxt[0], sid) if nxt and not _passed(conn, nxt[0]) else []
    elif (
        guesses
        or _unfinished(conn, section_id)
        or conn.execute(
            "SELECT 1 FROM steps s JOIN book_sessions b ON b.session_id = s.session_id JOIN"
            " sessions x ON x.id = s.session_id WHERE b.section_id = ? AND s.kind = 'words'"
            " AND s.served_at IS NOT NULL AND s.done_at IS NULL AND x.ended_at IS NULL"
            " AND coalesce(x.last_seen_at, x.created_at) > ? AND s.session_id != ?",
            (section_id, (store.now() - STALE_AFTER).isoformat(), sid),
        ).fetchone()
    ):
        tail = []
    else:
        tail = ["words"]
    return (
        _refresh(conn, section_id, guesses)
        + _to_ask(conn, section_id, (finish, recall), sid)
        + (
            ["guesses"]
            if guesses and not recall_left and not _guesses_held(conn, section_id)
            else []
        )
        + _to_ask(conn, section_id, rest, sid)
        + tail
    )


def waits(conn, section_id) -> dict | None:
    """None when a read section's break may start now. A break not yet started waits while
    a lesson can serve today or its new cards don't fit the review-time budget: lessons
    and breaks share session.fits, lessons first. Then {"opens": "later" when it fits
    after the lessons that serve today, else "tomorrow"; "budget": that fits, without its
    verdict}. A started break finishes, like a lesson."""
    from learn import session  # session imports this module

    if (
        not _passed(conn, section_id)
        or conn.execute(
            "SELECT 1 FROM steps s JOIN book_sessions b ON b.session_id = s.session_id JOIN"
            " book_cards c ON c.card_id = s.card_id WHERE b.section_id = ? AND c.role !="
            " 'preview' AND s.served_at IS NOT NULL",
            (section_id,),
        ).fetchone()
    ):
        return None
    new = conn.execute(
        "SELECT count(*) FROM book_cards b JOIN cards c ON c.id = b.card_id"
        " WHERE b.section_id = ? AND b.role != 'preview' AND c.fsrs_card IS"
        " NULL",
        (section_id,),
    ).fetchone()[0]
    lesson_id, today = session.lesson_ahead(conn)
    first = 0
    if today:
        # The lesson ahead serves today, then each later one while it still fits.
        first = session._new_cards(conn, lesson_id)
        for (lid,) in conn.execute(
            "SELECT DISTINCT lesson_id FROM steps WHERE lesson_id IS NOT"
            " NULL AND lesson_id != ? AND served_at IS NULL ORDER BY"
            " lesson_id",
            (lesson_id,),
        ).fetchall():
            n = session._new_cards(conn, lid)
            if not session.fits(conn, first + n)["fits"]:
                break
            first += n
    gate = session.fits(conn, first + new)
    fit = gate.pop("fits")
    if fit and not today:
        return None
    return {"opens": "later" if fit else "tomorrow", "budget": gate}


def pick(conn, sid, section_id, retries, ready) -> int | None:
    """The next step of a section break (part of the caller's transaction): a retry ready
    now, else the break's next card in order (due finish cards first), else any retry this
    session may take. `retries` and `ready` are retry step ids, as session._open_retries
    sorts them: none the serving rule holds back. No daily cap applies."""
    if ready:
        return ready[0]
    if left := _left(conn, section_id, sid):
        if left[0] == "guesses":
            return conn.execute(
                "INSERT INTO steps (session_id, kind, body) VALUES (?,?,?)",
                (sid, "guesses", json.dumps(_guesses(conn, section_id))),
            ).lastrowid
        if left[0] == "words":
            return conn.execute(
                "INSERT INTO steps (session_id, kind) VALUES (?,?)", (sid, "words")
            ).lastrowid
        return conn.execute(
            "INSERT INTO steps (session_id, kind, card_id) VALUES (?,?,?)",
            (sid, "question", left[0]),
        ).lastrowid
    return retries[0] if retries else None


def role(conn, card_id) -> str | None:
    row = conn.execute(
        "SELECT role FROM book_cards WHERE card_id = ?", (card_id,)
    ).fetchone()
    return row and row[0]


def is_guess(conn, step) -> bool:
    """A guess question at a section break: recorded, never graded nor scheduled."""
    return bool(
        step["card_id"]
        and section_of(conn, step["session_id"])
        and role(conn, step["card_id"]) == "preview"
    )


def held(conn, step) -> bool:
    """A guess whose answer is held: its section isn't passed yet."""
    if not is_guess(conn, step):
        return False
    row = conn.execute(
        "SELECT section_id FROM book_cards WHERE card_id = ?", (step["card_id"],)
    ).fetchone()
    return not _passed(conn, row[0])


def shown(conn, card):
    """A card as he sees it: a book card's text in his copy's numbering. Grading sees the
    same, so a picked option matches its answer."""
    book = _book_of(conn, card)
    if book is None:
        return card
    out = dict(card) | {
        f: books.render(book, card[f]) for f in ("prompt", "answer", "explanation")
    }
    if card["options"]:
        out["options"] = json.dumps(
            [books.render(book, o) for o in json.loads(card["options"])]
        )
    return out


def book_title(conn, card_id) -> str | None:
    """The title of the book a card belongs to, for the card's header; None if none."""
    row = conn.execute(
        "SELECT k.title FROM book_cards b JOIN book_sections s ON s.id ="
        " b.section_id JOIN books k ON k.id = s.book_id WHERE b.card_id = ?",
        (card_id,),
    ).fetchone()
    return row and row[0]


def _book_of(conn, card):
    return conn.execute(
        "SELECT k.* FROM book_cards b JOIN book_sections s ON s.id ="
        " b.section_id JOIN books k ON k.id = s.book_id WHERE b.card_id = ?",
        (card["id"],),
    ).fetchone()


def stored(conn, card, edits: dict) -> dict:
    """A book card's edits, sent as he sees it (shown), as stored: every chapter label of
    the book, in its numbering, turned back into its {ch:N} token, so an edit that moves
    a reference to another chapter still follows his numbering setting."""
    book = _book_of(conn, card)
    last = conn.execute(
        "SELECT max(last_ch) FROM book_sections WHERE book_id = ?", (book["id"],)
    ).fetchone()[0]
    tokens = {books.chapter(book, n): f"{{ch:{n}}}" for n in range(1, last + 1)}
    # Longest first, and never a prefix of a longer number: ch. 1, not ch. 12.
    label = re.compile(
        "(?:"
        + "|".join(map(re.escape, sorted(tokens, key=len, reverse=True)))
        + r")(?!\d)"
    )

    def back(text):  # anything not a string is the caller's to reject
        return (
            label.sub(lambda m: tokens[m[0]], text) if isinstance(text, str) else text
        )

    return {
        f: [back(o) for o in v]
        if f == "options" and isinstance(v, list)
        else back(v)
        if f in ("prompt", "answer", "explanation")
        else v
        for f, v in edits.items()
    }


def reveals(conn) -> list[tuple[int, int]]:
    """(card, revealed card) for every card that gives away another's answer (a finish
    card's: its line's ending), from the import (books.reveals): a line's who and why
    cards, and every pair the content lists."""
    return sorted(books.reveals(conn))


def _waiting(conn, edges, at=None) -> set[int]:
    """The revealed cards not answered since they last came due (not yet in FSRS: never
    answered), so a card that is due, new, or open unanswered in another session. Not a
    multiple-choice recall card before its section's break is over: the break never asks
    it (it joins reviews after), so it can't go first there. Nor a card the card pause
    keeps out of reviews at `at`: it can't be answered until the pause is over."""
    answered = {
        r[0]
        for r in conn.execute(
            "SELECT DISTINCT a.card_id FROM attempts a JOIN cards f ON f.id = a.card_id"
            " WHERE f.due IS NULL OR f.due > ? OR a.received_at >= f.due",
            (store.now().isoformat(),),
        )
    }
    unasked = {
        r[0]
        for r in conn.execute(
            "SELECT c.id FROM book_cards b JOIN cards c ON c.id = b.card_id WHERE b.role ="
            " 'recall' AND c.kind = 'mc' AND c.fsrs_card IS NULL"
        )
    }
    paused = store.paused_cards(conn, at)
    return {other for _, other in edges} - answered - unasked - paused


def _holding(conn, at=None) -> set[int]:
    """Every card that reveals a card still _waiting, guess questions included."""
    edges = reveals(conn)
    waiting = _waiting(conn, edges, at)
    return {card for card, other in edges if other in waiting}


def held_back(conn, at=None) -> set[int]:
    """The serving rule, for normal sessions and breaks alike: a card waits until every
    card it reveals has been answered since it last came due. A guess question is asked
    before its section is read, so its answer, not itself, waits: the break's guesses
    step (_guesses_held). As of now, but with the card pause as of `at`."""
    held = _holding(conn, at)
    return held - {
        r[0]
        for r in conn.execute("SELECT card_id FROM book_cards WHERE role = 'preview'")
    }


def _guesses_held(conn, section_id) -> bool:
    """The guesses step shows the section's guess answers: it waits like the cards."""
    held = _holding(conn)
    return any(
        r[0] in held
        for r in conn.execute(
            "SELECT card_id FROM book_cards WHERE section_id = ? AND role = 'preview'",
            (section_id,),
        )
    )


def _unanswered(conn, section_id) -> int:
    """The section's cards, its multiple-choice recall cards included, never answered."""
    return conn.execute(
        "SELECT count(*) FROM book_cards b WHERE b.section_id = ? AND b.role IN"
        f" ({','.join('?' * len(ORDER))}) AND NOT EXISTS (SELECT 1 FROM attempts a WHERE"
        " a.card_id = b.card_id)",
        (section_id, *ORDER),
    ).fetchone()[0]


def _unfinished(conn, section_id) -> int:
    """The section's break cards not yet graduated."""
    return conn.execute(
        "SELECT count(*) FROM book_cards b JOIN cards c ON c.id = b.card_id WHERE b.section_id"
        f" = ? AND b.role IN ({','.join('?' * len(ORDER))}) AND c.fsrs_card IS NULL"
        " AND NOT (b.role = 'recall' AND c.kind = 'mc')",
        (section_id, *ORDER),
    ).fetchone()[0]


def after_review(conn, card_id, at) -> None:
    """Part of the caller's transaction, after a card's review or graduation. When a
    break's last card graduates, the break is finished and the section's multiple-choice
    recall cards join reviews."""
    row = conn.execute(
        "SELECT * FROM book_cards WHERE card_id = ?", (card_id,)
    ).fetchone()
    if row is None:
        return
    sec = row["section_id"]
    if conn.execute(
        "SELECT 1 FROM passed_sections WHERE section_id = ? AND joined = 0 AND"
        " finished_at IS NULL",
        (sec,),
    ).fetchone() and not _unfinished(conn, sec):
        conn.execute(
            "UPDATE passed_sections SET finished_at = ? WHERE section_id = ?",
            (at.isoformat(), sec),
        )
        _make_due(
            conn, [sec], ("recall",), at
        )  # its free recall cards graduated already


def reopen(conn, card_id) -> None:
    """Part of the caller's transaction: a graduation undone reopens its section's break
    as unfinished."""
    row = conn.execute(
        "SELECT p.* FROM passed_sections p JOIN book_cards b ON b.section_id ="
        " p.section_id WHERE b.card_id = ? AND p.finished_at IS NOT NULL",
        (card_id,),
    ).fetchone()
    if row and _unfinished(conn, row["section_id"]):
        conn.execute(
            "UPDATE passed_sections SET finished_at = NULL WHERE section_id = ?",
            (row["section_id"],),
        )
