"""One model call grades an answer pass, fail, or unclear with a follow-up question."""

import json

from fsrs import Rating

from learn import llm
from learn.writing import PLAIN

PROMPT_VERSION = "grade-v12"
# A rewrite flag's reason when an answer was right under another reading of its question.
SECOND_READING = "second reading: "
# A reading's text that means there is none, even with has_other_reading true.
NO_READING = {
    "",
    "null",
    "none",
    "nil",
    "n/a",
    "na",
    "no",
    "not applicable",
    "no other reading",
    "no second reading",
    "no other reasonable reading",
}

# docs/grading-rule.md is the rule, and only Kennedy can change it. After editing any prompt,
# run scripts/grade_examples.py and commit the saved run, or CI fails.
RULES = (
    """Rules:
- Pass means the answer gives the main point the question asks for, in any wording.
- An answer about a different concept fails, even if what it says is true. So does a true
  remark on the topic that doesn't answer the question, or one that only restates the
  question. Example: Q "Why does reassigning math.sqrt affect other files?" A "because Python
  is dynamic" fails: true, but it doesn't say why other files are affected.
- Extra correct material earns nothing.
- Extra wrong material counts against: a wrong claim about the same idea fails the answer.
- For code, line-by-line narration ("it sets x, then loops...") doesn't give the purpose
  ("it retries until the lock is free"). When the question asks for the purpose, it is unclear.
- Paraphrase is fine: judge meaning, not wording. A unit is present when the answer states
  its substance in other words, even plainly. Example: Q "Why does reassigning math.sqrt
  change behavior in files you didn't edit?" unit "calls look up sqrt on the shared math
  module object" is present in "The code and math is shared between files."
- Only what the question asks for is required. Names, terms, examples and contrast cases in
  the reference that the question doesn't ask about are not required. A unit that bundles
  one in is present once the answer states the part the question asks for, in plain or rough
  words. Example: Q "What is a duvet cover?" unit "a removable washable fabric case for a
  duvet" is present in "the cloth bag you put a duvet in"."""
    + PLAIN
)

TUTOR = """
After grading, only if a wrong answer reveals a specific conceptual mix-up, add
"tutor_question" for optional practice after the correction. Ask one short question
that applies the distinction to a fresh, concrete example. For a stack confused with
a queue, try "You push A and then B onto a stack. Which comes off first, and why?"
Don't give away the answer or repeat the card or a grading follow-up. Omit this
field for a simple fact, spelling slip, nonanswer or another valid reading."""

RECALL = (
    """You grade one free-recall answer.
{rules}

Question: {prompt}
Reference answer: {answer}
Required idea units:
{units}
Answer given: {given}

First decide, for each idea unit, whether the question's wording asks for it (asked). Read
the question alone, as someone who hasn't seen the reference. Would a fair tutor say that an
answer without this idea hasn't answered the question?
asked true: the main point, and every part the wording calls for. "How do X and Y differ?"
  asks for both sides, "which two cases?" for both, "what and why?" for the reason too. A
  "why" asks for the direct reason: when units are steps of one explanation, only the step
  that answers the question is asked, and the steps behind it are details. When units are
  separate reasons that each answer a "why" alone, one complete reason is enough unless the
  wording asks for more ("which two reasons", "what are the reasons"): only the reason the
  answer comes closest to giving, or else the first, is asked, and the others are details.
asked false: a detail that only adds to a complete answer, such as a name, an example, a
  flag or prefix, how a stated cause works underneath, what lies behind it or follows from it,
  or a contrast case the wording never mentions.
At least one unit is always asked. Except for separate reasons, don't let the answer given
change what is asked.
Then decide whether the answer states each unit (present) or not (absent). In each mark,
copy the unit's text exactly as it is listed above.
Then give one verdict, where a missing detail never counts against the answer:
pass: every asked idea unit is present and there is no wrong claim about them.
unclear: a real start on the answer that doesn't show whether he knows the rest. It gives one
  part of a question that asks for more, or a vague version of the right idea, such as "some
  kind of lock" for "What is a mutex?"
fail: a wrong claim about the idea, an answer about a different concept, a remark that
  doesn't answer the question, a blank, or a non-answer such as "I don't know".
Unsure between pass and unclear: unclear. Unsure between unclear and fail: unclear.
For unclear or fail, give just the missing asked idea or correction in one short sentence.
Aim for 12 words. Skip grading commentary. The learner sees the reference answer.
Never give a missing detail as the correction: with every asked unit present and nothing
wrong, the verdict is pass.
For a pass or another valid reading, set "note" to "".
Second reading: when the answer doesn't pass but is right under another reasonable reading
of the question's wording, give that reading in other_reading: name the words that can be
read two ways (which approach, which code, which version) and what the answer took them to
mean. The wording must really allow that reading. An answer wrong under every reading, or
about a different concept, has none: has_other_reading false, other_reading null.

For any verdict but fail, when an asked unit is absent and there is no second reading, write
one short follow-up question. It tests only that unit, can be answered in a few words, and
neither states nor hints at the unit. If several are absent, pick the one that matters most to
the question. Example: Q "Why does a type -> item ID -> setting folder tree fight you when you
want peak value for every item at one setting?" A "You walk each directory, collect the data at the bottom, and regroup it."
Missing unit "the tree fixes one grouping order". Follow-up: "Is peak value per item type easy
or hard in that tree?" expects "easy: the tree already groups by type".

Reply with only a JSON object:
{{"idea_units": [{{"unit": "...", "asked": true, "present": true}}],
  "verdict": "pass|unclear|fail",
  "note": "a short correction or an empty string",
  "has_other_reading": true or false, "other_reading": null or "..."}}
For a follow-up, add "probe": {{"unit": "the missing unit as listed", "question": "...",
  "expects": "what a reply that knows the unit says"}}. Omit unused fields.

After grading the original answer, consider its clarity separately. If a correct or
partly correct explanation is hard to follow, add "clarity": {{"rewrite": "...", "tip": "..."}}.
Rewrite the learner's own point in one direct sentence. Keep their meaning, examples
and uncertainty. Don't fill in missing ideas, copy the reference or correct facts here.
In one short tip, name a specific edit and how it helps the reader. For example, for
"It checks the file and then if it changed it reads it again, the app does", try
"The app checks the file and rereads it only if it changed." and "Naming the app first makes it
clear who checks the file." Use the learner's language and plain text.
Omit clarity for already clear answers, names or values alone, nonanswers, false claims,
another valid reading, or when you can't improve the wording without changing the idea.
Wording alone must never lower the recall verdict."""
    + TUTOR
)

