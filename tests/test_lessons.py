import json
import subprocess

import pytest

from learn import lessons, store
from conftest import (DOCS, PAGES, REAL_FETCH, FakeLLM, follow_up_json, lesson_json,
                      oversized_lesson_json)


def step_names(steps):
    return [(s["kind"], s["item"], s.get("card", s.get("about"))) for s in steps]


def _clashes(prev, s):
    return (s["kind"] == "question" and prev["kind"] == "explain"
            and prev["item"] == s["item"] and prev["card"] == s["about"])


def check_order(items, steps, clash_ok=False):
    """The spec's ordering rules, checked on any lesson. `clash_ok`: a scored question
    may follow its card because no order avoids it."""
    if not clash_ok:
        for prev, s in zip(steps, steps[1:]):
            assert not _clashes(prev, s), \
                f"question directly follows its explanation card: {step_names([prev, s])}"
    # Every question is scored exactly once, after all of its item's cards (so no retry
    # can come before its card either). A guess (prequestion or problem-first lead) is
    # unscored, comes right before the card it names, and is asked again scored.
    scored = [s for s in steps if s["kind"] == "question" and not s.get("pre")]
    assert sorted(id(s["q"]) for s in scored) == sorted(
        id(q) for it in items for q in it["questions"])
    for k, s in enumerate(steps):
        if s["kind"] == "question" and not s.get("pre"):
            assert not [t for t in steps[k:] if t["kind"] == "explain"
                        and t["item"] == s["item"]], step_names(steps)
        if s.get("pre"):
            assert len(json.loads(s["body"])["options"]) == 3  # a guess is a 3-option pick
            assert s["q"]["guess"] and (s["q"]["pre"] or s.get("lead"))
            c = next(c for c in range(k + 1, len(steps)) if not steps[c].get("pre"))
            assert (steps[c]["kind"], steps[c]["item"], steps[c].get("card")) == (
                "explain", s["item"], 0 if s.get("lead") else s["about"]), step_names(steps)
            assert any(t["q"] is s["q"] for t in scored if steps.index(t) > c)
            assert not s["final"]
    # The lesson ends with the closing block of scored questions covering every item.
    n = sum(bool(s.get("final")) for s in steps)
    tail = steps[len(steps) - n:]
    assert all(s.get("final") and s["kind"] == "question" for s in tail)
    assert {s["item"] for s in tail} == set(range(len(items)))
    # Before the closing block, each item's steps stay together: no later item's card
    # is pulled in front of an earlier item's practice question.
    body = [s["item"] for s in steps[:len(steps) - n]]
    assert body == sorted(body), f"items interleaved: {step_names(steps)}"


def test_assemble_order():
    items = lessons.validate(lesson_json())["items"]
    steps = lessons.assemble(items)
    check_order(items, steps)
    names = step_names(steps)
    # Item 0's first question is about its last card, so it can't follow it: the item
    # practices its other question and holds this one for the closing block.
    assert names[:4] == [("explain", 0, 0), ("explain", 0, 1), ("question", 0, 0),
                         ("explain", 1, 0)]
    assert ("question", 0, 1) in names[-3:]
    # Procedural item: explanation, then worked example, then practice.
    i = names.index(("example", 1, None))
    assert names[i - 1] == ("explain", 1, 2) and names[i + 1][0] == "question"


def test_assemble_leads_with_a_question_about_another_card():
    data = lesson_json()
    qs = data["items"][0]["questions"]
    qs.insert(1, dict(qs[1], prompt="Which object does a def statement bind its name to?"))
    items = lessons.validate(data)["items"]
    steps = lessons.assemble(items)
    check_order(items, steps)
    assert step_names(steps)[:3] == [("explain", 0, 0), ("explain", 0, 1), ("question", 0, 0)]


SQRT_GUESS = {"options": ["3.0", "0", "9"], "answer": "0"}
CALLERS_GUESS = {"options": ["Callers that go through the math module",
                             "Earlier from-imports of sqrt", "Callers running in another thread"],
                 "answer": "Earlier from-imports of sqrt"}


def test_problem_first_item_asks_before_it_explains():
    data = lesson_json()
    data["items"][1]["problem_first"] = True
    data["items"][1]["questions"][0]["guess"] = SQRT_GUESS
    items = lessons.validate(data)["items"]
    steps = lessons.assemble(items)
    check_order(items, steps)
    names = step_names(steps)
    i = names.index(("explain", 1, 0))
    # Item 1 opens with an unscored guess at a question it asks again, scored, after
    # its cards (check_order); its other question stays for the closing block.
    assert names[i - 1] == ("question", 1, 1) and steps[i - 1]["lead"]
    assert names.count(("question", 1, 1)) == 2 and ("question", 1, 2) in names[-3:]


def test_problem_first_only_when_the_items_own_topic_is_known(monkeypatch, conn):
    """Seen live (lesson 5): the fork item named its known prerequisite, "Operating system
    processes", and opened with a guess. Only the concept the item teaches counts."""
    data = lesson_json()
    for item in data["items"]:
        item["questions"][0]["guess"] = SQRT_GUESS if item is data["items"][1] else CALLERS_GUESS
    data["items"][0] |= {"concept": "The fork-exec model of process creation",
                         "known_concept": "Operating system processes"}  # a prerequisite
    data["items"][1]["concept"] = "operating system processes"  # its own topic, known
    data["items"][2] |= {"concept": "Decorators", "builds_on": ["Operating system processes"]}
    fake = FakeLLM(lesson=data)
    monkeypatch.setattr(lessons.llm, "ask", fake)
    with conn:
        conn.execute("INSERT INTO concepts VALUES ('Operating system processes', 'known', 'x'),"
                     " ('The fork-exec model of process creation', 'learnable', 'x'),"
                     " ('Decorators', 'learnable', 'x'), ('Monads', 'unprobed', 'x')")
    lesson_id = lessons.create(conn, "The Unix fork-exec model of process creation")
    prompt = fake.prompts[1]
    # The writer can name the item's own topic even when it isn't known yet.
    assert "The fork-exec model of process creation" in prompt and "Monads" not in prompt
    assert '"concept"' in prompt and "known_concept" not in prompt
    assert ("Set each item's \"concept\" to the concept the item itself teaches, copied"
            " exactly when it is one named above. Name its own topic, never a concept it only"
            " builds on.") in prompt
    first = conn.execute("SELECT s.kind FROM steps s JOIN items i ON i.id = s.item_id"
                         " WHERE s.lesson_id = ? GROUP BY i.idx HAVING min(s.pos) = s.pos"
                         " ORDER BY i.idx", (lesson_id,)).fetchall()
    assert [r[0] for r in first] == ["explain", "question", "explain"]
    with pytest.raises(ValueError):
        lessons.validate(dict(data, items=[dict(i, concept=["x"]) for i in data["items"]]))


def test_a_guess_is_asked_only_with_its_three_options():
    data = lesson_json()
    data["items"][1]["questions"][1] |= {"pre": True, "guess": CALLERS_GUESS}
    data["items"][2]["questions"][1]["pre"] = True  # no options: asked only scored
    data["items"][0]["problem_first"] = True        # no question has options: no lead
    items = lessons.validate(data)["items"]
    steps = lessons.assemble(items)
    check_order(items, steps)
    assert [(s["item"], json.loads(s["body"])) for s in steps if s.get("pre")] == [
        (1, CALLERS_GUESS)]
    assert all(not s.get("body") for s in steps if s["kind"] == "question" and not s.get("pre"))
    # A malformed guess doesn't reject the writer's reply: its question is asked only scored.
    for bad in (False, "", {}, [], ["a", "b", "c"], {"options": "a b c", "answer": "a"},
                {"options": ["a", "b", "c"]}, {"options": ["a", "b", "c"], "answer": None},
                {"options": ["a", "b", "c"], "answer": 1}):
        q = dict(data["items"][1]["questions"][1], guess=bad)
        lessons.validate_question(q, 3)
        assert q["guess"] is None, bad
        data["items"][1]["questions"][1]["guess"] = bad
        assert lessons.validate(data)["items"][1]["questions"][1]["guess"] is None
    # Stray spaces would make a right tap miss: options and answer are stripped.
    q = dict(data["items"][1]["questions"][1], guess={"options": [" a ", "b", "c\n"],
                                                      "answer": "a "})
    lessons.validate_question(q, 3)
    assert q["guess"] == {"options": ["a", "b", "c"], "answer": "a"}


def _bodies(conn, lesson_id, prompt):
    """The bodies of the lesson's steps that ask the card with this prompt, in order."""
    return [r[0] for r in conn.execute(
        "SELECT s.body FROM steps s JOIN cards c ON c.id = s.card_id WHERE s.lesson_id = ?"
        " AND c.prompt = ? ORDER BY s.pos", (lesson_id, prompt))]


def test_a_guess_only_question_is_kept_when_its_repair_breaks_it(monkeypatch, conn):
    data = lesson_json()
    q = data["items"][1]["questions"][1]
    q |= {"pre": True, "guess": {"options": ["Earlier from-imports", "Nobody"],
                                 "answer": "Earlier from-imports"}}
    broken = dict(q, prompt="List the callers that keep the original sqrt.")  # enumeration
    monkeypatch.setattr(lessons.llm, "ask", FakeLLM(lesson=data, repairs=[broken]))
    lesson_id = lessons.create(conn, "t")
    assert _bodies(conn, lesson_id, q["prompt"]) == [""]  # the original, without its guess
    assert not _bodies(conn, lesson_id, broken["prompt"])


