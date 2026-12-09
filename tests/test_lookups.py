import sqlite3
import threading
from datetime import datetime, timedelta

import pytest
from fsrs import Card, State

from learn import books, llm, lookups, reading, session, speech, store
from test_api import call, segment, wav  # noqa: F401  (call: test_api's server)
from test_books import CONTENT, SHIPPED, edited

# Vol. I, ch. 1 of the source text, as it reads there.
CAPRICE = ("Mr. Bennet was so odd a mixture of quick parts, sarcastic humour, reserve, and"
           " caprice, that the experience of three-and-twenty years had been insufficient to"
           " make his wife understand his character.")
MEANING = "Sudden, unaccountable changes of mind or mood."


@pytest.fixture
def book(conn):
    books.import_book(conn, CONTENT)
    return conn.execute("SELECT * FROM books").fetchone()


def stub(monkeypatch, meaning=f" {MEANING} "):
    """The model's lookup reply; returns the prompts it was sent."""
    prompts = []

    def ask(prompt, search=False):
        prompts.append(prompt)
        return {"meaning": meaning}, "fake-model"

    monkeypatch.setattr(llm, "ask", ask)
    return prompts


def section(conn, idx):
    return conn.execute("SELECT id FROM book_sections WHERE idx = ?", (idx,)).fetchone()[0]


def test_lookup_explains_a_word_with_the_books_sentence(call, conn, book, monkeypatch):
    prompts = stub(monkeypatch)
    call("POST", f"/books/{book['id']}/bookmark", {"chapter": 6})
    status, out = call("POST", f"/books/{book['id']}/lookups", {"word": " caprice "})
    assert status == 201
    assert out == {"lookup_id": out["lookup_id"], "word": "caprice", "meaning": MEANING,
                   "sentence": CAPRICE, "chapter": "Vol. I, ch. 1", "section_id": section(conn, 0)}
    [prompt] = prompts
    assert '"caprice"' in prompt and CAPRICE in prompt and "Pride and Prejudice" in prompt
    assert "is in Vol. I, ch. 7" in prompt  # he finished ch. 6
    row = conn.execute("SELECT * FROM lookups").fetchone()
    assert (row["word"], row["meaning"], row["sentence"], row["ch"], row["model"],
            row["card_id"]) == ("caprice", MEANING, CAPRICE, 1, "fake-model", None)
    # The sentence is the source text's, as the import's quote check reads it.
    text = (SHIPPED.parent / "pg1342.txt").read_text(encoding="utf-8")
    assert books._norm(CAPRICE) in books.chapters(text)[1]


@pytest.mark.parametrize("mark", [6, 3, 0])
@pytest.mark.parametrize("word, ch", [("Netherfield", 6), ("carriage", 5), ("militia", None)])
def test_a_lookup_at_a_break_never_quotes_the_next_section(call, conn, book, monkeypatch,
                                                            word, ch, mark):
    """At section 1's break (ch. 1 to 6 read), the chapter he'd read next is section 2's,
    whose recall is still to come: "militia" there would quote a recall answer. The break's
    section sets the limit, so moving the bookmark back since changes nothing."""
    prompts = stub(monkeypatch)
    call("POST", f"/books/{book['id']}/bookmark", {"chapter": 6})
    sid = call("POST", "/sessions", {"section": section(conn, 0)})[1]["session_id"]
    call("POST", f"/books/{book['id']}/bookmark", {"chapter": mark})
    path = f"/books/{book['id']}/lookups"
    status, out = call("POST", path, {"word": word, "session": sid})
    assert status == 201
    row = conn.execute("SELECT ch FROM lookups WHERE id = ?", (out["lookup_id"],)).fetchone()
    assert out["chapter"] == (ch and f"Vol. I, ch. {ch}") and row["ch"] <= 6
    assert "is in Vol. I, ch. 6" in prompts[0]
    if mark == 6:  # away from a break he is reading ch. 7, which has each of them
        assert call("POST", path, {"word": word})[1]["chapter"] == "Vol. I, ch. 7"
    normal = call("POST", "/sessions", {})[1]["session_id"]
    for bad in ("yes", normal, 9999):  # not a break of a section he has read
        assert call("POST", path, {"word": word, "session": bad})[0] == 400