SAME_VALUE = (
    """Does this answer mean the same value as the reference, for this question?
Differences in wording, case, punctuation or format don't matter ("Zero", "zero." and "0" are
the same); a different number, outcome or value does.
Question: {prompt}
Reference answer: {answer}
Answer given: {given}
Second reading: when it is not the same but is right under another reasonable reading of
the question's wording, give that reading in other_reading: name the words that can be read
two ways (which approach, which code, which version) and what the answer took them to mean.
The wording must really allow that reading. An answer wrong under every reading has none:
has_other_reading false, other_reading null.
Give the correction in one short sentence. Leave reason empty for a match.
Reply with only a JSON object: {{"same": true or false, "reason": "...",
  "has_other_reading": true or false, "other_reading": null or "..."}}"""
    + PLAIN
)

WRONG_PICK = (
    """A multiple-choice answer picked an option other than the intended one.
Question: {prompt}
Options: {options}
Intended option: {answer}
Option picked: {given}
Is the picked option right under another reasonable reading of the question's wording? If so,
give that reading in other_reading: name the words that can be read two ways (which approach,
which code, which version) and what the pick took them to mean. The wording must really allow
that reading. A pick wrong under every reading has none: has_other_reading false,
other_reading null.
Reply with only a JSON object: {{"has_other_reading": true or false,
  "other_reading": null or "..."}}"""
    + TUTOR
    + PLAIN
)

NO_UNITS = """(none listed: first name the 1 to 3 ideas the question's wording asks for, as the
reference states them, and mark those)"""


def _norm(text):
    return " ".join(text.casefold().strip().strip(".").split())


def _unmarked(units, marks) -> list:
    """The required units the marks don't show as stated. A unit is stated only when a mark
    names it present and none names it absent: a renamed or self-contradicting reply can't
    be read, and must not raise the grade."""
    seen = {}
    for m in marks:
        seen.setdefault(_norm(m["unit"]), set()).add(m["present"])
    return [u for u in units if seen.get(_norm(u)) != {True}]


def _listed(units, marks) -> list:
    """The card's units; with none listed, the ideas the grader named, each once by name as
    `_unmarked` matches them."""
    if units:
        return units
    named = {}
    for m in marks:
        named.setdefault(_norm(m["unit"]), m["unit"])
    return list(named.values())


def _required(units, marks) -> list:
    """The listed units the question asks for. Only marks that all say asked false make a
    unit a detail, so a malformed, missing or contradicting mark keeps it required. A question
    asks for something: when every unit is marked a detail, all of them stay required."""
    units = _listed(units, marks)
    asked = {}
    for m in marks:
        asked.setdefault(_norm(m["unit"]), []).append(m.get("asked") is not False)
    return [u for u in units if any(asked.get(_norm(u), [True]))] or units