def test_a_fix_that_leaves_out_the_guess_keeps_it(monkeypatch, conn):
    data = lesson_json()
    q = data["items"][1]["questions"][1]
    q |= {"pre": True, "guess": CALLERS_GUESS}
    fixed = {k: v for k, v in q.items() if k != "guess"} | {
        "prompt": "Which callers still run the real sqrt after you patch math.sqrt?"}
    fake = FakeLLM(lesson=data, fixes=[{"item": 1, "question": 1, "problem": "p",
                                        "fixed": fixed}])
    monkeypatch.setattr(lessons.llm, "ask", fake)
    lesson_id = lessons.create(conn, "t")
    assert [json.loads(b or "null") for b in _bodies(conn, lesson_id, fixed["prompt"])] == [
        CALLERS_GUESS, None]
    assert 'keep its "guess"' in fake.prompts[2]


def test_a_repair_that_leaves_out_the_guess_keeps_it(monkeypatch, conn):
    data = lesson_json()
    q = data["items"][2]["questions"][1]
    q |= {"pre": True, "guess": CALLERS_GUESS, "prompt": "List what a wrapper does."}
    repaired = {k: v for k, v in q.items() if k != "guess"} | {
        "prompt": "What does a wrapper do once its extra behavior has run?"}
    fake = FakeLLM(lesson=data, repairs=[repaired])
    monkeypatch.setattr(lessons.llm, "ask", fake)
    lesson_id = lessons.create(conn, "t")
    assert [json.loads(b or "null") for b in _bodies(conn, lesson_id, repaired["prompt"])] == [
        CALLERS_GUESS, None]
    assert 'keep its "guess"' in next(p for p in fake.prompts
                                      if p.startswith("This practice question failed"))


def test_a_flawed_guess_is_dropped_and_its_question_kept(monkeypatch, conn):
    data = lesson_json()
    q = data["items"][1]["questions"][1]
    q |= {"pre": True, "guess": {"options": ["Earlier from-imports", "Nobody"],
                                 "answer": "Earlier from-imports"}}
    fake = FakeLLM(lesson=data, repairs=[dict(q)])  # the repair keeps the flaw
    monkeypatch.setattr(lessons.llm, "ask", fake)
    lesson_id = lessons.create(conn, "t")
    repair = next(p for p in fake.prompts if p.startswith("This practice question failed"))
    assert "guess: multiple choice needs exactly 3 options" in repair
    cid = conn.execute("SELECT id FROM cards WHERE prompt = ?", (q["prompt"],)).fetchone()[0]
    assert conn.execute("SELECT count(*), max(body) FROM steps WHERE lesson_id = ? AND"
                        " card_id = ?", (lesson_id, cid)).fetchone()[:] == (1, "")


def test_prequestion_comes_right_before_the_card_that_answers_it():
    data = lesson_json()
    qs = data["items"][1]["questions"]
    qs.insert(0, dict(qs[1], prompt="Guess: which callers keep the original sqrt?", pre=True,
                      guess=CALLERS_GUESS))
    items = lessons.validate(data)["items"]
    steps = lessons.assemble(items)
    check_order(items, steps)
    pre = next(k for k, s in enumerate(steps) if s.get("pre"))
    assert step_names(steps)[pre - 1:pre + 2] == [
        ("explain", 1, 1), ("question", 1, 2), ("explain", 1, 2)]
    # check_order: it is scored again after its card. Even when every question is one:
    for q in items[2]["questions"]:
        q |= {"pre": True, "guess": CALLERS_GUESS}
    steps = lessons.assemble(items)
    check_order(items, steps)
    assert sum(bool(s.get("pre")) for s in steps) == 3
    with pytest.raises(ValueError):
        lessons.validate_question(dict(qs[0], pre="yes"), 3)


def _best_in_item(qs, last, problem_first, alone):
    """Brute force: the most questions an item can keep before the closing block, over
    every order and split into practice and held-back block, preferring orders where no
    scored question follows its card. Returns (avoidable, count). A problem-first lead
    is an extra unscored guess, so it doesn't change this."""
    import itertools
    clash = lambda s: last is not None and s["about"] == last  # noqa: E731
    best = (False, 0)
    for perm in itertools.permutations(qs):
        for b in range(1, len(perm) + 1):
            practice, block = perm[:len(perm) - b], perm[len(perm) - b:]
            ok = not (practice and clash(practice[0])) and not (
                alone and not practice and clash(block[0]))
            best = max(best, (ok, len(perm) - b))
    return best


def test_assemble_exhaustively_on_small_lessons():
    import random
    rng = random.Random(6)
    for _ in range(3000):
        items = []
        for _ in range(rng.choice((1, 1, 2, 3))):
            n_cards = rng.randint(1, 3)
            items.append({"cards": [f"c{j}" for j in range(n_cards)],
                          "worked_example": rng.choice(("", "", "ex")), "synthesis": "",
                          "problem_first": rng.random() < 0.4,
                          "questions": [{"about": rng.randrange(n_cards),
                                         "pre": rng.random() < 0.3,
                                         "guess": rng.choice((None, CALLERS_GUESS,
                                                              CALLERS_GUESS))}
                                        for _ in range(rng.randint(1, 4))]})
        steps = lessons.assemble(items)
        avoidable = True
        for i, item in enumerate(items):
            last = None if item["worked_example"] else len(item["cards"]) - 1
            qs = [{"about": q["about"], "q": q} for q in item["questions"]]
            ok, count = _best_in_item(qs, last, item["problem_first"], len(items) == 1)
            avoidable &= ok
            inside = [s for s in steps if s["item"] == i and s["kind"] == "question"
                      and not s.get("pre") and not s["final"]]
            assert len(inside) == count, (item["questions"], item["problem_first"],
                                          len(items), step_names(steps))
        check_order(items, steps, clash_ok=not avoidable)


def test_assemble_when_every_question_targets_the_last_card():
    data = lesson_json()
    for item in data["items"]:
        item["worked_example"] = ""
        item["kind"] = "conceptual"
        for q in item["questions"]:
            q["about"] = len(item["cards"]) - 1
        item["questions"].append(dict(item["questions"][0]))
    items = lessons.validate(data)["items"]
    check_order(items, lessons.assemble(items))


def test_a_lesson_has_as_many_items_as_its_pieces_need(monkeypatch):
    one = lesson_json()
    one["pieces"], one["items"] = one["pieces"][:1], one["items"][:1]
    assert len(lessons.validate(one)["items"]) == 1
    many = lesson_json()
    many["pieces"] = [f"piece {n}" for n in range(6)]
    many["items"] = [dict(many["items"][n % 3], pieces=[n]) for n in range(6)]
    assert len(lessons.validate(many)["items"]) == 6
    # The writer lists the pieces first; nothing asks for a fixed number of items.
    fake = FakeLLM()
    monkeypatch.setattr(lessons.llm, "ask", fake)
    lessons.generate("t")
    write = fake.prompts[1]
    assert "essential pieces" in write and "3 to 5" not in write


def test_the_lesson_stores_its_pieces_and_the_item_that_teaches_each(monkeypatch, conn):
    data = lesson_json()
    data["pieces"].insert(1, "a later lookup finds the new object")
    data["items"][0]["pieces"] = [0, 1]  # two tightly linked pieces in one item
    data["items"][1]["pieces"], data["items"][2]["pieces"] = [2], [3]
    monkeypatch.setattr(lessons.llm, "ask", FakeLLM(lesson=data))
    lesson_id = lessons.create(conn, "monkey patching")
    rows = conn.execute("SELECT p.idx, p.name, i.title FROM pieces p JOIN items i"
                        " ON i.id = p.item_id WHERE p.lesson_id = ? ORDER BY p.idx",
                        (lesson_id,)).fetchall()
    assert [tuple(r) for r in rows] == [
        (0, "a name is bound to a function", "Names point at functions"),
        (1, "a later lookup finds the new object", "Names point at functions"),
        (2, "patching a module attribute", "Patching module attributes"),
        (3, "wrapping the saved original", "Wrapping the original")]


def test_a_target_too_big_for_one_sitting_leaves_pieces_for_a_follow_up(monkeypatch, conn):
    data = lesson_json()
    data["pieces"] = [f"piece {n}" for n in range(lessons.MAX_PIECES + 2)]
    for n, item in enumerate(data["items"]):
        item["pieces"] = [2 * n, 2 * n + 1]
    fake = FakeLLM(lesson=data)
    monkeypatch.setattr(lessons.llm, "ask", fake)
    lesson_id = lessons.create(conn, "everything about Python")
    assert f"more than {lessons.MAX_PIECES} pieces" in fake.prompts[1]
    rows = conn.execute("SELECT idx, item_id FROM pieces WHERE lesson_id = ? ORDER BY idx",
                        (lesson_id,)).fetchall()
    assert len(rows) == lessons.MAX_PIECES + 2
    assert all(r["item_id"] for r in rows[:lessons.MAX_PIECES])
    assert [r["item_id"] for r in rows[lessons.MAX_PIECES:]] == [None, None]  # follow-up
    # This lesson teaches only the first MAX_PIECES pieces: an item's claim to a later one
    # is dropped (that piece waits for the follow-up), and an item with no earlier one is
    # rejected, naming the limit so the retry can fix it.
    data["items"][0]["pieces"] = [0, 1, lessons.MAX_PIECES]
    assert lessons.validate(data)["items"][0]["pieces"] == [0, 1]
    data["items"][0]["pieces"] = [lessons.MAX_PIECES]
    with pytest.raises(ValueError, match=f"first {lessons.MAX_PIECES} pieces"):
        lessons.validate(data)


