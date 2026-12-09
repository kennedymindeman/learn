import json
import sqlite3
from pathlib import Path

import pytest

from fsrs import Rating

from learn import books, checks, cli, store

# The importer's tests run on a frozen copy of the content, so editing the shipped content
# (as the 2026-11-08 card repair does) doesn't move their fixtures.
CONTENT = Path(__file__).resolve().parent / "fixtures" / "pride-and-prejudice.json"
SHIPPED = Path(__file__).resolve().parent.parent / "content" / "pride-and-prejudice.json"
ROLE_COUNTS = {"preview": 44, "recall": 59, "line_finish": 33, "line_who": 30, "line_why": 33,
               "concept": 21}


def edited(tmp_path, change):
    """A copy of the P&P content with `change` applied, still citing the real text."""
    book = json.loads(CONTENT.read_text())
    book["source_text"] = str(CONTENT.parent / book["source_text"])
    change(book)
    path = tmp_path / "book.json"
    path.write_text(json.dumps(book))
    return path


def test_the_shipped_content_imports_without_the_cards_review_deleted(conn):
    added, *_ = books.import_book(conn, SHIPPED)
    assert added["sections"] == 11
    items = {r[0] for r in conn.execute("SELECT item FROM book_cards")}
    gone = {"question-wickham-explains-elizabeth", "concept-shared-respectability",
            "concept-judged-by-family", "line_who-truth-universally", "line_who-not-romantic",
            "line_why-truth-universally"}
    assert not gone & items
    # Card 191's second reason is a new question in the content, not a split-off card.
    assert "question-darcy-letter-family" in items
    edges = {tuple(r) for r in conn.execute(
        "SELECT a.item, b.item FROM book_card_reveals r JOIN book_cards a ON a.card_id ="
        " r.card_id JOIN book_cards b ON b.card_id = r.revealed_id")}
    assert {("line_why-in-the-middle", "line_who-in-the-middle"),
            ("line_why-captivated-by-youth", "line_who-captivated-by-youth")} <= edges


def test_a_book_card_names_its_book_for_the_review_header(conn):
    from learn import reading
    books.import_book(conn, CONTENT)
    cid = conn.execute("SELECT card_id FROM book_cards LIMIT 1").fetchone()[0]
    assert reading.book_title(conn, cid) == "Pride and Prejudice"
    assert reading.book_title(conn, store.add_card(conn, "Q?", "A.", "s")) is None


def test_import_creates_sections_and_cards(conn, capsys):
    assert cli.import_book(CONTENT, conn=conn) == 11 + sum(ROLE_COUNTS.values())

    out = capsys.readouterr().out
    assert "Added 11 sections and 220 cards (44 preview, 59 recall, 33 line_finish," in out
    assert "Updated 0 sections and 0 cards.\nUnchanged 0 sections and 0 cards." in out
    assert conn.execute("SELECT count(*) FROM book_sections").fetchone()[0] == 11
    roles = dict(conn.execute("SELECT role, count(*) FROM book_cards GROUP BY role").fetchall())
    assert roles == ROLE_COUNTS
    # Nothing enters reviews until it is served.
    assert conn.execute("SELECT count(*) FROM cards WHERE fsrs_card IS NOT NULL"
                        " OR due IS NOT NULL").fetchone()[0] == 0
    # Each key line is asked three ways, tied by its quote key; three lines that share a
    # scene with another have no who card.
    keys = dict(conn.execute("SELECT quote_key, group_concat(role) FROM book_cards WHERE"
                             " quote_key IS NOT NULL GROUP BY quote_key").fetchall())
    assert len(keys) == 33
    assert {k for k, roles in keys.items() if "line_who" not in roles} == {
        "never-ridicule", "gentlemanlike", "gentlemans-daughter"}
    assert all({"line_finish", "line_why"} <= set(roles.split(",")) for roles in keys.values())
    who = conn.execute("SELECT c.* FROM cards c JOIN book_cards b ON b.card_id = c.id"
                       " WHERE b.quote_key = 'truth-universally' AND b.role = 'line_who'"
                       ).fetchone()
    options = json.loads(who["options"])
    assert who["kind"] == "mc" and len(options) == 3
    assert who["answer"] == "The narrator, in the novel's opening sentence" in options
    finish = conn.execute("SELECT c.* FROM cards c JOIN book_cards b ON b.card_id = c.id"
                          " WHERE b.quote_key = 'truth-universally' AND b.role = 'line_finish'"
                          ).fetchone()
    assert finish["prompt"] == "Finish the line: “It is a truth universally acknowledged, …”"
    assert finish["answer"].startswith("…that a single man in possession of a good fortune")


def test_import_twice_adds_nothing(conn, capsys):
    cli.import_book(CONTENT, conn=conn)
    before = conn.execute("SELECT count(*) FROM cards").fetchone()[0]

    assert cli.import_book(CONTENT, conn=conn) == 0

    assert "Updated 0 sections and 0 cards.\nUnchanged 11 sections and 220 cards" in (
        capsys.readouterr().out)
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == before
    assert conn.execute("SELECT count(*) FROM book_cards").fetchone()[0] == before
    assert conn.execute("SELECT count(*) FROM books").fetchone()[0] == 1


def test_reimport_corrects_a_card_in_place_keeping_its_reviews(tmp_path, conn, capsys):
    books.import_book(conn, CONTENT)
    card = conn.execute("SELECT c.* FROM cards c JOIN book_cards b ON b.card_id = c.id"
                        " WHERE b.item = 'line_who-truth-universally'").fetchone()
    store.record_review(conn, card["id"], Rating.Good, "")
    reviewed = store.get_card(conn, card["id"])

    def fix(book):
        who = book["sections"][0]["quotes"][0]["who"]
        who["options"] = [o.replace("urging", "pressing") for o in who["options"]]

    cli.import_book(edited(tmp_path, fix), conn=conn)

    out = capsys.readouterr().out
    assert "Added 0 sections and 0 cards.\nUpdated 0 sections and 1 cards (1 line_who)." in out
    assert "Unchanged 11 sections and 219 cards" in out
    now = store.get_card(conn, card["id"])
    assert "Mrs. Bennet, pressing her husband to call on Mr. Bingley" in json.loads(now["options"])
    assert now["prompt"] == card["prompt"] and now["version"] == card["version"] + 1
    assert (now["fsrs_card"], now["due"]) == (reviewed["fsrs_card"], reviewed["due"])
    assert conn.execute("SELECT count(*) FROM review_logs WHERE card_id = ?",
                        (card["id"],)).fetchone()[0] == 1
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == 220


def reimport(tmp_path, conn, capsys, change):
    """Import the content and review every card once, then re-import it with `change`.
    Returns the re-import's output, the edited content's path, and the cards before it."""
    books.import_book(conn, CONTENT)
    for (cid,) in conn.execute("SELECT id FROM cards").fetchall():
        store.record_review(conn, cid, Rating.Good, "")
    before = {r["id"]: r for r in conn.execute("SELECT * FROM cards").fetchall()}
    path = edited(tmp_path, change)
    capsys.readouterr()
    cli.import_book(path, conn=conn)
    return capsys.readouterr().out, path, before


def revealed(conn):
    """books.reveals(conn) as (item, item) pairs."""
    item = dict(conn.execute("SELECT card_id, item FROM book_cards").fetchall())
    return {(item[a], item[b]) for a, b in books.reveals(conn)}


def assert_consistent(conn, path, before, removed=0, added=0):
    """The DB asks exactly what the content at `path` asks, each card in its section with
    its role, chapter and the lines it reveals. Every card keeps its id, FSRS state and
    reviews; a card whose question left the content is unlinked and out of reviews."""
    qs = books.questions(json.loads(path.read_text()))
    want = {(q["section"], q["item"], q["role"], q["ch"], q["prompt"]) for q in qs}
    got = {tuple(r) for r in conn.execute(
        "SELECT s.idx, b.item, b.role, b.ch, c.prompt FROM book_cards b"
        " JOIN book_sections s ON s.id = b.section_id JOIN cards c ON c.id = b.card_id")}
    assert got == want
    assert {(q["item"], k) for q in qs for k in q["reveals"]} == revealed(conn)
    linked = {r[0] for r in conn.execute("SELECT card_id FROM book_cards")}
    assert len(set(before) - linked) == removed
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == len(before) + added
    for cid, old in before.items():
        now = store.get_card(conn, cid)
        assert now["fsrs_card"] == old["fsrs_card"]
        assert now["due"] == (old["due"] if cid in linked else None)
    assert conn.execute("SELECT count(*) FROM review_logs").fetchone()[0] == len(before)


def test_reimport_after_swapping_two_questions_changes_nothing(tmp_path, conn, capsys):
    def swap(book):
        recall = book["sections"][0]["recall"]
        recall[0], recall[1] = recall[1], recall[0]

    out, path, before = reimport(tmp_path, conn, capsys, swap)

    assert "Updated 0 sections and 0 cards.\nUnchanged 11 sections and 220 cards" in out
    assert "Removed 0 cards." in out
    assert_consistent(conn, path, before)


