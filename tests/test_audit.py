import json
import re
from datetime import timedelta

import pytest
from fsrs import Rating

from learn import audit, cli, llm, session, store


def fake_auditor(failing=(), personal=(), cold_misses=(), pairs=()):
    """The rubric fails the `failing` ids on criterion 3; the cold answerer misses
    `cold_misses`; the deck pass reports `pairs`."""
    prompts = []

    def ask(prompt, search=False):
        prompts.append(prompt)
        ids = [int(i) for i in re.findall(r'"id": (\d+)', prompt)]
        if prompt.startswith("You review a whole deck"):
            return {"pairs": list(pairs)}, "m"
        if prompt.startswith("You audit"):
            return {"cards": [{"id": i, "failed": [3] if i in failing else [],
                               "reason": "two answers fit" if i in failing else "",
                               "fix": "ask which one" if i in failing else "",
                               "personal": i in personal} for i in ids]}, "m"
        if prompt.startswith("Answer each question"):
            return {"answers": [{"id": i, "answer": f"cold {i}"} for i in ids]}, "m"
        if prompt.startswith("For each card"):
            return {"cards": [{"id": i, "match": i not in cold_misses} for i in ids]}, "m"
        raise AssertionError(prompt[:40])
    return ask, prompts


def cards(conn):
    a = store.add_card(conn, "Why does X happen?", "Because Y.", "s", idea_units=["Y"])
    b = store.add_card(conn, "Which kind, and why?", "Z.", "s")
    c = store.add_card(conn, "What does my laptop run?", "macOS.", "s")
    return a, b, c


def test_audit_reports_rubric_and_check_failures_and_flags_cold_misses(conn, monkeypatch):
    a, b, c = cards(conn)
    ask, prompts = fake_auditor(failing={a}, personal={c}, cold_misses={b, c})
    monkeypatch.setattr(llm, "ask", ask)
    rows = {r["id"]: r for r in audit.audit(conn)}
    assert rows[a]["failed"] == [3] and rows[a]["fix"] == "ask which one"
    # A mechanical hint is shown and handed to the rubric, which passed the card here.
    assert rows[b]["failed"] == [] and rows[b]["hints"] == ["two-part question: ask for one"
                                                             " thing"]
    assert '"hints": [' in next(p for p in prompts if p.startswith("You audit"))
    # A cold miss is a flag, not a failure; on a personal-fact card it is ignored.
    assert rows[b]["cold"] == "miss" and rows[c]["cold"] == "personal" and not rows[c]["failed"]
    rubric = next(p for p in prompts if p.startswith("You audit"))
    for n in range(1, 8):  # 8 and 9 come from the deck pass and the deterministic checks
        assert f"{n}. " in rubric, audit.CRITERIA[n]
    # The cold answerer sees only the questions: no reference, no lesson.
    cold = next(p for p in prompts if p.startswith("Answer each question"))
    assert "Why does X happen?" in cold and "Because Y." not in cold
    out = audit.table(audit.audit(conn))
    assert f"| {a} | 3 one clear answer | hit | two answers fit | ask which one |" in out
    assert f"- {b}: two-part question: ask for one thing" in out
    assert "3 cards audited: 1 failed, 1 cold misses flagged for review." in out


def test_audit_cards_command_exits_nonzero_on_failures_and_saves_json(conn, monkeypatch,
                                                                     tmp_path, capsys):
    a, b, c = cards(conn)
    monkeypatch.setattr(llm, "ask", fake_auditor(failing={b})[0])
    with pytest.raises(SystemExit) as e:
        cli.main(["audit-cards", "--no-cold", "--json", str(tmp_path / "a.json")])
    assert e.value.code == 1
    saved = json.loads((tmp_path / "a.json").read_text())
    assert [r["id"] for r in saved if r["failed"]] == [b] and saved[0]["cold"] is None
    with pytest.raises(SystemExit) as e:
        cli.main(["audit-cards", "--no-cold", "--ids", f"{a},{c}"])
    assert e.value.code == 0
    assert "2 cards audited: 0 failed" in capsys.readouterr().out


