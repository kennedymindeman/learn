import json
import os
import re
import sqlite3
import subprocess
import threading
from datetime import timedelta
from pathlib import Path

import pytest
import test_store
from conftest import script
from fsrs import Rating

from learn import cli, lessons, llm, store

QUESTIONS = [{"question": f"Why line {i}?", "answer": f"Because L{i}."} for i in range(1, 9)]


def fake_llm(grades):
    """Answer the question prompt, then hand out the given grades in order."""
    grades = iter(grades)
    prompts = []

    def ask(prompt):
        prompts.append(prompt)
        if prompt.startswith("You are a senior engineer"):
            return {"questions": QUESTIONS}, "m"
        return {"grade": next(grades), "reason": "see L1"}, "m"

    return ask, prompts


def test_drill_saves_only_final_again(tmp_path, monkeypatch, conn, capsys):
    diff = tmp_path / "x.diff"
    diff.write_text("--- a/f\n+++ b/f\n+new line\n")
    ask, prompts = fake_llm(["again", "again", "good", "easy", "good", "good", "again", "good"])
    monkeypatch.setattr(llm, "ask", ask)
    answers = []
    # Q1 accept Again, Q2 override Again->Good, Q3 override Good->Again, rest accept.
    for i, grade in enumerate(["", "g", "a", "", "", "", "", ""], 1):
        answers += [f"answer {i}", "second line", ".", grade]
    saved = cli.drill(str(diff), inp=script(*answers), conn=conn)

    assert saved == 3
    rows = conn.execute("SELECT prompt, answer, source FROM cards ORDER BY id").fetchall()
    assert [r["prompt"] for r in rows] == ["Why line 1?", "Why line 3?", "Why line 7?"]
    assert rows[0]["answer"] == "Because L1." and rows[0]["source"] == str(diff.resolve())
    assert "L3: +new line" in prompts[0]
    assert "answer 1\nsecond line" in prompts[1]
    out = capsys.readouterr().out
    assert "Reference: Because L1." in out and "Missed questions were saved for review" in out
    assert store.due_cards(conn) == []
    assert len(store.due_cards(conn, store.now() + timedelta(days=2, minutes=1))) == 3


def test_drill_fetches_pr_with_gh(monkeypatch, conn):
    calls = []

    def fake_run(cmd, **kw):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "+x\n", "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(llm, "ask", lambda p: ({"questions": []}, "m"))
    cli.drill("kennedymindeman/dotfiles#12", inp=script(), conn=conn)
    assert calls == [["gh", "pr", "diff", "12", "-R", "kennedymindeman/dotfiles"]]


def test_blank_answer_is_again_without_llm(conn):
    # conftest's llm.ask raises, so this proves no call was made.
    assert cli.propose_grade("Q", "A", "") == (Rating.Again, "No answer given.")


def test_failed_proposal_requires_explicit_grade(monkeypatch, conn):
    def broken(prompt):
        raise ValueError("bad json")

    monkeypatch.setattr(llm, "ask", broken)
    proposed, reason = cli.propose_grade("Q", "A", "x")
    assert proposed is None and "bad json" in reason
    assert cli.confirm_grade(None, script("", "e")) == Rating.Easy


def test_review_session_in_terminal(conn, capsys, fake):
    t0 = store.now() - timedelta(days=3)
    cid = store.add_card(conn, "Due Q", "Due A", "src", idea_units=["u"])
    store.record_review(conn, cid, Rating.Good, "", at=t0, origin="lesson")
    later = store.add_card(conn, "Later Q", "Later A", "src")
    store.record_review(conn, later, Rating.Good, "", origin="lesson")

    cli.review(inp=script("", ".", "the right", "answer", ".", "e"), conn=conn)

    log = conn.execute("SELECT * FROM review_logs WHERE origin = 'review'").fetchone()
    assert (log["card_id"], log["proposed_rating"], log["rating"]) == (
        cid, Rating.Good, Rating.Easy)
    out = capsys.readouterr().out
    assert "Due Q" in out and "Later Q" not in out and "An answer is required" in out
    # The reference prints before the grade.
    assert out.index("Reference: Due A") < out.index("Grade: good")


def test_lesson_in_terminal(conn, capsys, fake):
    n = cli.lesson("monkey patching", inp=_Responder(conn), conn=conn)
    out = capsys.readouterr().out
    assert n == 6 and "Graduated into reviews" in out and "[example]" in out
    assert "final check" in out and "Nothing more to do" in out