@pytest.mark.parametrize("index", [0, -1])
def test_reimport_after_deleting_a_question_unlinks_its_card(tmp_path, conn, capsys, index):
    def delete(book):
        del book["sections"][0]["recall"][index]

    out, path, before = reimport(tmp_path, conn, capsys, delete)

    assert "Updated 0 sections and 0 cards.\nUnchanged 11 sections and 219 cards" in out
    assert "Removed 1 cards (1 recall)." in out
    assert_consistent(conn, path, before, removed=1)


def test_reimport_putting_a_deleted_question_back_links_its_card_again(tmp_path, conn,
                                                                      capsys):
    before = reimport(tmp_path, conn, capsys,
                      lambda book: book["sections"][0]["recall"].pop())[2]

    cli.import_book(CONTENT, conn=conn)

    assert "Added 0 sections and 0 cards.\nUpdated 0 sections and 1 cards (1 recall)." in (
        capsys.readouterr().out)
    assert_consistent(conn, CONTENT, before)


def move_chapter_18_to_section_4(book):
    """Section 3's chapter 18 cards move to section 4, with the reveals among them; a
    reveals entry between a moved card and a staying one no longer applies."""
    s3, s4 = book["sections"][2:4]
    s3["to"], s4["from"] = 17, 18
    moved = {it["id"] for role in ("preview", "recall", "quotes", "concepts")
             for it in s3[role] if it["ch"] == 18}
    for role in ("preview", "recall", "quotes", "concepts"):
        s4[role][:0] = [it for it in s3[role] if it["ch"] == 18]
        s3[role] = [it for it in s3[role] if it["ch"] != 18]

    def ids(e):
        return {e["card"].split("-", 1)[1], e["reveals"].split("-", 1)[1]}

    s4["reveals"] += [e for e in s3["reveals"] if ids(e) <= moved]
    s3["reveals"] = [e for e in s3["reveals"] if not ids(e) & moved]


def test_reimport_after_moving_questions_between_sections_keeps_their_cards(tmp_path, conn,
                                                                           capsys):
    out, path, before = reimport(tmp_path, conn, capsys, move_chapter_18_to_section_4)

    assert ("Updated 2 sections and 8 cards (1 preview, 3 recall, 1 line_finish, 1 line_who,"
            " 2 line_why).") in out
    assert "Removed 0 cards." in out
    assert_consistent(conn, path, before)


def test_reimport_applies_a_chapter_only_correction(tmp_path, conn, capsys):
    def recite(book):
        it = book["sections"][0]["recall"][2]
        assert (it["ch"], it["quote"]) == (3, "danced with her twice")  # also in chapter 5
        it["ch"] = 5

    out, path, before = reimport(tmp_path, conn, capsys, recite)

    assert "Updated 0 sections and 1 cards (1 recall)." in out
    assert_consistent(conn, path, before)


def test_reimport_updates_a_section_summary(tmp_path, conn, capsys):
    def resummarize(book):
        book["sections"][1]["summary"] += " (Corrected.)"

    out = reimport(tmp_path, conn, capsys, resummarize)[0]

    assert "Updated 1 sections and 0 cards." in out
    summary = conn.execute("SELECT summary FROM book_sections WHERE idx = 1").fetchone()[0]
    assert summary.endswith(" (Corrected.)")


def test_a_curly_apostrophe_matches_the_texts_and_corrects_the_card(tmp_path, conn, capsys):
    def curl(book):
        it = book["sections"][2]["preview"][1]
        assert it["quote"] == "Fordyce's Sermons"  # the text has a curly apostrophe
        it["quote"] = "Fordyce’s Sermons"

    out, path, before = reimport(tmp_path, conn, capsys, curl)

    assert "Updated 0 sections and 1 cards (1 preview)." in out
    assert conn.execute("SELECT count(*) FROM cards WHERE source_span = 'Fordyce’s Sermons'"
                        ).fetchone()[0] == 1
    assert_consistent(conn, path, before)


def test_a_rejected_reimport_writes_nothing(tmp_path, conn, capsys):
    books.import_book(conn, CONTENT)
    tables = ("cards", "card_versions", "book_sections", "book_cards", "book_card_reveals")
    rows = [list(map(tuple, conn.execute(f"SELECT * FROM {t}"))) for t in tables]

    def clash(book):
        # The first question's card keeps its prompt when the question is deleted, so
        # the second can't take that prompt over. The summary edit comes first.
        book["sections"][0]["summary"] += " (Corrected.)"
        recall = book["sections"][0]["recall"]
        recall[1]["q"] = recall.pop(0)["q"]

    with pytest.raises(SystemExit) as e:
        cli.import_book(edited(tmp_path, clash), conn=conn)

    assert ("'What yearly income does the ballroom say Mr. Darcy has?': card 5, which no"
            " question in the content claims, already has that prompt") in str(e.value.code)
    assert rows == [list(map(tuple, conn.execute(f"SELECT * FROM {t}"))) for t in tables]


@pytest.mark.parametrize("new_first", [False, True])
def test_reimport_a_new_question_may_take_a_reworded_questions_old_prompt(
        tmp_path, conn, capsys, new_first):
    def change(book):
        recall = book["sections"][0]["recall"]
        old = recall[3]
        assert old["id"] == "sir-william-lucas"
        new = dict(old, id="sir-william-knighted")
        old["q"] = "What did Sir William Lucas do before he was knighted?"
        recall.insert(3 if new_first else 4, new)

    out, path, before = reimport(tmp_path, conn, capsys, change)

    assert "Added 0 sections and 1 cards (1 recall).\nUpdated 0 sections and 1 cards" in out
    assert_consistent(conn, path, before, added=1)
    kept = conn.execute("SELECT c.* FROM cards c JOIN book_cards b ON b.card_id = c.id"
                        " WHERE b.item = 'question-sir-william-lucas'").fetchone()
    assert kept["prompt"].startswith("What did Sir William Lucas do") and kept["id"] in before


def test_reimport_swaps_prompts_between_two_kept_questions(tmp_path, conn, capsys):
    def swap(book):
        recall = book["sections"][0]["recall"]
        recall[1]["q"], recall[3]["q"] = recall[3]["q"], recall[1]["q"]

    out, path, before = reimport(tmp_path, conn, capsys, swap)

    assert "Updated 0 sections and 2 cards (2 recall)." in out
    assert_consistent(conn, path, before)


def link_vocab(conn):
    """A vocab card he linked to section 1, as a word lookup would, reviewed once."""
    cid = store.add_card(conn, "tolerable", "Bearable; only just good enough.",
                         "Pride and Prejudice",
                         source_url="https://www.gutenberg.org/ebooks/1342")
    section = conn.execute("SELECT id FROM book_sections WHERE idx = 0").fetchone()[0]
    with conn:
        conn.execute("INSERT INTO book_cards VALUES (?,?,?,?,?,?)",
                     (cid, section, "vocab-tolerable", "vocab", 3, None))
    store.record_review(conn, cid, Rating.Good, "")
    return cid, section


def test_reimport_leaves_his_vocab_cards_alone(conn, capsys):
    books.import_book(conn, CONTENT)
    cid, section = link_vocab(conn)
    card = store.get_card(conn, cid)

    cli.import_book(CONTENT, conn=conn)

    out = capsys.readouterr().out
    assert "Unchanged 11 sections and 220 cards" in out and "Removed 0 cards." in out
    assert tuple(conn.execute("SELECT section_id, item, role FROM book_cards WHERE card_id = ?",
                              (cid,)).fetchone()) == (section, "vocab-tolerable", "vocab")
    assert store.get_card(conn, cid)["due"] == card["due"] is not None


def test_a_removed_card_reviewed_again_leaves_reviews_at_the_next_import(tmp_path, conn,
                                                                        capsys):
    path = reimport(tmp_path, conn, capsys,
                    lambda book: book["sections"][0]["recall"].pop(0))[1]
    cid = conn.execute("SELECT id FROM cards WHERE id NOT IN (SELECT card_id FROM book_cards)"
                       ).fetchone()[0]
    store.record_review(conn, cid, Rating.Good, "")
    assert store.get_card(conn, cid)["due"] is not None

    cli.import_book(path, conn=conn)

    assert store.get_card(conn, cid)["due"] is None


def drop_last_section(book):
    book["sections"].pop()
    book["sections"][-1]["to"] = 61  # its chapters join the section before


def test_reimport_removing_the_last_section_deletes_it(tmp_path, conn, capsys):
    out, path, before = reimport(tmp_path, conn, capsys, drop_last_section)

    assert ("Removed 1 sections and 20 cards (4 preview, 5 recall, 3 line_finish, 3 line_who,"
            " 3 line_why, 2 concept).") in out
    assert_consistent(conn, path, before, removed=20)
    assert conn.execute("SELECT count(*) FROM book_sections").fetchone()[0] == 10


def merge_sections_3_and_4(book):
    s3, s4 = book["sections"][2], book["sections"].pop(3)
    s3["to"] = s4["to"]
    for role in ("preview", "recall", "quotes", "concepts"):
        s3[role] += s4[role]


