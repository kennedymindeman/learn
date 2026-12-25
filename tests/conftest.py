import io
import webbrowser

import pytest

from learn import jev, lessons, llm, session, speech, store

REAL_FETCH = (
    lessons.fetch_text
)  # tests of the real fetcher use this; the rest get PAGES
DOCS = "https://docs.python.org/3/reference/datamodel.html"
# Fake fetched pages: every fixture span is quoted from DOCS.
PAGES = {
    DOCS: """<p>In Python a function name is just a variable bound to a function object.
Rebinding the name makes later lookups find the new object.</p><p>A module's functions are
attributes; math.sqrt(9) now returns 0 after patching. Code that ran from math import sqrt
earlier holds its own reference.</p><p>Save the original before patching. A wrapper
delegates to the saved original.</p>"""
}


@pytest.fixture(autouse=True)
def isolate(tmp_path, monkeypatch):
    """Point the database at a temp file; make any real model call or fetch fail loudly."""
    monkeypatch.setenv("LEARN_DB", str(tmp_path / "learn.db"))
    monkeypatch.setenv("LEARN_CORRECTION_MODEL", "")
    monkeypatch.setattr(jev, "CONFIG", tmp_path / ".config")
    monkeypatch.setenv(
        "PATH", str(tmp_path)
    )  # backstop: no real `claude` (or anything) to run

    def no_real_llm(prompt, search=False):
        raise AssertionError("test tried to call the real claude CLI")

    monkeypatch.setattr(llm, "ask", no_real_llm)

    def no_real_whisper(samples, prompt):
        raise AssertionError("test tried to load the real Whisper model")

    monkeypatch.setattr(speech, "whisper", no_real_whisper)
    monkeypatch.setattr(lessons, "fetch_text", lambda url: PAGES.get(url, ""))

    def no_real_browser(url):  # a session's page
        raise AssertionError("test tried to open a real browser")

    monkeypatch.setattr(webbrowser, "open", no_real_browser)
    yield
    session.drain(options=True)


@pytest.fixture
def conn():
    return store.connect()


def script(*lines):
    return io.StringIO("".join(line + "\n" for line in lines))


def lesson_json():
    """A valid three-item lesson whose questions pass every deterministic check."""
    return {
        "pieces": [
            "a name is bound to a function",
            "patching a module attribute",
            "wrapping the saved original",
        ],
        "items": [
            {
                "title": "Names point at functions",
                "kind": "conceptual",
                "pieces": [0],
                "cards": [
                    "In Python a function name is just a variable bound to a function object.",
                    "Rebinding the name makes later lookups find the new object.",
                ],
                "worked_example": "",
                "synthesis": "",
                "questions": [
                    {
                        "type": "free",
                        "about": 1,
                        "prompt": "Why does assigning a new function to an existing name change what "
                        "later calls run?",
                        "answer": "Calls look the name up when they run, so they find the newly bound "
                        "object.",
                        "idea_units": [
                            "lookup happens at call time",
                            "finds the new object",
                        ],
                        "source_url": DOCS,
                        "source_span": "Rebinding the name makes later lookups find the new object.",
                        "explanation": "Lookup is dynamic.",
                    },
                    {
                        "type": "free",
                        "about": 0,
                        "prompt": "What does a def statement create besides the function object?",
                        "answer": "A variable binding from the name to that object.",
                        "idea_units": ["a name binding"],
                        "source_url": DOCS,
                        "source_span": "a function name is just a variable",
                        "explanation": "def binds a name.",
                    },
                ],
            },
            {
                "title": "Patching module attributes",
                "kind": "procedural",
                "pieces": [1],
                "cards": [
                    "A module is an object whose functions are attributes.",
                    "Assigning math.sqrt = fake replaces the attribute for every caller that "
                    "goes through math.",
                    "Code that ran from math import sqrt earlier holds its own reference.",
                ],
                "worked_example": "import math; math.sqrt = lambda x: 0; math.sqrt(9) now returns 0.",
                "synthesis": "",
                "questions": [
                    {
                        "type": "exact",
                        "about": 1,
                        "prompt": "After math.sqrt = lambda x: 0, what does math.sqrt(9) return?",
                        "answer": "0",
                        "idea_units": [],
                        "source_url": DOCS,
                        "source_span": "math.sqrt(9) now returns 0",
                        "explanation": "",
                    },
                    {
                        "type": "free",
                        "about": 2,
                        "prompt": "Which callers keep the original after you patch math.sqrt?",
                        "answer": "Code that imported sqrt directly with from math import sqrt before "
                        "the patch.",
                        "idea_units": ["from-import copied the reference early"],
                        "source_url": DOCS,
                        "source_span": "holds its own reference",
                        "explanation": "Early binding.",
                    },
                ],
            },
            {
                "title": "Wrapping the original",
                "kind": "code",
                "pieces": [2],
                "cards": [
                    "Save the original before patching so the replacement can call it.",
                    "A wrapper adds behavior then delegates to the saved original.",
                ],
                "worked_example": "",
                "synthesis": "",
                "questions": [
                    {
                        "type": "mc",
                        "about": 0,
                        "prompt": "Which line keeps a usable original before patching math.sqrt?",
                        "options": [
                            "orig = math.sqrt",
                            "math.sqrt = orig",
                            "del math.sqrt",
                        ],
                        "answer": "orig = math.sqrt",
                        "idea_units": [],
                        "source_url": DOCS,
                        "source_span": "Save the original before patching",
                        "explanation": "Save first.",
                    },
                    {
                        "type": "free",
                        "about": 1,
                        "prompt": "What does a wrapper do after its extra behavior?",
                        "answer": "It calls the saved original function.",
                        "idea_units": ["delegates to the original"],
                        "source_url": DOCS,
                        "source_span": "delegates to the saved original",
                        "explanation": "Delegation.",
                    },
                ],
            },
        ],
    }