def test_lesson_says_how_to_continue_an_oversized_target(conn, capsys, fake, monkeypatch):
    from conftest import oversized_lesson_json
    fake.lesson = oversized_lesson_json()
    cli.lesson("everything about Python", inp=_Responder(conn), conn=conn)
    out = capsys.readouterr().out
    assert "piece 6, piece 7" in out and "learn lesson --continue 1" in out
    calls = []
    monkeypatch.setattr(cli, "lesson", lambda *a, **k: calls.append((a, k)))
    cli.main(["lesson", "--continue", "1"])
    assert calls == [((None, ""), {"continue_from": 1})]
    with pytest.raises(SystemExit):
        cli.main(["lesson"])  # a target or --continue is required


class _Responder:
    """Fake stdin: Enter on cards and grade prompts, a correct answer on questions."""

    def __init__(self, conn):
        self.conn, self.queue = conn, []

    def readline(self):
        if not self.queue:
            row = self.conn.execute(
                "SELECT c.kind, c.answer, a.id AS aid FROM steps s JOIN cards c"
                " ON c.id = s.card_id LEFT JOIN attempts a ON a.step_id = s.id"
                " WHERE s.served_at IS NOT NULL AND s.done_at IS NULL").fetchone()
            if row is None or row["aid"]:
                return "\n"
            ans = "the right idea" if row["kind"] == "free" else row["answer"]
            self.queue = [ans + "\n", ".\n"]
        return self.queue.pop(0)

    def __iter__(self):
        return iter(self.readline, "")


def test_a_guess_in_terminal_is_labeled_and_not_graded(conn, capsys, monkeypatch):
    from conftest import FakeLLM, lesson_json
    data = lesson_json()
    data["items"][1]["questions"][1] |= {"pre": True, "guess": {
        "options": ["Callers that go through the math module", "Earlier from-imports of sqrt",
                    "Callers running in another thread"], "answer": "Earlier from-imports of sqrt"}}
    monkeypatch.setattr(llm, "ask", FakeLLM(lesson=data))
    cli.lesson("monkey patching", inp=_Responder(conn), conn=conn)
    out = capsys.readouterr().out
    assert out.count("--- guess first, not scored") == 1
    assert "Right answer: Earlier from-imports of sqrt" in out
    assert out.count("Change? [") == 6  # the six scored asks; the guess has no grade


def test_lesson_says_how_to_continue_after_a_stuck_piece(conn, capsys, fake):
    from conftest import lesson_json
    bad = lambda: dict(lesson_json()["items"][2], computed=[
        {"where": 0, "result": "nowhere", "question": "q?"}])
    fake.lesson["items"][2] = bad()
    fake.replacements = [[bad()] for _ in range(lessons.REPLACE_TRIES)]
    cli.lesson("monkey patching", inp=_Responder(conn), conn=conn)
    out = capsys.readouterr().out
    assert "wrapping the saved original" in out and "learn lesson --continue 1" in out


def test_streak_command(conn, capsys):
    store.record_review(conn, store.add_card(conn, "Q", "A", "s"), Rating.Good, "",
                        origin="lesson")
    cli.show_streak(conn)
    out = capsys.readouterr().out
    assert "Streak: 1 day(s). Freezes held: 2." in out and "Reviewed today." in out


CARD = """# SRS card: x

Source: session.
Why: because.

**Q:** What is {q}?

**A:** It is {q}.

## Steps used to teach it

1. Step.
"""


def test_port_old_cards_dry_run_then_backup_and_add(tmp_path, conn, capsys, monkeypatch):
    srs = tmp_path / "srs.db"
    test_store.old_app_db(srs)
    store.set_timezone(conn, "America/Chicago")
    monkeypatch.setattr(store, "now", lambda: test_store.AT)
    cli.main(["port-old-cards", str(srs), "--dry-run"])
    out = capsys.readouterr().out
    assert "2026-11-04  Due?  (was due 2026-10-01)" in out
    assert "2026-11-05  Already here  (was due 2026-10-03)" in out
    assert "2026-11-30  Next month?\n" in out and "pending     Never reviewed?" in out
    assert ("Spread 2 overdue cards over 2 days, oldest due first:\n"
            "  2026-11-04  1\n  2026-11-05  1\n") in out
    assert f"Would add 5 cards (4 scheduled, 1 pending) from {srs}; skipped 1 already here." in out
    assert not list(tmp_path.glob("learn.db.bak-pre-port-*"))
    assert cli.port_old_cards(srs, dry_run=False, conn=conn) == 5
    backup, = tmp_path.glob("learn.db.bak-pre-port-*")
    assert sqlite3.connect(backup).execute("SELECT count(*) FROM cards").fetchone()[0] == 0
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == 5