def test_reimport_merging_two_sections_deletes_the_emptied_one(tmp_path, conn, capsys):
    out, path, before = reimport(tmp_path, conn, capsys, merge_sections_3_and_4)

    assert "Updated 8 sections and 20 cards" in out
    assert "Removed 1 sections and 0 cards." in out
    assert_consistent(conn, path, before)
    assert tuple(conn.execute("SELECT key, first_ch, last_ch FROM book_sections WHERE idx = 2"
                              ).fetchone()) == ("s3", 13, 23)
    assert [r[0] for r in conn.execute("SELECT key FROM book_sections ORDER BY idx")] == [
        "s1", "s2", "s3", "s5", "s6", "s7", "s8", "s9", "s10", "s11"]


def test_reimport_keeps_a_section_reading_has_reached(tmp_path, conn):
    books.import_book(conn, CONTENT)
    cid = link_vocab(conn)[0]  # his vocab card there doesn't change that
    with conn:
        conn.execute("UPDATE book_cards SET section_id = (SELECT id FROM book_sections"
                     " WHERE idx = 3), ch = 20 WHERE card_id = ?", (cid,))
    pass_section(conn, 3)
    tables = ("cards", "book_sections", "book_cards", "book_card_reveals")
    rows = [list(map(tuple, conn.execute(f"SELECT * FROM {t}"))) for t in tables]

    with pytest.raises(SystemExit) as e:
        cli.import_book(edited(tmp_path, merge_sections_3_and_4), conn=conn)

    assert ("section 's4' (chapters 19 to 23) left the content, but reading has reached it or"
            " cards are linked to it") in str(e.value.code)
    assert rows == [list(map(tuple, conn.execute(f"SELECT * FROM {t}"))) for t in tables]


def test_reimport_moves_his_vocab_and_lookups_out_of_a_section_that_leaves(tmp_path, conn,
                                                                           capsys):
    books.import_book(conn, CONTENT)
    cid = link_vocab(conn)[0]
    s4 = conn.execute("SELECT id FROM book_sections WHERE idx = 3").fetchone()[0]
    with conn:  # a word he looked up and accepted in chapter 20
        conn.execute("UPDATE book_cards SET section_id = ?, ch = 20 WHERE card_id = ?",
                     (s4, cid))
        lid = conn.execute("INSERT INTO lookups (book_id, section_id, word, ch, card_id,"
                           " created_at) VALUES (1, ?, 'tolerable', 20, ?, '2026-10-19')",
                           (s4, cid)).lastrowid
    card = store.get_card(conn, cid)
    capsys.readouterr()

    cli.import_book(edited(tmp_path, merge_sections_3_and_4), conn=conn)

    out = capsys.readouterr().out
    assert "Updated 8 sections and 21 cards (" in out and " 1 vocab).\nUnchanged" in out
    assert "Removed 1 sections and 0 cards." in out
    s3 = conn.execute("SELECT id FROM book_sections WHERE key = 's3'").fetchone()[0]
    assert tuple(conn.execute("SELECT section_id, item, role FROM book_cards WHERE card_id = ?",
                              (cid,)).fetchone()) == (s3, "vocab-tolerable", "vocab")
    assert conn.execute("SELECT section_id FROM lookups WHERE id = ?", (lid,)).fetchone()[0] == s3
    assert store.get_card(conn, cid)["due"] == card["due"] is not None


@pytest.mark.parametrize("change, problem", [
    (lambda book: book["sections"].pop(1),
     "section 2 covers chapters 13 to 18; it must start at chapter 7"),
    (lambda book: book["sections"][2].update(to=19),
     "section 4 covers chapters 19 to 23; it must start at chapter 20"),
    (lambda book: book["sections"][3].update(**{"from": 18, "to": 17}),
     "section 4 covers chapters 18 to 17; it must start at chapter 19 and not end before it"),
    (lambda book: book["sections"][-1].update(to=60),
     "the sections end at chapter 60, not the text's last, 61"),
])
def test_rejects_sections_that_dont_cover_every_chapter_once(tmp_path, conn, change, problem):
    assert problem in rejected(tmp_path, conn, change)


@pytest.mark.parametrize("field, column, value", [
    ("title", "source", "Pride and Prejudice (corrected)"),
    ("source_url", "source_url", "https://www.gutenberg.org/cache/epub/1342/pg1342.txt"),
])
def test_reimport_after_the_books_title_or_url_changes(tmp_path, conn, capsys, field, column,
                                                       value):
    out, path, before = reimport(tmp_path, conn, capsys,
                                 lambda book: book.__setitem__(field, value))

    assert "Updated 0 sections and 220 cards" in out
    assert_consistent(conn, path, before)
    assert conn.execute(f"SELECT count(*) FROM cards WHERE {column} = ?",
                        (value,)).fetchone()[0] == 220
    assert conn.execute(f"SELECT {field} FROM books").fetchone()[0] == value


@pytest.mark.parametrize("field, value", [
    ("source_url", "https://example.org/my-copy"),
    ("prompt", "Whom does Darcy dance with at the assembly in Meryton?"),
])
def test_reimport_keeps_his_own_edit_and_says_so(tmp_path, conn, capsys, field, value):
    books.import_book(conn, CONTENT)
    cid = card_of(conn, "question-darcy-dances-assembly")
    store.edit_card(conn, cid, **{field: value})  # as POST /cards/<id> does

    def correct(book):  # the content corrects the same card's answer meanwhile
        book["sections"][0]["recall"][1]["answer"] += " (Corrected.)"

    capsys.readouterr()
    cli.import_book(edited(tmp_path, correct), conn=conn)

    out = capsys.readouterr().out
    assert f"Kept your edit to question-darcy-dances-assembly ({field}) over the content's." in out
    assert "Updated 0 sections and 1 cards (1 recall)." in out
    card = store.get_card(conn, cid)
    assert card[field] == value and card["answer"].endswith(" (Corrected.)")


def test_a_clash_with_his_own_edit_is_a_clean_rejection(tmp_path, conn):
    books.import_book(conn, CONTENT)
    mine = "Whom does Darcy dance with at the assembly in Meryton?"
    store.edit_card(conn, card_of(conn, "question-darcy-dances-assembly"), prompt=mine)

    def add(book):  # a new question asks exactly what his edit now asks
        book["sections"][0]["recall"].append(dict(book["sections"][0]["recall"][1],
                                                  id="darcy-partners", q=mine))

    with pytest.raises(SystemExit) as e:
        cli.import_book(edited(tmp_path, add), conn=conn)

    assert "the content clashes with what the DB holds: UNIQUE constraint failed" in str(
        e.value.code)


def card_of(conn, item):
    return conn.execute("SELECT card_id FROM book_cards WHERE item = ?", (item,)).fetchone()[0]


def edge(card, other, because="test"):
    return {"card": card, "reveals": other, "because": because}


def test_reveals_are_stored_and_follow_a_reimport(tmp_path, conn, capsys):
    books.import_book(conn, CONTENT)
    finish = card_of(conn, "line_finish-tolerable")
    assert books.revealed_by(conn, card_of(conn, "line_who-tolerable")) == {
        finish, card_of(conn, "line_who-forgive-pride")}
    assert books.revealed_by(conn, card_of(conn, "line_why-tolerable")) == {
        finish, card_of(conn, "line_who-tolerable"), card_of(conn, "line_who-forgive-pride")}
    assert books.revealed_by(conn, finish) == set()
    assert (card_of(conn, "question-darcy-dances-assembly"),
            card_of(conn, "line_who-tolerable")) in books.reveals(conn)

    def relist(book):
        s = book["sections"][0]
        s["reveals"] = [e for e in s["reveals"] if e["card"] != "question-darcy-dances-assembly"]
        s["reveals"].append(edge("question-yearly-income-ballroom", "line_finish-tolerable"))

    capsys.readouterr()
    cli.import_book(edited(tmp_path, relist), conn=conn)

    assert "Updated 0 sections and 2 cards (2 recall)." in capsys.readouterr().out
    assert books.revealed_by(conn, card_of(conn, "question-darcy-dances-assembly")) == set()
    assert books.revealed_by(conn, card_of(conn, "question-yearly-income-ballroom")) == {finish}


def test_rejects_reveals_that_form_a_cycle(tmp_path, conn):
    def change(book):  # the why card already reveals the who card
        book["sections"][0]["reveals"].append(edge("line_who-tolerable", "line_why-tolerable"))

    assert ("reveals form a cycle, so no order asks each card first: line_who-tolerable ->"
            " line_why-tolerable -> line_who-tolerable") in rejected(tmp_path, conn, change)


def test_rejects_a_cycle_through_a_derived_edge(tmp_path, conn):
    def change(book):  # who reveals finish by itself
        book["sections"][0]["reveals"].append(edge("line_finish-tolerable",
                                                   "line_who-tolerable"))

    msg = rejected(tmp_path, conn, change)  # the cycle, from whichever card it is found at
    assert ("line_finish-tolerable -> line_who-tolerable -> line_finish-tolerable" in msg
            or "line_who-tolerable -> line_finish-tolerable -> line_who-tolerable" in msg)


