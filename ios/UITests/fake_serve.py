"""Synthetic learn server for FlowTests: the real API and session engine, a fake LLM.

usage: LEARN_DB=/tmp/x.db uv run python ios/UITests/fake_serve.py <port> [--seed]
Writing a lesson takes LESSON_DELAY seconds (default 20), so "writing" is visible.
Grading waits GRADE_DELAY seconds (default 6) so the "grade pending" state is visible.
An answer passes when it shares at least 40% of the reference's longer words.
"I don't get this" waits REEXPLAIN_DELAY seconds (default 3) so its loading state is visible.
An answer containing "honestly" makes the grader fail, which asks for a manual grade.
Transcribing a spoken answer waits TRANSCRIBE_DELAY seconds (default 3) so it is visible;
the first transcription fails, so the error is too, and the second hears nothing. After
that any audio louder than silence is heard as HEARD.
With --seed it also seeds fake_book's book, read to Vol. I, ch. 6, and serves on <port>+1 a
second database whose book has no bookmark yet, for joining mid-book.
A word lookup waits LOOKUP_DELAY seconds (default 2; four times that for "entail") and knows the words in MEANINGS; any
other word fails, so the error shows. A word said with no question step is heard as SAID.
POST /test/lose-sessions forgets every session, as a reset database would.
POST /test/idle-sessions leaves every session idle for an hour, so the server takes back the card
on screen.
POST /test/budget sets the review budget; POST /test/lesson-ahead adds or removes a stand-in lesson.
POST /test/review-cards adds two due review cards whose Why is long.
POST /test/long-card adds a due review card whose question is 60 words long.
POST /test/two-part-card adds a due review card that asks two things.
POST /test/follow-up-card adds a due review card. An answer that says "own name" leaves out one
of its two ideas and gets a follow-up question; a reply that says "billing.now" is right. Checking
the reply waits PROBE_DELAY seconds (default 4).
POST /test/ping sends the simulator SIM_UDID a one-card notification for the newest of those cards.
POST /test/upcoming-down makes GET /reviews/upcoming fail, or work again.
POST /test/slow-next makes every POST /sessions/<id>/next take that many seconds longer.
POST /test/fail-transcription makes the next transcription fail, outside the count above.
POST /test/quit stops the server.
POST /test/reason-cards adds two due review cards and a due book card for "I don't get this"'s
reasons; POST /test/reasons answers with the reasons logged, the cards flagged unclear and
the cards added from a reply.
No course is active until POST /test/course starts a stand-in one, whose lesson is GET /test/lesson;
its Finish button, POST /test/lesson-done, finishes lesson 1. GET /test/flaky fails every other time.
GET /test/embedded is the page in the lesson's frame.
"""

import json
import os
import plistlib
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
from datetime import date, timedelta, datetime, timezone

port = int(sys.argv[1])
# The mini has a real local correction model. A path that isn't absolute turns it off.
os.environ["LEARN_CORRECTION_MODEL"] = "off"
from fsrs import Rating  # noqa: E402
from learn import api, checks, courses, lessons, llm, session, speech, store, streak  # noqa: E402
import fake_book  # noqa: E402

if os.environ.get("FAKE_NOW"):  # a fixed clock: tests of the seed at any hour
    FIXED = datetime.fromisoformat(os.environ["FAKE_NOW"]).astimezone(timezone.utc)
    store.now = lambda: FIXED

DOCS = "https://docs.python.org/3/library/unittest.mock.html"
PAGE = """<p>patch() works by (temporarily) changing the object that a name points to with
another one. There can be many names pointing to any individual object, so for patching to
work you must ensure that you patch the name used by the system under test.</p>
<p>The basic principle is that you patch where an object is looked up, which is not
necessarily the same place as where it is defined.</p>
<p>If a module does from a import SomeClass, it has its own reference to SomeClass and you
must patch the name in that module. If it does import a, the lookup a.SomeClass happens at
call time, so patching a.SomeClass works.</p>
<p>patch.object patches the named member (attribute) on an object with a mock object.</p>
<p>patch() can be used as a decorator, class decorator or a context manager.</p>
<p>Auto-speccing creates mock objects that have the same attributes and methods as the
objects they are replacing.</p>"""