def test_an_audit_batch_missing_a_card_is_retried_then_raises(conn, monkeypatch):
    cards(conn)
    calls = []

    def ask(prompt, search=False):
        calls.append(prompt)
        return {"cards": [], "pairs": []}, "m"
    monkeypatch.setattr(llm, "ask", ask)
    with pytest.raises(ValueError, match="no entry for"):
        audit.audit(conn, cold=False)
    assert sum(p.startswith("You audit") for p in calls) == 2


def plan_for(conn):
    a = store.add_card(conn, "Which rating fits, and how does it differ from Easy?",
                       "Good. Easy is effortless.", "s", idea_units=["Good", "Easy: effortless"])
    store.record_review(conn, a, Rating.Good, "Good")
    b = store.add_card(conn, "Why can't cd be external?", "A child's cwd dies with it; that"
                       " is why cd is a builtin.", "s", idea_units=["child's cwd", "builtin"])
    store.record_review(conn, b, Rating.Good, "x")
    d = store.add_card(conn, "Pick one step and explain it.", "Any.", "s")
    store.record_review(conn, d, Rating.Again, "?")
    return a, b, d, {"repairs": [
        {"id": a, "was": "Which rating fits, and how does it differ from Easy?", "action": "split",
         "why": "two asks", "set": {"prompt": "Recall after a brief pause: which rating fits?",
                                    "answer": "Good.", "idea_units": ["Good"]},
         "add": [{"prompt": "When does Easy fit?", "answer": "Effortless recall.",
                  "idea_units": ["effortless"]}]},
        {"id": b, "was": "Why can't cd be external?", "action": "edit", "why": "unasked unit",
         "set": {"answer": "It would change only the child's cwd, which dies with it.",
                 "idea_units": ["only the child's cwd changes"]}},
        {"id": d, "was": "Pick one step and explain it.", "action": "delete", "why": "open"}]}


def test_a_repair_plan_keeps_edited_cards_state_and_starts_split_cards_fresh(conn):
    a, b, d, plan = plan_for(conn)
    before = {i: store.get_card(conn, i)["fsrs_card"] for i in (a, b)}
    assert audit.problems(conn, plan) == []
    assert audit.apply(conn, plan) == {"edited": 2, "added": 1, "deleted": 1}
    for i in (a, b):  # a changed question still keeps its schedule
        assert store.get_card(conn, i)["fsrs_card"] == before[i]
    assert store.get_card(conn, a)["prompt"] == "Recall after a brief pause: which rating fits?"
    assert json.loads(store.get_card(conn, b)["idea_units"]) == ["only the child's cwd changes"]
    new = conn.execute("SELECT * FROM cards WHERE prompt = 'When does Easy fit?'").fetchone()
    assert new["source"] == "s" and json.loads(new["fsrs_card"])["stability"] is None
    assert new["due"] <= store.now().isoformat()
    assert store.get_card(conn, d) is None
    assert conn.execute("SELECT count(*) FROM review_logs WHERE card_id = ?",
                        (d,)).fetchone()[0] == 0
    # Applied, the plan no longer matches the cards: running it again is refused.
    assert any("no longer" in p or "no such card" in p for p in audit.problems(conn, plan))


def test_a_plan_is_refused_when_a_card_changed_or_a_fix_is_still_flawed(conn):
    _, b, _, plan = plan_for(conn)
    plan["repairs"][1]["was"] = "something else"
    plan["repairs"][0]["add"][0]["prompt"] = "When does Easy fit, and why?"
    plan["repairs"][2]["action"] = "retire"
    bad = audit.problems(conn, plan)
    assert f"card {b}: its prompt is no longer 'something else'" in bad
    assert not any("two-part" in p for p in bad)  # a mechanical hint never refuses a plan
    assert any("action must be one of" in p for p in bad)


def test_a_plan_may_not_leave_a_lesson_item_without_cards(conn):
    with conn:
        lid = conn.execute("INSERT INTO lessons (target, context, created_at, status)"
                           " VALUES ('t', '', 'x', 'ready')").lastrowid
        item = conn.execute("INSERT INTO items (lesson_id, idx, title, kind)"
                            " VALUES (?, 7, 'What a monkey patch actually replaces', 'fact')",
                            (lid,)).lastrowid
    a = store.add_card(conn, "Q1?", "A.", "lesson", item_id=item)
    b = store.add_card(conn, "Q2?", "B.", "lesson", item_id=item)
    plan = {"repairs": [{"id": a, "was": "Q1?", "action": "delete"}]}
    assert audit.problems(conn, plan) == []
    plan["repairs"].append({"id": b, "was": "Q2?", "action": "delete"})
    assert audit.problems(conn, plan) == [f"lesson item {item} would have no cards left"]