@pytest.mark.parametrize("bad, problem", [
    (edge("question-yearly-income-ballroom", "line_finish-extensive-reading"),
     "'line_finish-extensive-reading' is no card of section 1"),
    (edge("question-yearly-income-ballroom", "line_finish-nonsense"),
     "'line_finish-nonsense' is no card of section 1"),
    (edge("question-yearly-income-ballroom", "question-yearly-income-ballroom"),
     "a card can't reveal itself"),
    (edge("question-yearly-income-ballroom", "question-neighbourhood-thinks-bingley"),
     "a preview is asked before its section is read"),
    (edge("question-neighbourhood-thinks-bingley", "line_who-tolerable"),
     "a preview is shown before anything in its section is asked"),
    (edge("line_why-tolerable", "question-bennet-sister-bingley"),
     "a multiple-choice recall card is asked only in reviews, never at the break"),
    (edge("line_who-tolerable", "line_finish-tolerable"), "implied already"),
    (edge("line_why-truth-universally", "line_who-truth-universally"), "listed twice"),
    (edge("question-yearly-income-ballroom", "line_finish-tolerable", " "),
     "says no reason"),
    ({"card": "question-yearly-income-ballroom", "reveals": ["line_finish-tolerable"]},
     "needs a card and the card it reveals"),
])
def test_rejects_a_bad_reveals_entry(tmp_path, conn, bad, problem):
    msg = rejected(tmp_path, conn, lambda book: book["sections"][0]["reveals"].append(bad))
    assert problem in msg and "Traceback" not in msg


def corrupt_line(book):
    q = book["sections"][0]["quotes"][0]
    q["quote"] = q["quote"].replace("single man", "single woman")


def lowercase_concept(book):
    c = book["sections"][0]["concepts"][0]
    c["quote"] = c["quote"].replace("Pride relates", "pride relates")


@pytest.mark.parametrize("change, quote", [(corrupt_line, "single woman"),
                                           (lowercase_concept, "pride relates")])
def test_rejects_a_quote_not_verbatim_in_its_chapter(tmp_path, conn, change, quote):
    with pytest.raises(SystemExit) as e:
        cli.import_book(edited(tmp_path, change), conn=conn)

    msg = str(e.value.code)
    assert "nothing imported" in msg and "quote not found verbatim in chapter" in msg
    assert quote in msg
    assert conn.execute("SELECT count(*) FROM books").fetchone()[0] == 0
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == 0


def test_rejects_a_front_that_gives_away_its_answer(tmp_path, conn):
    def give_away(book):
        book["sections"][0]["concepts"][0]["q"] = ("Is pride your own opinion of yourself,"
                                                   " and vanity what you want others to think?")

    with pytest.raises(SystemExit) as e:
        cli.import_book(edited(tmp_path, give_away), conn=conn)

    assert "section 1 concept 'Is pride your own opinion" in str(e.value.code)
    assert "front gives away its answer" in str(e.value.code)
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == 0


def rejected(tmp_path, conn, change) -> str:
    """The CLI's rejection message for content with `change`; nothing is imported."""
    with pytest.raises(SystemExit) as e:
        cli.import_book(edited(tmp_path, change), conn=conn)
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == 0
    return str(e.value.code)


def test_rejects_a_changed_word_in_a_recall_evidence_quote(tmp_path, conn):
    def change(book):
        it = book["sections"][0]["recall"][1]
        it["quote"] = it["quote"].replace("danced only once", "danced only twice")

    assert "quote not found verbatim in chapter 3" in rejected(tmp_path, conn, change)


def test_rejects_a_verbatim_quote_cited_to_the_wrong_chapter(tmp_path, conn):
    def change(book):
        book["sections"][0]["concepts"][0]["ch"] = 6  # the line is in chapter 5

    assert "quote not found verbatim in chapter 6" in rejected(tmp_path, conn, change)


def test_rejects_the_same_question_asked_twice(tmp_path, conn):
    def change(book):
        recall = book["sections"][0]["recall"]
        recall[3]["q"] = recall[1]["q"]

    assert "the same question is asked twice" in rejected(tmp_path, conn, change)


def test_rejects_an_unknown_numbering(tmp_path, conn):
    def change(book):
        book["numbering"] = "chapters"

    assert "numbering must be straight or volumes, not 'chapters'" in rejected(tmp_path, conn,
                                                                               change)


def test_rejects_volumes_that_dont_add_up_to_the_chapters(tmp_path, conn):
    def change(book):
        book["volumes"] = [23, 19, 18]

    msg = rejected(tmp_path, conn, change)
    assert "volumes [23, 19, 18] don't add up to the text's 61 chapters" in msg


@pytest.mark.parametrize("start, problem", [
    ("It was a truth", "the line doesn't begin with its start 'It was a truth'"),
    ("It is a  truth", "the line doesn't begin with its start 'It is a  truth'"),
    ("It is a _truth_", "the line doesn't begin with its start 'It is a _truth_'"),
    ("It is a tru", "the start 'It is a tru' ends mid-word"),
    (None, "is the whole line"),
])
def test_rejects_a_start_that_isnt_a_whole_word_prefix_of_the_line(tmp_path, conn, start,
                                                                    problem):
    def change(book):
        q = book["sections"][0]["quotes"][0]
        q["start"] = start or q["quote"]

    assert problem in rejected(tmp_path, conn, change)


def concept_quote(quote, ch):
    def change(book):
        book["sections"][0]["concepts"][0] |= {"quote": quote, "ch": ch}
    return change


def first_line(cut_start, cut_end):
    def change(book):
        q = book["sections"][0]["quotes"][0]
        q["quote"] = q["quote"][cut_start:len(q["quote"]) - cut_end]
        q["start"] = q["start"][cut_start:]
    return change


@pytest.mark.parametrize("change, quote", [
    (concept_quote("man of mean understanding", 1), "'man of mean understanding'"),
    (first_line(0, 3), "must be in want of a wi'"),
    (first_line(1, 0), "'t is a truth universally acknowledged"),
])
def test_rejects_a_quote_that_starts_or_ends_mid_word(tmp_path, conn, change, quote):
    msg = rejected(tmp_path, conn, change)
    assert "not found verbatim in chapter 1 (matching case, whole words)" in msg
    assert quote in msg


@pytest.mark.parametrize("old, new", [("our opinion", "_our_ opinion"),
                                      ("relates more", "relates  more"),
                                      ("relates more", "relates\nmore"),
                                      ("Pride relates", " Pride relates"),
                                      ("of us.", "of us. ")])
def test_rejects_a_quote_with_underscores_or_stray_whitespace(tmp_path, conn, old, new):
    def change(book):
        c = book["sections"][0]["concepts"][0]
        c["quote"] = c["quote"].replace(old, new)

    assert "quote has an underscore or stray whitespace" in rejected(tmp_path, conn, change)


def test_rejects_chapter_tokens_outside_the_book(tmp_path, conn):
    def change(book):
        book["sections"][0]["recall"][1]["q"] += " ({ch:0}, {ch:62})"

    msg = rejected(tmp_path, conn, change)
    assert "chapter token {ch:0} is outside chapters 1 to 61" in msg
    assert "chapter token {ch:62} is outside chapters 1 to 61" in msg


def test_rejects_chapter_tokens_outside_the_book_in_a_summary(tmp_path, conn):
    def change(book):
        book["sections"][2]["summary"] += " See {ch:99}."

    assert "chapter token {ch:99} is outside chapters 1 to 61" in rejected(tmp_path, conn,
                                                                           change)


@pytest.mark.parametrize("bad", ["{vol: see {ch:3}.}", "{ch: 5}", "{chapter:5}"])
def test_rejects_malformed_or_nested_tokens(tmp_path, conn, bad):
    def change(book):
        book["sections"][2]["summary"] += f" {bad}"

    assert "malformed or nested token in" in rejected(tmp_path, conn, change)


def test_rejects_a_front_or_option_showing_a_lines_ending(tmp_path, conn):
    def change(book):
        mc = book["sections"][2]["recall"][4]  # first two dances at the ball
        mc["options"][mc["answer"]] = "Mr. Bennet: “You have delighted us long enough”"

    assert ("shows the ending of key line 'delighted-us': 'you have delighted us long'"
            in rejected(tmp_path, conn, change))


TOLERABLE = "“She is tolerable: but not handsome enough to tempt me.” Elizabeth overhears."


def test_rejects_an_answer_showing_the_ending_of_a_line_in_its_section(tmp_path, conn):
    def change(book):
        book["sections"][0]["recall"][1]["answer"] = TOLERABLE

    assert ("section 1 recall 'Whom does Darcy dance with at the Meryton assembly?': shows the"
            " ending of key line 'tolerable': 'but not handsome enough to'"
            ) in rejected(tmp_path, conn, change)


def test_an_answer_may_show_a_lines_ending_when_the_card_reveals_its_finish_card(
        tmp_path, conn, capsys):
    def change(book):
        book["sections"][0]["recall"][1]["answer"] = TOLERABLE
        book["sections"][0]["reveals"].append(
            edge("question-darcy-dances-assembly", "line_finish-tolerable"))

    cli.import_book(edited(tmp_path, change), conn=conn)

    assert "Added 11 sections and 220 cards" in capsys.readouterr().out