KNOWN = "unittest.mock.patch.object"  # seeded as known: its item opens with a guess
PIECES = [
    "a patch rebinds one name",
    "from-imports copy the reference",
    "module imports look attributes up at call time",
    "which import style a patch reaches",
    "patch.object takes the object itself",
    "when patch.object is handier",
    "patch as a decorator or context manager",
    "autospec keeps the real signature",
]
LESSON = {
    "pieces": PIECES,
    "items": [
        {
            "title": "Where a patch must point",
            "kind": "conceptual",
            "pieces": [0, 1],
            "cards": [
                "Patch a name where it is looked up, not where it is defined.",
                "`from clock import now` copies a reference into `billing`. After that, `billing.now` "
                "and `clock.now` are two separate names pointing at the same function.\n\n"
                "```python\n# billing.py\nfrom clock import now\n\ndef charge(order):\n    order.paid_at = now()\n```\n\n"
                "Replacing `clock.now` changes one name. `billing` still holds the other.",
            ],
            "worked_example": "",
            "synthesis": "",
            "questions": [
                {
                    "type": "free",
                    "about": 1,
                    "prompt": 'Your test does `patch("clock.now")`, but `billing.charge()` still stamps the '
                    "real time. Why, and what should it patch instead?",
                    "answer": "`from clock import now` gave billing its own name for the function. Patching "
                    "`clock.now` doesn't touch it. Patch `billing.now`.",
                    "idea_units": [
                        "billing holds its own reference to now",
                        "patch billing.now, where it is looked up",
                    ],
                    "source_url": DOCS,
                    "source_span": "you patch where an object is looked up",
                    "explanation": "Imported names can be patched fine. The catch is that there are two names. "
                    "`patch` swaps one attribute on one module object, so it has to be the module "
                    "your code reads from.",
                },
                {
                    "type": "free",
                    "about": 0,
                    "prompt": "In one sentence, which name should a patch replace?",
                    "answer": "The name the code under test looks up when it runs.",
                    "idea_units": ["the name the code under test looks up"],
                    "source_url": DOCS,
                    "source_span": "patch the name used by the system under test",
                    "explanation": "patch rebinds one name; only lookups through that name see the mock.",
                },
            ],
        },
        {
            "title": "Module imports look up late",
            "kind": "conceptual",
            "pieces": [2, 3],
            "cards": [
                "`import requests` binds the module, and `requests.get` is read on each call.",
                "So patching `requests.get` reaches every caller that goes through the module.",
            ],
            "worked_example": "",
            "synthesis": "",
            "questions": [
                {
                    "type": "free",
                    "about": 1,
                    "prompt": "A test patches `requests.get` but `sync.py` did `import requests`. Does the "
                    "patch reach `sync.fetch()`? Why?",
                    "answer": "Yes. `import requests` keeps a reference to the module, and `requests.get` is "
                    "read on each call, so the patched attribute is what runs.",
                    "idea_units": [
                        "lookup goes through the module at call time",
                        "so the patched attribute runs",
                    ],
                    "source_url": DOCS,
                    "source_span": "the lookup a.SomeClass happens at call time",
                    "explanation": "The module object is shared; its attribute is what patch replaces.",
                    "pre": True,
                    "guess": {
                        "options": [
                            "Yes: lookup is at call time",
                            "No: the module copied get at import",
                            "Just when patched before the import",
                        ],
                        "answer": "Yes: lookup is at call time",
                    },
                },
                {
                    "type": "mc",
                    "about": 0,
                    "prompt": 'Which import style lets `patch("requests.get")` reach the caller?',
                    "options": [
                        "import requests",
                        "from requests import get",
                        "from requests import get as fetch",
                    ],
                    "answer": "import requests",
                    "idea_units": [],
                    "source_url": DOCS,
                    "source_span": "patching a.SomeClass works",
                    "explanation": "Only the module import looks the attribute up at call time.",
                },
            ],
        },
        {
            "title": "patch.object",
            "kind": "fact",
            "pieces": [4, 5],
            "concept": KNOWN,
            "cards": [
                '`patch.object(target, "name")` patches one attribute on an object you already hold.'
            ],
            "worked_example": "",
            "synthesis": "",
            "questions": [
                {
                    "type": "exact",
                    "about": 0,
                    "prompt": "You hold a module object in a variable. Which helper swaps one of its attributes for a mock?",
                    "answer": "patch.object",
                    "idea_units": [],
                    "source_url": DOCS,
                    "source_span": "patch.object patches the named member",
                    "explanation": 'patch.object(obj, "attr") swaps obj.attr.',
                    "guess": {
                        "options": [
                            "setattr(obj, name, mock)",
                            "patch.object",
                            "patch.dict",
                        ],
                        "answer": "patch.object",
                    },
                },
                {
                    "type": "free",
                    "about": 0,
                    "prompt": "When is `patch.object` handier than `patch` with a dotted string?",
                    "answer": "When you already hold the object, so you don't have to spell out its import path.",
                    "idea_units": ["you already hold the object"],
                    "source_url": DOCS,
                    "source_span": "patches the named member (attribute) on an object",
                    "explanation": "It skips resolving a dotted path.",
                },
            ],
        },
    ],
}


FOLLOW_UP = [
    {
        "title": "Scoping a patch",
        "kind": "fact",
        "pieces": [0, 1],
        "cards": [
            "`patch` works as a decorator or as a `with` block; either way it undoes itself.",
            "`autospec=True` builds the mock from the real object, so wrong calls fail.",
        ],
        "worked_example": "",
        "synthesis": "",
        "questions": [
            {
                "type": "free",
                "about": 0,
                "prompt": "Why prefer `with patch(...)` over assigning a mock to the attribute yourself?",
                "answer": "The context manager restores the original attribute when the block ends.",
                "idea_units": ["it restores the original afterwards"],
                "source_url": DOCS,
                "source_span": "patch() can be used as a decorator",
                "explanation": "Manual assignment leaks the mock into later tests.",
            },
            {
                "type": "free",
                "about": 1,
                "prompt": "A mock accepts a call with the wrong arguments and the test passes. What option stops that?",
                "answer": "autospec=True, so the mock has the same signature as the object it replaces.",
                "idea_units": ["autospec copies the real signature"],
                "source_url": DOCS,
                "source_span": "same attributes and methods as the objects they are replacing",
                "explanation": "An autospecced mock raises TypeError on a bad call.",
            },
        ],
    }
]