def test_every_malformed_repair_is_named(conn):
    a, b, _, plan = plan_for(conn)
    mc = store.add_card(conn, "Which?", "x", "s", kind="mc", options=["x", "y", "z"])
    plan["repairs"] += [
        {"id": a, "was": plan["repairs"][0]["was"], "action": "edit", "set": {}},
        {"id": 999, "was": "?", "action": "delete"},
        {"id": mc, "was": "Which?", "action": "split", "set": {"answer": "w", "due": "x"},
         "add": [{"prompt": "Q?"}, {"prompt": "R?", "answer": "r", "stage": 1}]}]
    plan["repairs"][1]["action"] = "split"
    bad = audit.problems(conn, plan)
    for want in (f"card {a}: more than one repair", "card 999: no such card",
                 f"card {mc}: can't set ['due']", f"card {b}: a split adds at least one card",
                 f"card {mc}: every card needs a prompt and an answer",
                 f"card {mc}: 'Which?': its answer is not one of its options",
                 f"card {mc}: a new card can't set ['stage']"):
        assert want in bad, want


def test_the_auditor_sees_a_cards_options_and_explanation(conn, monkeypatch):
    store.add_card(conn, "Which?", "x", "s", kind="mc", options=["x", "y", "z"],
                   explanation="Because x.")
    ask, prompts = fake_auditor()
    monkeypatch.setattr(llm, "ask", ask)
    audit.audit(conn, cold=False)
    rubric = next(p for p in prompts if p.startswith("You audit"))
    assert '"options": [' in rubric and '"explanation": "Because x."' in rubric


def test_duplicates_and_giveaways_across_the_deck_fail_one_card(conn, monkeypatch):
    a, b, c = cards(conn)
    monkeypatch.setattr(llm, "ask", fake_auditor(pairs=[
        {"a": c, "b": a, "kind": "duplicate", "reason": "same fact"},
        {"a": a, "b": b, "kind": "giveaway", "reason": "names Z"},
        {"a": a, "b": 999, "kind": "duplicate"}])[0])
    rows = {r["id"]: r for r in audit.audit(conn, cold=False)}
    assert rows[c]["failed"] == [8] and f"duplicate of card {a}" in rows[c]["reason"]
    assert rows[a]["failed"] == [9] and f"gives away card {b}" in rows[a]["reason"]
    # The deck pass sees every card even when only some are audited.
    assert [r["id"] for r in audit.audit(conn, ids={c}, cold=False)] == [c]


def test_a_preview_is_asked_before_any_card_of_its_section_or_later():
    book = lambda role, section: {"book": {"role": role, "quote_key": None,  # noqa: E731
                                           "section": section}}
    assert audit.previewed_first(book("recall", 3), book("preview", 3))
    assert audit.previewed_first(book("concept", 4), book("preview", 3))
    assert not audit.previewed_first(book("recall", 2), book("preview", 3))
    assert not audit.previewed_first(book("preview", 3), book("preview", 3))
    assert not audit.previewed_first({}, book("preview", 3))


def test_guess_prompts_and_provenance_notes_fail_standing_alone(conn, monkeypatch):
    g = store.add_card(conn, "Darcy calls at Longbourn. Guess how he behaves.", "Grave.", "s",
                       idea_units=["grave"])
    p = store.add_card(conn, "What is A's base?", "Main.", "s", idea_units=["main"],
                       explanation="1. Taught as a draft card list in chat.")
    monkeypatch.setattr(llm, "ask", fake_auditor()[0])
    rows = {r["id"]: r for r in audit.audit(conn, cold=False)}
    assert rows[g]["failed"] == [5] and "guess or predict" in rows[g]["reason"]
    assert rows[p]["failed"] == [5] and "'Taught as'" in rows[p]["reason"]