def test_a_follow_up_lesson_teaches_exactly_the_pieces_left_over(monkeypatch, conn):
    fake = FakeLLM(lesson=oversized_lesson_json())
    monkeypatch.setattr(lessons.llm, "ask", fake)
    first = lessons.create(conn, "everything about Python", "my notes")
    assert lessons.leftover_pieces(conn, first) == ["piece 6", "piece 7"]
    fake.lesson = follow_up_json(["piece 6", "piece 7"])
    second = lessons.begin(conn, continue_from=first)
    lessons.build(conn, second)
    row = conn.execute("SELECT target, context, status FROM lessons WHERE id = ?",
                       (second,)).fetchone()
    assert tuple(row) == ("everything about Python", "my notes", "ready")
    # The writer gets the piece list instead of inventing one.
    write = [p for p in fake.prompts if p.startswith("You write")][-1]
    assert '["piece 6", "piece 7"]' in write and "Use exactly these" in write
    names = [r[0] for r in conn.execute("SELECT name FROM pieces WHERE lesson_id = ?"
                                        " AND item_id IS NOT NULL ORDER BY idx", (second,))]
    assert names == ["piece 6", "piece 7"] and lessons.leftover_pieces(conn, second) == []
    # A writer that changes the given pieces is asked again, then the lesson fails.
    fake.lesson = follow_up_json(["piece 6", "something else"])
    third = lessons.begin(conn, continue_from=first)
    with pytest.raises(ValueError, match="pieces"):
        lessons.build(conn, third)
    with pytest.raises(ValueError):  # nothing is left over after the follow-up's own pieces
        lessons.begin(conn, continue_from=second)
    with pytest.raises(KeyError):
        lessons.begin(conn, continue_from=999)


def test_a_rewrite_claims_only_the_pieces_left_untaught(monkeypatch, conn):
    data = lesson_json()
    data["items"][0] = _fails_its_claim(data["items"][0])
    again = dict(lesson_json()["items"][0], pieces=[0, 1, 2])  # 1 and 2 are still taught
    dup = dict(lesson_json()["items"][1], pieces=[1])          # teaches nothing missing
    fake = FakeLLM(lesson=data, replacements=[[again, dup]])
    monkeypatch.setattr(lessons.llm, "ask", fake)
    lesson_id = lessons.create(conn, "monkey patching")
    rows = conn.execute("SELECT p.idx, i.title FROM pieces p JOIN items i ON i.id = p.item_id"
                        " WHERE p.lesson_id = ? ORDER BY p.idx", (lesson_id,)).fetchall()
    assert [tuple(r) for r in rows] == [(0, "Names point at functions"),
                                        (1, "Patching module attributes"),
                                        (2, "Wrapping the original")]
    assert conn.execute("SELECT count(*) FROM items").fetchone()[0] == 3


def test_rewritten_items_get_their_own_critique(monkeypatch, conn):
    data = lesson_json()
    data["items"][0] = _fails_its_claim(data["items"][0])
    q = lesson_json()["items"][0]["questions"][0]
    fixed = dict(q, answer="Each call looks the name up when it runs and finds the new object.")
    fake = FakeLLM(lesson=data, replacements=[[lesson_json()["items"][0]]],
                   critiques=[[], [{"item": 0, "question": 0, "problem": "p", "fixed": fixed}]])
    monkeypatch.setattr(lessons.llm, "ask", fake)
    lessons.create(conn, "monkey patching")
    assert not fake.critiques
    critiques = [p for p in fake.prompts if p.startswith("You check")]
    # The second critique sees the rewritten item only, and its fix lands on it.
    assert "Names point at functions" in critiques[1]
    assert "Wrapping the original" not in critiques[1]
    answers = {r["prompt"]: r["answer"] for r in conn.execute("SELECT * FROM cards")}
    assert answers[q["prompt"]] == fixed["answer"]


def _fails_its_claim(item):
    """The item states a computed result its cards never state, so the checks drop it."""
    return dict(item, computed=[{"where": 0, "result": "nowhere", "question": "q?"}])


def test_a_dropped_item_is_rewritten_for_the_piece_it_taught(monkeypatch, conn):
    data = lesson_json()
    data["items"][0] = _fails_its_claim(data["items"][0])
    fake = FakeLLM(lesson=data, replacements=[[_fails_its_claim(lesson_json()["items"][0])],
                                              [lesson_json()["items"][0]]])
    monkeypatch.setattr(lessons.llm, "ask", fake)
    lesson_id = lessons.create(conn, "monkey patching")
    assert not fake.replacements
    asks = [p for p in fake.prompts if "Write new items that teach only" in p]
    assert len(asks) == 2 and all('["a name is bound to a function"]' in p for p in asks)
    # The replacement takes the dropped item's place, first, and teaches its piece.
    titles = [r[0] for r in conn.execute("SELECT title FROM items ORDER BY idx")]
    assert titles == ["Names point at functions", "Patching module attributes",
                      "Wrapping the original"]
    assert conn.execute("SELECT i.idx FROM pieces p JOIN items i ON i.id = p.item_id"
                        " WHERE p.lesson_id = ? AND p.idx = 0", (lesson_id,)).fetchone()[0] == 0


def test_a_piece_no_item_can_teach_is_left_for_a_follow_up(monkeypatch, conn, capsys):
    data = lesson_json()
    data["items"][2] = _fails_its_claim(data["items"][2])
    fake = FakeLLM(lesson=data, replacements=[[_fails_its_claim(lesson_json()["items"][2])]
                                              for _ in range(lessons.REPLACE_TRIES)])
    monkeypatch.setattr(lessons.llm, "ask", fake)
    first = lessons.create(conn, "monkey patching")
    assert not fake.replacements  # it tried REPLACE_TRIES times, then gave up on the piece
    # The lesson ships with the pieces that passed; the stuck one waits for a follow-up.
    assert conn.execute("SELECT status FROM lessons WHERE id = ?", (first,)).fetchone()[0] \
        == "ready"
    assert [r[0] for r in conn.execute("SELECT title FROM items ORDER BY idx")] == [
        "Names point at functions", "Patching module attributes"]
    assert lessons.leftover_pieces(conn, first) == ["wrapping the saved original"]
    err = capsys.readouterr().err
    assert "['wrapping the saved original'] for a follow-up lesson" in err
    # Every drop says which item and why.
    assert "dropped item 'Wrapping the original': self-consistency: the card 0 doesn't" \
        " state its result 'nowhere'" in err
    # The follow-up teaches it.
    fake.lesson = follow_up_json(["wrapping the saved original"])
    second = lessons.create(conn, continue_from=first)
    assert lessons.leftover_pieces(conn, second) == []
    assert conn.execute("SELECT count(*) FROM pieces WHERE lesson_id = ? AND item_id IS NOT"
                        " NULL", (second,)).fetchone()[0] == 1
    # A replacement must teach the missing piece.
    with pytest.raises(ValueError):
        lessons.validate(dict(lesson_json(), items=[lesson_json()["items"][0]]), need=[2])


def test_an_item_whose_questions_all_fail_is_logged(monkeypatch, conn, capsys):
    data = lesson_json()
    data["items"][1]["pieces"] = [1, 2]  # item 2's piece is still taught when it's dropped
    for q in data["items"][2]["questions"]:
        q["idea_units"], q["type"], q["options"] = [], "free", None  # no idea units: a flaw
    monkeypatch.setattr(lessons.llm, "ask", FakeLLM(lesson=data, repairs=[
        q for q in data["items"][2]["questions"]]))
    lessons.create(conn, "t")
    err = capsys.readouterr().err
    assert "dropped item 'Wrapping the original': no question passed the checks" in err
    assert err.count("dropped question") == 2


def test_a_critique_text_fix_must_state_the_results_it_declares(monkeypatch, conn):
    """Lesson 5 of the 2026-10-18 run lost its wait() item: the critique's fixed card 0
    declared the result "the terminated child's PID" in words the fixed text didn't use,
    so the item failed its claim check though the correction was right. The critique is
    asked again instead, naming the mismatch."""
    stated = "wait() returns the terminated child's PID, and a def binds a name."
    fix = {"item": 0, "where": 0, "problem": "wait() returns the PID, not the status",
           "fixed": "wait() returns the PID of the child that ended; a def binds a name.",
           "computed": [{"question": "What does wait() return on success?",
                         "result": "the terminated child's PID"}]}
    fake = FakeLLM(critiques=[[fix], [dict(fix, fixed=stated)]],
                   solved=["the terminated child's PID"] * 2)
    monkeypatch.setattr(lessons.llm, "ask", fake)
    lesson_id = lessons.create(conn, "t")
    retry = [p for p in fake.prompts if p.startswith("You check")][1]
    assert "doesn't state its result \"the terminated child's PID\"" in retry
    assert not fake.solved
    bodies = [r[0] for r in conn.execute("SELECT body FROM steps WHERE lesson_id = ?",
                                         (lesson_id,))]
    assert stated in bodies
    assert "Names point at functions" in [r[0] for r in conn.execute("SELECT title FROM items")]


