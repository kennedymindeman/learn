"""The multiple-choice form of a never-answered card's first question.

Once the card is shown, its options are written in the background and kept on the step that
showed it. The question step copies them when it is served, so it reads the same ever after.
The card itself stays free recall. A question served without options stays that way too.
"""

import contextlib
import json
import random
from itertools import combinations

from learn import checks, grading, llm, reading, store
from learn.writing import PLAIN

WRITE = (
    """He has just read this flash card once. Write options for an easy first question
about it: he taps the right answer.
Question: {prompt}
Reference answer: {answer}

- "right": the reference's main point, answering the question in at most 12 words. Shorten a
  long reference to its core idea. Add nothing it doesn't say.
- "wrong": four wrong answers. Each answers this same question with one specific mistake, so
  someone who knows the card sees at once that it is wrong. None may be true, partly right,
  a rewording of the right one, or right in some cases.
- A wrong answer is a mistake a real person could make before reading the card, never a joke.
- All five look alike: the same grammar, the same level of detail, about the same length.
  Make at least two of the wrong ones slightly longer than the right one.
- If the right one uses a word from the question, use that word in the wrong ones too.
- Don't use the words always, never, all, none, only, every, must or impossible in any.
- Plain text, no Markdown, one line each.

Reply with only a JSON object: {{"right": "...", "wrong": ["...", "...", "...", "..."]}}"""
    + PLAIN
)

CHECK = """Here is a flash card and some possible answers to its question.
Question: {prompt}
Reference answer: {answer}
Possible answers:
{options}
Which of them could a careful expert mark as right? Judge each alone, against the reference
and against what is true. Include one that is only partly right, right under another
reasonable reading of the question, or that you are unsure about.
Reply with only a JSON object: {{"right": [their numbers]}}"""


def _candidates(card) -> tuple[str, list[str]]:
    """The right option and the possible wrong ones, from one model call."""
    reply, _ = llm.ask(WRITE.format(prompt=card["prompt"], answer=card["answer"]))
    options = [reply["right"], *reply["wrong"]]
    if not all(isinstance(o, str) and o.strip().isprintable() for o in options):
        raise ValueError("an option is not one line of text")
    right, *wrong = (o.strip() for o in options)
    return right, wrong


def _wrong(card, right, wrong) -> list[str]:
    """The wrong options the model check agrees are wrong. It isn't told which is meant to
    be right, and must pick that one."""
    options = random.sample([right, *wrong], len(wrong) + 1)
    reply, _ = llm.ask(
        CHECK.format(
            prompt=card["prompt"],
            answer=card["answer"],
            options="\n".join(f"{n}. {o}" for n, o in enumerate(options, 1)),
        )
    )
    numbers = reply["right"]
    if not all(type(n) is int and 1 <= n <= len(options) for n in numbers):
        raise ValueError("the check named an option that isn't there")
    picked = [options[n - 1] for n in numbers]
    if right not in picked:
        raise ValueError("the check found the right option wrong")
    return [o for o in wrong if o not in picked]


def _flaws(card, right, pair) -> list[str]:
    options = [right, *pair]
    if not all(options) or len({grading._norm(o) for o in options}) < len(options):
        return ["an option is empty or repeated"]
    question = {"type": "mc", "prompt": card["prompt"], "answer": right}
    return checks.check(question | {"options": options}, [])


def make(card) -> dict:
    """{answer, options}: three options in a random order, one right. Raises when the model
    fails or no three pass the checks."""
    right, wrong = _candidates(card)
    # Before the model check, so options that can't pass don't cost one.
    if all(_flaws(card, right, pair) for pair in combinations(wrong, 2)):
        raise ValueError("no options pass the checks")
    for pair in combinations(_wrong(card, right, wrong), 2):
        if not _flaws(card, right, pair):
            options = [right, *pair]
            return {"answer": right, "options": random.sample(options, len(options))}
    raise ValueError("too few options are clearly wrong")


def wanted(conn, step) -> bool:
    """Whether `step` shows a card whose first question can be a tap: a free-recall card,
    not a book's."""
    if step["kind"] != "explain" or step["lesson_id"] is not None:
        return False
    card = store.get_card(conn, step["card_id"])
    return card["kind"] == "free" and reading.book_title(conn, card["id"]) is None