def missing_details(units, marks) -> list:
    """The listed units the answer left out that the question doesn't ask for: shown as an
    addition, never held against the answer."""
    required = {_norm(u) for u in _required(units, marks)}
    return [
        u for u in _unmarked(_listed(units, marks), marks) if _norm(u) not in required
    ]


def _text(value) -> str:
    """A grader's note; "" when it isn't text, so no "None" or repr is shown."""
    return value if isinstance(value, str) else ""


def clarity_feedback(value, given, reference=""):
    """Keep only a short, distinct rewrite and an actionable tip."""
    if not isinstance(value, dict) or len(given.split()) < 3:
        return None
    rewrite = " ".join(_text(value.get("rewrite")).split())
    tip = " ".join(_text(value.get("tip")).split())
    if len(rewrite) > 240 or len(tip) > 140:
        return None
    if not any(map(str.isalnum, rewrite)) or not any(map(str.isalnum, tip)):
        return None
    seen = {_norm(given), _norm(reference), "", "null", "none", "n/a"}
    if _norm(rewrite) in seen or _norm(tip) in seen | {_norm(rewrite)}:
        return None
    return {"rewrite": rewrite, "tip": tip}


def _wording_advice(reply, given, reference):
    advice = clarity_feedback(reply.get("clarity"), given, reference)
    return {"clarity": advice} if advice else {}


def _marks(r1, units) -> list:
    """Stage one's idea-unit marks. A malformed mark means the grader can't be trusted
    here: he grades it himself."""
    marks = r1["idea_units"]
    if not isinstance(marks, list):
        raise TypeError("the grader's idea_units is not a list")
    if not all(
        isinstance(m, dict)
        and isinstance(m.get("unit"), str)
        and isinstance(m.get("present"), bool)
        for m in marks
    ):
        raise ValueError("the grader returned a malformed idea-unit mark")
    if units and not marks:
        raise ValueError("the grader marked no idea unit")
    return marks


def _reading(r) -> str:
    """The second reading in a grader's reply, on one line; "" unless the grader says there
    is one with has_other_reading true, whatever other_reading's text ("There is no other
    reading."), and "" too when that text is a placeholder such as "null" or "N/A"."""
    if not isinstance(r, dict) or r.get("has_other_reading") is not True:
        return ""
    other = r.get("other_reading")
    other = " ".join(other.split()) if isinstance(other, str) else ""
    return "" if _norm(other).strip("()-") in NO_READING else other


def _reading_checked(reply, matched=False) -> bool:
    """A miss needs an explicit answer about ambiguity before a repair can be saved."""
    return matched or (
        reply.get("has_other_reading") is False
        and "other_reading" in reply
        and reply["other_reading"] is None
    )


def _another(other, reason) -> dict:
    """Right under `other`, another reading of the question: a pass, the question's fault."""
    return {
        "proposed": Rating.Good,
        "reading_checked": True,
        "other_reading": other,
        "reason": f"Right under another reading: {other} {reason}".strip(),
    }


def _exact(card, given) -> dict:
    if _norm(given) == _norm(card["answer"]):
        return {
            "proposed": Rating.Good,
            "reason": "Exact match.",
            "reading_checked": True,
        }
    try:
        r, model = llm.ask(
            SAME_VALUE.format(prompt=card["prompt"], answer=card["answer"], given=given)
        )
        if not isinstance(r["same"], bool):
            raise TypeError("the grader's same is not true or false")
    except Exception as e:  # noqa: BLE001 -- a failed proposal should not end the session
        return {"proposed": None, "reason": f"(no proposal: {e})"}
    reason, other = _text(r.get("reason")), not r["same"] and _reading(r)
    if other:
        return {"model": model} | _another(other, reason)
    return {
        "model": model,
        "proposed": Rating.Good if r["same"] else Rating.Again,
        "reading_checked": _reading_checked(r, r["same"]),
        "reason": reason,
    }


def _tutor_question(reply, card, given):
    question = " ".join(_text(reply.get("tutor_question")).split())
    if (
        0 < len(question) <= 180
        and question.endswith("?")
        and question.count("?") == 1
        and question.isprintable()
        and any(c.isalpha() for c in question)
        and _norm(question.rstrip("?"))
        not in {
            _norm(text.rstrip("?")) for text in (card["prompt"], card["answer"], given)
        }
    ):
        return {"tutor_question": question}
    return {}


def _mc(card, given) -> dict:
    """Only a wrong pick asks the model, for a second reading; without one, or if the model
    fails, it stays Again."""
    if given == card["answer"]:
        return {
            "proposed": Rating.Good,
            "reason": "Correct choice.",
            "reading_checked": True,
        }
    out = {"proposed": Rating.Again, "reason": "Not the right option."}
    try:
        r, model = llm.ask(
            WRONG_PICK.format(
                prompt=card["prompt"],
                options="; ".join(json.loads(card["options"] or "[]")),
                answer=card["answer"],
                given=given,
            )
        )
    except Exception:  # noqa: BLE001 -- the rule grade stands without the model
        return out
    if not isinstance(r, dict):
        return out
    other = _reading(r)
    if other:
        return {"model": model} | _another(other, out["reason"])
    out["reading_checked"] = _reading_checked(r)
    return out | _tutor_question(r, card, given)