def test_port_old_cards_never_overwrites_a_backup(tmp_path, conn, monkeypatch):
    srs = tmp_path / "srs.db"
    test_store.old_app_db(srs)
    stamp = cli.datetime(2026, 11, 6, 9, 30, 1, 123456)
    monkeypatch.setattr(cli, "datetime", type("Frozen", (), {"now": staticmethod(lambda: stamp)}))
    taken = tmp_path / "learn.db.bak-pre-port-20261106-093001-123456"
    taken.write_text("an earlier backup")
    with pytest.raises(SystemExit, match="already exists"):
        cli.port_old_cards(srs, dry_run=False, conn=conn)
    assert taken.read_text() == "an earlier backup"
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == 0


def test_import_cards_moves_files_and_dedupes(tmp_path, conn, fake):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    (inbox / "a.md").write_text(CARD.format(q="a"))
    (inbox / "b.md").write_text("**Q:** one?\n**A:** 1\n\n**Q:** two?\n**A:** 2\n")
    (inbox / "notes.md").write_text("no cards here\n")

    assert cli.import_cards(inbox, conn) == 3
    rows = conn.execute("SELECT prompt, answer, source FROM cards ORDER BY id").fetchall()
    # The draft's Source line is the card's source; a draft without one falls back to its path.
    assert tuple(rows[0]) == ("What is a?", "It is a.", "session.")
    assert rows[1]["source"] == str(inbox / "imported" / "b.md")
    # Imported cards enter reviews with an FSRS-set first interval and keep the teaching notes.
    assert store.get_card(conn, 1)["explanation"] == "1. Step."
    assert {r[0] for r in conn.execute("SELECT origin FROM review_logs")} == {"import"}
    assert len(store.due_cards(conn, store.now() + timedelta(days=2, minutes=1))) == 3
    assert [r["prompt"] for r in rows[1:]] == ["one?", "two?"]
    assert sorted(p.name for p in inbox.iterdir()) == ["imported", "notes.md"]
    assert sorted(p.name for p in (inbox / "imported").iterdir()) == ["a.md", "b.md"]

    # The same file dropped in again does not duplicate its cards.
    (inbox / "a.md").write_text(CARD.format(q="a"))
    assert cli.import_cards(inbox, conn) == 0
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == 3
    assert not (inbox / "a.md").exists()


def test_import_cards_reads_plain_q_a_lines(tmp_path, conn, fake):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    (inbox / "plain.md").write_text("Q: What is x?\n\nA: It is x.\nSource: chat.\n")
    (inbox / "tail.md").write_text("Q: y?\nA: It is y.\nWhy: asked.\n# Notes\nmore\n")

    assert cli.import_cards(inbox, conn) == 2
    rows = conn.execute("SELECT prompt, answer, source FROM cards ORDER BY id").fetchall()
    # The answer stops before a trailing Source: / Why: line or heading.
    assert tuple(rows[0]) == ("What is x?", "It is x.", "chat.")
    assert tuple(rows[1])[:2] == ("y?", "It is y.")


def test_import_cards_treats_drafts_as_data(tmp_path, conn, monkeypatch, fake):
    def refuse(*a, **k):
        raise AssertionError("import ran or fetched something")

    monkeypatch.setattr(subprocess, "run", refuse)
    monkeypatch.setattr(subprocess, "Popen", refuse)
    monkeypatch.setattr("urllib.request.urlopen", refuse)
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    hostile = "$(touch pwned) `id`'); DROP TABLE cards;-- see https://example.invalid/x"
    (inbox / "h.md").write_text(f"**Q:** {hostile}\n**A:** [link](file:///etc/passwd)\n")

    assert cli.import_cards(inbox, conn) == 1
    assert tuple(conn.execute("SELECT prompt, answer FROM cards").fetchone()) == (
        hostile, "[link](file:///etc/passwd)")
    assert not (tmp_path / "pwned").exists()