def test_a_front_showing_a_lines_ending_is_rejected_even_when_it_reveals_the_line(tmp_path,
                                                                                 conn):
    def change(book):
        mc = book["sections"][2]["recall"][4]  # who interrupts the dance at the ball
        mc["options"][mc["answer"]] = "Mr. Bennet: “You have delighted us long enough”"
        book["sections"][2]["reveals"].append(
            edge("question-interrupts-darcy-dance", "line_finish-delighted-us"))

    assert ("shows the ending of key line 'delighted-us': 'you have delighted us long'"
            in rejected(tmp_path, conn, change))


def test_an_answer_may_show_the_ending_of_an_earlier_sections_line(tmp_path, conn, capsys):
    def change(book):  # section 2's break comes after section 1's line is quizzed
        book["sections"][1]["recall"][3]["answer"] += f" ({TOLERABLE})"

    cli.import_book(edited(tmp_path, change), conn=conn)

    assert "Added 11 sections and 220 cards" in capsys.readouterr().out


def test_rejects_an_answer_showing_the_ending_of_a_later_sections_line(tmp_path, conn):
    def change(book):  # a spoiler: section 2's line, shown at section 1's break
        book["sections"][0]["recall"][3]["answer"] += (
            " (“and to all she must yet add something more substantial in the improvement of"
            " her mind by extensive reading.”)")

    assert ("section 1 recall 'How did Sir William Lucas get his knighthood?': shows the ending"
            " of key line 'extensive-reading'") in rejected(tmp_path, conn, change)


def test_rejects_a_summary_giving_away_an_answer(tmp_path, conn):
    def change(book):
        book["sections"][2]["summary"] += " Later she winks at Kitty and Elizabeth."
        book["sections"][3]["summary"] += " You have delighted us long enough."

    msg = rejected(tmp_path, conn, change)
    assert "section 3 summary gives away question-bennet-winks-kitty: 'she winks at" in msg
    assert "section 4 summary gives away" not in msg  # section 3's line is already past


def test_rejects_a_preview_front_naming_a_two_word_mc_answer_of_the_section_before(
        tmp_path, conn):
    def change(book):  # section 8's 'Exceedingly shy', shown at its break with this preview
        it = next(p for p in book["sections"][8]["preview"] if p["id"] == "lydia-comes-back")
        it["q"] = "Lydia, far from exceedingly shy, comes back to Longbourn. Guess her attitude."

    assert ("section 9 preview 'Lydia, far from exceedingly shy, comes back to Longbourn. Guess"
            " her attitude.' gives away question-georgiana-darcy-really of section 8, whose"
            " break shows it: 'exceedingly shy'") in rejected(tmp_path, conn, change)


def test_rejects_a_preview_option_naming_an_mc_answer_of_the_section_before(tmp_path, conn):
    def change(book):
        it = next(p for p in book["sections"][8]["preview"] if p["id"] == "lydia-comes-back")
        it |= {"type": "mc", "answer": 1, "options": [
            "Quiet and ashamed", "Utterly unashamed and boastful", "Exceedingly shy",
            "Angry with her sisters"]}

    msg = rejected(tmp_path, conn, change)
    assert ("section 9 preview 'Lydia comes back to Longbourn. Guess her attitude.' gives away"
            " question-georgiana-darcy-really of section 8") in msg


def test_rejects_a_card_citing_a_chapter_outside_its_section(tmp_path, conn):
    msg = rejected(tmp_path, conn, lambda book: book["sections"][1]["concepts"].append(
        book["sections"][0]["concepts"][0]))  # chapter 5, in section 2's chapters 7 to 12

    assert ("section 2 concept 'Mary Bennet draws a distinction between pride and vanity. What"
            " is it?': cites chapter 5, outside its section's chapters 7 to 12") in msg


def test_rejects_a_card_whose_extra_evidence_is_outside_its_section(tmp_path, conn):
    def change(book):
        book["sections"][0]["recall"][0]["also"] = [
            {"ch": 8, "quote": "Her dirty petticoat quite escaped my notice"}]

    assert ("section 1 recall 'What yearly income does the ballroom say Mr. Darcy has?': cites"
            " chapter 8, outside its section's chapters 1 to 6") in rejected(tmp_path, conn,
                                                                            change)


def test_rejects_sections_without_an_id_or_with_the_same_id(tmp_path, conn):
    def change(book):
        del book["sections"][0]["id"]
        book["sections"][2]["id"] = book["sections"][1]["id"]

    msg = rejected(tmp_path, conn, change)
    assert "1 sections have no id" in msg
    assert "the section id 's2' is used twice" in msg


def test_rejects_questions_without_an_id_or_with_the_same_id(tmp_path, conn):
    def change(book):
        recall = book["sections"][0]["recall"]
        del recall[0]["id"]
        recall[2]["id"] = recall[1]["id"]
        book["sections"][1]["quotes"][0]["id"] = book["sections"][0]["quotes"][0]["id"]

    msg = rejected(tmp_path, conn, change)
    assert "1 preview or recall questions have no id" in msg
    assert "the id of 'question-darcy-dances-assembly' is used twice" in msg
    assert "the id of 'line_finish-truth-universally' is used twice" in msg


def test_rejects_who_says_it_options_with_a_repeated_speaker(tmp_path, conn):
    def change(book):
        who = book["sections"][0]["quotes"][1]["who"]  # Darcy's "tolerable"
        k = (who["answer"] + 1) % 3
        who["options"][k] = "Darcy, to Sir William Lucas at Lucas Lodge, when urged to dance"

    assert "two options have the same speaker" in rejected(tmp_path, conn, change)


def test_rejects_a_wrong_option_naming_the_speaker(tmp_path, conn):
    def change(book):
        who = book["sections"][0]["quotes"][1]["who"]
        k = (who["answer"] + 1) % 3
        who["options"][k] = "Miss Bingley, to Darcy, mocking Elizabeth at the assembly"

    assert "a wrong option names the speaker, Darcy" in rejected(tmp_path, conn, change)


@pytest.mark.parametrize("name", ["Charlotte", "Miss Lucas", "Charlotte Lucas"])
def test_rejects_who_says_it_options_naming_one_speaker_two_ways(tmp_path, conn, name):
    def change(book):
        who = book["sections"][0]["quotes"][0]["who"]  # one wrong option is Charlotte Lucas's
        k = next(k for k, o in enumerate(who["options"]) if k != who["answer"]
                 and not o.startswith("Charlotte"))
        who["options"][k] = f"{name}, to Jane, at the assembly"

    assert "two options have the same speaker" in rejected(tmp_path, conn, change)


def test_rejects_a_wrong_option_naming_the_speaker_by_another_name(tmp_path, conn):
    def change(book):
        who = book["sections"][3]["quotes"][2]["who"]  # Charlotte Lucas's "not romantic"
        assert who["options"][0] == "Jane, to Elizabeth, on hearing of Mr. Collins's proposal"
        who["options"][0] = "Jane, to Elizabeth, about Miss Lucas's engagement"

    assert "a wrong option names the speaker, Charlotte" in rejected(tmp_path, conn, change)


@pytest.mark.parametrize("option", [
    "Bingley has returned to Netherfield for the shooting season",  # he returns in ch 53
    "Charlotte; her father objects",  # she is engaged to Mr. Collins in ch 22
    "A commission in the army",  # Darcy buys Wickham one in ch 52
    "She refuses outright and changes the subject",  # she dodges, then answers
    "Mr. Bennet, to Elizabeth, after reading Collins's letter",  # he does judge him so
    "He is deeply ashamed, and insists on repaying every penny to Darcy at once",  # he'll offer
])
def test_content_has_no_reviewed_spoiler_or_near_true_option(option):
    qs = books.questions(json.loads(CONTENT.read_text()))
    assert option not in [o for q in qs for o in q["options"] or []]


def test_the_age_answer_keeps_both_halves_of_elizabeths_reply():
    qs = books.questions(json.loads(CONTENT.read_text()))
    age = next(q for q in qs if q["prompt"].endswith("when Lady Catherine asks her age?"))
    assert age["quotes"] == [(29, "I am not one-and-twenty"),
                             (29, "your Ladyship can hardly expect me to own it")]
    assert "joke, then says she is not one-and-twenty" in age["answer"]


@pytest.mark.parametrize("text", [
    "hears that a rich young man",  # truth-universally: "a single man ... good fortune"
    "about rich single men",  # truth-universally: "a single man in possession of a good fortune"
    "by telling her to let others play",  # delighted-us: "Let the other young ladies have time"
    "has exposed herself somewhere public",  # exposed-herself
    "went out of the Bennets' marriage early on",  # captivated-by-youth: "very early in"
    "would have been better than this misfortune",  # death-a-blessing
])
def test_content_has_no_front_paraphrasing_a_lines_ending(text):
    qs = books.questions(json.loads(CONTENT.read_text()))
    assert not [q["prompt"] for q in qs if text in " ".join([q["prompt"], *(q["options"] or [])])]