def words(text):
    return {w for w in re.findall(r"[a-z_.]+", text.lower()) if len(w) > 3}


MEANINGS = {
    "entail": "To settle an estate so it passes down a fixed line of heirs and can't be sold or left elsewhere.",
    "caprice": "A sudden, unaccountable change of mind or mood; acting on whim.",
    "tolerable": "Fairly good; passable, but no more than that.",
    "felicity": "Great happiness, or a source of it.",
}


def fake_ask(prompt, search=False):
    import copy

    if prompt.startswith("Explain a word as a novel uses it"):
        word = re.search(r'looked up "(.*?)"', prompt)[1]
        # "entail" takes longer, so its loading state is on screen for the screenshot.
        time.sleep(
            float(os.environ.get("LOOKUP_DELAY", "2")) * (4 if word == "entail" else 1)
        )
        if word.lower() not in MEANINGS:
            raise RuntimeError("synthetic model outage")
        return {"meaning": MEANINGS[word.lower()]}, "fake"
    if prompt.startswith("Find the primary sources"):
        return {"urls": [DOCS]}, "fake"
    if prompt.startswith("You write a short lesson"):
        time.sleep(float(os.environ.get("LESSON_DELAY", "20")))
        if "The essential pieces are already listed" in prompt:
            given = json.loads(re.search(r"already listed: (\[.*?\])\n", prompt)[1])
            return {"pieces": given, "items": copy.deepcopy(FOLLOW_UP)}, "fake"
        return copy.deepcopy(LESSON), "fake"
    if prompt.startswith("You check a lesson"):
        return {"fixes": []}, "fake"
    if prompt.startswith("Work out the answer"):
        return {"result": ""}, "fake"
    if prompt.startswith("You grade one"):
        time.sleep(float(os.environ.get("GRADE_DELAY", "6")))
        given = re.search(r"^Answer given: (.*)$", prompt, re.M)[1]
        if "honestly" in given.lower():
            raise RuntimeError("synthetic grader outage")
        ref = re.search(r"^Reference answer: (.*)$", prompt, re.M)[1]
        if ref == FOLLOW_UP_CARD["answer"] and "own name" in given:
            has, lacks, _ = FOLLOW_UP_CARD["idea_units"]
            return {
                "idea_units": [
                    {"unit": has, "present": True},
                    {"unit": lacks, "present": False},
                    {"unit": DETAIL, "asked": False, "present": False},
                ],
                "verdict": "unclear",
                "note": "The test has to replace the name billing looks up.",
                "probe": {
                    "unit": lacks,
                    "question": "So which name should the test patch?",
                    "expects": "billing.now",
                },
            }, "fake"
        units = re.findall(
            r"^- (.*)$",
            prompt.split("Required idea units:")[1].split("Answer given:")[0],
            re.M,
        )
        ok = len(words(given) & words(ref)) >= 0.4 * len(words(ref))
        return {
            "idea_units": [
                {"unit": u, "asked": u != DETAIL, "present": ok} for u in units
            ],
            "verdict": "pass" if ok else "fail",
            "note": "Names the mechanism."
            if ok
            else "Misses that the module holds its own name.",
        }, "fake"
    if prompt.startswith("A learner was asked a follow-up question"):
        time.sleep(float(os.environ.get("PROBE_DELAY", "4")))
        reply = re.search(r"^His reply: (.*)$", prompt, re.M)[1]
        return {"knows": "billing.now" in reply, "reason": "checked"}, "fake"
    if prompt.startswith("This answer already passed"):
        return {"grade": "good", "reason": "fine"}, "fake"
    if prompt.startswith("Check one review card"):  # the model atomicity check
        # Only the two-part card (and its rewordings) asks two things; the lesson's cards pass.
        asked = re.search(r"^Question: (.*)$", prompt, re.M)[1]
        two_part = "patching clock.now miss it" in asked and checks.two_part(asked)
        return {"two_part": two_part, "unasked": [], "reason": "checked"}, "fake"
    if prompt.startswith(
        (
            "Explain this",
            "Explain the answer",
            "Reword this",
            "Write a contrast",
            "Go deeper",
            "Answer his question",
        )
    ):
        time.sleep(float(os.environ.get("REEXPLAIN_DELAY", "3")))
    if prompt.startswith("Explain this lesson card three other ways"):
        return {
            "scenario": "Say `billing.py` runs `from clock import now` at import. Python stores "
            'that function as `billing.now`. Later `patch("clock.now")` rebinds only '
            "`clock.now`, so `charge()` still stamps the real time.",
            "analogy": "Two phones each save a contact for the same person. Editing the "
            "number in one phone leaves the other phone dialing the old one.",
            "prerequisite": "A Python name is a label in one namespace, not the object. Two "
            "modules can each hold a label for the same function.",
        }, "fake"
    if prompt.startswith("Reword this practice question once"):
        if "requests.get" in prompt:
            return {
                "rewrite": "Put plainly: your test swaps out `requests.get`. Later `sync.fetch()` "
                "calls `requests.get(url)`. Which function runs, the swapped one or the original?"
            }, "fake"
        asked = re.search(
            r"^Practice question: (?:Reason (?:long |two-part )?card [\d.]+: )?(.*)$",
            prompt,
            re.M,
        )[1]
        asked = " ".join(
            asked.split()[: lessons.REWORD_WORDS - 2]
        )  # within the rewording's limit
        return {"rewrite": f"Put plainly: {asked[0].upper()}{asked[1:]}"}, "fake"
    if prompt.startswith("Explain the answer to this practice question"):
        return {
            "why": "Picture `sync.fetch()` running: it evaluates `requests.get` right then, "
            "reading the attribute off the shared module object, which the patch replaced.",
            "wrong": ""
            if "Grade: passed" in prompt
            else "Your answer treats the import as a copy of `get`; only a from-import copies.",
            "background": {
                "prompt": "What does `import requests` bind in the importing module?",
                "answer": "The name `requests`, bound to the module object itself.",
                "idea_units": ["the module object"],
            },
        }, "fake"
    if prompt.startswith("Write a contrast case"):
        return {
            "prompt": "`report.py` did `import clock` and calls `clock.now()`. Why does patching "
            "`clock.now` reach it, when it misses code that ran `from clock import now`?",
            "answer": "It looks `now` up on the shared module at call time; the from-import "
            "copied its own name before the patch.",
            "idea_units": ["looks the attribute up on the module at call time"],
        }, "fake"
    if prompt.startswith("Go deeper on one explanation"):
        return {
            "explanation": "Step 1: `from clock import now` runs once. Step 2: it copies the "
            "function into `billing` under the name `now`. Step 3: `patch` changes "
            "`clock.now` only. Step 4: `charge()` reads `billing.now`: the original."
        }, "fake"
    if prompt.startswith("Answer his question about a card"):
        return {
            "explanation": "Because `billing` never reads `clock.now` again after import: it "
            "reads its own name, so patch the name `billing` reads."
        }, "fake"
    raise RuntimeError(f"unexpected prompt: {prompt[:60]}")