def test_import_cards_skips_symlinks(tmp_path, conn, capsys, fake):
    inbox, elsewhere = tmp_path / "inbox", tmp_path / "elsewhere"
    inbox.mkdir()
    elsewhere.mkdir()
    (elsewhere / "secret.md").write_text("**Q:** leaked?\n**A:** yes\n")
    (inbox / "link.md").symlink_to(elsewhere / "secret.md")

    assert cli.import_cards(inbox, conn) == 0
    assert "skipped link.md" in capsys.readouterr().out
    assert (inbox / "link.md").is_symlink()

    # A symlinked imported/ is not written through: nothing is read or moved.
    (inbox / "link.md").unlink()
    (inbox / "a.md").write_text(CARD.format(q="a"))
    (inbox / "imported").symlink_to(elsewhere)
    assert cli.import_cards(inbox, conn) == 0
    assert "imported/ is a symlink" in capsys.readouterr().out
    assert (inbox / "a.md").exists()
    assert sorted(p.name for p in elsewhere.iterdir()) == ["secret.md"]
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == 0


def test_import_cards_never_overwrites_an_earlier_import(tmp_path, conn, fake):
    inbox = tmp_path / "inbox"
    (inbox / "imported").mkdir(parents=True)
    (inbox / "imported" / "b.md").write_text("earlier\n")
    (inbox / "b.md").write_text("**Q:** one?\n**A:** 1\n")

    assert cli.import_cards(inbox, conn) == 1
    assert (inbox / "imported" / "b.md").read_text() == "earlier\n"
    assert (inbox / "imported" / "b-1.md").read_text() == "**Q:** one?\n**A:** 1\n"

    # Re-dropping a draft with no Source: line keeps the same fallback source: no duplicate.
    (inbox / "b.md").write_text("**Q:** one?\n**A:** 1\n")
    assert cli.import_cards(inbox, conn) == 0
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == 1
    assert sorted(p.name for p in (inbox / "imported").iterdir()) == ["b-1.md", "b-2.md", "b.md"]


def test_import_cards_ignores_plain_lines_in_bold_drafts_and_teaching_steps(tmp_path, conn,
                                                                           fake):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    (inbox / "bold.md").write_text(CARD.format(q="a") + "Q: what did he say first?\n"
                                   "A: he guessed Y.\n\n**Q:** taught?\n**A:** no\n")
    (inbox / "plain.md").write_text("Q: x?\nA: x.\n\n## Steps used to teach it\n\nQ: y?\nA: y.\n")

    # Plain lines in a bold draft are not pairs; a bold pair in the teaching steps is, as on
    # main. A plain draft's teaching steps hold no pairs.
    assert cli.import_cards(inbox, conn) == 3
    assert [r[0] for r in conn.execute("SELECT prompt FROM cards ORDER BY id")] == [
        "What is a?", "taught?", "x?"]
    assert MAIN_QA.findall((inbox / "imported" / "bold.md").read_text()) == [
        ("What is a?", "It is a."), ("taught?", "no")]


def test_import_cards_plain_question_needs_its_answer_next(tmp_path, conn, capsys, fake):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    (inbox / "far.md").write_text("Q: What is X?\n\n## Notes\n\nsome note\n\nA: X.\n")

    assert cli.import_cards(inbox, conn) == 0
    assert "skipped far.md: no Q: / A: pair" in capsys.readouterr().out


def test_import_cards_refuses_a_symlinked_inbox(tmp_path, conn, capsys, fake):
    real = tmp_path / "real"
    real.mkdir()
    (real / "a.md").write_text(CARD.format(q="a"))
    (tmp_path / "inbox").symlink_to(real)

    assert cli.import_cards(tmp_path / "inbox", conn) == 0
    assert "is a symlink" in capsys.readouterr().out
    assert (real / "a.md").exists() and not (real / "imported").exists()


def test_import_cards_skips_hard_links(tmp_path, conn, capsys, fake):
    inbox, elsewhere = tmp_path / "inbox", tmp_path / "elsewhere"
    inbox.mkdir()
    elsewhere.mkdir()
    (elsewhere / "secret.md").write_text("**Q:** leaked?\n**A:** yes\n")
    os.link(elsewhere / "secret.md", inbox / "hard.md")

    assert cli.import_cards(inbox, conn) == 0
    assert "skipped hard.md: not a regular file" in capsys.readouterr().out


