"""One practice round outside the review queue, with a single explicit decision."""

import json
from datetime import timedelta
from uuid import uuid4

from fsrs import Rating

from learn import grading, store


def create(conn, card):
    token = uuid4().hex
    now = store.now()
    with conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS card_drafts (
            token TEXT PRIMARY KEY, expires TEXT NOT NULL, payload TEXT NOT NULL
        )""")
        conn.execute("DELETE FROM card_drafts WHERE expires <= ?", (now.isoformat(),))
        if conn.execute(
            "SELECT 1 FROM cards WHERE source=? AND prompt=?",
            (card["source"], card["prompt"]),
        ).fetchone():
            raise LookupError("a card with this source and prompt already exists")
        conn.execute(
            "INSERT INTO card_drafts VALUES (?, ?, ?)",
            (
                token,
                (now + timedelta(days=1)).isoformat(),
                json.dumps(dict(card, state="question")),
            ),
        )
    return {"path": f"/drafts/{token}/page"}


def _read(conn, token):
    if not conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='card_drafts'"
    ).fetchone():
        raise KeyError(token)
    row = conn.execute(
        "SELECT payload FROM card_drafts WHERE token=? AND expires>?",
        (token, store.now().isoformat()),
    ).fetchone()
    if not row:
        raise KeyError(token)
    return json.loads(row["payload"])


def view(conn, token):
    data = _read(conn, token)
    if data["state"] == "question":
        return {"state": "question", "prompt": data["prompt"]}
    data.pop("idea_units", None)
    return data


def _feedback(data, given):
    if not given:
        return "Compare the answer below with the question.", "", None
    result = grading.grade(
        dict(data, kind="free", idea_units=json.dumps(data["idea_units"])), given
    )
    return practice_feedback(result, data["idea_units"])


def practice_feedback(result, units):
    """Show one unscored attempt, including any other defensible reading."""
    other = result["other_reading"] or ""
    if other:
        return "Your answer fits another reading of the question.", other, None
    if result["proposed"] is None:
        return (
            "The grader was unavailable. Compare your answer with the card.",
            "",
            None,
        )
    label = {
        Rating.Good: "Correct.",
        Rating.Easy: "Correct.",
        # Hard can mean either a hesitant correct answer or a near miss.
        Rating.Hard: "",
        Rating.Again: "Check the answer below.",
    }[result["proposed"]]
    feedback = f"{label} {result['reason']}".strip()
    if label == "Correct." and (
        details := grading.missing_details(units, result.get("idea_units") or [])
    ):
        feedback += f" Also worth knowing: {'; '.join(details)}"
    return feedback or "Compare your answer with the card.", "", result.get("clarity")


def attempt(conn, token, given):
    data = _read(conn, token)
    if not isinstance(given, str):
        raise ValueError("given must be a string")  # noqa: TRY004 - HTTP 400
    if data["state"] != "question":
        raise LookupError("This draft already had its practice round.")
    # Grading can be slow. Never hold a writer lock while waiting for it.
    feedback, other, clarity = _feedback(data, given.strip())
    data.update(
        state="feedback",
        given=given,
        feedback=feedback,
        other_reading=other,
        clarity=clarity,
    )
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        if _read(conn, token)["state"] != "question":
            raise LookupError("The draft changed during practice.")
        _write(conn, token, data)
    return view(conn, token)


def _write(conn, token, data):
    conn.execute(
        "UPDATE card_drafts SET payload=? WHERE token=?", (json.dumps(data), token)
    )


def decide(conn, token, action):
    # The decision, card and first interval either all land or all roll back.
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        card = _read(conn, token)
        state = card["state"]
        if state == "saved" and action == "save":
            return card
        if state not in ("question", "feedback"):
            raise LookupError("This draft is closed.")
        if action == "skip":
            result = {"state": "skipped"}
        elif state != "feedback":
            raise LookupError("Try the question first.")
        elif action == "edit":
            result = {"state": "edit"}
        elif action == "save" and not card["other_reading"]:
            cid = store.add_card(
                conn,
                card["prompt"],
                card["answer"],
                card["source"],
                idea_units=card["idea_units"],
                explanation=card["notes"],
                commit=False,
            )
            if cid is None:
                raise LookupError("a card with this source and prompt already exists")
            store.record_review(
                conn, cid, Rating.Good, "", origin="import", commit=False
            )
            result = {"state": "saved", "card_id": cid}
        else:
            raise LookupError("Revise this question before saving it.")
        _write(conn, token, result)
        return result