def test_a_book_line_card_naming_its_speaker_gives_the_who_card_away():
    views = [{"id": 1, "question": "Who says it, and when?", "reference": "Darcy, at the ball",
              "book": {"role": "line_who", "quote_key": "q"}},
             {"id": 2, "question": "Darcy says this. What does it show?", "reference": "Pride.",
              "book": {"role": "line_why", "quote_key": "q"}},
             {"id": 3, "question": "What does Darcy's letter reveal?", "reference": "Truth.",
              "book": {"role": "line_why", "quote_key": "other"}},
             {"id": 4, "question": "Which network call blocks the shell until a child exits?",
              "reference": "waitpid blocks the shell until the child exits."},
             {"id": 5, "question": "Why does waitpid block the shell until the child exits?",
              "reference": "It waits for the child."}]
    flaws = audit.sibling_flaws(views)
    assert flaws[2] == ["names 'Darcy', the answer of its line's who-says-it card"]
    assert flaws[5] == ["its question gives away card 4's answer"]
    assert set(flaws) == {2, 5}
    # Pairs the book's reveals graph orders are fine: the app asks the revealed card first.
    assert set(audit.sibling_flaws(views, reveals={(5, 4), (2, 1)})) == set()


def test_the_audit_runs_no_code(conn, monkeypatch):
    assert not hasattr(audit, "run_probe")
    with pytest.raises(SystemExit):
        cli.main(["audit-cards", "--probe"])


def test_split_of_an_untaught_lesson_card_stays_out_of_reviews(conn):
    with conn:
        lid = conn.execute("INSERT INTO lessons (target, context, created_at, status)"
                           " VALUES ('t', '', 'x', 'ready')").lastrowid
        item = conn.execute("INSERT INTO items (lesson_id, idx, title, kind)"
                            " VALUES (?, 0, 'i', 'fact')", (lid,)).lastrowid
    a = store.add_card(conn, "Which rating fits, and why?", "Good.", "lesson", item_id=item,
                       idea_units=["Good"])
    with conn:
        for pos, (kind, cid) in enumerate([("explain", None), ("question", a),
                                           ("question", None)]):
            conn.execute("INSERT INTO steps (lesson_id, pos, kind, card_id, item_id)"
                         " VALUES (?,?,?,?,?)", (lid, pos, kind, cid, item))
    plan = {"repairs": [{"id": a, "was": "Which rating fits, and why?", "action": "split",
                         "set": {"prompt": "Which rating fits?"},
                         "add": [{"prompt": "When is Easy right?", "answer": "Effortless.",
                                  "idea_units": ["effortless recall"]}]}]}
    assert audit.problems(conn, plan) == []
    audit.apply(conn, plan)
    new = conn.execute("SELECT * FROM cards WHERE prompt = 'When is Easy right?'").fetchone()
    # Untaught like its original: no schedule, in the same item, taught by its own step.
    assert new["fsrs_card"] is None and new["due"] is None and new["item_id"] == item
    assert store.due_cards(conn, store.now() + timedelta(days=365)) == []
    assert [tuple(s) for s in conn.execute("SELECT pos, card_id FROM steps WHERE lesson_id = ?"
                                           " ORDER BY pos", (lid,))] == [
        (0, None), (1, a), (2, new["id"]), (3, None)]


def test_an_unapplied_answer_to_the_old_wording_never_applies(conn):
    a, b, _, plan = plan_for(conn)
    with conn:
        sid = conn.execute("INSERT INTO sessions (created_at) VALUES ('x')").lastrowid
        step = conn.execute("INSERT INTO steps (session_id, kind, card_id) VALUES (?, 'question',"
                            " ?)", (sid, b)).lastrowid
        for cid in (a, b):
            conn.execute("INSERT INTO attempts (session_id, step_id, card_id, card_version,"
                         " answer, prompt_len, answer_len, client, received_at, final)"
                         " VALUES (?,?,?,1,'x',1,1,'[]','x',1)", (sid, step, cid))
    plan["repairs"][1]["set"] = {"explanation": "cosmetic"}  # b: nothing asked changes
    logs = conn.execute("SELECT count(*) FROM review_logs").fetchone()[0]
    audit.apply(conn, plan)
    settled = dict(conn.execute("SELECT card_id, settled FROM attempts"))
    assert settled == {a: 1, b: 0}  # a's question changed; b's answer still counts
    # No review was applied: the only change is the deleted card's own log.
    assert conn.execute("SELECT count(*) FROM review_logs").fetchone()[0] == logs - 1


