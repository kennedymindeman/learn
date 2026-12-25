"""Word lookups while reading a book (#39): what a word means as the book uses it where
his bookmark is, the book's own sentence using it, and a vocab card he may accept."""

import json
import re
import sqlite3
from datetime import timedelta
from pathlib import Path

from fsrs import Card

from learn import books, llm, store
from learn.writing import PLAIN

CONTENT = Path(__file__).resolve().parent / "content"  # the wheel puts it here
if not CONTENT.is_dir():  # a checkout keeps it at its root
    CONTENT = Path(__file__).resolve().parents[2] / "content"
FIRST_DUE = timedelta(days=1)  # an accepted card's first review, with none before it
ABBREV = re.compile(
    r"\b(?:Mr|Mrs|Dr|St|Esq)\.$"
)  # a full stop after these ends no sentence
END = re.compile(r"[.!?][”’]?(?=\s+[“‘]?[A-Z])")
# An illustration's caption, which may hold a bracketed credit: not the book's prose.
ILLUSTRATION = re.compile(r"\[Illustration[^\[\]]*(?:\[[^\[\]]*\][^\[\]]*)*\]")

LOOKUP = (
    """Explain a word as a novel uses it. The reader, an adult reading {title} by {author},
is in {where} and looked up "{word}".
{context}

Give just the meaning the author uses here. Aim for one short phrase, at most 25 words.
Say it once. Use simpler words than the word being defined. Leave out quotes and plot details.
Reply with only a JSON object: {{"meaning": "..."}}"""
    + PLAIN
)


def _chapters(book) -> dict[int, list[str]]:
    """The book's source text as sentences per chapter, 1 to n: verbatim but for line
    breaks, Gutenberg's italics underscores and illustrations."""
    content = json.loads((CONTENT / f"{book['slug']}.json").read_text(encoding="utf-8"))
    text = (CONTENT / content["source_text"]).read_text(encoding="utf-8")
    text = text.split("*** END OF THE PROJECT GUTENBERG")[0]
    # Split first: a chapter's heading may close an illustration ("Chapter I.]").
    return {
        i: [
            s
            for p in re.split(r"\n\s*\n", ILLUSTRATION.sub("", part))
            for s in _sentences(p)
        ]
        for i, part in enumerate(books.HEADING.split(text))
        if i
    }


def _sentences(paragraph: str) -> list[str]:
    paragraph = " ".join(paragraph.replace("_", "").split())
    out, start = [], 0
    for m in END.finditer(paragraph):
        if not ABBREV.search(paragraph[start : m.end()]):
            out.append(paragraph[start : m.end()])
            start = m.end() + 1
    return [s for s in [*out, paragraph[start:]] if s]


def _pattern(word: str) -> re.Pattern:
    """`word` whole, any case, a straight apostrophe matching the book's curly one."""
    body = re.sub("['’]", "['’]", re.escape(word))
    return re.compile(rf"(?<!\w){body}(?!\w)", re.IGNORECASE)


def _front(book, word: str) -> str:
    """The word as a card's front, so "Caprice" and "caprice" are one card: as the book
    writes it mid-sentence, lowercase if it is anywhere, so only a name keeps its capital.
    Lowercase as given, with curly apostrophes, when the book never has it mid-sentence."""
    pattern = _pattern(word)
    forms = [
        m[0]
        for sentences in _chapters(book).values()
        for s in sentences
        for m in pattern.finditer(s)
        if re.search(r"\w", s[: m.start()])
    ]
    return next(
        (f for f in forms if not f[0].isupper()), forms[0] if forms else _same(word)
    )


def _same(front: str) -> str:
    """A front as compared for duplicates: any case, either apostrophe."""
    return front.lower().replace("'", "’")


class Exists(LookupError):
    """The book already has a vocab card for this word: `card_id`."""

    def __init__(self, card_id):
        super().__init__("a card for this word from this book already exists")
        self.card_id = card_id


def find(book, reading: int, word: str) -> tuple[int | None, str | None]:
    """The first sentence using `word` (_pattern) and its chapter: in chapter `reading`,
    else the nearest chapter before it. Never a chapter after it, which he hasn't read.
    (None, None) when none does."""
    pattern = _pattern(word)
    chapters = _chapters(book)
    for ch in range(reading, 0, -1):
        for s in chapters.get(ch, []):
            if pattern.search(s):
                return ch, s
    return None, None


def _reading(conn, book_id, session=None) -> int:
    """The chapter he is reading: the one after the last he finished (the last chapter
    once he has finished the book). In `session`, a read section's break, that section's
    last chapter, wherever the bookmark is now: the next chapter belongs to a section whose
    questions are still to come."""
    if session is not None:
        row = conn.execute(
            "SELECT s.book_id, s.last_ch FROM book_sessions b JOIN"
            " book_sections s ON s.id = b.section_id JOIN passed_sections p ON"
            " p.section_id = s.id WHERE b.session_id = ?",
            (session,),
        ).fetchone()
        if row is None or row["book_id"] != book_id:
            raise ValueError(
                "session must be the break of a section of this book he has read"
            )
        return row["last_ch"]
    mark = conn.execute(
        "SELECT ch FROM bookmarks WHERE book_id = ?", (book_id,)
    ).fetchone()
    last = conn.execute(
        "SELECT max(last_ch) FROM book_sections WHERE book_id = ?", (book_id,)
    ).fetchone()[0]
    return min((mark[0] if mark else 0) + 1, last)