HEARD = "the context manager restores the original attribute when the block ends."
SAID = "Caprice."  # a word to look up, as Whisper writes one on its own
transcriptions = []
fail_transcription = False


def fake_whisper(samples, prompt):
    global fail_transcription
    if fail_transcription:
        fail_transcription = False
        time.sleep(float(os.environ.get("TRANSCRIBE_DELAY", "3")))
        raise RuntimeError("synthetic model outage")
    # The book's spoken recall answer, and a word to look up (no step, so no prompt):
    # outside the count below.
    if "knighthood" in prompt or not prompt:
        time.sleep(float(os.environ.get("TRANSCRIBE_DELAY", "3")))
        return [
            {
                "text": " " + (fake_book.HEARD if prompt else SAID),
                "no_speech_prob": 0.01,
                "compression_ratio": 1.3,
                "avg_logprob": -0.2,
                "start": 0.0,
                "end": len(samples) / speech.RATE,
            }
        ]
    # A spoken answer, or the reply to a follow-up: outside the count too.
    said = {
        "Follow-up card": "billing.now",
        "Polish card": "billing.now, because billing holds its own reference.",
        "Reason long card": "billing.now, the name billing looks up.",
    }
    if heard := next((h for card, h in said.items() if card in prompt), None):
        time.sleep(float(os.environ.get("TRANSCRIBE_DELAY", "3")))
        return [
            {
                "text": " " + heard,
                "no_speech_prob": 0.01,
                "compression_ratio": 1.3,
                "avg_logprob": -0.2,
                "start": 0.0,
                "end": len(samples) / speech.RATE,
            }
        ]
    transcriptions.append(prompt)
    time.sleep(float(os.environ.get("TRANSCRIBE_DELAY", "3")))
    if len(transcriptions) == 1:
        raise RuntimeError("synthetic model outage")
    if len(transcriptions) == 2:
        return []
    return [
        {
            "text": " " + HEARD,
            "no_speech_prob": 0.01,
            "compression_ratio": 1.3,
            "avg_logprob": -0.2,
            "start": 0.0,
            "end": len(samples) / speech.RATE,
        }
    ]


llm.ask = fake_ask
speech.whisper = fake_whisper
DETAIL = "a from-import copies the name once, at import"  # not asked for
FOLLOW_UP_CARD = {
    "answer": "billing has its own name for the function, so the test should patch billing.now.",
    "idea_units": [
        "billing has its own name for the function",
        "the test should patch billing.now",
        DETAIL,
    ],
}
lessons.fetch_text = lambda url: PAGE if url == DOCS else ""


def lose_sessions(conn, body):
    """Every session gone, as after a reset database: the app's saved one 404s."""
    with conn:
        conn.execute("DELETE FROM book_sessions")
        n = conn.execute("DELETE FROM sessions").rowcount
    return 200, {"lost": n}


api.ROUTES.insert(
    0, ("POST", re.compile(r"^/test/lose-sessions$"), lose_sessions, "application/json")
)