@pytest.mark.parametrize("section, text", [
    (2, "Lady Catherine's nephew"),  # lady-catherine-related: she is his aunt
    (4, "rank"),  # concept-rank: she likes the distinction of rank preserved
    (4, "Sir William"),  # travels-elizabeth-hunsford: he goes with her
    (1, "Jane"),  # section 1's bennet-sister-bingley, shown at its break: Jane
    (2, "a charming new officer"),  # section 2's news-has-delighted, shown at its break: the militia
    (1, "decorum"),  # concept-decorum-walk's answer
    (3, "example of matrimony"),  # concept-self-exposure's answer lists his reasons in order
    (3, "add to his happiness"),
])
def test_content_has_no_preview_giving_away_a_card_of_its_section(section, text):
    qs = books.questions(json.loads(CONTENT.read_text()))
    assert not [q["prompt"] for q in qs if q["role"] == "preview" and q["section"] == section
                and text in " ".join([q["prompt"], q["answer"]])]


def test_content_rewordings_from_review():
    qs = {q["item"]: q for q in books.questions(json.loads(CONTENT.read_text()))}
    # In ch 9 Mrs. Bennet voices a hope; nobody asks him.
    assert "is asked" not in qs["question-bingley-done-in-a-hurry"]["prompt"]
    # An inn in the answer, seen at the break, would make the inn option of the
    # multiple-choice recall card, asked later in reviews, stand out.
    assert "inn" not in checks.words(qs["question-first-told-news"]["answer"])
    assert "inn" in " ".join(qs["question-georgiana-first-met"]["options"])


def test_content_lists_the_reviewed_reveals():
    qs = books.questions(json.loads(CONTENT.read_text()))
    edges = {(q["item"], other) for q in qs for other in q["reveals"]}
    assert {
        ("line_why-tolerable", "line_who-forgive-pride"),
        ("line_finish-gentlemanlike", "line_who-in-vain"),
        ("question-part-darcy-letter", "line_who-all-the-goodness"),
        ("concept-elopement-ruin", "line_who-you-will-laugh"),
        ("question-darcy-dances-assembly", "line_who-tolerable"),
        ("concept-proper-pride", "line_who-good-opinion"),
        ("concept-selfish-being", "line_who-properly-humbled"),
        ("question-lady-catherine-visit", "line_who-properly-humbled"),
        ("question-bennet-react-learning", "line_who-neither-happy"),
        ("question-darcy-letter-separate", "question-give-two-reasons"),
        ("concept-shared-respectability", "line_who-exposed-herself"),
        ("line_why-gentlemanlike", "line_who-in-vain"),
        ("line_why-gentlemans-daughter", "line_who-shades-of-pemberley"),
        ("question-give-two-reasons", "line_who-in-vain"),
        ("concept-vanity-folly", "line_finish-never-knew-myself"),
        ("concept-ironic-narrator", "line_finish-truth-universally"),
        ("question-elizabeth-answer-lady", "line_who-decidedly"),
        ("question-elizabeth-asks-darcy", "line_who-in-the-middle"),
        ("question-gardiner-darcy-stepped", "question-gardiner-letter-found"),
        ("line_who-most-suit-her", "question-gardiner-letter-found"),
    } <= edges
    # Replaced: each was answered by a card it answered in turn.
    gone = {"darcy-elizabeth-bingley", "stops-mary-singing", "charlotte-defend-choice",
            "becomes-engaged-collins", "rereading-darcy-letter", "bennet-elizabeth-begs",
            "lydia-note-forster", "news-jane-two", "brings-lady-catherine",
            "elizabeth-refuse-promise", "bennet-fear-elizabeth"}
    # Replaced: a preview is seen before its section's cards, so it may give none away.
    gone |= {"bingley-lists-truly", "darcy-elizabeth-trade", "lady-no-collins",
             "bennet-demands-bennet", "lady-catherine-quizzes", "dinner-rosings-collins",
             "way-home-kitty", "elizabeth-jane-must", "narrator-explains-bennet",
             "housekeeper-pemberley-shows", "collins-sends-letter", "bennet-comes-home",
             "bennet-guesses-much", "bennet-tries-leave", "grand-visitor-arrives",
             "darcy-talks-raised"}
    # Replaced: multiple-choice recall, asked only in reviews, and given away at the break.
    gone |= {"holds-darcy-back", "collins-think-marrying", "colonel-fitzwilliam-let",
             "where-gardiners-plan", "becomes-engaged", "first-two-dances"}
    # Replaced: previews giving away a card of their section or of the one before.
    gone |= {"end-public-ball", "jane-invited-dine"}
    assert not gone & {q["item"].removeprefix("question-") for q in qs}
    previews = {q["item"] for q in qs if q["role"] == "preview"}
    assert not [e for e in edges if e[0] in previews]
    mc_recall = {q["item"] for q in qs if q["role"] == "recall" and q["kind"] == "mc"}
    assert not [e for e in edges if e[1] in mc_recall]
    assert len(edges) == 134  # 71 listed and 63 derived


def mc_items(book):
    for s in book["sections"]:
        yield from (it for role in ("preview", "recall") for it in s[role] if it["type"] == "mc")
        yield from (q["who"] for q in s["quotes"] if "who" in q)


def move_answers(book, k, position):
    """Put the answer of the i-th k-option question at position(i)."""
    for i, it in enumerate(it for it in mc_items(book) if len(it["options"]) == k):
        it["options"].insert(position(i), it["options"].pop(it["answer"]))
        it["answer"] = position(i)


def test_rejects_3_option_answers_skewed_to_two_positions(tmp_path, conn):
    msg = rejected(tmp_path, conn, lambda b: move_answers(b, 3, lambda i: 0 if i < 22 else 1))
    assert "the answer is option A in 22 of 30 3-option questions; expected about 1 in 3" in msg
    assert "the answer is option C in 0 of 30 3-option questions" in msg
    assert "4-option" not in msg


def test_rejects_4_option_answers_all_at_a(tmp_path, conn):
    msg = rejected(tmp_path, conn, lambda b: move_answers(b, 4, lambda i: 0))
    assert "the answer is option A in 34 of 34 4-option questions; expected about 1 in 4" in msg
    assert "3-option" not in msg


def test_rejects_a_book_whose_answer_is_always_the_longest_option(tmp_path, conn):
    def change(book):
        for it in mc_items(book):
            it["options"] = [o if k == it["answer"] else f"N{k}"
                             for k, o in enumerate(it["options"])]

    msg = rejected(tmp_path, conn, change)
    assert "the answer is the longest option in 30 of 30 3-option questions" in msg
    assert "the answer is the longest option in 34 of 34 4-option questions" in msg


def test_rejects_a_book_whose_answer_is_never_the_longest_option(tmp_path, conn):
    def change(book):
        for it in mc_items(book):
            other = (it["answer"] + 1) % len(it["options"])
            it["options"][other] = it["options"][it["answer"]] + ", or so they say"

    msg = rejected(tmp_path, conn, change)
    assert "the answer is the longest option in 0 of 30 3-option questions" in msg
    assert "the answer is the longest option in 0 of 34 4-option questions" in msg


def test_rejects_a_book_whose_answer_is_always_the_shortest_option(tmp_path, conn):
    def change(book):
        for it in mc_items(book):
            ans = it["options"][it["answer"]]
            it["options"] = [o if k == it["answer"] else f"{ans}, or {k}"
                             for k, o in enumerate(it["options"])]

    msg = rejected(tmp_path, conn, change)
    assert "the answer is the shortest option in 30 of 30 3-option questions" in msg
    assert "the answer is the shortest option in 34 of 34 4-option questions" in msg


def test_chapters_render_in_the_book_numbering(conn):
    volumes = {"numbering": "volumes", "volumes": "[23, 19, 19]"}
    straight = {"numbering": "straight", "volumes": "[]"}
    assert books.chapter(volumes, 24) == "Vol. II, ch. 1"
    assert books.chapter(volumes, 23) == "Vol. I, ch. 23"
    assert books.chapter(volumes, 61) == "Vol. III, ch. 19"
    assert books.chapter(straight, 24) == "Chapter 24"
    # Prose stores tokens and renders them through the book's setting.
    books.import_book(conn, CONTENT)
    book = conn.execute("SELECT * FROM books").fetchone()
    assert book["numbering"] == "volumes"
    prompt = conn.execute("SELECT prompt FROM cards WHERE prompt LIKE 'After tea in%'"
                          ).fetchone()[0]
    assert prompt.startswith("After tea in {ch:55}, how does Mrs. Bennet")
    assert books.render(book, prompt).startswith("After tea in Vol. III, ch. 13, how does")
    assert books.render(straight, prompt).startswith("After tea in Chapter 55, how does")
    # A volume's end is mentioned only to a reader whose copy has volumes.
    summary = conn.execute("SELECT summary FROM book_sections WHERE idx = 3").fetchone()[0]
    assert books.render(book, summary).endswith("enraging Mrs. Bennet. This ends Volume I.")
    assert books.render(straight, summary).endswith("enraging Mrs. Bennet.")


