"""Deterministic item-writing flaw checks run on every generated question."""

import re

MAX_ANSWER_WORDS = {"free": 60, "exact": 5, "mc": 15}
MAX_IDEA_UNITS = 4          # more than this is an enumeration to memorize
OVERLAP_LIMIT = 0.5         # share of answer words already in the prompt
NEAR_DUPLICATE = 0.6        # word-set Jaccard between two prompts
ABSOLUTES = {"always", "never", "all", "none", "only", "every", "must", "impossible"}
STOPWORDS = set("""a an the and or but if of to in on at by for with from as is are was were be
been it its this that these those what which who how why when where does do did can could
would should will not no you your into than then there their they them about""".split())
ENUMERATION = re.compile(
    r"\b(list|enumerate|name (all|every|each|two|three|four|five))\b"
    r"|\bwhat are (the )?(two|three|four|five|\d+)\b", re.I)
QUOTED = re.compile(r"“[^”]*”|\"[^\"]*\"|`[^`]*`")  # a quoted line's own "?" or "and who"
# A second question joined on: "Which rating fits, and how does it differ?", "Why, and what
# should the test patch?", "Should it connect, and why?".
TWO_PART = re.compile(
    r"\b(and|or)\s+(why|how|what|which|when|where|who|whom|whose)\b"
    r"|,\s*(and|or)\s+(is|are|was|were|has|have|does|do|did|can|could|should|would|will)\b",
    re.I)
# "is called X" names X; "is called once / at exit / by the loader" is the verb.
NAMING = re.compile(r"\b((is|are|was|were|be|it's) called|known as|termed|the term)\b"
                    r"(?!\s+(once|twice|again|only|first|last|every|each|whenever|when|by|from"
                    r"|at|on|in|with|after|before|for|during|\d))", re.I)
ASKS_NAME = re.compile(r"\b(called|name|named|term|word|known as)\b", re.I)
CONTRAST = re.compile(r"\b(unlike|whereas|by contrast|in contrast|as opposed to"
                      r"|on the other hand)\b", re.I)
ASKS_CONTRAST = re.compile(r"\b(differ\w*|compare\w*|contrast\w*|unlike|versus|vs\.?"
                           r"|instead|rather than|whereas)\b", re.I)


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9_]+", text.lower())


def content(text: str) -> set[str]:
    return {w for w in words(text) if len(w) > 2 and w not in STOPWORDS}


def gives_away(text: str, answer: str) -> bool:
    """Whether `text` already holds most of the answer's words."""
    ans = content(answer)
    return bool(ans) and len(ans & content(text)) / len(ans) > OVERLAP_LIMIT


def two_part(prompt: str) -> bool:
    """Whether the prompt asks two questions at once. A quoted line's text doesn't count,
    nor does "between X and what Y", which names one comparison."""
    bare = QUOTED.sub("", prompt)
    return bare.count("?") > 1 or any(
        not re.search(r"\bbetween\b[^,;?]*$", bare[:m.start()], re.I)
        for m in TWO_PART.finditer(bare))


def unasked_units(prompt: str, units) -> list[str]:
    """The idea units that are plainly not asked for: a name or term the question doesn't
    ask for, or a contrast case it doesn't ask about. Subtler ones are the critique's."""
    return [u for u in units
            if NAMING.search(u) and not ASKS_NAME.search(prompt)
            or CONTRAST.search(u) and not ASKS_CONTRAST.search(prompt)]


def card_flaws(prompt: str, units, kind: str = "free") -> list[str]:
    """The atomicity flaws: a two-part question, an idea unit it doesn't ask for. A
    multiple-choice option is one answer, so its question may name two parts of it."""
    flaws = ["two-part question: ask for one thing"] if kind != "mc" and two_part(prompt) else []
    return flaws + [f"idea unit not asked for by the question: {u!r}"
                    for u in unasked_units(prompt, units)]


def check(q: dict, others: list[str]) -> list[str]:
    """Return the flaws found in question `q`; empty means it may enter.

    `others` are the prompts of the other cards it must not nearly duplicate.
    """
    flaws = []
    kind, prompt, answer = q["type"], q["prompt"], q["answer"]
    if kind == "mc":
        options = q.get("options") or []
        if len(options) != 3:
            flaws.append("multiple choice needs exactly 3 options")
        if answer not in options:
            flaws.append("answer is not one of the options")
        else:
            rest = [o for o in options if o != answer]
            if rest and len(answer) > max(len(o) for o in rest):
                flaws.append("the longest option is the answer")
            stem = content(prompt)
            if stem & content(answer) and not any(stem & content(o) for o in rest):
                flaws.append("stem word repeated in the answer")
        if any(re.search(r"\b(all|none) of the above\b", o, re.I) for o in options):
            flaws.append("all/none of the above")
        if any(ABSOLUTES & set(words(o)) for o in options):
            flaws.append("absolute term in an option")
    else:
        if gives_away(prompt, answer):
            flaws.append("prompt and answer share most of their words")
    if (ENUMERATION.search(prompt) or re.search(r"^\s*([-*]|\d+\.)\s", answer, re.M)
            or len(q.get("idea_units") or []) > MAX_IDEA_UNITS):
        flaws.append("enumeration answer")
    if len(words(answer)) > MAX_ANSWER_WORDS.get(kind, 60):
        flaws.append(f"reference answer longer than {MAX_ANSWER_WORDS.get(kind, 60)} words")
    if kind == "free" and not q.get("idea_units"):
        flaws.append("no required idea units")
    mine = content(prompt)
    for other in others:
        theirs = content(other)
        if mine and theirs and len(mine & theirs) / len(mine | theirs) >= NEAR_DUPLICATE:
            flaws.append(f"near-duplicate of another card: {other!r}")
            break
    return flaws