@pytest.mark.parametrize("bad", [
    {"items": []},
    dict(lesson_json(), items=lesson_json()["items"][:2]),  # piece 2 is taught by no item
    dict(lesson_json(), pieces=[]),
    {"items": lesson_json()["items"]},
    {"items": [dict(i, pieces=[]) for i in lesson_json()["items"]], "pieces": ["a"]},
    dict(lesson_json(), items=[dict(i, pieces=[3]) for i in lesson_json()["items"]]),
    dict(lesson_json(), items=[dict(i, pieces=["0"]) for i in lesson_json()["items"]]),
    {"items": [dict(i, kind="procedural", worked_example="") for i in lesson_json()["items"]]},
    {"items": [dict(i, questions=i["questions"][:1]) for i in lesson_json()["items"]]},
])
def test_validate_rejects(bad):
    with pytest.raises(ValueError):
        lessons.validate(bad)


def test_invalid_reply_is_retried_once(monkeypatch):
    replies = iter([{"urls": []}, {"items": "nope"}, lesson_json(), {"fixes": []}])
    calls = []
    monkeypatch.setattr(lessons.llm, "ask",
                        lambda p, search=False: calls.append((p, search)) or (next(replies), "m"))
    pieces, items = lessons.generate("t")
    assert len(pieces) == len(items) == 3
    assert "previous reply was invalid" in calls[2][0]
    assert [s for _, s in calls] == [True, False, False, False]  # only the search has a tool


def test_repair_once_then_drop_and_flag_ungrounded(monkeypatch, conn):
    data = lesson_json()
    q0 = data["items"][0]["questions"][0]
    q0["prompt"] = "List why rebinding changes later calls."        # repaired below
    data["items"][2]["questions"][1]["prompt"] = "List the wrapper's steps."  # never fixed
    q1 = data["items"][0]["questions"][1]
    q1["source_span"] = "a sentence the docs never say"              # kept, flagged
    repaired = dict(q0, prompt="Why do later calls see a rebound name?")
    still_bad = dict(data["items"][2]["questions"][1])
    fake = FakeLLM(lesson=data, repairs=[repaired, still_bad])
    monkeypatch.setattr(lessons.llm, "ask", fake)
    store.add_card(conn, "Unrelated", "x", "s")
    with conn:
        conn.execute("INSERT INTO concepts VALUES ('Closures', 'known', 'x'),"
                     " ('Decorators', 'learnable', 'x')")

    lesson_id = lessons.create(conn, "monkey patching")
    rows = {r["prompt"]: r for r in conn.execute("SELECT * FROM cards WHERE item_id IS NOT NULL")}
    assert "Why do later calls see a rebound name?" in rows and len(rows) == 5
    assert "List the wrapper's steps." not in rows
    assert rows[q1["prompt"]]["grounded"] == 0
    assert rows["Why do later calls see a rebound name?"]["grounded"] == 1
    assert rows[q1["prompt"]]["source_url"] == DOCS
    [dropped] = conn.execute("SELECT * FROM dropped_questions").fetchall()
    assert dropped["lesson_id"] == lesson_id
    assert "enumeration answer" in json.loads(dropped["reasons"])
    repairs = [w for p, w in zip(fake.prompts, fake.search) if p.startswith("This practice")]
    assert repairs == [False, False]  # repairs run without tools
    assert "already knows these concepts" in fake.prompts[1] and "Closures" in fake.prompts[1]
    # A learnable concept is named too, so an item on it can say so, but not as known.
    assert "learning these concepts, not known yet: Decorators." in fake.prompts[1]
    # The step order is stored on the lesson, ending with the closing block.
    steps = conn.execute("SELECT kind, final_block FROM steps WHERE lesson_id = ? ORDER BY pos",
                         (lesson_id,)).fetchall()
    assert steps[0]["kind"] == "explain" and steps[-1]["final_block"] == 1


def test_generation_drops_a_two_part_question_and_an_unasked_idea_unit(monkeypatch, conn):
    data = lesson_json()
    two = data["items"][0]["questions"][0]
    two["prompt"] = "Why do later calls see a rebound name, and what is that called?"
    unasked = data["items"][2]["questions"][1]
    unasked["idea_units"] = ["delegates to the original", "This is called wrapping."]
    fake = FakeLLM(lesson=data, repairs=[dict(two), dict(unasked)])  # repairs keep the flaws
    monkeypatch.setattr(lessons.llm, "ask", fake)
    lessons.create(conn, "monkey patching")
    prompts = {r[0] for r in conn.execute("SELECT prompt FROM cards")}
    assert two["prompt"] not in prompts and unasked["prompt"] not in prompts
    reasons = [r for (j,) in conn.execute("SELECT reasons FROM dropped_questions")
               for r in json.loads(j)]
    assert "two-part question: ask for one thing" in reasons
    assert "idea unit not asked for by the question: 'This is called wrapping.'" in reasons
    # The writer and the critique get the same rules, so most such questions never get here.
    writer = next(p for p in fake.prompts if p.startswith("You write a short lesson"))
    assert "One question asks for one thing" in writer
    assert "each one something\n  the question's wording asks for" in writer
    assert "never the answer again" in writer and "at most 4 short steps" in writer
    assert "Ask \"why\" only when the reason is a\n  mechanism" in writer
    critique = next(p for p in fake.prompts if p.startswith("You check a lesson"))
    assert "Is every idea unit something the question's wording asks for?" in critique
    assert "Does it ask for more than one thing?" in critique


def test_an_approved_card_gets_idea_units_only_for_what_it_asks(fake):
    assert lessons.approved_units("Why X?", "Because Y.", ["Y"]) == ["Y"]
    assert lessons.approved_units("Why X?", "Because Y.") == ["the core idea"]  # derived
    assert any(p.startswith("Pick the idea units") and "Question: Why X?" in p
               for p in fake.prompts)
    with pytest.raises(ValueError, match="two-part question"):
        lessons.approved_units("What is X, and why does it matter?", "Y.", ["Y"])
    with pytest.raises(ValueError, match="not asked for"):
        lessons.approved_units("Why X?", "Because Y.", ["Y", "This is called Z."])


ACCEPTED = [  # valid cards the mechanical checks flag (#81 review); the model passes them
    ("Which git command shows who last changed each line of a file and when?", "git blame",
     ["git blame"]),
    ("Which Unix tool lists each running process and how much memory it uses?", "ps (or top)",
     ["ps or top"]),
    ("If the list is empty, or is None, what does `not x` evaluate to?", "True", ["True"]),
    ("In JavaScript, what does a ?? b return when a is 0?", "0", ["0"]),
    ("When does an asyncio callback scheduled with call_soon run?",
     "On the next loop iteration.", ["it is called asynchronously, after the current step"]),
]


@pytest.mark.parametrize("prompt,answer,units", ACCEPTED)
def test_a_flagged_card_the_model_passes_is_accepted(monkeypatch, prompt, answer, units):
    from learn import checks
    asked = []

    def ask(p, search=False):
        asked.append(p)
        return {"two_part": False, "unasked": [], "reason": "one question"}, "m"
    monkeypatch.setattr(lessons.llm, "ask", ask)
    assert checks.card_flaws(prompt, units)  # the regexes nominate it ...
    assert lessons.approved_units(prompt, answer, units) == units  # ... the model decides
    assert asked and asked[0].startswith("Check one review card")


def test_a_flagged_card_is_accepted_when_the_model_is_down(monkeypatch):
    def down(p, search=False):
        raise OSError("no model")
    monkeypatch.setattr(lessons.llm, "ask", down)
    prompt, answer, units = ACCEPTED[0]
    assert lessons.approved_units(prompt, answer, units) == units


def test_units_that_cant_be_derived_leave_the_card_without_units(monkeypatch):
    """The grader's no-units path then requires only what the question asks."""
    for reply in ({"idea_units": []}, {"nope": 1}, {"idea_units": ["x"] * 9}):
        monkeypatch.setattr(lessons.llm, "ask", lambda p, r=reply: (r, "m"))
        assert lessons.approved_units("Why X?", "Because Y.") == []


@pytest.mark.parametrize("error", [FileNotFoundError("claude"),
                                   subprocess.TimeoutExpired("claude", 600)])
def test_a_model_that_is_down_never_refuses_a_card(monkeypatch, error):
    def down(p, search=False):
        raise error
    monkeypatch.setattr(lessons.llm, "ask", down)
    assert lessons.approved_units("Why X?", "Because Y.") == []
    assert lessons.approved_units("Why X?", "Because Y.", ["Y"]) == ["Y"]


REFUSED = [  # no regex catches these; the model, asked about every agent card, does
    ("Name SQLite's default journal mode and the mode Litestream requires.", "DELETE; WAL",
     ["DELETE", "WAL"], "two-part"),
    ("What does `git fetch` do; also, how is it different from `git pull`?",
     "Downloads refs and objects; pull also merges.", ["downloads", "pull merges"], "two-part"),
    ("Give the default HTTPS port plus the year TLS 1.3 was published.", "443; 2018",
     ["443", "2018"], "two-part"),
    ("What does setting FD_CLOEXEC do?", "Closes the fd on exec.",
     ["closes the fd on exec", "O_CLOEXEC was added in Linux 2.6.23"], "not asked"),
]