def oversized_lesson_json():
    """A lesson on a target with MAX_PIECES + 2 pieces: its items teach the first
    MAX_PIECES, and "piece 6" and "piece 7" are left for a follow-up lesson."""
    data = lesson_json()
    data["pieces"] = [f"piece {n}" for n in range(lessons.MAX_PIECES + 2)]
    for n, item in enumerate(data["items"]):
        item["pieces"] = [2 * n, 2 * n + 1]
    return data


def follow_up_json(pieces):
    """A one-item lesson teaching `pieces`, with questions unlike lesson_json's."""
    return {
        "pieces": list(pieces),
        "items": [
            {
                "title": "Attribute access hooks",
                "kind": "fact",
                "pieces": list(range(len(pieces))),
                "cards": [
                    "A descriptor is an object defining __get__ or __set__.",
                    "__slots__ replaces the per-instance __dict__.",
                ],
                "worked_example": "",
                "synthesis": "",
                "questions": [
                    {
                        "type": "free",
                        "about": 0,
                        "prompt": "What protocol lets a class customize attribute access on its instances?",
                        "answer": "Descriptors: objects defining __get__ or __set__.",
                        "idea_units": ["descriptor"],
                        "source_url": "",
                        "source_span": "",
                        "explanation": "Descriptors hook lookup.",
                    },
                    {
                        "type": "exact",
                        "about": 1,
                        "prompt": "Which class attribute stops each instance from getting a __dict__?",
                        "answer": "__slots__",
                        "idea_units": [],
                        "source_url": "",
                        "source_span": "",
                        "explanation": "",
                    },
                ],
            }
        ],
    }