def idle_sessions(conn, body):
    """Every session last seen an hour ago, and its open card taken back, as when a session
    starts on another device."""
    ago = (store.now() - timedelta(hours=1)).isoformat()
    with conn:
        n = conn.execute("UPDATE sessions SET last_seen_at = ?", (ago,)).rowcount
    session.recover(conn)
    return 200, {"idle": n}


api.ROUTES.insert(
    0, ("POST", re.compile(r"^/test/idle-sessions$"), idle_sessions, "application/json")
)


def set_budget(conn, body):
    """The review-time budget's starting minutes, which lessons and breaks share. FlowTests
    run many breaks and a lesson in one day, so it starts high; testBookBreak lowers it to
    see a break wait."""
    session.BUDGET_START = body["minutes"]
    return 200, {"minutes": session.BUDGET_START}


session.BUDGET_START = 1000
api.ROUTES.insert(
    0, ("POST", re.compile(r"^/test/budget$"), set_budget, "application/json")
)


def lesson_ahead(conn, body):
    """{"on": true} adds a ready lesson of one explain step, so a passed section's break
    waits for it ("opens later today"); {"on": false} removes it unserved."""
    with conn:
        if body["on"]:
            lid = conn.execute(
                "INSERT INTO lessons (target, context, created_at, status) VALUES"
                " ('A lesson ahead', '', ?, 'ready')",
                (store.now().isoformat(),),
            ).lastrowid
            iid = conn.execute(
                "INSERT INTO items (lesson_id, idx, title, kind) VALUES"
                " (?, 0, 'Stand-in', 'conceptual')",
                (lid,),
            ).lastrowid
            conn.execute(
                "INSERT INTO steps (lesson_id, kind, item_id) VALUES (?, 'explain', ?)",
                (lid, iid),
            )
        else:
            lid = conn.execute(
                "SELECT id FROM lessons WHERE target = 'A lesson ahead'"
            ).fetchone()[0]
            conn.execute("DELETE FROM steps WHERE lesson_id = ?", (lid,))
            conn.execute("DELETE FROM items WHERE lesson_id = ?", (lid,))
            conn.execute("DELETE FROM lessons WHERE id = ?", (lid,))
    return 200, {}


api.ROUTES.insert(
    0, ("POST", re.compile(r"^/test/lesson-ahead$"), lesson_ahead, "application/json")
)

LONG_WHY = (
    "Step 1: `from clock import now` runs once, when billing is imported. "
    "Step 2: it copies the function into billing under the name `now`. "
    'Step 3: `patch("clock.now")` rebinds the name in clock and nowhere else. '
    "Step 4: `charge()` reads `billing.now`, which still points at the original. "
    "Step 5: so patch `billing.now`, the name the code under test looks up. "
    "Step 6: the same holds for any from-import: the importer holds its own name."
)
adding = threading.Lock()


def review_cards(conn, body):
    """Two more due review cards with a long Why, so a test has a review session of its own
    whatever ran before it. The batch number comes from the cards already there, so it
    survives a restart on the same database."""
    with adding:
        n = (
            conn.execute(
                "SELECT COUNT(*) FROM cards WHERE prompt LIKE 'Polish card %'"
            ).fetchone()[0]
            // 2
            + 1
        )
        for i in (1, 2):
            cid = store.add_card(
                conn,
                f"Polish card {n}.{i}: which name should the test patch, and why?",
                "billing.now, because billing holds its own reference to the function.",
                "lesson:seed",
                explanation=LONG_WHY,
                idea_units=["billing holds its own reference"],
            )
            store.record_review(
                conn, cid, Rating.Good, "", at=noon(conn, 12), origin="lesson"
            )
    return 200, {"batch": n}


api.ROUTES.insert(
    0, ("POST", re.compile(r"^/test/review-cards$"), review_cards, "application/json")
)

REASON_CARDS = [
    (
        "after `from clock import now` in billing, which name should the test patch?",
        "billing.now, the name billing looks up.",
    ),
    (
        'which module\'s attribute does `patch("clock.now")` rebind?',
        "clock's attribute now, and no other name.",
    ),
]


def reason_cards(conn, body):
    """Two due review cards and a due card of fake_book's book, for the reason picker's flow.
    Numbered from the cards already there, like review_cards."""
    with adding:
        n = (
            conn.execute(
                "SELECT COUNT(*) FROM cards WHERE prompt LIKE 'Reason book card %'"
            ).fetchone()[0]
            + 1
        )
        for i, (prompt, answer) in enumerate(REASON_CARDS, 1):
            cid = store.add_card(
                conn,
                f"Reason card {n}.{i}: {prompt}",
                answer,
                "lesson:seed",
                explanation="Patch the name the code under test looks up.",
                idea_units=["the name the code looks up"],
            )
            store.record_review(
                conn, cid, Rating.Good, "", at=noon(conn, 12), origin="lesson"
            )
        cid = store.add_card(
            conn,
            f"Reason book card {n}: How did Sir William Lucas get his knighthood?",
            "He was knighted after an address to the King while mayor.",
            "Pride and Prejudice",
            idea_units=["an address to the King as mayor"],
        )
        section = conn.execute("SELECT id FROM book_sections WHERE idx = 0").fetchone()[
            0
        ]
        with conn:
            conn.execute(
                "INSERT INTO book_cards VALUES (?,?,?,?,?,?)",
                (cid, section, f"reason-{n}", "recall", 7, None),
            )
        store.record_review(
            conn, cid, Rating.Good, "", at=noon(conn, 12), origin="lesson"
        )
    return 200, {"batch": n}


