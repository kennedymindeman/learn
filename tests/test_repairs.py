"""Repair the current review only after practice and explicit approval."""

import json

import pytest

from learn import api, diagnosis, lessons, llm, session, store
from test_diagnosis import SPLIT, STACK
from test_tutor_question import UNIT, answer, review

REWRITE = dict(kind="rewrite", reason="Specify the data structure.", cards=[STACK])


@pytest.fixture
def missed(conn, fake, monkeypatch):
    sid, cid = review(conn)
    step, fb = answer(conn, sid)
    assert fb["repair_available"]
    ask = llm.ask

    def respond(prompt):
        assert not conn.in_transaction
        if prompt.startswith("Review one missed card"):
            return SPLIT, "model"
        return ask(prompt)

    monkeypatch.setattr(llm, "ask", respond)
    return sid, cid, fb["attempt_id"]


def act(conn, aid, action="check", **body):
    return api.post_repair(conn, dict(action=action, **body), aid)[1]


def practice(conn, aid, proposal):
    return act(
        conn,
        aid,
        "try",
        index=proposal["index"],
        revision=proposal["revision"],
        given="right",
    )


def test_practice_each_before_any_save(conn, missed):
    sid, cid, aid = missed
    old = store.get_card(conn, cid)
    proposal = act(conn, aid)
    assert proposal["kind"] == "split"
    assert proposal["cards"] == [{"prompt": p["prompt"]} for p in SPLIT["cards"]]
    for index in (0, 1):
        assert proposal["index"] == index
        assert act(conn, aid) == proposal
        with pytest.raises(LookupError):
            act(conn, aid, "save", revision=proposal["revision"])
        with pytest.raises(ValueError):
            act(conn, aid, "try", revision=proposal["revision"], index=index, given=" ")
        proposal = practice(conn, aid, proposal)
        if index == 0:
            assert "answer" not in proposal["cards"][0]
    assert proposal["state"] == "feedback" and proposal["can_save"]
    assert proposal["cards"][1]["answer"] == SPLIT["cards"][1]["answer"]
    assert store.get_card(conn, cid)["version"] == old["version"]
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == 1
    result = act(conn, aid, "save", revision=proposal["revision"], cards=[])
    assert result["state"] == "saved"
    assert (
        act(conn, aid)
        == act(conn, aid, "save", revision=proposal["revision"])
        == result
    )
    assert store.get_card(conn, cid)["prompt"] == STACK["prompt"]
    assert store.get_card(conn, cid)["fsrs_card"] == old["fsrs_card"]
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == 2
    assert (
        conn.execute(
            "SELECT count(*) FROM steps WHERE repair_after IS NOT NULL"
        ).fetchone()[0]
        == 2
    )
    assert session.feedback(conn, aid)["final"] == "again"
    assert session.next_step(conn, sid) is None
    assert not conn.execute(
        "SELECT 1 FROM review_logs WHERE attempt_id=?", (aid,)
    ).fetchone()


@pytest.mark.parametrize("action", ["skip", "slip"])
def test_no_card_or_grade_change(conn, missed, action):
    sid, cid, aid = missed
    kwargs = {} if action == "slip" else {"revision": act(conn, aid)["revision"]}
    assert act(conn, aid, action, **kwargs)["state"] == (
        "slip" if action == "slip" else "skipped"
    )
    assert act(conn, aid)["state"] == act(conn, aid, action, **kwargs)["state"]
    assert session.next_step(conn, sid)["retry"]
    assert session.feedback(conn, aid)["final"] == "again"
    assert store.get_card(conn, cid)["version"] == 1
    assert (
        conn.execute(
            "SELECT count(*) FROM review_logs WHERE attempt_id=?", (aid,)
        ).fetchone()[0]
        == 1
    )


def test_slip_does_not_trigger_repeat_practice(conn, missed):
    sid, _, aid = missed
    act(conn, aid, "slip")
    _, fb = answer(conn, sid)
    assert fb["final"] == "again" and fb["tutor_question"] is None


def test_tutor_reply_changes_proposal(conn, missed, monkeypatch):
    _, cid, aid = missed
    first = practice(conn, aid, practice(conn, aid, act(conn, aid)))
    step = session._attempt(conn, aid)["step_id"]
    lessons.confused(conn, step, question="I thought it was a queue.")
    with pytest.raises(LookupError, match="tutor replied"):
        act(conn, aid, "save", revision=first["revision"])
    monkeypatch.setattr(llm, "ask", lambda prompt: (REWRITE, "test"))
    revised = act(conn, aid)
    assert revised["kind"] == "rewrite"
    assert revised["revision"] != first["revision"]
    with pytest.raises(LookupError):
        practice(conn, aid, first)
    assert act(conn, aid) == revised


def test_edit_between_display_and_answer_blocks_repair(conn, fake):
    sid, cid = review(conn)
    step = session.next_step(conn, sid)["step_id"]
    changed = "In what order does a stack remove items?"
    api.post_card_edit(conn, {"prompt": changed}, cid)
    aid = session.submit(conn, sid, step, "Oldest first")["attempt_id"]
    session.drain()
    assert not session.feedback(conn, aid)["repair_available"]
    assert act(conn, aid)["state"] == "off"
    assert act(conn, aid, "save", revision=0)["state"] == "off"
    assert store.get_card(conn, cid)["prompt"] == changed
    assert not conn.execute(
        "SELECT 1 FROM steps WHERE repair_after IS NOT NULL"
    ).fetchone()


def test_saved_decision_survives_end(conn, missed):
    sid, _, aid = missed
    result = practice(conn, aid, practice(conn, aid, act(conn, aid)))
    saved = act(conn, aid, "save", revision=result["revision"])
    api.post_end(conn, {}, sid)
    assert saved["state"] == "saved"
    assert act(conn, aid) == saved