class FakeLLM:
    """Answers lesson, repair and grading prompts. A free answer containing "right"
    passes with rating `stage2`, "close" misses one unit and the rest fail."""

    def __init__(
        self,
        lesson=None,
        repairs=(),
        stage2="good",
        urls=(DOCS,),
        fixes=(),
        solved=(),
        replacements=(),
        critiques=None,
        judged=(),
    ):
        self.urls = list(urls)
        self.lesson = lesson or lesson_json()
        self.repairs = list(repairs)
        self.fixes = list(fixes)
        self.solved = list(solved)  # replies to self-consistency solves, in order
        self.judged = list(judged)  # same-value verdicts, in order; then "different"
        self.replacements = list(
            replacements
        )  # item lists for uncovered pieces, in order
        # Fix lists for successive critique calls, in order; None: `fixes` every time.
        self.critiques = None if critiques is None else list(critiques)
        self.stage2 = stage2
        # "I don't know the answer": the background card offered, if any; "This is obvious
        # to me": the contrast card.
        self.background = None
        self.contrast = {
            "prompt": "Why does code that ran `from math import sqrt` keep the"
            " real sqrt after `math.sqrt` is patched?",
            "answer": "It bound its own name to the original function at import.",
            "idea_units": ["its own name bound at import"],
        }
        self.contrasts = []  # contrast cards for successive calls, in order; then `contrast`
        self.rewrites = []  # rewordings for successive calls, in order; then the default
        self.unasked = []  # units the atomicity check calls unasked, beyond the mechanical flags
        self.other_reading = None  # a failed answer's second reading, from stage one
        self.has_other_reading = None  # the flag sent with it; None: whether it is set
        # A close answer (one containing "close") implies its first missing unit: the
        # follow-up asked, or None for no unit implied. A reply containing "right" knows it.
        self.probe = "Is peak value per item type easy or hard in that tree?"
        self.prompts, self.search = [], []

    def __call__(self, prompt, search=False):
        if prompt.startswith("Review one missed card"):
            self.prompts.append(prompt)
            self.search.append(search)
            return {
                "kind": "uncertain",
                "reason": "There isn't enough evidence.",
                "cards": [],
            }, "fake-model"
        return self.reply(prompt, search), "fake-model"

    def reading(self):
        has = self.has_other_reading
        return {
            "has_other_reading": self.other_reading is not None if has is None else has,
            "other_reading": self.other_reading,
        }

    def reply(self, prompt, search):
        import copy
        import re

        self.prompts.append(prompt)
        self.search.append(search)
        if prompt.startswith("Find the primary sources"):
            return {"urls": self.urls}
        if "Write new items that teach only" in prompt:
            return {"items": self.replacements.pop(0)}
        if prompt.startswith("You write a short lesson"):
            return copy.deepcopy(self.lesson)
        if prompt.startswith("Work out the answer"):
            return {"result": self.solved.pop(0)}
        if prompt.startswith("Do these state the same value"):
            return {"same": self.judged.pop(0) if self.judged else False}
        if prompt.startswith("You check a lesson"):
            return {
                "fixes": self.fixes if self.critiques is None else self.critiques.pop(0)
            }
        if prompt.startswith("This practice question failed"):
            return {"question": self.repairs.pop(0)}
        if prompt.startswith("You grade one"):
            given = re.search(r"^Answer given: (.*)$", prompt, re.M)[1]
            units = re.findall(
                r"^- (.*)$", prompt.split("Required idea units:")[1], re.M
            )
            ok = "right" in given
            if "close" in given:  # the first unit missing, the rest there
                probe = (
                    {"unit": units[0], "question": self.probe, "expects": "easy"}
                    if self.probe and units
                    else None
                )
                return {
                    "idea_units": [
                        {"unit": u, "present": k > 0} for k, u in enumerate(units)
                    ],
                    "answers_some": True,
                    "verdict": "close",
                    "note": "Right idea, but it misses one.",
                    "has_other_reading": False,
                    "other_reading": None,
                    "probe": probe,
                }
            return {
                "idea_units": [{"unit": u, "present": ok} for u in units],
                "answers_some": ok,
                "verdict": "pass" if ok else "fail",
                "note": "ok" if ok else "missing the mechanism",
            } | (
                {
                    "has_other_reading": False,
                    "other_reading": None,
                    "grade": self.stage2,
                    "doubt": "right",
                    "reason": "fine",
                }
                if ok
                else self.reading()
            )
        if prompt.startswith("A learner was asked a follow-up"):
            return {
                "knows": "right"
                in re.search(r"^His reply: (.*)$", prompt, re.MULTILINE)[1],
                "reason": "checked",
            }
        if prompt.startswith(
            "Does this answer mean the same value"
        ):  # only exact matches
            return {"same": False, "reason": "a different value"} | self.reading()
        if prompt.startswith("A multiple-choice answer picked"):
            return self.reading()
        if prompt.startswith(
            "Check one review card"
        ):  # agrees with every mechanical flag
            flags = prompt.split("Mechanical flags")[1]
            return {
                "two_part": "two-part" in flags,
                "unasked": re.findall(r"not asked for by the question: '(.*?)'", flags)
                + [u for u in self.unasked if f'"{u}"' in prompt],
                "reason": "agreed",
            }
        if prompt.startswith("Pick the idea units"):
            return {"idea_units": ["the core idea"]}
        if prompt.startswith("Explain this lesson card three other ways"):
            return {
                "scenario": "Picture it.",
                "analogy": "Like a label.",
                "prerequisite": "First, names.",
            }
        if prompt.startswith("Reword this practice question once"):
            return {
                "rewrite": self.rewrites.pop(0)
                if self.rewrites
                else "Say you rebind it: which function do later calls run?"
            }
        if prompt.startswith("Explain the answer to this practice question"):
            return {
                "why": "Because lookup.",
                "wrong": "",
                "background": self.background,
            }
        if prompt.startswith("Write a contrast case"):
            return self.contrasts.pop(0) if self.contrasts else self.contrast
        if prompt.startswith("Go deeper on one explanation"):
            return {"explanation": "Step one, step two."}
        if prompt.startswith("Answer his question about a card"):
            return {"explanation": "Here is why."}
        raise AssertionError(f"unexpected prompt: {prompt[:60]}")


@pytest.fixture
def fake(monkeypatch):
    f = FakeLLM()
    monkeypatch.setattr(llm, "ask", f)
    return f