def test_lookup_searches_the_chapter_he_is_reading_then_back(conn, book, monkeypatch):
    prompts = stub(monkeypatch)
    out = lookups.lookup(conn, book["id"], "Caprice.")  # no bookmark: he is reading ch. 1
    assert (out["word"], out["sentence"], out["chapter"]) == ("caprice", CAPRICE, "Vol. I, ch. 1")
    # A word only later in the same section (ch. 3): not read yet, so no sentence.
    out = lookups.lookup(conn, book["id"], "tolerable")
    assert (out["sentence"], out["chapter"], out["section_id"]) == (None, None, section(conn, 0))
    assert out["meaning"] == MEANING
    assert "doesn't occur in what he has read" in prompts[-1] and "Vol. I, ch. 1" in prompts[-1]
    # Finished ch. 6: he is reading ch. 7, the next section's first, and its words are found.
    reading.move_bookmark(conn, book["id"], 6)
    out = lookups.lookup(conn, book["id"], "regimentals")
    assert (out["chapter"], out["section_id"]) == ("Vol. I, ch. 7", section(conn, 1))
    assert "regimentals" in out["sentence"] and "Vol. I, ch. 7" in prompts[-1]
    # A word only in an earlier section is found there, and the lookup belongs to it.
    reading.move_bookmark(conn, book["id"], 7)
    out = lookups.lookup(conn, book["id"], "caprice")
    assert (out["sentence"], out["chapter"], out["section_id"]) == (
        CAPRICE, "Vol. I, ch. 1", section(conn, 0))
    # The sentence's chapter, else the one he was reading.
    assert [r[0] for r in conn.execute("SELECT ch FROM lookups ORDER BY id")] == [1, 1, 7, 1]
    # Nearest chapter first; whole words only; illustration captions aren't the book's prose.
    assert lookups.find(book, 61, "caprice")[0] == 34  # also in chapters 1, 24 and 33
    assert lookups.find(book, 6, "capric") == (None, None)
    ch, sentence = lookups.find(book, 3, "tolerable")  # ch. 3 also has its illustration
    assert ch == 3 and sentence.startswith("“Which do you mean?” and turning round")


def test_accepting_a_lookup_makes_a_word_only_vocab_card_in_review(call, conn, book,
                                                                     monkeypatch):
    stub(monkeypatch)
    call("POST", f"/books/{book['id']}/bookmark", {"chapter": 6})
    lid = call("POST", f"/books/{book['id']}/lookups", {"word": "caprice"})[1]["lookup_id"]
    status, out = call("POST", f"/lookups/{lid}/accept", {})
    assert status == 201
    cid = out["card_id"]
    assert out == {"card_id": cid, "prompt": "caprice", "answer": MEANING,
                   "explanation": f"“{CAPRICE}” (Vol. I, ch. 1)"}
    card = store.get_card(conn, cid)
    assert (card["prompt"], card["answer"], card["source"], card["source_span"]) == (
        "caprice", MEANING, "Pride and Prejudice", CAPRICE)
    assert card["explanation"] == f"“{CAPRICE}” ({{ch:1}})"  # his copy's numbering, as shown
    link = conn.execute("SELECT * FROM book_cards WHERE card_id = ?", (cid,)).fetchone()
    assert (link["section_id"], link["item"], link["role"], link["ch"], link["quote_key"]) == (
        section(conn, 0), f"vocab-{cid}", "vocab", 1, None)
    # A new FSRS card due a day after accepting, with no review: he hasn't been asked it.
    fsrs = Card.from_json(card["fsrs_card"])
    accepted = datetime.fromisoformat(card["created_at"])
    assert (fsrs.state, fsrs.stability, fsrs.last_review) == (State.Learning, None, None)
    assert datetime.fromisoformat(card["due"]) == fsrs.due == accepted + timedelta(days=1)
    assert conn.execute("SELECT count(*) FROM review_logs").fetchone()[0] == 0
    assert conn.execute("SELECT card_id FROM lookups WHERE id = ?", (lid,)).fetchone()[0] == cid
    # Sent again (its reply lost): the same card, made once.
    assert call("POST", f"/lookups/{lid}/accept", {"definition": "Whim."}) == (200, out)
    assert conn.execute("SELECT count(*) FROM book_cards WHERE role = 'vocab'").fetchone()[0] == 1
    assert cid not in [r["id"] for r in store.due_cards(conn)]
    # Once due, a normal session asks it: the word alone on the front.
    later = accepted + timedelta(days=1, minutes=1)
    monkeypatch.setattr(store, "now", lambda: later)
    assert cid in [r["id"] for r in store.due_cards(conn)]
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    assert (step["card_id"], step["prompt"]) == (cid, "caprice")


def test_accept_with_an_edited_definition(call, conn, book, monkeypatch):
    stub(monkeypatch)
    lid = call("POST", f"/books/{book['id']}/lookups", {"word": "caprice"})[1]["lookup_id"]
    for bad in ({"definition": ""}, {"definition": "  "}, {"definition": 3}):
        assert call("POST", f"/lookups/{lid}/accept", bad)[0] == 400
    status, out = call("POST", f"/lookups/{lid}/accept", {"definition": " Whim. "})
    assert status == 201 and out["prompt"] == "caprice" and out["answer"] == "Whim."
    assert store.get_card(conn, out["card_id"])["answer"] == "Whim."
    # The model's own reply stays as it gave it.
    assert conn.execute("SELECT meaning FROM lookups").fetchone()[0] == MEANING