def test_end_during_check_discards_proposal(conn, missed, monkeypatch):
    sid, _, aid = missed

    def delayed(*_):
        with store.connect() as other:
            api.post_end(other, {}, sid)
        return REWRITE

    monkeypatch.setattr(diagnosis, "check", delayed)
    assert act(conn, aid)["state"] == "off"
    assert session._attempt(conn, aid)["repair"] is None


@pytest.mark.parametrize("change", ["move", "override", "edit", "duplicate", "end"])
def test_late_save_cannot_edit_the_deck(conn, missed, change):
    sid, cid, aid = missed
    result = practice(conn, aid, practice(conn, aid, act(conn, aid)))
    if change == "duplicate":
        store.add_card(conn, SPLIT["cards"][1]["prompt"], "existing", "test")
        with pytest.raises(LookupError):
            act(conn, aid, "save", revision=result["revision"])
    else:
        if change == "move":
            session.next_step(conn, sid)
        if change == "override":
            session.set_grade(conn, aid, "good")
        if change == "edit":
            store.edit_card(conn, cid, explanation="An updated description")
        if change == "end":
            api.post_end(conn, {}, sid)
        stale = act(conn, aid, "save", revision=result["revision"])
        assert stale["state"] == "off" and not stale["cards"]
    assert store.get_card(conn, cid)["prompt"] != STACK["prompt"]
    assert not conn.execute(
        "SELECT 1 FROM steps WHERE repair_after IS NOT NULL"
    ).fetchone()


@pytest.mark.parametrize("failed", [False, True])
def test_another_reading_or_failed_grade_blocks_save(conn, missed, monkeypatch, failed):
    _, cid, aid = missed
    monkeypatch.setattr(diagnosis, "check", lambda *_: REWRITE)
    proposal = act(conn, aid)

    def ask(prompt):
        if failed:
            raise OSError
        return {
            "verdict": "fail",
            "idea_units": [{"unit": STACK["idea_units"][0], "present": False}],
            "has_other_reading": True,
            "other_reading": "A different queue.",
        }, "test"

    monkeypatch.setattr(llm, "ask", ask)
    done = practice(conn, aid, proposal)
    assert not done["can_save"]
    assert bool(done["cards"][0]["other_reading"]) != failed
    with pytest.raises(LookupError):
        act(conn, aid, "save", revision=done["revision"])
    assert store.get_card(conn, cid)["version"] == 1


@pytest.mark.parametrize("kind", ["mc", "exact", "free"])
@pytest.mark.parametrize(
    "reading,expected",
    [
        (None, "unavailable"),
        ({}, "unavailable"),
        ({"has_other_reading": False}, "unavailable"),
        ({"has_other_reading": False, "other_reading": "A queue."}, "unavailable"),
        ({"has_other_reading": True, "other_reading": None}, "unavailable"),
        ({"has_other_reading": True, "other_reading": "A queue."}, "ambiguous"),
        ({"has_other_reading": False, "other_reading": None}, "clear"),
    ],
)
def test_practice_miss_requires_a_reading_check(
    conn, fake, monkeypatch, kind, reading, expected
):
    sid, cid = review(conn, kind)
    wrong = "first in, first out"
    if kind == "mc":
        store.edit_card(conn, cid, options=[UNIT, wrong, "random"], keep_state=True)
    _, fb = answer(conn, sid)
    aid = fb["attempt_id"]
    assert fb["final"] == "again"
    version = store.get_card(conn, cid)["version"]

    def ask(prompt):
        if prompt.startswith("Review one missed card"):
            part = STACK if kind == "free" else {"prompt": STACK["prompt"]}
            return dict(REWRITE, cards=[part]), "test"
        if reading is None:
            raise OSError
        return dict(
            reading,
            same=False,
            verdict="fail",
            idea_units=[dict(unit=UNIT, present=False)],
        ), "test"

    monkeypatch.setattr(llm, "ask", ask)
    proposal = act(conn, aid)
    done = act(conn, aid, "try", revision=proposal["revision"], index=0, given=wrong)
    revision = done["revision"]
    if expected == "clear":
        assert done["can_save"]
        assert act(conn, aid, "save", revision=revision)["state"] == "saved"
        assert store.get_card(conn, cid)["prompt"] == STACK["prompt"]
        return
    assert not done["can_save"]
    part = done["cards"][0]
    if expected == "ambiguous":
        assert part["other_reading"] == reading["other_reading"]
    else:
        assert "unavailable" in part["feedback"]
    with pytest.raises(LookupError):
        act(conn, aid, "save", revision=revision)
    assert store.get_card(conn, cid)["version"] == version


def test_slip_during_model_call_wins(conn, missed, monkeypatch):
    _, cid, aid = missed

    def delayed(*_):
        with store.connect() as other:
            act(other, aid, "slip")
        return REWRITE

    monkeypatch.setattr(diagnosis, "check", delayed)
    assert act(conn, aid)["state"] == "slip"
    assert json.loads(session._attempt(conn, aid)["repair"])["state"] == "slip"


def test_additive_migration_preserves_existing_attempts(conn, missed):
    _, cid, aid = missed
    with conn:
        conn.execute("ALTER TABLE attempts DROP COLUMN repair")
        conn.execute("ALTER TABLE steps DROP COLUMN repair_after")
    with store.connect() as db:
        assert session._attempt(db, aid)["repair"] is None
        assert (
            db.execute(
                "SELECT type FROM pragma_table_info('steps') WHERE name='repair_after'"
            ).fetchone()[0]
            == "INTEGER"
        )
        assert act(db, aid)["kind"] == "split"