@pytest.mark.parametrize("prompt,answer,units,why", REFUSED)
def test_every_agent_card_gets_the_model_check(monkeypatch, prompt, answer, units, why):
    from learn import checks
    asked = []

    def model(p, search=False):
        asked.append(p)
        return {"two_part": why == "two-part",
                "unasked": [u for u in units if "2.6.23" in u], "reason": "x"}, "m"
    monkeypatch.setattr(lessons.llm, "ask", model)
    assert not checks.card_flaws(prompt, units)  # no regex hint at all
    with pytest.raises(ValueError, match=why):
        lessons.approved_units(prompt, answer, units)
    assert "Mechanical flags (hints, may be wrong or empty): none" in asked[0]


def test_critique_fixes_are_checked_like_any_question(monkeypatch, conn):
    data = lesson_json()
    q = data["items"][1]["questions"][1]
    better = dict(q, answer="Code that ran from math import sqrt before the patch.")
    flawed = dict(data["items"][2]["questions"][1], prompt="List what a wrapper does.")
    fake = FakeLLM(lesson=data, repairs=[dict(flawed, prompt="What does a wrapper end with?")],
                   fixes=[{"item": 1, "question": 1, "problem": "too vague", "fixed": better},
                          {"item": 2, "question": 1, "problem": "x", "fixed": flawed}])
    monkeypatch.setattr(lessons.llm, "ask", fake)
    lessons.create(conn, "monkey patching")
    critique = fake.prompts.index(next(p for p in fake.prompts if p.startswith("You check")))
    assert critique == 2 and not fake.search[critique]  # after writing, without tools
    assert DOCS in fake.prompts[critique] and q["prompt"] in fake.prompts[critique]
    answers = {r["prompt"]: r["answer"] for r in conn.execute("SELECT * FROM cards")}
    assert answers[q["prompt"]] == better["answer"]
    # The critique's fix had a flaw: the deterministic checks caught it and it was repaired.
    assert "List what a wrapper does." not in answers and "What does a wrapper end with?" in answers
    assert fake.prompts[critique + 1].startswith("This practice question failed")
    # Nothing is replaced silently: each original is kept with the critique's reason.
    replaced = {json.loads(r[0])["prompt"]: r[1] for r in conn.execute(
        "SELECT question, reasons FROM dropped_questions")}
    assert "replaced after critique: too vague" in replaced[q["prompt"]]


def test_critique_can_fix_cards_and_must_not_bend_questions_to_them(monkeypatch, conn):
    fake = FakeLLM(fixes=[{"item": 0, "where": 0, "problem": "imprecise", "computed": [],
                           "fixed": "A def statement binds the function's name to it."},
                          {"item": 1, "where": "worked_example", "problem": "p",
                           "fixed": "math.sqrt = lambda x: 0 makes math.sqrt(9) return 0.",
                           "computed": [{"question": "After math.sqrt = lambda x: 0, what"
                                                    " does math.sqrt(9) return?", "result": "0"}]}],
                   solved=["0", "0"])
    monkeypatch.setattr(lessons.llm, "ask", fake)
    lesson_id = lessons.create(conn, "t")
    critique = next(p for p in fake.prompts if p.startswith("You check"))
    assert "never change a correct question to agree with a wrong card" in critique
    bodies = [r[0] for r in conn.execute("SELECT body FROM steps WHERE lesson_id = ?",
                                         (lesson_id,))]
    assert "A def statement binds the function's name to it." in bodies
    assert "math.sqrt = lambda x: 0 makes math.sqrt(9) return 0." in bodies
    assert not fake.solved  # the computed value the new worked example states was solved
    for bad in ({"where": 5, "computed": []}, {"where": 0},  # it must declare its claims
                {"where": 0, "computed": [{"result": "1"}]}):
        with pytest.raises(ValueError):
            lessons.critique_check(lesson_json()["items"],
                                   {"fixes": [dict(bad, item=0, fixed="x")]})


def test_a_computed_value_the_critique_adds_to_a_card_is_solved(monkeypatch, conn):
    data = lesson_json()
    data["items"][1]["pieces"] = [0, 1]  # so item 0's piece is still taught when it's dropped
    fake = FakeLLM(lesson=data, fixes=[{"item": 0, "where": 0, "problem": "p",
                           "fixed": "sorted([3,1,2])[0] is 1, and a def binds a name.",
                           "computed": [{"question": "What is sorted([3,1,2])[0]?",
                                         "result": "1"}]}], solved=["1", "2"])
    monkeypatch.setattr(lessons.llm, "ask", fake)
    lessons.create(conn, "t")
    assert not fake.solved
    titles = [r[0] for r in conn.execute("SELECT title FROM items")]
    assert "Names point at functions" not in titles and len(titles) == 2


def test_cards_that_state_a_computed_result_are_solved_again(monkeypatch, conn):
    data = lesson_json()
    data["items"][0]["computed"] = [{"where": 1, "result": "the new object",
                                     "question": "After rebinding a name, what do lookups find?"}]
    data["items"][1]["computed"] = [{"where": "worked_example", "result": "0",
                                     "question": "After math.sqrt = lambda x: 0, what is math.sqrt(9)?"}]
    data["items"][2]["computed"] = [{"where": 0, "result": "5", "question": "What is 2 + 3?"}]
    data["items"][1]["pieces"] = [0, 1, 2]  # the dropped items' pieces are still taught
    fake = FakeLLM(lesson=data, solved=["the new object", "an old one", "0", "0"])
    monkeypatch.setattr(lessons.llm, "ask", fake)
    lessons.create(conn, "t")
    assert not fake.solved  # item 2's card never states "5", so it isn't solved
    solves = [p for p in fake.prompts if p.startswith("Work out")]
    assert data["items"][1]["computed"][0]["question"] in solves[2]
    titles = [r[0] for r in conn.execute("SELECT title FROM items")]
    assert titles == ["Patching module attributes"]
    reasons = [r[0] for r in conn.execute("SELECT reasons FROM dropped_questions")]
    assert len(reasons) == 4 and all("self-consistency" in r for r in reasons)
    for bad in ([{"where": 7, "question": "q", "result": "r"}], [{"where": 0, "result": "r"}],
                "x"):
        with pytest.raises(ValueError):
            lessons.validate(dict(data, items=[dict(i, computed=bad) for i in data["items"]]))


def test_a_failed_critique_keeps_the_items_as_written(monkeypatch, conn):
    fake = FakeLLM(fixes=[{"item": 9, "question": 0, "problem": "x", "fixed": {}}])
    monkeypatch.setattr(lessons.llm, "ask", fake)
    lessons.create(conn, "t")
    assert sum(p.startswith("You check") for p in fake.prompts) == 2  # retried once
    assert conn.execute("SELECT status FROM lessons").fetchone()[0] == "ready"
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == 6


def test_computed_answers_are_kept_only_when_independent_solves_match(monkeypatch, conn):
    data = lesson_json()
    data["items"][1]["questions"][0]["result"] = "0"
    mc = data["items"][2]["questions"][0]
    mc["result"] = "orig = math.sqrt"
    fake = FakeLLM(lesson=data, solved=["0.", " 0", "math.sqrt = orig"])
    monkeypatch.setattr(lessons.llm, "ask", fake)
    lessons.create(conn, "t")
    solves = [(p, s) for p, s in zip(fake.prompts, fake.search) if p.startswith("Work out")]
    assert len(solves) == 3 and not any(s for _, s in solves)
    assert data["items"][1]["questions"][0]["prompt"] in solves[0][0]
    assert all(o in solves[2][0] for o in mc["options"])
    prompts = {r[0] for r in conn.execute("SELECT prompt FROM cards")}
    assert data["items"][1]["questions"][0]["prompt"] in prompts and mc["prompt"] not in prompts
    [reasons] = conn.execute("SELECT reasons FROM dropped_questions").fetchone()
    assert "self-consistency" in reasons
    assert not fake.solved
    with pytest.raises(ValueError):
        lessons.validate_question(dict(mc, result=0), 2)


def test_the_answer_must_state_the_result_the_solves_reproduce(monkeypatch):
    replies = []
    monkeypatch.setattr(lessons.llm, "ask", lambda p, search=False: (
        {"result": replies.pop(0)}, "m"))
    exact = {"type": "exact", "prompt": "What does math.sqrt(9) return after the patch?",
             "answer": "3", "result": "0"}
    replies[:] = ["0", "0"]
    assert "answer" in lessons.inconsistent(exact)  # solves agree with result, not answer
    free = dict(exact, type="free", answer="It returns 0, the patched value.")
    replies[:] = [0, "0"]  # a numeric reply is the same value
    assert lessons.inconsistent(free) == "" and not replies
    for answer in ("It returns 10.", "It returns nothing."):
        replies[:] = ["0", "0"]
        assert "answer" in lessons.inconsistent(dict(free, answer=answer))