def test_a_word_not_read_yet_makes_a_card_with_no_sentence(conn, book, monkeypatch):
    stub(monkeypatch)
    reading.move_bookmark(conn, book["id"], 8)
    out = lookups.lookup(conn, book["id"], "obsequious")  # first used in ch. 60
    cid = lookups.accept(conn, out["lookup_id"])[0]
    card = store.get_card(conn, cid)
    assert (card["prompt"], card["answer"], card["explanation"], card["source_span"]) == (
        "obsequious", MEANING, "", "")
    link = conn.execute("SELECT section_id, ch FROM book_cards WHERE card_id = ?",
                        (cid,)).fetchone()
    assert tuple(link) == (section(conn, 1), 9)  # the chapter he was reading


def test_lookup_errors(call, conn, book, monkeypatch):
    assert call("POST", "/books/99/lookups", {"word": "caprice"})[0] == 404
    for bad in ({}, {"word": ""}, {"word": " "}, {"word": "…"}, {"word": 3}):
        assert call("POST", f"/books/{book['id']}/lookups", bad)[0] == 400
    assert call("POST", "/lookups/99/accept", {})[0] == 404
    stub(monkeypatch, meaning="")
    status, out = call("POST", f"/books/{book['id']}/lookups", {"word": "caprice"})
    assert (status, out) == (502, {"error": "the model gave no meaning"})
    lid = conn.execute("SELECT id FROM lookups").fetchone()[0]  # kept, with no meaning
    assert call("POST", f"/lookups/{lid}/accept", {})[0] == 409
    stub(monkeypatch)
    first = call("POST", f"/books/{book['id']}/lookups", {"word": "caprice"})[1]["lookup_id"]
    again = call("POST", f"/books/{book['id']}/lookups", {"word": "Caprice"})[1]["lookup_id"]
    status, made = call("POST", f"/lookups/{first}/accept", {})
    assert status == 201
    status, out = call("POST", f"/lookups/{again}/accept", {})  # any case: the same card
    assert status == 409 and "already exists" in out["error"]
    assert out["card_id"] == made["card_id"]  # so he can open it
    assert conn.execute("SELECT count(*) FROM cards WHERE prompt LIKE 'caprice'"
                        ).fetchone()[0] == 1


def test_a_renamed_book_still_has_one_card_per_word(tmp_path, call, conn, book, monkeypatch):
    stub(monkeypatch)
    lid = lookups.lookup(conn, book["id"], "caprice")["lookup_id"]
    cid = lookups.accept(conn, lid)[0]
    books.import_book(conn, edited(tmp_path, lambda b: b.__setitem__("title", "P&P")))
    assert conn.execute("SELECT title FROM books").fetchone()[0] == "P&P"
    lid = lookups.lookup(conn, book["id"], "Caprice")["lookup_id"]
    status, out = call("POST", f"/lookups/{lid}/accept", {})
    assert (status, out["card_id"]) == (409, cid)
    # A word the book never uses: either apostrophe is the same front.
    lid = lookups.lookup(conn, book["id"], "ain't")["lookup_id"]
    assert lookups.lookup(conn, book["id"], "ain’t")["word"] == "ain’t"
    cid = lookups.accept(conn, lid)[0]
    assert store.get_card(conn, cid)["prompt"] == "ain’t"
    with pytest.raises(lookups.Exists):
        lookups.accept(conn, lid + 1)


def merge_section_2_into_3(book):
    s2, s3 = book["sections"].pop(1), book["sections"][1]
    s3["from"] = s2["from"]
    for role in ("preview", "recall", "quotes", "concepts"):
        s3[role] = s2[role] + s3[role]


def test_accept_links_the_section_holding_the_chapter_now(tmp_path, call, conn, book,
                                                          monkeypatch):
    stub(monkeypatch)
    reading.move_bookmark(conn, book["id"], 6)  # reading ch. 7, section 2's first
    out = lookups.lookup(conn, book["id"], "regimentals")
    assert out["section_id"] == section(conn, 1)
    # A re-import merges section 2 into section 3 before he accepts: section 2 is gone.
    books.import_book(conn, edited(tmp_path, merge_section_2_into_3))
    assert conn.execute("SELECT count(*) FROM book_sections WHERE id = ?",
                        (out["section_id"],)).fetchone()[0] == 0
    status, card = call("POST", f"/lookups/{out['lookup_id']}/accept", {})
    assert status == 201 and card["explanation"].endswith("” (Vol. I, ch. 7)")
    link = conn.execute("SELECT section_id, ch FROM book_cards WHERE card_id = ?",
                        (card["card_id"],)).fetchone()
    assert tuple(link) == (section(conn, 1), 7)  # section 3, now chapters 7 to 18
    assert conn.execute("SELECT key, first_ch FROM book_sections WHERE id = ?",
                        (link[0],)).fetchone()[:] == ("s3", 7)