def _follow_up(reply, unmarked) -> dict | None:
    """The grader's one question about an asked idea the answer left out: {unit, question,
    expects, prompt_version}. None when it wrote none that can be asked."""
    r = reply.get("probe")
    if not isinstance(r, dict):
        return None
    name, question = _norm(_text(r.get("unit"))), _text(r.get("question")).strip()
    unit = next((u for u in unmarked if _norm(u) == name), None)
    if unit is None or not question:
        return None
    return {
        "unit": unit,
        "question": question,
        "expects": _text(r.get("expects")),
        "prompt_version": PROBE_VERSION,
    }


def grade(card, given: str) -> dict:
    """Propose a grade for an answer to `card` (a cards row).

    Returns {proposed: Good|Again|None, reason, idea_units, model, prompt_version,
    other_reading, probe} and optional clarity feedback.
    `proposed` is None when the grader failed, so a person must grade.
    `probe` is set for an unclear answer: one follow-up question. `proposed` is then Again,
    the grade if it goes unanswered. An unclear answer without a usable one passes.
    `reading_checked` is true for a match or a conclusive check of another reading.
    `other_reading` is set when the answer misses but is right under another reasonable
    reading of the question: the question's fault, so Good, not Again.
    """
    out = {
        "idea_units": None,
        "model": "rule",
        "prompt_version": PROMPT_VERSION,
        "other_reading": None,
        "reading_checked": False,
        "probe": None,
    }
    given = given.strip()
    if not given:
        return out | {"proposed": Rating.Again, "reason": "No answer given."}
    if card["kind"] == "mc":
        return out | _mc(card, given)
    if card["kind"] == "exact":
        return out | _exact(card, given)
    units = json.loads(card["idea_units"])
    try:
        r1, model = llm.ask(
            RECALL.format(
                rules=RULES,
                prompt=card["prompt"],
                answer=card["answer"],
                units="\n".join(f"- {u}" for u in units) or NO_UNITS,
                given=given,
            )
        )
        marks = _marks(r1, units)
        out |= {"idea_units": marks, "model": model}
        verdict = str(r1["verdict"]).strip().lower()
        if verdict not in ("pass", "unclear", "fail"):
            raise ValueError(f"unknown verdict {verdict!r}")
        # With no units listed, the ideas the grader named are the ones asked for.
        unmarked = _unmarked(_required(units, marks), marks)
        reason = _text(r1.get("note"))
        out["reading_checked"] = _reading_checked(r1, verdict == "pass")
        if other := verdict != "pass" and _reading(r1):
            return out | _another(other, reason)
    except Exception as e:  # noqa: BLE001 -- a failed proposal should not end the session
        return out | {"proposed": None, "reason": f"(no proposal: {e})"}
    # A pass whose own marks say a part is missing is unclear too.
    if verdict != "fail":
        out["probe"] = _follow_up(r1, unmarked)
    missed = verdict == "fail" or out["probe"]
    out["proposed"] = Rating.Again if missed else Rating.Good
    out["reason"] = reason
    if missed:
        out |= _tutor_question(r1, card, given)
    if verdict != "fail":
        out |= _wording_advice(r1, given, card["answer"])
    return out


PROBE_VERSION = "probe-v3"

PROBE_CHECK = """A learner was asked a follow-up question to see whether he knows one idea unit
his answer left out. Does his reply show he knows it? Judge meaning, not wording: a short or
plain reply that gets it right counts, even said with "prob" or "I think". A wrong or blank
reply, or one that gives no answer ("maybe", "I don't know"), doesn't.
Card question: {prompt}
Reference answer: {answer}
Original answer: {given}
Idea unit: {unit}
Follow-up question: {question}
A reply that knows it says: {expects}
His reply: {reply}
Reply with only a JSON object: {{"knows": true or false, "reason": "one line"}}"""


def check_probe(card, p: dict, given: str, reply: str) -> bool:
    """Whether his reply to the follow-up shows the idea the answer `given` left out."""
    r, _ = llm.ask(
        PROBE_CHECK.format(
            prompt=card["prompt"],
            answer=card["answer"],
            given=given,
            unit=p["unit"],
            question=p["question"],
            expects=p["expects"],
            reply=reply.strip(),
        )
    )
    if not isinstance(r.get("knows"), bool):
        raise TypeError("the follow-up check's knows is not true or false")
    return r["knows"]