LONG_CARD = (
    "a test module imports `billing`, and `billing` ran `from clock import now` at import, "
    'before the test; the test then applies `patch("clock.now")` as a '
    "decorator, calls `billing.charge(order)`, and finds the order stamped with the real time "
    "instead of the frozen one it set up, even though the patch raised no error: which "
    "name should it patch?"
)


def long_card(conn, body):
    """A due review card whose question runs to 60 words, for the answer box and Check answer
    under the keyboard."""
    with adding:
        n = (
            conn.execute(
                "SELECT COUNT(*) FROM cards WHERE prompt LIKE 'Reason long card %'"
            ).fetchone()[0]
            + 1
        )
        cid = store.add_card(
            conn,
            f"Reason long card {n}: {LONG_CARD}",
            "billing.now, the name billing looks up.",
            "lesson:seed",
            idea_units=["the name billing looks up"],
        )
        store.record_review(
            conn, cid, Rating.Good, "", at=noon(conn, 12), origin="lesson"
        )
    return 200, {"batch": n, "words": len(f"Reason long card {n}: {LONG_CARD}".split())}


def two_part_card(conn, body):
    """A due review card that asks two things, like live card 25: every rewording of it asks
    two things too."""
    with adding:
        n = (
            conn.execute(
                "SELECT COUNT(*) FROM cards WHERE prompt LIKE 'Reason two-part card %'"
            ).fetchone()[0]
            + 1
        )
        cid = store.add_card(
            conn,
            f"Reason two-part card {n}: which name does billing look up, and why does"
            " patching clock.now miss it?",
            "billing.now; billing copied its own name at import.",
            "lesson:seed",
            idea_units=["billing.now", "its own name copied at import"],
        )
        store.record_review(
            conn, cid, Rating.Good, "", at=noon(conn, 12), origin="lesson"
        )
    return 200, {"batch": n}


def follow_up_card(conn, body):
    with adding:
        n = (
            conn.execute(
                "SELECT COUNT(*) FROM cards WHERE prompt LIKE 'Follow-up card %'"
            ).fetchone()[0]
            + 1
        )
        cid = store.add_card(
            conn,
            f"Follow-up card {n}: billing ran `from clock import now`. Why does patching"
            " clock.now miss it, and what should the test do?",
            source="lesson:seed",
            explanation="Patch the name the code under test looks up.",
            **FOLLOW_UP_CARD,
        )
        store.record_review(
            conn, cid, Rating.Good, "", at=noon(conn, 12), origin="lesson"
        )
    return 200, {"batch": n}


def reasons(conn, body):
    """What the reason picker left on the server: each tap's reason, the cards flagged unclear
    and the cards added from a reply."""
    return 200, {
        "modes": [
            r[0] for r in conn.execute("SELECT mode FROM confusions ORDER BY id")
        ],
        "unclear": [
            r[0]
            for r in conn.execute(
                "SELECT c.prompt FROM rewrite_flags f JOIN cards c ON c.id = f.card_id WHERE f.reason = 'unclear'"
            )
        ],
        "two_part": [
            r[0]
            for r in conn.execute(
                "SELECT c.prompt FROM rewrite_flags f JOIN cards c ON c.id = f.card_id WHERE f.reason = 'two-part'"
            )
        ],
        "added": [
            r[0]
            for r in conn.execute(
                "SELECT prompt FROM cards WHERE source LIKE 'confusion %' AND fsrs_card IS NOT NULL"
            )
        ],
    }


api.ROUTES.insert(
    0, ("POST", re.compile(r"^/test/reason-cards$"), reason_cards, "application/json")
)
api.ROUTES.insert(
    0, ("POST", re.compile(r"^/test/reasons$"), reasons, "application/json")
)
api.ROUTES.insert(
    0, ("POST", re.compile(r"^/test/long-card$"), long_card, "application/json")
)
api.ROUTES.insert(
    0,
    (
        "POST",
        re.compile(r"^/test/follow-up-card$"),
        follow_up_card,
        "application/json",
    ),
)
api.ROUTES.insert(
    0, ("POST", re.compile(r"^/test/two-part-card$"), two_part_card, "application/json")
)


