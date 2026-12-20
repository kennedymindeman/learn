"""Check the requests Learn actually sends, without consulting personal skill files."""

from datetime import timedelta

from fsrs import Rating
from test_books import CONTENT

from learn import books, grading, lessons, llm, lookups, session, store


def assert_plain(prompt):
    assert prompt.count("Name the actor and action.") == 1
    assert "Keep precise technical terms." in prompt
    assert "Split anything that takes two reads." in prompt
    assert "Skip praise" in prompt


def test_card_writing_and_revisions_only(fake):
    question = fake.lesson["items"][0]["questions"][0]
    fake.repairs = [question.copy()]
    question["prompt"] = "List why rebinding changes later calls."
    lessons.generate("Python functions")
    writers = (
        "You write a short lesson",
        "You check a lesson",
        "This practice question failed",
    )
    for writer in writers:
        assert any(p.startswith(writer) for p in fake.prompts)
    for prompt in fake.prompts:
        if prompt.startswith(writers):
            assert_plain(prompt)
        else:
            assert "Name the actor and action." not in prompt


def test_one_short_correction_and_a_separate_decision(conn, fake):
    cid = store.add_card(
        conn,
        "What does a stack do?",
        "Last in, first out.",
        "s",
        idea_units=["last in, first out"],
    )
    card = store.get_card(conn, cid)
    grade = grading.grade(card, "close")
    probe = grading.probe(card, "close", grade)
    assert grade["proposed"] == Rating.Hard and probe
    [prompt] = fake.prompts
    assert_plain(prompt)
    assert "one short sentence" in prompt
    assert 'set "note" to ""' in prompt
    assert grading.check_probe(card, probe, "right")
    assert len(fake.prompts) == 2
    assert "Name the actor and action." not in fake.prompts[-1]


def test_card_ideas_are_plain_but_the_check_is_unchanged(fake):
    assert lessons.approved_units("What is X?", "Y.") == ["the core idea"]
    writer, check = fake.prompts
    assert_plain(writer)
    assert "Name the actor and action." not in check


def test_other_readings_use_plain_language(fake):
    fake.other_reading = "The question allows either unit."
    for kind in ("exact", "mc"):
        card = {
            "kind": kind,
            "prompt": "How long?",
            "answer": "60",
            "options": '["60", "1", "3"]',
        }
        grade = grading.grade(card, "1")
        assert grade["proposed"] == Rating.Hard
        assert grade["other_reading"] == fake.other_reading
        assert_plain(fake.prompts[-1])
    assert len(fake.prompts) == 2


def test_plain_help_keeps_the_answer_hidden(conn, fake):
    cid = store.add_card(conn, "Which name?", "sqrt", "s")
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )
    step = session.next_step(conn, session.start(conn))
    lessons.confused(conn, step["step_id"], question="What does name mean?")
    [prompt] = fake.prompts
    assert_plain(prompt)
    assert lessons.NO_GIVEAWAY in prompt


def test_word_lookup_keeps_the_original_sentence(conn, monkeypatch):
    books.import_book(conn, CONTENT)
    book_id = conn.execute("SELECT id FROM books").fetchone()[0]
    prompts = []

    def ask(prompt):
        prompts.append(prompt)
        return {"meaning": "A sudden change of mind."}, "fake"

    monkeypatch.setattr(llm, "ask", ask)
    out = lookups.lookup(conn, book_id, "caprice")
    [prompt] = prompts
    assert_plain(prompt)
    assert out["sentence"] and out["sentence"] in prompt