def test_solves_that_differ_only_in_wording_agree(monkeypatch, capsys):
    """The 2026-10-18 run dropped correct items over wording: hedges, a number without its
    unit, a Path repr, separators. Normalization settles these without a judge call."""
    fake = FakeLLM()
    monkeypatch.setattr(lessons.llm, "ask", fake)
    for got, result in [("12 days", "about 12 days"), ("20", "about 20 days"),
                        ("20 days", "about 20 days"), ("~20 days", "roughly 20 days"),
                        ("PosixPath('/abc/.ssh')", 'Path("/abc/.ssh")'),
                        ("is_private: False, is_global: False",
                         "is_private False and is_global False")]:
        fake.solved[:] = [got, got]
        assert lessons._solved_again("q", result) == "", (got, result)
    assert not any(p.startswith("Do these") for p in fake.prompts)
    for got, result in [("12 days", "20 days"), ("20 hours", "20 days"), ("20", "2"),
                        ("PosixPath('/abc')", 'Path("/abc/.ssh")'),
                        ("is_private: True, is_global: False",
                         "is_private False and is_global False")]:
        fake.solved[:] = [got, got]
        assert "solved again as" in lessons._solved_again("q", result), (got, result)
    # A different number is a real disagreement, settled without asking the judge.
    assert sum(p.startswith("Do these") for p in fake.prompts) == 2
    assert "judged" in capsys.readouterr().err


def test_a_judge_decides_what_normalization_cannot(monkeypatch, capsys):
    long = ("The difficulty-3 card gets the longer interval. In FSRS, the stability gain"
            " on a successful review scales with (11 - D).")
    fake = FakeLLM(solved=[long, long], judged=[True, True])
    monkeypatch.setattr(lessons.llm, "ask", fake)
    assert lessons._solved_again("Which card ends up longer?", "the difficulty-3 card") == ""
    judges = [(p, s) for p, s in zip(fake.prompts, fake.search) if p.startswith("Do these")]
    assert len(judges) == 2 and not any(s for _, s in judges)
    assert "Which card ends up longer?" in judges[0][0] and long in judges[0][0]
    assert "judged same" in capsys.readouterr().err
    fake.solved[:], fake.judged[:] = ["the difficulty-9 card"], [False]
    assert "solved again as" in lessons._solved_again("q", "the difficulty-3 card")
    assert "judged different" in capsys.readouterr().err
    # A failed or malformed verdict counts as a disagreement.
    for bad in ("yes", None):
        fake.solved[:], fake.judged[:] = [long], [bad]
        assert "solved again as" in lessons._solved_again("q", "the difficulty-3 card")
    fake.solved[:] = [long]
    real = fake.reply
    def timeout(prompt, search):
        if prompt.startswith("Do these"):
            raise subprocess.TimeoutExpired("claude", 1)
        return real(prompt, search)
    fake.reply = timeout
    assert "solved again as" in lessons._solved_again("q", "the difficulty-3 card")
    assert "judge failed" in capsys.readouterr().err


def test_a_text_states_its_result_in_other_words(monkeypatch):
    item = {"cards": ["Stability is about 20 days here.",
                      "is_private and is_global both return False for it."],
            "computed": [{"where": 0, "question": "Due in?", "result": "roughly 20 days"}]}
    fake = FakeLLM(solved=["20 days", "20"])
    monkeypatch.setattr(lessons.llm, "ask", fake)
    assert lessons.claims_inconsistent(item) == ""
    assert lessons._states('getssh() returns PosixPath("/abc/.ssh")', "Path('/abc/.ssh')")
    assert not lessons._states("Stability is about 12 days.", "20 days")
    # 'both False': only a judge can tell the card states it.
    item["computed"] = [{"where": 1, "question": "What do both return?", "result": "both False"}]
    fake.solved[:], fake.judged[:] = ["both False", "both False"], [True]
    assert lessons.claims_inconsistent(item) == ""
    fake.solved[:], fake.judged[:] = ["both False", "both False"], [False]
    assert "doesn't state its result 'both False'" in lessons.claims_inconsistent(item)
    # A numeric result the text doesn't contain is missing, without a judge call.
    item["computed"] = [{"where": 0, "question": "Due in?", "result": "12 days"}]
    fake.prompts.clear()
    assert "doesn't state" in lessons.claims_inconsistent(item)
    assert not fake.prompts


def test_rewrites_keep_the_result_so_they_are_still_solved(monkeypatch, conn):
    data = lesson_json()
    q = data["items"][1]["questions"][0]
    q["result"] = "0"
    q["prompt"] = "List what math.sqrt(9) returns after math.sqrt = lambda x: 0."  # flawed
    repaired = {k: v for k, v in q.items() if k != "result"}
    repaired["prompt"] = "After math.sqrt = lambda x: 0, what does math.sqrt(9) return?"
    fixed = {k: v for k, v in data["items"][2]["questions"][0].items()}
    data["items"][2]["questions"][0]["result"] = "orig = math.sqrt"
    fake = FakeLLM(lesson=data, repairs=[repaired], solved=["1", "orig = math.sqrt", "x"],
                   fixes=[{"item": 2, "question": 0, "problem": "p", "fixed": fixed}])
    monkeypatch.setattr(lessons.llm, "ask", fake)
    lessons.create(conn, "t")
    assert not fake.solved  # both rewritten questions were still solved
    prompts = {r[0] for r in conn.execute("SELECT prompt FROM cards")}
    assert repaired["prompt"] not in prompts and fixed["prompt"] not in prompts


def test_grounded_needs_span_in_context_or_cited_page():
    q = {"source_span": "Rebinding  the name", "source_url": DOCS}
    pages = {DOCS: "... rebinding the name makes ..."}
    assert lessons.grounded(q, "", pages)
    assert lessons.grounded(dict(q, source_url=""), "rebinding the name, he said", {})
    assert not lessons.grounded(q, "", {})  # cited but never fetched by the app
    assert not lessons.grounded(dict(q, source_url="https://example.com/x"), "", pages)
    assert not lessons.grounded(dict(q, source_span=""), "", pages)


def test_null_optional_fields_take_their_defaults():
    data = lesson_json()
    data["items"][0]["concept"] = None
    data["items"][0]["questions"][0] |= {"result": None, "pre": None, "source_span": None,
                                         "explanation": None, "guess": None}
    item = lessons.validate(data)["items"][0]
    assert item["concept"] == "" and (item["questions"][0]["result"],
                                      item["questions"][0]["pre"]) == ("", False)
    assert item["questions"][0]["guess"] is None and item["questions"][1]["guess"] is None
    assert item["questions"][0]["source_span"] == item["questions"][0]["explanation"] == ""


def test_question_field_types_are_validated():
    q = dict(lesson_json()["items"][0]["questions"][0], explanation=["Lookup is", "dynamic."])
    lessons.validate_question(q, 2)
    assert q["explanation"] == "Lookup is\ndynamic."  # seen live: a list where text belongs
    for bad in ({"idea_units": "one idea"}, {"idea_units": [1]}, {"explanation": 3},
                {"type": "mc", "options": ["a", 2, "c"]}):
        with pytest.raises(ValueError):
            lessons.validate_question(dict(lesson_json()["items"][0]["questions"][0], **bad), 2)
    data = lesson_json()
    data["items"][1]["worked_example"] = ["import math", "math.sqrt = f"]
    assert lessons.validate(data)["items"][1]["worked_example"] == "import math\nmath.sqrt = f"
    data["items"][1]["synthesis"] = {"x": 1}
    with pytest.raises(ValueError):
        lessons.validate(data)


class FakeNet:
    """DNS answers and HTTP responses by host; records every connection's target."""

    def __init__(self, monkeypatch, dns, responses):
        import socket
        self.dns, self.responses, self.lookups, self.connects = dns, responses, [], []

        def getaddrinfo(host, port, *a, **k):
            self.lookups.append(host)
            answer = self.dns[host]
            addr = answer.pop(0) if isinstance(answer, list) else answer
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (addr, port))]

        def connect(conn):  # replaces the pinned connections' connect()
            self.connects.append((conn.host, conn.ip, conn.port))
            conn.sock = FakeSock(self.responses[conn.host])

        monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
        monkeypatch.setattr(lessons._PinnedHTTP, "connect", connect)
        monkeypatch.setattr(lessons._PinnedHTTPS, "connect", connect)


class FakeSock:
    def __init__(self, raw):
        import io
        self.raw, self.sent = io.BytesIO(raw), b""

    def sendall(self, data):
        self.sent += data

    def makefile(self, mode):
        return self.raw

    def close(self):
        pass


def response(body=b"<p>Rebinding &amp; lookups</p>", ctype="text/html", status="200 OK",
             extra=""):
    return (f"HTTP/1.1 {status}\r\nContent-Type: {ctype}\r\nContent-Length: {len(body)}\r\n"
            f"{extra}\r\n").encode() + body


@pytest.mark.parametrize("url, addr", [
    ("file:///etc/passwd", None), ("ftp://docs.python.org/x", None),
    ("http://localhost/x", "127.0.0.1"), ("http://intranet/x", "10.0.0.5"),
    ("http://metadata/x", "169.254.169.254"), ("http://mini/x", "100.100.12.3"),
    ("http://v6/x", "::1"), ("http://rebind.example/x", "192.168.1.9"),
])
def test_fetch_refuses_non_public_targets(monkeypatch, url, addr):
    host = url.split("/")[2]
    net = FakeNet(monkeypatch, {host: addr}, {host: response()})
    assert REAL_FETCH(url) == "" and net.connects == []