def test_import_cards_survives_bad_entries(tmp_path, conn, capsys, fake):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    (inbox / "a.md").write_bytes(b"**Q:** \xff?\n**A:** 1\n")
    (inbox / "b.md").write_text("**Q:** two?\n**A:** 2\n")
    (inbox / "imported").write_text("not a directory\n")

    # imported/ is a file: refused before any card is added.
    assert cli.import_cards(inbox, conn) == 0
    assert "imported/ is not a directory" in capsys.readouterr().out
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == 0

    # A draft that isn't UTF-8 is skipped and later drafts still import.
    (inbox / "imported").unlink()
    assert cli.import_cards(inbox, conn) == 1
    assert "skipped a.md: not UTF-8" in capsys.readouterr().out
    assert (inbox / "a.md").exists() and (inbox / "imported" / "b.md").exists()


def test_import_cards_dedupes_relative_and_absolute_runs(tmp_path, conn, monkeypatch, fake):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "inbox").mkdir()
    (tmp_path / "inbox" / "b.md").write_text("**Q:** one?\n**A:** 1\n")
    assert cli.import_cards(Path("inbox"), conn) == 1

    (tmp_path / "inbox" / "b.md").write_text("**Q:** one?\n**A:** 1\n")
    assert cli.import_cards(tmp_path / "inbox", conn) == 0
    assert conn.execute("SELECT source FROM cards").fetchone()[0] == str(
        tmp_path / "inbox" / "imported" / "b.md")


def test_import_cards_dedupes_against_main_imports_through_a_symlinked_path(tmp_path, conn,
                                                                            fake):
    (tmp_path / "real" / "inbox").mkdir(parents=True)
    (tmp_path / "link").symlink_to(tmp_path / "real")
    inbox = tmp_path / "link" / "inbox"
    # main stored the fallback source as given, symlinked parent included.
    store.add_approved_card(conn, "one?", "1", str(inbox / "imported" / "b.md"))
    (inbox / "b.md").write_text("**Q:** one?\n**A:** 1\n")

    assert cli.import_cards(inbox, conn) == 0
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == 1


# origin/main's bold pair regex, copied unchanged: bold drafts must give exactly its cards.
MAIN_QA = re.compile(r"^\*\*Q:\*\*\s*(.+?)\s*^\*\*A:\*\*\s*(.+?)\s*(?=^\s*$|^#|^\*\*Q:\*\*|\Z)",
                     re.MULTILINE | re.DOTALL)


@pytest.mark.parametrize("text", [
    "**Q:** What is X?\n\n**A:** X.\n",
    "**Q:** What is X?\n# comment\n**A:** X.\n",
    CARD.format(q="a") + "**Q:** taught?\n**A:** yes\n",
    "# card\n\n## Steps used to teach it\n\n**Q:** late?\n**A:** yes\n",
    "**Q:** x?\n**A:** X.\nWhy: asked.\n",
    "**Q:** x?\n**A:** X.\nQ: plain?\nA: p.\n",
    "**Q:** x?\n**A:** X.\n\nQ: what?\nA: y.\n",
], ids=["blank-before-answer", "comment-before-answer", "pair-in-teaching", "only-after-teaching",
        "why-after-answer", "plain-after-answer", "plain-in-notes"])
def test_import_cards_parses_bold_drafts_like_main(tmp_path, conn, text, fake):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    (inbox / "d.md").write_text(text)

    assert cli.QA.pattern == MAIN_QA.pattern
    expected = MAIN_QA.findall(text)
    assert expected
    assert cli.import_cards(inbox, conn) == len(expected)
    assert [tuple(r) for r in conn.execute("SELECT prompt, answer FROM cards ORDER BY id")] == (
        expected)


def test_import_cards_skips_an_unreadable_draft(tmp_path, conn, capsys, fake):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    (inbox / "a.md").write_text("**Q:** one?\n**A:** 1\n")
    (inbox / "b.md").write_text("**Q:** two?\n**A:** 2\n")
    (inbox / "a.md").chmod(0o000)
    try:
        assert cli.import_cards(inbox, conn) == 1
    finally:
        (inbox / "a.md").chmod(0o644)
    assert "skipped a.md: unreadable" in capsys.readouterr().out
    assert (inbox / "a.md").exists() and (inbox / "imported" / "b.md").exists()


