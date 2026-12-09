from learn.checks import card_flaws, check


def hints(q):
    """The mechanical atomicity hints for a card: nominations a model confirms, never a
    refusal on their own (lessons.confirmed_flaws)."""
    return card_flaws(q["prompt"], q.get("idea_units") or [], q["type"])

def q(**kw):
    base = {"type": "free", "prompt": "Why can threads not speed up CPU-bound Python code?",
            "answer": "Only one thread executes bytecode at once under the GIL.",
            "idea_units": ["one thread at a time"], "source_span": "one thread run Python bytecode"}
    return base | kw


def mc(**kw):
    return q(type="mc", prompt="Which workload gains from Python threads?",
             options=["socket waits", "matrix maths", "tight loops"], answer="socket waits",
             idea_units=[]) | kw


def test_the_hints_never_reach_the_generation_checks():
    assert check(q(prompt="What is X, and why does it exist?"), []) == []


def test_clean_items_pass():
    assert check(q(), []) == []
    assert check(mc(), []) == []


def test_mc_flaws():
    assert "multiple choice needs exactly 3 options" in check(mc(options=["a", "b"]), [])
    assert "the longest option is the answer" in check(
        mc(options=["network waits for slow servers", "maths", "loops"],
           answer="network waits for slow servers"), [])
    assert "all/none of the above" in check(
        mc(options=["socket waits", "none of the above", "loops"]), [])
    assert "absolute term in an option" in check(
        mc(options=["socket waits", "always maths", "loops"]), [])
    assert "stem word repeated in the answer" in check(
        mc(options=["workload waits", "maths", "loops"], answer="workload waits"), [])
    assert "answer is not one of the options" in check(mc(answer="disk"), [])


def test_free_recall_flaws():
    assert "prompt and answer share most of their words" in check(
        q(prompt="What does the GIL let one thread run?", answer="The GIL lets one thread run."), [])
    assert "enumeration answer" in check(q(prompt="List the GIL's effects."), [])
    assert "enumeration answer" in check(q(answer="- one\n- two"), [])
    assert "enumeration answer" in check(q(idea_units=list("abcde")), [])
    assert "reference answer longer than 60 words" in check(q(answer="word " * 61), [])
    assert "reference answer longer than 5 words" in check(
        q(type="exact", answer="one two three four five six"), [])
    assert "no required idea units" in check(q(idea_units=[]), [])


def test_near_duplicate_cues():
    flaws = check(q(), ["Why can't threads speed up CPU-bound Python code at all?"])
    assert any(f.startswith("near-duplicate") for f in flaws)
    assert check(q(), ["What is a coroutine?"]) == []


def test_a_two_part_question_is_hinted():
    for prompt in ("You paused briefly. Which rating fits, and how does it differ from Easy?",
                   "A test patches os.getcwd but the module still calls the real one. Why, and"
                   " what should the test patch?",
                   "A host resolves to 169.254.10.20. Should your fetcher connect, and why?",
                   "Which of the Bennets' relatives do the Bingley sisters laugh at, and why?",
                   "What is a rollover? Which kind should you use?"):
        assert "two-part question: ask for one thing" in hints(q(prompt=prompt)), prompt
    # A quoted line's own words don't count, and one multiple-choice option is one answer.
    assert hints(q(prompt="Why does this line matter? “May I ask whether these attentions"
                          " proceed from impulse, or are the result of study?”")) == []
    assert hints(mc(prompt="Who says it, and when?", options=["Jane, at a ball", "Lydia",
                                                              "Kitty"],
                    answer="Lydia")) == []


def test_called_as_a_verb_and_a_between_comparison_are_fine():
    assert hints(q(prompt="When does a Python decorator's outer function run?",
                   answer="At definition time: it is called once, at import time.",
                   idea_units=["it is called once, at import time"])) == []
    assert hints(q(prompt="When do atexit handlers run?",
                   answer="When the interpreter exits normally.",
                   idea_units=["they are called at normal interpreter exit"])) == []
    assert hints(q(prompt="What is the difference between a process and what the kernel"
                          " schedules?", answer="Threads; a process only holds resources.",
                   idea_units=["threads"])) == []
    # Still hinted: a name, and a real second question.
    assert any("not asked for" in f for f in hints(q(idea_units=["It is called the GIL."])))
    assert "two-part question: ask for one thing" in hints(
        q(prompt="What is the GIL, and why does it exist?"))


def test_an_idea_unit_the_question_does_not_ask_for_is_hinted():
    prompt = "Why does reassigning math.sqrt change behavior in files you didn't edit?"
    units = ["calls look up sqrt on the shared math module object",
             "This is called monkey patching.",
             "Unlike attribute calls, from math import sqrt keeps the original."]
    flaws = hints(q(prompt=prompt, idea_units=units))
    assert "idea unit not asked for by the question: 'This is called monkey patching.'" in flaws
    assert any("Unlike attribute calls" in f for f in flaws)
    assert not any("shared math module" in f for f in flaws)
    # Asked for, they are fine.
    assert hints(q(prompt="What is reassigning a module's function at runtime called?",
                   idea_units=["It is called monkey patching."])) == []


def test_single_answer_name_prompts_are_not_enumerations():
    assert check(q(prompt="Name the lock that stops threads from running bytecode together."),
                 []) == []
    assert "enumeration answer" in check(q(prompt="Name three effects of the GIL."), [])