def write(path, step_id: int) -> None:
    """The background job for the step that showed a card. Whatever fails, the card is
    asked as free recall."""
    try:
        with contextlib.closing(store.connect(path)) as conn:
            step = conn.execute(
                "SELECT card_id, body FROM steps WHERE id = ?", (step_id,)
            ).fetchone()
            card = store.get_card(conn, step["card_id"])
            tap = make(card) | {"prompt": card["prompt"], "version": card["version"]}
            with conn:  # `body`: a deleted card's ids may now be another card's
                conn.execute(
                    "UPDATE steps SET tap = ? WHERE id = ? AND card_id = ? AND body = ?",
                    (json.dumps(tap), step_id, card["id"], step["body"]),
                )
    except Exception:  # noqa: BLE001, S110 -- no options: free recall
        pass


def first_question(conn, sid: int, card_id: int) -> str | None:
    """Part of the caller's transaction: the `tap` of session `sid`'s new question for the
    card. Its options if this is its first question since it was shown, they are ready, and
    the card still asks the same; None for free recall. A first question he left unanswered
    keeps the form it was served in."""
    if conn.execute(
        "SELECT 1 FROM attempts WHERE card_id = ?", (card_id,)
    ).fetchone() or card_id not in store.never_answered(conn):
        return None
    shown = conn.execute(
        "SELECT id, tap FROM steps WHERE card_id = ? AND kind = 'explain'"
        " AND lesson_id IS NULL ORDER BY id DESC LIMIT 1",
        (card_id,),
    ).fetchone()
    if shown is None:
        return None
    served = conn.execute(
        "SELECT tap FROM steps WHERE card_id = ? AND kind = 'question' AND id > ?"
        " ORDER BY id DESC LIMIT 1",
        (card_id, shown["id"]),
    ).fetchone()
    tap = json.loads((served or shown)["tap"] or "null")
    card = store.get_card(conn, card_id)
    if (
        tap is None
        or card["kind"] != "free"
        or store.asked_changed(conn, card_id, tap["version"])
    ):
        return None
    return json.dumps(tap | {"version": card["version"], "session": sid})


def unsent(conn, sid: int) -> set[int]:
    """Cards session `sid` asked by tap and got no answer to. The iPhone app may still hold
    the option he picked as the card's draft, for as long as the session lasts, and would
    put it in a text box: the session never asks these by recall."""
    return {
        r[0]
        for r in conn.execute(
            "SELECT card_id FROM steps WHERE kind = 'question' AND"
            " json_extract(tap, '$.session') = ? EXCEPT SELECT a.card_id FROM attempts a"
            " JOIN steps s ON s.id = a.step_id WHERE a.session_id = ? AND s.tap IS NOT NULL",
            (sid, sid),
        )
    }


def option_shown_as_answer(conn, card) -> bool:
    """Whether a client may show the right option as the card's answer: the card's last
    answer was a tap, or its last one in the iPhone app was. The app fills its edit form
    with that option and can't say so. "I don't know" names no device: a tap may be the
    app's, a recall is if its session has another answer from the app."""
    app = (
        " AND (a.device != 'web' OR a.device IS NULL AND (s.tap IS NOT NULL OR EXISTS"
        " (SELECT 1 FROM attempts b WHERE b.session_id = a.session_id"
        " AND b.device != 'web')))"
    )
    for who in ("", app):
        step = conn.execute(
            "SELECT s.* FROM attempts a JOIN steps s ON s.id = a.step_id"
            f" WHERE a.card_id = ?{who} ORDER BY a.id DESC LIMIT 1",
            (card["id"],),
        ).fetchone()
        tap = of(step)
        if tap and grading._norm(tap["answer"]) != grading._norm(card["answer"]):
            return True
    return False


def of(step) -> dict | None:
    """The options a question step was served with: {prompt, answer, options, version},
    and the session that asked it."""
    if step is None or step["kind"] != "question" or not step["tap"]:
        return None
    return json.loads(step["tap"])


def asked(conn, card_id: int, step):
    """The card as `step` asked it, in his copy's numbering (reading.shown). Asked with
    options, it reads as a multiple-choice card whose answer is the right option. The
    explanation then starts with the card's own answer, which he will be asked to recall."""
    card = reading.shown(conn, store.get_card(conn, card_id))
    tap = of(step)
    if tap is None:
        return card
    notes = [card["explanation"]] if card["explanation"] else []
    if grading._norm(tap["answer"]) != grading._norm(card["answer"]):
        notes.insert(0, f"The full answer: {card['answer']}")
    return dict(card) | {
        "kind": "mc",
        "prompt": tap["prompt"],
        "answer": tap["answer"],
        "options": json.dumps(tap["options"]),
        "idea_units": "[]",
        "explanation": "\n\n".join(notes),
    }