def test_fetch_connects_to_the_address_it_checked(monkeypatch):
    # DNS rebinding: a public answer for the check, then a private one. Resolve once, pin.
    net = FakeNet(monkeypatch, {"docs.python.org": ["151.101.0.223", "127.0.0.1"]},
                  {"docs.python.org": response(b"<script>x()</script><p>Rebinding &amp; lookups</p>")})
    monkeypatch.setenv("HTTPS_PROXY", "http://10.0.0.1:3128")  # proxies are never used
    assert " ".join(REAL_FETCH("https://docs.python.org/x").split()) == "Rebinding & lookups"
    assert net.connects == [("docs.python.org", "151.101.0.223", 443)]
    assert net.lookups == ["docs.python.org"]


def test_fetch_pins_and_checks_every_redirect_hop(monkeypatch):
    net = FakeNet(monkeypatch, {"a.example": "151.101.0.1", "b.example": "151.101.0.2",
                                "inside": "10.0.0.1"},
                  {"a.example": response(b"", status="302 Found",
                                         extra="Location: http://b.example/page\r\n"),
                   "b.example": response(b"plain words", ctype="text/plain")})
    assert REAL_FETCH("https://a.example/") == "plain words"
    assert net.connects == [("a.example", "151.101.0.1", 443), ("b.example", "151.101.0.2", 80)]
    net.responses["a.example"] = response(b"", status="301 Moved",
                                          extra="Location: http://inside/x\r\n")
    net.connects.clear()
    assert REAL_FETCH("https://a.example/") == ""
    assert net.connects == [("a.example", "151.101.0.1", 443)]  # never reached "inside"