def recall_item(book, id):
    return next(it for s in book["sections"] for it in s["recall"] if it["id"] == id)


@pytest.mark.parametrize("his, content", [
    # He re-keys the answer; the content renames that option.
    ({"answer": "Elizabeth"}, lambda it: it["options"].__setitem__(0, "Elizabeth Bennet")),
    # He renames a wrong option; the content rewords the answer.
    ({"options": ["Elizabeth", "Jane", "Lydia Bennet", "Mary"]},
     lambda it: it["options"].__setitem__(1, "Jane Bennet")),
])
def test_his_edit_to_an_answer_or_options_keeps_the_whole_set(tmp_path, conn, capsys, his,
                                                              content):
    books.import_book(conn, CONTENT)
    cid = card_of(conn, "question-bennet-sister-bingley")
    store.edit_card(conn, cid, **his)
    mine = store.get_card(conn, cid)

    capsys.readouterr()
    cli.import_book(edited(tmp_path, lambda book: content(
        recall_item(book, "bennet-sister-bingley"))), conn=conn)

    assert ("Kept your edit to question-bennet-sister-bingley (answer, options) over the"
            " content's.") in capsys.readouterr().out
    card = store.get_card(conn, cid)
    assert (card["answer"], card["options"]) == (mine["answer"], mine["options"])
    assert card["answer"] in json.loads(card["options"])


def test_his_edit_leaving_an_answer_outside_its_options_is_named(tmp_path, conn):
    books.import_book(conn, CONTENT)
    store.edit_card(conn, card_of(conn, "question-bennet-sister-bingley"), answer="Kitty")

    with pytest.raises(SystemExit) as e:
        cli.import_book(CONTENT, conn=conn)

    assert ("question-bennet-sister-bingley: his edit left the answer 'Kitty' outside the"
            " card's options; fix the card, then import again") in str(e.value.code)


def pass_section(conn, idx):
    with conn:  # #38 records a passed section like this
        conn.execute("CREATE TABLE IF NOT EXISTS passed_sections (section_id INTEGER"
                     " PRIMARY KEY, joined INTEGER NOT NULL, passed_at TEXT NOT NULL,"
                     " finished_at TEXT)")
        conn.execute("INSERT INTO passed_sections SELECT id, 0, '2026-10-19', NULL"
                     " FROM book_sections WHERE idx = ?", (idx,))


def rename_supper_question(book):
    """Section 3's supper question under a new id, its reveals entry with it."""
    recall_item(book, "bennet-talk-supper")["id"] = "supper-younger-daughters"
    for e in book["sections"][2]["reveals"]:
        if e["card"] == "question-bennet-talk-supper":
            e["card"] = "question-supper-younger-daughters"


def add_section_3_question(book):
    book["sections"][2]["recall"].append(dict(
        recall_item(book, "wickham-absent-netherfield"), id="ball-absence",
        q="According to Denny, what keeps Wickham from the Netherfield ball?"))


def remove_supper_from_section_4(book):
    move_chapter_18_to_section_4(book)
    s4 = book["sections"][3]
    s4["recall"] = [it for it in s4["recall"] if it["id"] != "bennet-talk-supper"]
    s4["reveals"] = [e for e in s4["reveals"] if "question-bennet-talk-supper" not in (
        e["card"], e["reveals"])]


@pytest.mark.parametrize("first, then, problem", [
    ([None], merge_sections_3_and_4,
     ("section 's3': reading has reached it, so its chapters can't change from 13 to 18 to"
      " 13 to 23")),
    ([move_chapter_18_to_section_4], None,
     ("question-bennet-talk-supper can't move from section 's4' into 's3', which reading has"
      " reached")),
    # Renamed, it is found by its prompt, and still may not move in.
    ([move_chapter_18_to_section_4], rename_supper_question,
     ("question-supper-younger-daughters can't move from section 's4' into 's3', which"
      " reading has reached")),
    # Removed from section 4, then put back in section 3: it still comes from section 4.
    ([move_chapter_18_to_section_4, remove_supper_from_section_4], None,
     ("question-bennet-talk-supper can't move from section 's4' into 's3', which reading has"
      " reached")),
    ([None], add_section_3_question,
     "question-ball-absence can't be added to section 's3', which reading has reached"),
])
def test_reimport_leaves_a_reached_section_alone(tmp_path, conn, first, then, problem):
    for i, change in enumerate(first):
        (tmp_path / str(i)).mkdir()
        books.import_book(conn, edited(tmp_path / str(i), change) if change else CONTENT)
    pass_section(conn, 2)
    tables = ("cards", "book_sections", "book_cards", "book_card_reveals", "book_card_state")
    rows = [list(map(tuple, conn.execute(f"SELECT * FROM {t}"))) for t in tables]

    with pytest.raises(SystemExit) as e:
        cli.import_book(edited(tmp_path, then) if then else CONTENT, conn=conn)

    assert problem in str(e.value.code)
    assert rows == [list(map(tuple, conn.execute(f"SELECT * FROM {t}"))) for t in tables]


def test_a_section_whose_break_has_started_counts_as_reached(tmp_path, conn):
    books.import_book(conn, CONTENT)
    with conn:  # #38 runs a section's break as a session like this
        sid = conn.execute("INSERT INTO sessions (created_at) VALUES ('2026-10-19')").lastrowid
        conn.execute("INSERT INTO book_sessions SELECT ?, id FROM book_sections WHERE idx = 2",
                     (sid,))

    with pytest.raises(SystemExit) as e:
        cli.import_book(edited(tmp_path, merge_sections_3_and_4), conn=conn)

    assert "section 's3': reading has reached it" in str(e.value.code)


@pytest.mark.parametrize("older", [False, True])
def test_reimport_may_put_back_a_question_removed_from_a_reached_section(tmp_path, conn,
                                                                         capsys, older):
    books.import_book(conn, CONTENT)
    if older:  # imported before cards' records held their section
        with conn:
            conn.execute("UPDATE book_card_state SET imported = json_remove(imported,"
                         " '$.section')")
    pass_section(conn, 2)
    cid = card_of(conn, "question-wickham-absent-netherfield")
    cli.import_book(edited(tmp_path, lambda book: book["sections"][2]["recall"].remove(
        recall_item(book, "wickham-absent-netherfield"))), conn=conn)
    capsys.readouterr()

    cli.import_book(CONTENT, conn=conn)

    assert "Updated 0 sections and 1 cards (1 recall)." in capsys.readouterr().out
    assert card_of(conn, "question-wickham-absent-netherfield") == cid


def test_a_question_removed_before_sections_were_recorded_isnt_put_back_in_a_reached_one(
        tmp_path, conn):
    books.import_book(conn, CONTENT)
    pass_section(conn, 2)
    cli.import_book(edited(tmp_path, lambda book: book["sections"][2]["recall"].remove(
        recall_item(book, "wickham-absent-netherfield"))), conn=conn)
    with conn:  # as the importer before this one removed it: no section recorded
        conn.execute("UPDATE book_card_state SET imported = json_remove(imported,"
                     " '$.section') WHERE removed_at IS NOT NULL")

    with pytest.raises(SystemExit) as e:
        cli.import_book(CONTENT, conn=conn)

    assert ("question-wickham-absent-netherfield can't be put back into section 's3', which"
            " reading has reached: the importer that removed it didn't record the section it"
            " was in") in str(e.value.code)


def test_reimport_moves_his_vocab_and_lookups_when_a_sections_chapters_change(tmp_path, conn,
                                                                              capsys):
    books.import_book(conn, CONTENT)
    cid = link_vocab(conn)[0]
    s3 = conn.execute("SELECT id FROM book_sections WHERE idx = 2").fetchone()[0]
    with conn:  # a word he looked up and accepted in chapter 18
        conn.execute("UPDATE book_cards SET section_id = ?, ch = 18 WHERE card_id = ?",
                     (s3, cid))
        lid = conn.execute("INSERT INTO lookups (book_id, section_id, word, ch, card_id,"
                           " created_at) VALUES (1, ?, 'tolerable', 18, ?, '2026-10-19')",
                           (s3, cid)).lastrowid
    capsys.readouterr()

    cli.import_book(edited(tmp_path, move_chapter_18_to_section_4), conn=conn)

    assert " 1 vocab).\nUnchanged" in capsys.readouterr().out
    s4 = conn.execute("SELECT id FROM book_sections WHERE idx = 3").fetchone()[0]
    assert conn.execute("SELECT section_id FROM book_cards WHERE card_id = ?",
                        (cid,)).fetchone()[0] == s4
    assert conn.execute("SELECT section_id FROM lookups WHERE id = ?", (lid,)).fetchone()[0] == s4


