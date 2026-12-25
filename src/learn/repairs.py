"""A proposed repair belongs to one graded answer and one version of the card.

The browser only supplies practice answers and a decision. It cannot supply the
replacement text. Check and practice may call the model without holding a lock.
"""

import json

from fsrs import Rating

from learn import diagnosis, drafts, grading, lessons, reading, session, store

CLOSED = {"saved", "slip", "skipped"}


def available(conn, card, att, step):
    """Only a completed miss or ambiguous answer in an active, scheduled review."""
    return bool(
        att["grade_status"] == "done"
        and att["overridden_at"] is None
        and not att["moved_on_at"]
        and not att["settled"]
        and card["version"] == att["card_version"]
        and card["fsrs_card"]
        and step
        and step["lesson_id"] is None
        and not step["body"]
        and not step["done_at"]
        and not (att["probe"] and att["probe_result"] not in ("wrong", "right"))
        and (att["other_reading"] or lessons._tutor_grade(conn, card, att) == "failed")
        and not session._ended(conn, att["session_id"])
        # The attempt records the version at submission, after the learner saw the card.
        and not conn.execute(
            "SELECT 1 FROM card_versions WHERE card_id = ? AND created_at >= ?",
            (card["id"], step["served_at"]),
        ).fetchone()
        and not reading.section_of(conn, att["session_id"])
    )


def _load(conn, aid):
    att = session._attempt(conn, aid)
    data = json.loads(att["repair"] or '{"revision":0}')
    card = store.get_card(conn, att["card_id"])
    step = conn.execute("SELECT * FROM steps WHERE id=?", (att["step_id"],)).fetchone()
    if data.get("state") not in CLOSED and not available(conn, card, att, step):
        data = dict(state="off", revision=data["revision"])
    return att, card, data


def _view(data):
    state = data["state"]
    out = {
        k: data[k]
        for k in ("state", "revision", "kind", "reason", "index")
        if k in data
    }
    out["cards"] = []
    for part in data.get("cards", []):
        fields = ["prompt", "options"]
        if state == "feedback":
            fields += [
                "answer",
                "given",
                "feedback",
                "other_reading",
                "clarity",
                "notes",
            ]
        out["cards"].append({k: part[k] for k in fields if k in part})
    if state == "feedback":
        out["can_save"] = _can_save(data)
    return out


def _can_save(data):
    return data["state"] == "feedback" and all(
        part.get("checked") and not part["other_reading"] for part in data["cards"]
    )


def _duplicate(conn, parts):
    prompts = {grading._norm(p["prompt"]) for p in parts}
    return len(prompts) != len(parts) or any(
        grading._norm(row[0]) in prompts
        for row in conn.execute("SELECT prompt FROM cards")
    )


def _propose(conn, card, att):
    shown = reading.shown(conn, card)
    result = diagnosis.check(conn, shown, att)
    parts = result["cards"]
    if parts and _duplicate(conn, parts):
        return dict(
            state="ready",
            kind="uncertain",
            reason="That question is already in your deck.",
        )
    if parts and card["options"]:
        parts[0]["options"] = json.loads(shown["options"])
    return result | {"state": "question" if parts else "ready", "index": 0}


def _practice(data, card, body):
    index, given = body.get("index"), body.get("given")
    if (
        data.get("state") != "question"
        or type(index) is not int
        or index != data["index"]
    ):
        raise LookupError("Try the current question first.")
    if not isinstance(given, str) or not given.strip():
        raise ValueError("Enter a practice answer.")
    part = data["cards"][index]
    if card["kind"] == "mc" and given not in part["options"]:
        raise ValueError("Choose one of the options.")
    question = dict(
        part,
        kind=card["kind"],
        idea_units=json.dumps(part["idea_units"]),
        options=json.dumps(part.get("options")),
    )
    result = grading.grade(question, given.strip())
    if not result["reading_checked"]:
        result["proposed"] = None
    feedback, other, clarity = drafts.practice_feedback(result, part["idea_units"])
    part.update(
        given=given,
        feedback=feedback,
        other_reading=other,
        clarity=clarity,
        checked=result["proposed"] is not None,
    )
    data["index"] += 1
    if data["index"] == len(data["cards"]):
        data["state"] = "feedback"
    return data


def _changes(part):
    return dict(
        prompt=part["prompt"],
        answer=part["answer"],
        idea_units=part["idea_units"],
        explanation=part["notes"],
    )


def _save(conn, card, att, data):
    if not _can_save(data):
        raise LookupError(
            "Try every question and check for another valid answer first."
        )
    parts = data["cards"]
    if _duplicate(conn, parts):
        raise LookupError("That question is already in your deck.")
    changes = _changes(parts[0])
    if reading.book_title(conn, card["id"]):
        changes = reading.stored(conn, card, changes)
    if grading._norm(changes["prompt"]) == grading._norm(card["prompt"]):
        raise LookupError("The question hasn't changed.")
    store.edit_card(conn, card["id"], keep_state=True, commit=False, **changes)
    ids = [card["id"]]
    if len(parts) == 2:
        cid = store.add_card(
            conn,
            source=card["source"],
            source_url=card["source_url"],
            commit=False,
            **_changes(parts[1]),
        )
        if cid is None:
            raise LookupError("That question is already in your deck.")
        store.record_review(conn, cid, Rating.Good, "", origin="import", commit=False)
        ids.append(cid)
    # The old grade belongs to the old wording. The replacement takes its place.
    conn.execute("UPDATE attempts SET settled=1 WHERE id=?", (att["id"],))
    session.queue_repair(conn, att, ids)


def _exchange(conn, aid):
    return conn.execute(
        "SELECT max(id) FROM confusions WHERE attempt_id=? AND mode='ask' AND reply IS NOT NULL",
        (aid,),
    ).fetchone()[0]


def _prepare(conn, att, card, data, body, exchange):
    action = body["action"]
    revision = data["revision"]
    if action == "check":
        if revision and data["exchange"] == exchange:
            return None
        return _propose(conn, card, att)
    if action == "slip":
        return {"state": "slip"}
    if (
        not revision
        or type(body.get("revision")) is not int
        or body["revision"] != revision
    ):
        raise LookupError("This proposal changed. Check the card again.")
    if data["exchange"] != exchange:
        raise LookupError("The tutor replied. Check the card again.")
    if action == "try":
        return _practice(data, card, body)
    return {"state": "saved" if action == "save" else "skipped"}


def act(conn, aid, body):
    action = body.get("action")
    if action not in ("check", "try", "slip", "skip", "save"):
        raise ValueError("Unknown repair action.")
    att, card, data = _load(conn, aid)
    if data.get("state") in CLOSED | {"off"}:
        return _view(data)
    revision = data["revision"]
    exchange = _exchange(conn, aid)
    updated = _prepare(conn, att, card, data, body, exchange)
    if updated is None:
        return _view(data)

    with conn:
        conn.execute("BEGIN IMMEDIATE")
        current, card, latest = _load(conn, aid)
        if latest.get("state") in CLOSED | {"off"}:
            return _view(latest)
        if action != "slip" and latest["revision"] != revision:
            return _view(latest)
        if action in ("check", "try", "save") and _exchange(conn, aid) != exchange:
            raise LookupError("The tutor replied. Check the card again.")
        if action == "save":
            _save(conn, card, current, latest)
        updated.update(revision=latest["revision"] + 1, exchange=exchange)
        conn.execute(
            "UPDATE attempts SET repair=? WHERE id=?", (json.dumps(updated), aid)
        )
    return _view(updated)