def test_fetch_takes_only_text_and_caps_its_size(monkeypatch):
    big = b"word " * (lessons.MAX_PAGE_BYTES // 5 + 1000)
    net = FakeNet(monkeypatch, {"x.example": "151.101.0.9"},
                  {"x.example": response(b"%PDF-1.7", ctype="application/pdf")})
    assert REAL_FETCH("https://x.example/") == ""
    net.responses["x.example"] = response(big, ctype="text/plain; charset=utf-8")
    assert len(REAL_FETCH("https://x.example/")) <= lessons.MAX_PAGE_BYTES



def test_generation_searches_then_the_app_fetches_then_writes_without_tools(monkeypatch, conn):
    fake = FakeLLM()
    monkeypatch.setattr(lessons.llm, "ask", fake)
    fetched = []
    monkeypatch.setattr(lessons, "fetch_text", lambda url: fetched.append(url) or PAGES.get(url, ""))
    lessons.create(conn, "monkey patching")
    search, write = fake.prompts[0], fake.prompts[1]
    assert fake.search[:2] == [True, False] and not any(fake.search[2:])
    assert search.startswith("Find the primary sources") and "monkey patching" in search
    assert fetched[0] == DOCS
    # The page text the app fetched is what the no-tools call writes from.
    assert "Rebinding the name makes later lookups find the new object." in write
    assert DOCS in write
    assert conn.execute("SELECT count(*) FROM cards WHERE grounded = 1").fetchone()[0] == 6


def test_no_fetchable_source_still_builds_an_ungrounded_lesson(monkeypatch, conn):
    fake = FakeLLM(urls=["file:///etc/passwd"])
    monkeypatch.setattr(lessons.llm, "ask", fake)
    lessons.create(conn, "t")
    assert "No source page could be fetched" in fake.prompts[1]
    assert conn.execute("SELECT count(*) FROM cards WHERE grounded = 1").fetchone()[0] == 0


@pytest.mark.parametrize("error", [subprocess.TimeoutExpired("claude", 600),
                                   subprocess.CalledProcessError(1, "claude")])
def test_a_failed_repair_call_drops_only_that_question(monkeypatch, conn, error):
    data = lesson_json()
    data["items"][2]["questions"][1]["prompt"] = "List the wrapper's steps."
    fake = FakeLLM(lesson=data)

    def ask(prompt, search=False):
        if prompt.startswith("This practice question failed"):
            raise error
        return fake(prompt, search)
    monkeypatch.setattr(lessons.llm, "ask", ask)
    lessons.create(conn, "t")
    assert conn.execute("SELECT status FROM lessons").fetchone()[0] == "ready"
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == 5
    [reasons] = conn.execute("SELECT reasons FROM dropped_questions").fetchone()
    assert "repair failed" in reasons


def test_a_lesson_marked_failed_while_generating_stays_failed(monkeypatch, conn):
    fake = FakeLLM()

    def ask(prompt, search=False):
        if prompt.startswith("You check a lesson"):  # recovery gave up on it meanwhile
            lessons.fail_unfinished(conn)
        return fake(prompt, search)
    monkeypatch.setattr(lessons.llm, "ask", ask)
    lesson_id = lessons.create(conn, "t")
    assert conn.execute("SELECT status FROM lessons WHERE id = ?",
                        (lesson_id,)).fetchone()[0] == "failed"
    for table in ("steps", "items", "cards"):  # nothing of it is served or blocks a later one
        assert conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0


def test_a_solve_outage_fails_the_lesson_after_one_retry(monkeypatch, conn):
    data = lesson_json()
    data["items"][1]["computed"] = [{"where": "worked_example", "result": "0",
                                     "question": "After math.sqrt = lambda x: 0, what is math.sqrt(9)?"}]
    fake = FakeLLM(lesson=data, solved=["0", "0"])
    outages = []

    def ask(prompt, search=False):
        if prompt.startswith("Work out") and len(outages) < limit:
            outages.append(prompt)
            raise subprocess.TimeoutExpired("claude", 600)
        return fake(prompt, search)
    monkeypatch.setattr(lessons.llm, "ask", ask)
    limit = 1  # a single timeout is retried, and the item survives
    lessons.create(conn, "t")
    assert conn.execute("SELECT count(*) FROM items").fetchone()[0] == 3 and not fake.solved
    limit = 3  # an outage is not a disagreement: the lesson fails rather than lose items
    outages.clear()
    with conn:  # so the same questions aren't near-duplicates of the first lesson's
        conn.execute("DELETE FROM steps")
        conn.execute("DELETE FROM cards")
    with pytest.raises(subprocess.TimeoutExpired):
        lessons.create(conn, "t2")
    assert conn.execute("SELECT status FROM lessons WHERE target = 't2'").fetchone()[0] == "failed"


def test_a_lesson_with_no_item_left_fails(monkeypatch, conn, capsys):
    data = lesson_json()
    for item in data["items"]:
        item["computed"] = [{"where": 0, "result": "nowhere", "question": "q?"}]
    monkeypatch.setattr(lessons.llm, "ask", FakeLLM(lesson=data, replacements=[
        [_fails_its_claim(i) for i in lesson_json()["items"]]
        for _ in range(lessons.REPLACE_TRIES)]))
    with pytest.raises(ValueError):
        lessons.create(conn, "t")
    row = conn.execute("SELECT status, error FROM lessons").fetchone()
    assert row["status"] == "failed" and "no item" in row["error"]
    # The drops are logged as they happen, so a failed lesson's are in the log too.
    assert capsys.readouterr().err.count("dropped item") == 3 * (1 + lessons.REPLACE_TRIES)


def test_continuing_twice_never_rebuilds_the_follow_up(conn, fake):
    """`learn lesson --continue X` run again (or after the phone's Continue) returns the
    follow-up already written and leaves its cards alone."""
    from conftest import follow_up_json, oversized_lesson_json
    fake.lesson = oversized_lesson_json()
    first = lessons.create(conn, "everything about Python")
    fake.lesson = follow_up_json(["piece 6", "piece 7"])
    follow = lessons.create(conn, continue_from=first)

    def rows():
        return conn.execute(
            "SELECT (SELECT count(*) FROM items WHERE lesson_id = ?), (SELECT count(*) FROM"
            " cards c JOIN items i ON i.id = c.item_id WHERE i.lesson_id = ?)",
            (follow, follow)).fetchone()
    before = tuple(rows())
    prompts = len(fake.prompts)
    assert lessons.create(conn, continue_from=first) == follow
    assert tuple(rows()) == before and len(fake.prompts) == prompts  # nothing generated
    assert not conn.execute("SELECT 1 FROM steps WHERE card_id IS NOT NULL AND card_id NOT IN"
                            " (SELECT id FROM cards)").fetchone()


def test_a_discarded_build_deletes_only_what_it_inserted(conn, fake):
    from conftest import follow_up_json
    lesson_id = lessons.create(conn, "monkey patching")
    cards = conn.execute("SELECT count(*) FROM cards").fetchone()[0]
    fake.lesson = follow_up_json(["x", "y"])
    lessons.build(conn, lesson_id)  # not 'generating' any more: this build is discarded
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == cards
    assert not conn.execute("SELECT 1 FROM steps WHERE card_id IS NOT NULL AND card_id NOT IN"
                            " (SELECT id FROM cards)").fetchone()


def test_one_follow_up_even_when_two_ask_at_once(conn, fake):
    import threading

    from conftest import oversized_lesson_json
    fake.lesson = oversized_lesson_json()
    first = lessons.create(conn, "everything about Python")
    path = store.db_path_of(conn)
    got, gate = [], threading.Barrier(4)

    def ask():
        c = store.connect(path)
        gate.wait()
        got.append(lessons.begin(c, continue_from=first))
    threads = [threading.Thread(target=ask) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(set(got)) == 1
    assert conn.execute("SELECT count(*) FROM follow_ups").fetchone()[0] == 1


def test_a_request_token_returns_the_lesson_it_began(conn):
    a = lessons.begin_once(conn, "t", token="abc")
    assert a[1] is True
    assert lessons.begin_once(conn, "t", token="abc") == (a[0], False)
    assert lessons.begin_once(conn, "t", token="other")[1] is True


def test_continuing_replaces_an_abandoned_follow_up(conn, fake, monkeypatch):
    """`learn lesson --continue X` after a Ctrl-C'd run: the stuck follow-up is failed
    and written again instead of waited for."""
    from datetime import timedelta

    from conftest import follow_up_json, oversized_lesson_json
    fake.lesson = oversized_lesson_json()
    first = lessons.create(conn, "everything about Python")
    stale = lessons.begin(conn, continue_from=first)  # left 'generating'
    monkeypatch.setattr(lessons, "GENERATION_LIMIT", timedelta(0))
    fake.lesson = follow_up_json(["piece 6", "piece 7"])
    follow = lessons.create(conn, continue_from=first)
    assert follow != stale
    assert conn.execute("SELECT status FROM lessons WHERE id = ?", (stale,)).fetchone()[0] == "failed"


def test_continuing_waits_for_a_follow_up_still_being_written(conn, fake, monkeypatch):
    from datetime import timedelta

    from conftest import oversized_lesson_json
    fake.lesson = oversized_lesson_json()
    first = lessons.create(conn, "everything about Python")
    other = lessons.begin(conn, continue_from=first)  # another process is writing it
    naps = []

    def nap(seconds):  # the other process finishes, then fails, while this one waits
        naps.append(seconds)
        status = "ready" if len(naps) == 1 else "failed"
        conn.execute("UPDATE lessons SET status = ?, error = 'boom' WHERE id = ?", (status, other))
        conn.commit()
    monkeypatch.setattr(lessons.time, "sleep", nap)
    assert lessons.create(conn, continue_from=first) == other and naps
    conn.execute("UPDATE lessons SET status = 'generating' WHERE id = ?", (other,))
    conn.commit()
    with pytest.raises(RuntimeError, match="boom"):  # it ended failed: say so
        lessons.create(conn, continue_from=first)
    # Never finishes: once it is older than GENERATION_LIMIT it counts as abandoned.
    conn.execute("UPDATE lessons SET status = 'generating', created_at = ? WHERE id = ?",
                 ((store.now() - timedelta(minutes=50)).isoformat(), other))
    conn.commit()
    monkeypatch.setattr(lessons.time, "sleep", lambda s: monkeypatch.setattr(
        lessons, "GENERATION_LIMIT", timedelta(minutes=30)))
    with pytest.raises(RuntimeError, match="abandoned|interrupted|failed"):
        lessons.create(conn, continue_from=first)


def test_a_tilde_is_a_hedge_only_before_a_number():
    assert lessons._value("~12 days") == lessons._value("12 days")
    assert lessons._value("~/.ssh") != lessons._value("/.ssh")


def with_item(data, n=0, **fields):
    data["items"][n] |= fields
    return data


def test_each_item_needs_a_running_example_and_a_glossary():
    item = lessons.validate(lesson_json())["items"][2]
    # Optional fields are filled in.
    assert item["example"] == {"setup": "A test wraps math.sqrt to count its calls.",
                               "code": "", "values": []}
    assert item["glossary"] == [{"key": "wrapper", "term": "Wrapper", "aliases": [],
                                 "definition": "A function that adds behavior around another.",
                                 "example": ""}]
    entry = {"key": "k", "term": "T", "definition": "One. Two. Three."}
    for bad in ({"example": None}, {"example": "x = 1"}, {"example": {"setup": " "}},
                {"example": {"setup": "s", "code": 1}},
                {"example": {"setup": "s", "values": ["x = 1"]}},
                {"example": {"setup": "s", "values": [{"expr": "x", "value": ""}]}},
                {"glossary": None}, {"glossary": {"k": "v"}}, {"glossary": ["term"]},
                {"glossary": [{"key": "k", "term": "T"}]},
                {"glossary": [entry | {"aliases": "Ts"}]},
                {"glossary": [entry | {"example": ["x"]}]},
                {"glossary": [entry | {"definition": "One. Two. Three. Four."}]},
                {"glossary": [entry, entry | {"term": "U"}]}):
        with pytest.raises(ValueError):
            lessons.validate(with_item(lesson_json(), **bad))
    # Three sentences pass, and a dot inside code or an abbreviation doesn't end one.
    long = "Read `x.shape` first. It is a tuple, e.g. (2, 3). See also numpy.ndarray."
    lessons.validate(with_item(lesson_json(), glossary=[entry | {"definition": long}]))


def test_a_glossary_link_to_no_entry_keeps_only_its_words():
    links = [{"key": "view", "term": "View", "definition": "Shares a [[buffer]] with its [[base|"
              "owner]]; see [[copy]].", "example": "A [[base|base array]] owns it."},
             {"key": "base", "term": ".base", "definition": "The array a [[view]] reads."}]
    item = lessons.validate(with_item(lesson_json(), glossary=links))["items"][0]
    assert [(e["definition"], e["example"]) for e in item["glossary"]] == [
        ("Shares a buffer with its [[base|owner]]; see copy.", "A [[base|base array]] owns it."),
        ("The array a [[view]] reads.", "")]


def test_a_reply_without_examples_is_asked_again(monkeypatch, conn):
    fake = FakeLLM()
    bad = lesson_json()
    del bad["items"][1]["example"]
    replies = [bad]

    def ask(prompt, search=False):  # the first lesson reply lacks an example, then fixed
        if prompt.startswith("You write a short lesson") and replies:
            fake.prompts.append(prompt)
            return replies.pop(), "fake-model"
        return fake(prompt, search)
    monkeypatch.setattr(lessons.llm, "ask", ask)
    lesson_id = lessons.create(conn, "t")
    asked = [p for p in fake.prompts if p.startswith("You write a short lesson")]
    assert len(asked) == 2 and "item needs an example with a setup card" in asked[1]
    stored = [json.loads(r[0]) for r in conn.execute(
        "SELECT example FROM items WHERE lesson_id = ? ORDER BY idx", (lesson_id,))]
    assert stored[1] == {"setup": "A test patches math.sqrt.",
                         "code": "import math\nmath.sqrt = lambda x: 0", "values": []}


NUMPY = {"setup": "a is a column of 3 values and b a row of 3.",
         "code": "a = np.array([[0], [10], [20]])\nb = np.array([1, 2, 3])",
         "values": [{"expr": "(a + b).shape", "value": "(3, 3)"},
                    {"expr": "(a + b)[1, 2]", "value": "13"}]}


def test_example_values_are_kept_only_when_independent_solves_match(monkeypatch, conn):
    data = with_item(lesson_json(), 0, example=NUMPY)
    data = with_item(data, 2, example=NUMPY | {"code": "", "setup": "a + b, with a = 2, b = 3.",
                                               "values": [{"expr": "a + b", "value": "6"}]})
    fake = FakeLLM(lesson=data, solved=["(a + b).shape = (3, 3); (a + b)[1, 2] = 13",
                                        "(a + b).shape = (3, 3); (a + b)[1, 2] = 13",
                                        "a + b = 5"])
    monkeypatch.setattr(lessons.llm, "ask", fake)
    lesson_id = lessons.create(conn, "t")
    assert not fake.solved  # item 2's first solve disagreed, so it wasn't solved again
    solves = [(p, s) for p, s in zip(fake.prompts, fake.search) if p.startswith("Work out")]
    assert not any(s for _, s in solves)  # no tools
    # Solved from the code alone, never told the values; without code, from the setup card.
    assert NUMPY["code"] in solves[0][0] and "(a + b)[1, 2]" in solves[0][0]
    assert "(3, 3)" not in solves[0][0] and "13" not in solves[0][0]
    assert "a + b, with a = 2, b = 3." in solves[2][0]
    examples = [r[0] for r in conn.execute(
        "SELECT example FROM items WHERE lesson_id = ? ORDER BY idx", (lesson_id,))]
    assert json.loads(examples[0]) == NUMPY
    assert examples[2] is None  # its value didn't hold: not stored, the item still is
    assert conn.execute("SELECT count(*) FROM items").fetchone()[0] == 3


def test_an_example_whose_value_the_judge_rejects_is_dropped(monkeypatch, conn):
    data = with_item(lesson_json(), 0, example=NUMPY)
    fake = FakeLLM(lesson=data, solved=["shape (3, 3), and 13", "(3, 3) and 12"],
                   judged=[True, False])  # same in other words, then a different value
    monkeypatch.setattr(lessons.llm, "ask", fake)
    lessons.create(conn, "t")
    assert sum(p.startswith("Do these state the same value") for p in fake.prompts) == 2
    assert conn.execute("SELECT example FROM items WHERE idx = 0").fetchone()[0] is None