def lookup(conn, book_id: int, word: str, session: int | None = None) -> dict:
    """What `word` means in the book, from the model, with the book's sentence using it
    from the chapter he is reading or the nearest before it (find); in `session`, a break,
    from its section's last chapter or before. The lookup belongs to that sentence's
    section, else the section he is reading. Stored before the model is asked, so a failed
    reply leaves its row with no meaning."""
    word = re.sub(r"^[\W_]+|[\W_]+$", "", word)  # as typed or spoken: "Tolerable."
    if not word:
        raise ValueError("word is required")
    book = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
    if book is None:
        raise KeyError(book_id)
    word = _front(book, word)
    reading = _reading(conn, book_id, session)
    ch, sentence = find(book, reading, word)
    section = conn.execute(
        "SELECT * FROM book_sections WHERE book_id = ? AND first_ch <= ?"
        " AND last_ch >= ?",
        (book_id, ch or reading, ch or reading),
    ).fetchone()
    with conn:
        lid = conn.execute(
            "INSERT INTO lookups (book_id, section_id, word, sentence, ch,"
            " created_at) VALUES (?,?,?,?,?,?)",
            (
                book_id,
                section["id"],
                word,
                sentence,
                ch or reading,
                store.now().isoformat(),
            ),
        ).lastrowid
    where = books.chapter(book, reading)
    context = (
        f"The book's sentence using it: {sentence}"
        if sentence
        else "It doesn't occur in what he has read so far: give the sense this book most"
        " likely means."
    )
    reply, model = llm.ask(
        LOOKUP.format(
            title=book["title"],
            author=book["author"],
            where=where,
            word=word,
            context=context,
        )
    )
    meaning = reply.get("meaning")
    if not isinstance(meaning, str) or not meaning.strip():
        raise llm.Unavailable("the model gave no meaning")
    with conn:
        conn.execute(
            "UPDATE lookups SET meaning = ?, model = ? WHERE id = ?",
            (meaning.strip(), model, lid),
        )
    return {
        "lookup_id": lid,
        "word": word,
        "meaning": meaning.strip(),
        "sentence": sentence,
        "chapter": sentence and books.chapter(book, ch),
        "section_id": section["id"],
    }


def accept(conn, lookup_id: int, definition: str | None = None) -> tuple[int, bool]:
    """Save a lookup as a vocab card, `definition` (his edit) in place of the model's
    meaning; returns its id and whether it is new. Front: the word only. Back: the
    definition, then the book's sentence with its chapter as a token, shown in his copy's
    numbering. Linked with role vocab to the section holding the lookup's chapter now (a
    re-import may have moved it). It enters reviews unreviewed, due a day later
    (FIRST_DUE). All of it is written at once, so a failed accept can be sent again, and
    a lookup already accepted answers with its card: the reply may have been lost. Exists
    if the book has a vocab card for the word from another lookup, whatever its title."""
    row = conn.execute(
        "SELECT l.*, b.title, b.source_url FROM lookups l JOIN books b"
        " ON b.id = l.book_id WHERE l.id = ?",
        (lookup_id,),
    ).fetchone()
    if row is None:
        raise KeyError(lookup_id)
    if row["card_id"] is not None:
        return row["card_id"], False
    if row["meaning"] is None:
        raise LookupError("that lookup has no meaning to save: look the word up again")
    sentence = f"“{row['sentence']}” ({{ch:{row['ch']}}})" if row["sentence"] else ""
    at = store.now()
    first = Card(due=at + FIRST_DUE)  # a new FSRS card, as reading._make_due makes them
    conn.execute(
        "BEGIN IMMEDIATE"
    )  # two accepts at once: the second sees the first's card
    try:
        with conn:
            if cid := conn.execute(
                "SELECT card_id FROM lookups WHERE id = ?", (lookup_id,)
            ).fetchone()[0]:
                return cid, False
            for cid, front in conn.execute(
                "SELECT c.id, c.prompt FROM book_cards b JOIN book_sections s ON s.id ="
                " b.section_id JOIN cards c ON c.id = b.card_id WHERE s.book_id = ? AND"
                " b.role = 'vocab'",
                (row["book_id"],),
            ):
                if _same(front) == _same(row["word"]):
                    raise Exists(cid)
            section = conn.execute(
                "SELECT id FROM book_sections WHERE book_id = ? AND"
                " first_ch <= ? AND last_ch >= ?",
                (row["book_id"], row["ch"], row["ch"]),
            ).fetchone()[0]
            cid = conn.execute(
                "INSERT INTO cards (prompt, answer, source, explanation, source_span, source_url,"
                " fsrs_card, due, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    row["word"],
                    definition or row["meaning"],
                    row["title"],
                    sentence,
                    row["sentence"] or "",
                    row["source_url"],
                    first.to_json(),
                    first.due.isoformat(),
                    at.isoformat(),
                ),
            ).lastrowid
            # His own link, not the content's: a re-import leaves role vocab alone.
            conn.execute(
                "INSERT INTO book_cards VALUES (?,?,?,?,?,?)",
                (cid, section, f"vocab-{cid}", "vocab", row["ch"], None),
            )
            conn.execute(
                "UPDATE lookups SET section_id = ?, card_id = ? WHERE id = ?",
                (section, cid, lookup_id),
            )
    except (
        sqlite3.IntegrityError
    ):  # UNIQUE (source, prompt): a content card has this front
        raise LookupError("a card from this book already has this front") from None
    return cid, True