def test_import_cards_adds_no_cards_for_a_draft_it_cannot_move(tmp_path, conn, capsys, fake):
    inbox = tmp_path / "inbox"
    (inbox / "imported").mkdir(parents=True)
    (inbox / "a.md").write_text("**Q:** one?\n**A:** 1\n")
    (inbox / "b.md").write_text("**Q:** two?\n**A:** 2\n")
    (inbox / "imported").chmod(0o555)
    try:
        assert cli.import_cards(inbox, conn) == 0
    finally:
        (inbox / "imported").chmod(0o755)
    out = capsys.readouterr().out
    # Every draft is tried; each stays in the inbox with none of its cards in the DB.
    assert "skipped a.md: could not move it" in out and "skipped b.md: could not move it" in out
    assert (inbox / "a.md").exists() and (inbox / "b.md").exists()
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == 0

    assert cli.import_cards(inbox, conn) == 2


def test_import_cards_leaves_a_draft_with_a_flawed_card_in_the_inbox(tmp_path, conn, capsys,
                                                                     fake):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    (inbox / "a.md").write_text("**Q:** What is X?\n**A:** X.\n\n"
                                "**Q:** Which kind, and why?\n**A:** Y.\n")
    (inbox / "b.md").write_text("**Q:** What is Y?\n**A:** Y.\n")
    assert cli.import_cards(inbox, conn) == 1
    assert "skipped a.md: 'Which kind, and why?': two-part question" in capsys.readouterr().out
    assert (inbox / "a.md").exists()
    # The imported card's idea units were derived from what it asks.
    [units] = conn.execute("SELECT idea_units FROM cards").fetchone()
    assert json.loads(units) == ["the core idea"]


@pytest.mark.parametrize("error", [FileNotFoundError("claude"),
                                   subprocess.TimeoutExpired("claude", 600)])
def test_import_cards_imports_a_draft_while_the_model_is_down(tmp_path, conn, monkeypatch,
                                                              error):
    def down(p, search=False):
        raise error
    monkeypatch.setattr(llm, "ask", down)
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    (inbox / "a.md").write_text("**Q:** What is X?\n**A:** X.\n")
    assert cli.import_cards(inbox, conn) == 1
    assert (inbox / "imported" / "a.md").exists()
    [units] = conn.execute("SELECT idea_units FROM cards").fetchone()
    assert json.loads(units) == []


def test_main_dispatches_import(tmp_path, monkeypatch, fake):
    (tmp_path / "c.md").write_text(CARD.format(q="c"))
    cli.main(["import-cards", str(tmp_path)])
    assert store.connect().execute("SELECT count(*) FROM cards").fetchone()[0] == 1


COUNTS = re.compile(r"card \d|\d+ (new |more )?cards?\b|card\(s\)|Question \d|\d+ questions|"
                    r"\d+ already|\d+/\d+")


def test_terminal_output_has_no_card_numbers(tmp_path, monkeypatch, conn, capsys, fake):
    diff = tmp_path / "x.diff"
    diff.write_text("+x\n")
    ask, _ = fake_llm(["again"] * 8)
    monkeypatch.setattr(llm, "ask", ask)
    cli.drill(str(diff), inp=script(*(["a", ".", ""] * 8)), conn=conn)
    (tmp_path / "c.md").write_text(CARD.format(q="c"))
    monkeypatch.setattr(llm, "ask", fake)
    cli.import_cards(tmp_path, conn)
    cli.lesson("t", inp=_Responder(conn), conn=conn)
    out = capsys.readouterr().out
    assert not COUNTS.search(out), COUNTS.search(out)[0]


def test_streak_never_announces_a_broken_run(conn, capsys, monkeypatch):
    from learn import streak
    monkeypatch.setattr(streak, "today_status", lambda c: {
        "reviewed_today": False, "streak": 0, "freezes": 2})
    cli.show_streak(conn)
    out = capsys.readouterr().out
    assert out.startswith("Nothing reviewed yet today.") and "Streak" not in out


def test_serve_loads_whisper_while_it_starts(monkeypatch):
    from learn import api, speech
    heard, served = [], []
    monkeypatch.setattr(speech, "whisper", lambda samples, prompt: heard.append(len(samples)) or [])
    monkeypatch.setattr(api, "make_server", lambda *a, **k: type(
        "Server", (), {"serve_forever": lambda self: served.append(True)})())
    cli.main(["serve"])
    for t in threading.enumerate():
        if t.name == "whisper-warm":
            t.join(5)
    assert heard == [speech.RATE] and served  # a second of silence, through the transcribe path