def test_the_front_is_the_books_spelling(conn, book, monkeypatch):
    stub(monkeypatch)
    reading.move_bookmark(conn, book["id"], 54)  # reading ch. 55
    # A straight apostrophe finds the book's curly one, and the front takes the book's.
    out = lookups.lookup(conn, book["id"], "Shan't")
    assert out["word"] == "shan’t" and "shan’t" in out["sentence"] and out["chapter"]
    assert lookups.find(book, 13, "o'clock")[0] == 13 and lookups.find(book, 7, "o'clock") == (
        None, None)  # first in ch. 8
    # A name keeps its capital however it is typed; a word the book lacks is lowercased.
    assert lookups.lookup(conn, book["id"], "MERYTON")["word"] == "Meryton"
    assert lookups.lookup(conn, book["id"], "Zeitgeist")["word"] == "zeitgeist"


class Flaky(sqlite3.Connection):
    """Fails linking a vocab card once, after its card is written."""
    failed = False

    def execute(self, sql, *args):
        if sql.startswith("INSERT INTO book_cards") and not Flaky.failed:
            Flaky.failed = True
            raise sqlite3.OperationalError("database is locked")
        return super().execute(sql, *args)


def test_a_failed_accept_leaves_nothing_and_can_be_sent_again(conn, book, monkeypatch):
    stub(monkeypatch)
    lid = lookups.lookup(conn, book["id"], "caprice")["lookup_id"]
    flaky = sqlite3.connect(store.db_path(), factory=Flaky)
    flaky.row_factory = sqlite3.Row
    with pytest.raises(sqlite3.OperationalError):
        lookups.accept(flaky, lid)
    assert conn.execute("SELECT count(*) FROM cards WHERE prompt = 'caprice'").fetchone()[0] == 0
    assert conn.execute("SELECT card_id FROM lookups").fetchone()[0] is None
    cid, new = lookups.accept(flaky, lid)
    assert new
    assert conn.execute("SELECT role FROM book_cards WHERE card_id = ?", (cid,)).fetchone()[0] \
        == "vocab"


class Paused:
    """A connection that, once it has looked for the book's vocab cards, waits for the
    other accept to look too: without BEGIN IMMEDIATE neither would see the other's card."""

    def __init__(self, conn, barrier):
        self.conn, self.barrier = conn, barrier

    def execute(self, sql, *args):
        cur = self.conn.execute(sql, *args)
        if "b.role = 'vocab'" in sql:
            try:
                self.barrier.wait(timeout=2)
            except threading.BrokenBarrierError:  # the other is waiting for the write lock
                pass
        return cur

    def __enter__(self):
        return self.conn.__enter__()

    def __exit__(self, *exc):
        return self.conn.__exit__(*exc)


def test_two_accepts_of_one_word_at_once_make_one_card(conn, book, monkeypatch):
    stub(monkeypatch)
    lids = [lookups.lookup(conn, book["id"], "caprice")["lookup_id"] for _ in range(2)]
    barrier, outcomes = threading.Barrier(2), []

    def accept(lid):
        try:
            outcomes.append(("new", lookups.accept(Paused(store.connect(), barrier), lid)[0]))
        except lookups.Exists as e:
            outcomes.append(("exists", e.card_id))
        except Exception as e:
            outcomes.append(("error", repr(e)))

    threads = [threading.Thread(target=accept, args=(lid,)) for lid in lids]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    [cid] = [r[0] for r in conn.execute("SELECT id FROM cards WHERE prompt = 'caprice'")]
    assert sorted(outcomes) == [("exists", cid), ("new", cid)]


def test_transcribe_without_a_step(call, monkeypatch):
    heard = []

    def whisper(samples, prompt):
        heard.append(prompt)
        return [segment(" Caprice.")]

    monkeypatch.setattr(speech, "whisper", whisper)
    path = ("POST", "/transcribe")
    assert call(*path, wav(), {"Content-Type": "audio/wav"}) == (200, {"text": "Caprice."})
    assert heard == [""]  # no question, so no vocabulary prompt
    assert call(*path, wav(amplitude=0), {"Content-Type": "audio/wav"}) == (200, {"text": ""})
    assert call(*path, b"not a wav", {"Content-Type": "audio/wav"})[0] == 400
    assert call(*path, {"word": "x"})[0] == 415