def test_rejects_a_preview_front_giving_away_the_last_sections_multiple_choice_answer(
        tmp_path, conn):
    def change(book):  # section 3's interrupts-darcy-dance: Sir William Lucas
        book["sections"][3]["preview"][3]["q"] = (
            "Sir William Lucas brings news to Longbourn. Guess how Mrs. Bennet takes it.")

    assert ("section 4 preview 'Sir William Lucas brings news to Longbourn. Guess how Mrs."
            " Bennet takes it.' gives away question-interrupts-darcy-dance of section 3, whose"
            " break shows it: 'sir william lucas'") in rejected(tmp_path, conn, change)


def test_reimport_puts_back_a_question_whose_prompt_he_edited(tmp_path, conn, capsys):
    books.import_book(conn, CONTENT)
    cid = card_of(conn, "question-darcy-dances-assembly")
    mine = "Whom does Darcy dance with at the assembly in Meryton?"
    store.edit_card(conn, cid, prompt=mine)
    def remove(book):
        s1 = book["sections"][0]
        s1["recall"].remove(recall_item(book, "darcy-dances-assembly"))
        s1["reveals"] = [e for e in s1["reveals"]
                         if e["card"] != "question-darcy-dances-assembly"]

    cli.import_book(edited(tmp_path, remove), conn=conn)
    capsys.readouterr()

    cli.import_book(CONTENT, conn=conn)  # the question comes back, found by its last prompt

    assert "Added 0 sections and 0 cards." in capsys.readouterr().out
    assert card_of(conn, "question-darcy-dances-assembly") == cid
    assert store.get_card(conn, cid)["prompt"] == mine


@pytest.mark.parametrize("field", ["slug", "title", "author", "source_url"])
def test_rejects_a_book_without_its_slug_title_author_or_url(tmp_path, conn, field):
    msg = rejected(tmp_path, conn, lambda book: book.pop(field))
    assert msg.splitlines()[1:] == [f"the book has no {field}"]


def test_a_locked_db_is_a_clean_rejection(conn):
    other = store.connect(store.db_path_of(conn))
    other.execute("BEGIN IMMEDIATE")  # another writer holds the DB
    conn.execute("PRAGMA busy_timeout = 0")

    with pytest.raises(SystemExit) as e:
        cli.import_book(CONTENT, conn=conn)

    other.rollback()
    assert "the DB refused the import (database is locked)" in str(e.value.code)
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == 0


@pytest.mark.parametrize("change, problem", [
    (lambda book: book["sections"][0]["recall"][0].pop("q"),
     "the content is malformed (KeyError: 'q')"),
    (lambda book: book.__setitem__("source_text", "/nonexistent/pg1342.txt"),
     "can't read /nonexistent/pg1342.txt: No such file or directory"),
])
def test_bad_content_or_a_missing_text_is_a_clean_rejection(tmp_path, conn, change, problem):
    assert problem in rejected(tmp_path, conn, change)


def test_a_db_with_old_book_tables_is_told_how_to_fix_it(tmp_path):
    path = tmp_path / "old.db"
    old = sqlite3.connect(path)
    old.executescript(  # book_sections as c7fefe9 created it
        "CREATE TABLE book_sections (id INTEGER PRIMARY KEY, book_id INTEGER NOT NULL"
        " REFERENCES books (id), idx INTEGER NOT NULL, first_ch INTEGER NOT NULL, last_ch"
        " INTEGER NOT NULL, summary TEXT NOT NULL, UNIQUE (book_id, idx));")
    old.close()
    conn = store.connect(path)

    with pytest.raises(SystemExit) as e:
        cli.import_book(CONTENT, conn=conn)

    msg = str(e.value.code)
    assert "the DB holds book tables from an older importer. Drop them" in msg
    assert "DELETE FROM cards WHERE source = 'Pride and Prejudice'" in msg
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == 0


def test_rejects_a_front_showing_a_later_sections_line(tmp_path, conn):
    def change(book):
        mc = book["sections"][0]["recall"][0]  # section 1; the line is section 2's
        mc["options"][1] = "the improvement of her mind by extensive reading"

    assert ("section 1 recall 'What yearly income does the ballroom say Mr. Darcy has?':"
            " shows the ending of key line 'extensive-reading'") in rejected(tmp_path, conn,
                                                                          change)


def test_rejects_a_summary_showing_a_later_lines_ending(tmp_path, conn):
    def change(book):
        book["sections"][1]["summary"] += " Mr. Bennet: you have delighted us long enough."

    assert ("section 2 summary gives away line_finish-delighted-us: 'you have delighted us"
            " long'") in rejected(tmp_path, conn, change)


def test_reimport_after_renaming_a_questions_id_keeps_its_card(tmp_path, conn, capsys):
    def rename(book):
        recall_item(book, "sir-william-lucas")["id"] = "sir-william-knighthood"

    out, path, before = reimport(tmp_path, conn, capsys, rename)

    assert "Updated 0 sections and 1 cards (1 recall)." in out and "Removed 0 cards." in out
    assert_consistent(conn, path, before)


def test_rejects_reveals_that_is_not_a_list(tmp_path, conn):
    msg = rejected(tmp_path, conn,
                   lambda book: book["sections"][0].__setitem__("reveals", "line_who-tolerable"))
    assert msg.splitlines()[1:] == [
        "section 1 reveals must be a list of entries, not 'line_who-tolerable'"]


def own_wording(book):
    """#83: the content's per-card wording, units and explanations."""
    s = book["sections"][0]
    s["recall"][0] |= {"units": ["ten thousand a year"], "explanation": "Gossip."}
    s["concepts"][0]["units"] = ["pride is your own opinion of yourself"]
    line = s["quotes"][1]  # tolerable
    line |= {"finish_q": "Finish Darcy's line: “She is tolerable: …”", "finish_units": ["tempt"],
             "why_q": "Who overhears “She is tolerable” and laughs it off?",
             "why": "Elizabeth.", "why_units": ["Elizabeth"], "why_explanation": "Ch. 3."}
    line["who"] |= {"q": "Whose words, and at what moment? “She is tolerable …”",
                    "units": ["Darcy"]}
    del s["quotes"][2]["why"]  # forgive-pride: no why card
    s["reveals"] = [e for e in s["reveals"] if "line_why-forgive-pride" not in e.values()]


def test_the_content_may_word_a_card_itself_and_give_its_units(tmp_path, conn):
    books.import_book(conn, edited(tmp_path, own_wording))
    card = lambda item: store.get_card(conn, card_of(conn, item))  # noqa: E731
    recall = card("question-yearly-income-ballroom")
    assert json.loads(recall["idea_units"]) == ["ten thousand a year"]
    assert recall["explanation"] == "Gossip."
    assert json.loads(card("concept-pride-vanity")["idea_units"]) == [
        "pride is your own opinion of yourself"]
    finish, who, why = (card(f"{r}-tolerable") for r in ("line_finish", "line_who", "line_why"))
    assert finish["prompt"] == "Finish Darcy's line: “She is tolerable: …”"
    assert finish["answer"].startswith("…but not handsome enough")
    assert json.loads(finish["idea_units"]) == ["tempt"]
    assert (why["prompt"], why["answer"], why["explanation"]) == (
        "Who overhears “She is tolerable” and laughs it off?", "Elizabeth.", "Ch. 3.")
    assert who["prompt"].startswith("Whose words") and json.loads(who["idea_units"]) == ["Darcy"]
    items = {r[0] for r in conn.execute("SELECT item FROM book_cards")}
    assert "line_why-forgive-pride" not in items and "line_finish-forgive-pride" in items


def test_a_who_card_asking_whose_thoughts_may_name_one_speaker_in_every_option(tmp_path, conn):
    def thoughts(book):
        who = book["sections"][0]["quotes"][1]["who"]
        who["options"] = [f"Darcy's, {when}" for when in ("at the assembly", "at Lucas Lodge",
                                                          "at Netherfield")]
    assert "two options have the same speaker" in rejected(tmp_path, conn, thoughts)

    def worded(book):
        thoughts(book)
        book["sections"][0]["quotes"][1]["who"]["q"] = "Whose words, and at what moment?"
    books.import_book(conn, edited(tmp_path, worded))


def test_content_units_replace_what_an_older_import_never_recorded(tmp_path, conn, capsys):
    """An import before #83 recorded no idea units: the content's now apply, as the
    2026-11-08 repair's do; once recorded, his own edit to them is kept."""
    books.import_book(conn, CONTENT)
    cid = card_of(conn, "question-yearly-income-ballroom")
    with conn:
        conn.execute("UPDATE book_card_state SET imported = json_remove(imported, '$.idea_units')")
    store.edit_card(conn, cid, idea_units=["ten thousand a year"], keep_state=True)

    def units(book):
        book["sections"][0]["recall"][0]["units"] = ["ten thousand a year"]
    capsys.readouterr()
    cli.import_book(edited(tmp_path, units), conn=conn)
    assert "Kept your edit" not in capsys.readouterr().out
    store.edit_card(conn, cid, idea_units=["£10,000"], keep_state=True)
    cli.import_book(edited(tmp_path, units), conn=conn)
    assert ("Kept your edit to question-yearly-income-ballroom (idea_units) over the"
            " content's.") in capsys.readouterr().out
    assert json.loads(store.get_card(conn, cid)["idea_units"]) == ["£10,000"]