def test_overriding_a_pre_repair_answer_leaves_the_repaired_card_alone(conn):
    """The reviewer's probe: set_grade(conn, 10, "good") on the pre-repair attempt of card
    1 rescheduled the repaired card."""
    a, _, _, plan = plan_for(conn)
    with conn:
        sid = conn.execute("INSERT INTO sessions (created_at) VALUES ('x')").lastrowid
        step = conn.execute("INSERT INTO steps (session_id, kind, card_id) VALUES (?, 'question',"
                            " ?)", (sid, a)).lastrowid
        aid = conn.execute("INSERT INTO attempts (session_id, step_id, card_id, card_version,"
                           " answer, prompt_len, answer_len, client, received_at, final,"
                           " moved_on_at, grade_status) VALUES (?,?,?,1,'x',1,1,'[]',?,1,?,"
                           " 'done')", (sid, step, a, store.now().isoformat(),
                                        store.now().isoformat())).lastrowid
    audit.apply(conn, plan)
    before = store.get_card(conn, a)["fsrs_card"]
    logs = conn.execute("SELECT count(*) FROM review_logs").fetchone()[0]
    out = session.set_grade(conn, aid, "good")
    assert out["rescheduled"] is False and out["final"] == "good"
    assert store.get_card(conn, a)["fsrs_card"] == before
    assert conn.execute("SELECT count(*) FROM review_logs").fetchone()[0] == logs


def test_turning_a_multiple_choice_card_free_clears_its_options(conn):
    cid = store.add_card(conn, "Which?", "x", "s", kind="mc", options=["x", "y", "z"])
    audit.apply(conn, {"repairs": [{"id": cid, "was": "Which?", "action": "edit",
                                    "set": {"kind": "free", "options": None}}]})
    assert store.get_card(conn, cid)["options"] is None


@pytest.mark.parametrize("change", [{"idea_units": ["calls look up sqrt on the shared math"
                                                     " module"]},
                                     {"explanation": "Lookup happens at call time."}])
def test_fixing_units_then_overriding_an_old_again_reschedules(conn, change):
    """The #76 workflow: trim the units the question never asked for, then change the old
    Again to Good. Neither units nor explanation change the question, so it reschedules."""
    prompt = "Why does reassigning `math.sqrt` change behavior in files you didn't edit?"
    cid = store.add_card(conn, prompt, "Calls look it up on the module.", "s",
                         idea_units=["shared module", "monkey patching", "from-import"])
    store.record_review(conn, cid, Rating.Good, "", origin="import")
    now = store.now().isoformat()
    with conn:
        sid = conn.execute("INSERT INTO sessions (created_at) VALUES ('x')").lastrowid
        step = conn.execute("INSERT INTO steps (session_id, kind, card_id) VALUES (?, 'question',"
                            " ?)", (sid, cid)).lastrowid
        aid = conn.execute("INSERT INTO attempts (session_id, step_id, card_id, card_version,"
                           " answer, prompt_len, answer_len, client, received_at, final,"
                           " moved_on_at, grade_status) VALUES (?,?,?,1,'shared',1,1,'[]',?,1,"
                           " ?, 'done')", (sid, step, cid, now, now)).lastrowid
    session.set_grade(conn, aid, None)  # the grader's Again applies
    last = lambda: conn.execute("SELECT rating FROM review_logs WHERE card_id = ? ORDER BY id"  # noqa: E731
                                " DESC LIMIT 1", (cid,)).fetchone()[0]
    assert last() == int(Rating.Again)
    audit.apply(conn, {"repairs": [{"id": cid, "was": prompt, "action": "edit", "set": change}]})
    out = session.set_grade(conn, aid, "good")
    assert out["rescheduled"] is True and last() == int(Rating.Good)