def ping(conn, body):
    """Push the notification the app would have queued. A closed app opens without the
    tests' launch arguments, so this waits until its saved server is this one: the default
    is the live server."""
    udid, app = os.environ["SIM_UDID"], "dev.kennedymindeman.learn"
    data = subprocess.run(
        ["xcrun", "simctl", "get_app_container", udid, app, "data"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    saved = Path(data, "Library/Preferences", f"{app}.plist")
    prefs = plistlib.loads(saved.read_bytes()) if saved.exists() else {}
    if not prefs.get("baseURL", "").startswith(f"http://127.0.0.1:{port}"):
        return 200, {"sent": False}
    card = conn.execute(
        "SELECT id, prompt FROM cards WHERE prompt LIKE 'Polish card %'"
        " ORDER BY id DESC LIMIT 1"
    ).fetchone()
    subprocess.run(
        ["xcrun", "simctl", "push", udid, app, "-"],
        check=True,
        text=True,
        input=json.dumps(
            {
                "aps": {"alert": {"title": "One card", "body": card["prompt"]}},
                "card_id": card["id"],
            }
        ),
    )
    return 200, {"sent": True, "prompt": card["prompt"]}


api.ROUTES.insert(0, ("POST", re.compile(r"^/test/ping$"), ping, "application/json"))


upcoming_down = False


def toggle_upcoming(conn, body):
    global upcoming_down
    upcoming_down = not upcoming_down
    return 200, {"down": upcoming_down}


def upcoming(conn, body):
    if upcoming_down:
        return 503, {"error": "down for the test"}
    return api.get_upcoming(conn, body)


api.ROUTES.insert(
    0,
    (
        "POST",
        re.compile(r"^/test/upcoming-down$"),
        toggle_upcoming,
        "application/json",
    ),
)
api.ROUTES.insert(
    0, ("GET", re.compile(r"^/reviews/upcoming$"), upcoming, "application/json")
)


next_delay = 0


def fail_next_transcription(conn, body):
    global fail_transcription
    fail_transcription = True
    return 200, {"failing": True}


api.ROUTES.insert(
    0,
    (
        "POST",
        re.compile(r"^/test/fail-transcription$"),
        fail_next_transcription,
        "application/json",
    ),
)


def slow_next(conn, body):
    global next_delay
    next_delay = body["seconds"]
    return 200, {"seconds": next_delay}


def post_next(conn, body, sid):
    time.sleep(next_delay)
    return api.post_next(conn, body, sid)


api.ROUTES.insert(
    0, ("POST", re.compile(r"^/test/slow-next$"), slow_next, "application/json")
)
api.ROUTES.insert(
    0, ("POST", re.compile(r"^/sessions/(\d+)/next$"), post_next, "application/json")
)


# Never the real courses or the progress saved on this machine.
courses.COURSES = []
os.environ["LEARN_RESULTS_DIR"] = str(store.db_path().parent / "results")
COURSE = {
    "id": "sample",
    "title": "Chart design",
    "ready": True,
    "url": f"http://127.0.0.1:{port}/test/lesson",
    "slug": "sample",
    "lessons": ["One", "Two", "Three"],
}
# localhost is another host than the app's server, 127.0.0.1, so its link leaves the app.
LESSON_PAGE = f"""<!doctype html>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Stand-in lesson</title>
<style>
  :root {{ color-scheme: light dark }}
  body {{ font: 17px system-ui; margin: 20px; background: Canvas; color: CanvasText }}
  button, a, textarea {{ display: block; margin: 20px 0; font: inherit; padding: 10px }}
</style>
<h1>Stand-in lesson</h1>
<textarea aria-label="Your answer" rows="2"></textarea>
<button id="mic">Use the microphone</button>
<p id="heard">Microphone off</p>
<a href="/test/lesson/more" target="_blank">More in a new window</a>
<a href="/test/flaky">A page that fails once</a>
<a href="http://localhost:{port}/test/outside" target="_blank">A page elsewhere</a>
<iframe src="/test/embedded" title="Embedded page" height="80"></iframe>
<button id="over">Start over</button>
<p id="answered"></p>
<button id="finish">Finish lesson 1</button>
<p id="saved"></p>
<script>
  const $ = (id) => document.getElementById(id);
  $("mic").onclick = async () => {{
    try {{
      const got = await navigator.mediaDevices.getUserMedia({{ audio: {{ channelCount: 1 }} }});
      const rec = new MediaRecorder(got, {{ mimeType: "audio/mp4" }});
      rec.ondataavailable = (e) => {{ $("heard").textContent = "Recorded " + (e.data.size > 0); }};
      rec.start();
      setTimeout(() => {{ rec.stop(); got.getTracks().forEach((t) => t.stop()); }}, 1500);
    }} catch (e) {{ $("heard").textContent = "Refused: " + e.name; }}
  }};
  $("over").onclick = () => {{
    const sure = confirm("Start this lesson over?");
    if (sure) alert("Your answers are cleared.");
    $("answered").textContent = sure ? "Started over" : "Kept going";
  }};
  $("finish").onclick = async () => {{
    const r = await fetch("/test/lesson-done", {{
      method: "POST", headers: {{ "Content-Type": "application/json" }}, body: "{{}}" }});
    $("saved").textContent = r.ok ? "Lesson 1 saved" : "Not saved";
  }};
</script>"""
# No target="_blank": that one would open from the main page's rule.
EMBEDDED_PAGE = (
    f'<a href="http://localhost:{port}/test/outside">An embedded link elsewhere</a>'
)
flaky = False


def start_course(conn, body):
    courses.COURSES = [COURSE]
    (courses.results_dir() / "sample.json").unlink(missing_ok=True)
    return 200, {"started": True}


def lesson_done(conn, body):
    courses.results_dir().mkdir(exist_ok=True)
    progress = {"lessonsDone": [1], "finishedAt": None, "days": []}
    (courses.results_dir() / "sample.json").write_text(
        json.dumps({"values": {"course-progress": progress}})
    )
    return 200, {"done": 1}


def flaky_page(conn, body):
    global flaky
    flaky = not flaky
    return (503 if flaky else 200), "<h1>It loaded this time</h1>"


for method, path, fn in [
    ("POST", "course", start_course),
    ("POST", "lesson-done", lesson_done),
    ("GET", "lesson", lambda conn, body: (200, LESSON_PAGE)),
    ("GET", "lesson/more", lambda conn, body: (200, "<h1>The new window's page</h1>")),
    ("GET", "embedded", lambda conn, body: (200, EMBEDDED_PAGE)),
    ("GET", "outside", lambda conn, body: (200, "<h1>Outside the app</h1>")),
    ("GET", "flaky", flaky_page),
]:
    api.ROUTES.insert(
        0, (method, re.compile(rf"^/test/{path}$"), fn, "application/json")
    )


def quit_server(conn, body):
    """Stop this server (and the join server beside it) once the reply is out."""
    threading.Timer(0.2, os._exit, (0,)).start()
    return 200, {"quitting": True}


api.ROUTES.insert(
    0, ("POST", re.compile(r"^/test/quit$"), quit_server, "application/json")
)


def noon(conn, ago):
    """Noon on the review day `ago` days back. Seeding "N days ago" from the current time put
    reviews on the wrong side of the 04:00 day boundary between 03:00 and 04:00 in the weeks
    after a DST change, which broke the seeded streak."""
    day = streak.review_day(store.now(), conn) - timedelta(days=ago)
    return datetime.combine(day, datetime.min.time().replace(hour=12)).astimezone(
        timezone.utc
    )


def seed(conn):
    now = store.now()
    today = store.today(conn)
    learned = [
        (
            "What does FSRS stability measure?",
            "The days until recall probability falls to 90%.",
        ),
        (
            "Why does `pg_try_advisory_lock` return at once?",
            "It doesn't wait: it returns false if another session holds the lock.",
        ),
        (
            "What does a pytest fixture with `yield` run after the test?",
            "The code after the yield: its teardown.",
        ),
    ]
    for prompt, answer in learned:
        cid = store.add_card(
            conn, prompt, answer, "lesson:seed", idea_units=["core idea"]
        )
        for ago in (40, 25, 9):
            store.record_review(
                conn,
                cid,
                Rating.Good,
                answer,
                at=noon(conn, ago),
                origin="review" if ago != 40 else "lesson",
            )
        store.record_review(conn, cid, Rating.Good, answer, at=noon(conn, 3))
    due = [
        (
            "A card has stability of 10 days. With desired retention at 0.9, about how many days until it's due?",
            "About 10 days",
            "exact",
            "Stability is the interval at which recall falls to 90%.",
        ),
        (
            "Why should a test patch `billing.now` rather than `clock.now` after `from clock import now`?",
            "billing holds its own reference to now, so patching clock.now doesn't change the name billing looks up.",
            "free",
            "Patch where the name is looked up.",
        ),
    ]
    for prompt, answer, kind, why in due:
        cid = store.add_card(
            conn,
            prompt,
            answer,
            "lesson:seed",
            kind=kind,
            explanation=why,
            idea_units=[] if kind == "exact" else ["billing has its own reference"],
        )
        store.record_review(
            conn, cid, Rating.Good, "", at=noon(conn, 12), origin="lesson"
        )
    # A daily streak: with the learned cards' reviews 3 days ago, days -7 to -3 and -1 have
    # one, and -2 used a freeze: 6 days, 1 freeze, until a review today makes 7 and earns it back.
    streak_day = streak.review_day(now, conn)
    cid = store.add_card(
        conn,
        "Which day does a review at 01:30 count for?",
        "The evening before.",
        "lesson:seed",
        idea_units=["the evening before"],
    )
    for ago in (7, 6, 5, 4, 1):
        at = datetime.combine(
            streak_day - timedelta(days=ago), datetime.min.time().replace(hour=12)
        )
        store.record_review(conn, cid, Rating.Good, "", at=at.astimezone(timezone.utc))
    with conn:  # due well after the run, so it changes no screen the tests expect
        conn.execute(
            "UPDATE cards SET due = ? WHERE id = ?",
            ((now + timedelta(days=365)).isoformat(), cid),
        )
    streak.add_pause(conn, today + timedelta(days=6), today + timedelta(days=13))
    with conn:
        conn.execute(
            "INSERT INTO concepts VALUES (?, 'known', ?)", (KNOWN, now.isoformat())
        )


if "--seed" in sys.argv:
    seed(store.connect())
    fake_book.seed(store.connect())
    join = store.db_path().with_name("join.db")
    fake_book.add(store.connect(join), fake_book.JOIN)
    threading.Thread(
        target=api.make_server(port=port + 1, path=join).serve_forever, daemon=True
    ).start()
server = api.make_server(port=port)
print(f"fake learn on http://127.0.0.1:{port}", flush=True)
server.serve_forever()