def test_an_unread_book_card_cannot_be_split(conn):
    cid = store.add_card(conn, "Q?", "A.", "Pride and Prejudice")
    with conn:
        conn.execute("INSERT INTO book_cards (card_id, section_id, item, role, ch)"
                     " VALUES (?, 1, 'question-q', 'recall', 1)", (cid,))
    plan = {"repairs": [{"id": cid, "was": "Q?", "action": "split", "set": {},
                         "add": [{"prompt": "R?", "answer": "B."}]}]}
    assert any("an unread book card can't be split" in p for p in audit.problems(conn, plan))
    store.record_review(conn, cid, Rating.Good, "")  # once read, it may be
    assert audit.problems(conn, plan) == []


def test_a_failed_apply_changes_nothing(conn, monkeypatch):
    a, _, _, plan = plan_for(conn)
    before = [tuple(r) for r in conn.execute("SELECT * FROM cards ORDER BY id")]

    def boom(conn, cid):
        raise RuntimeError("disk full")
    monkeypatch.setattr(audit, "_delete", boom)
    with pytest.raises(RuntimeError):
        audit.apply(conn, plan)
    assert [tuple(r) for r in conn.execute("SELECT * FROM cards ORDER BY id")] == before
    assert conn.execute("SELECT count(*) FROM card_versions").fetchone()[0] == 0


def test_repair_cards_is_a_dry_run_unless_applied_and_backs_up_first(conn, tmp_path, capsys):
    _, _, d, plan = plan_for(conn)
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(plan))
    cli.main(["repair-cards", str(path)])
    out = capsys.readouterr().out
    assert f"delete {d}: 'Pick one step and explain it.'" in out and "Dry run: 3 repairs" in out
    assert store.get_card(conn, d) is not None
    cli.main(["repair-cards", str(path), "--apply"])
    assert "Edited 2, added 1, deleted 1 cards." in capsys.readouterr().out
    backup, = tmp_path.glob("learn.db.bak-pre-repair-*")
    assert store.get_card(store.connect(backup), d) is not None
    with pytest.raises(SystemExit, match="Plan rejected"):
        cli.main(["repair-cards", str(path)])


def test_a_plan_entry_without_an_action_is_named_not_a_crash(conn):
    a, _, _, plan = plan_for(conn)
    del plan["repairs"][0]["action"]
    assert f"card {a}: action must be one of ['delete', 'edit', 'split']" in audit.problems(
        conn, plan)


def test_repairing_an_untaught_cards_question_queues_a_retry_of_the_new_wording(conn):
    """#83: a lesson card answered but not yet graduated, its answer waiting to apply, is
    asked again in its new wording, as after any edit to its question, not left unasked."""
    cid = store.add_card(conn, "Why X?", "Y.", "s")
    now = store.now().isoformat()
    with conn:
        sid = conn.execute("INSERT INTO sessions (created_at) VALUES ('x')").lastrowid
        step = conn.execute("INSERT INTO steps (session_id, kind, card_id) VALUES (?, 'question',"
                            " ?)", (sid, cid)).lastrowid
        aid = conn.execute("INSERT INTO attempts (session_id, step_id, card_id, card_version,"
                           " answer, prompt_len, answer_len, client, received_at, final,"
                           " moved_on_at, grade_status) VALUES (?,?,?,1,'Y',1,1,'[]',?,3,?,"
                           " 'done')", (sid, step, cid, now, now)).lastrowid
    audit.apply(conn, {"repairs": [{"id": cid, "was": "Why X?", "action": "edit",
                                    "set": {"prompt": "Why does X happen?"}}]})
    assert conn.execute("SELECT settled FROM attempts WHERE id = ?", (aid,)).fetchone()[0] == 0
    session._try_settle(conn, aid)
    att = conn.execute("SELECT * FROM attempts WHERE id = ?", (aid,)).fetchone()
    assert att["settled"] == 1 and att["review_log_id"] is None  # the old answer didn't count
    retry = conn.execute("SELECT * FROM steps WHERE id = ?", (att["retry_step_id"],)).fetchone()
    assert retry["card_id"] == cid and retry["retry"] == 1
    assert store.get_card(conn, cid)["fsrs_card"] is None
