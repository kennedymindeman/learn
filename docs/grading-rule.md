# Grading rule

Set on 2026-12-26 by Kennedy, who owns Learn and is its only learner. **Changing this rule needs Kennedy's explicit approval.** An agent that thinks it should change asks first.

An answer passes or fails. There is no third result. FSRS, the library that picks each card's next date, is told Good for a pass and Again for a fail.

- **Pass:** the answer gives the main point the question asks for, in any wording. The card's next review moves further out.
- **Fail:** the answer is wrong, blank, "I don't know" or off topic, only restates the question, or is true but doesn't answer it. The card comes back in the same session, after three others, until it passes.
- **Unclear:** the answer is a real start that doesn't show whether Kennedy knows the rest, such as one part of a two-part question. Learn asks one follow-up and shows no result until that is decided. A right reply passes. A wrong, blank or skipped reply fails.

When the follow-up never reaches Kennedy, the answer passes, because that isn't Kennedy's fault. This covers moving on before Learn can ask, and the model failing to write or check it. If the model can't grade the answer at all, Learn shows no result and doesn't guess.

These never change the result:

- How fast the answer came.
- Rough wording or bad grammar.
- A missing detail the question doesn't ask for. The card shows it as an addition.

An answer that is right under another reasonable reading of the question passes, and the question is flagged for a rewrite.

Hard and Easy are not used. `store.record_review` refuses them. A client that sends `hard` or `easy` means a pass. Reviews saved before this rule keep their rating and due date. An old Hard shows as Correct if the answer had every idea the question asks for, and as Incorrect if not.

One exception to the dates: a new card first asked by tapping an option is asked again the next day, even after a pass.

## Why

The grading kept changing, and four ratings made each result hard to explain. Kennedy either knows a card well enough to keep it, or has to learn it again.

## How it is held in place

`tests/fixtures/grading-examples.json` holds made-up answers, each with the result the rule expects. A few allow two results, and say why. This command grades them with the real model and saves what it did:

```sh
uv run python scripts/grade_examples.py
```

The saved run, `tests/fixtures/grading-run.json`, also holds a fingerprint of the exact text each kind of grading sends the model. `tests/test_grading_rule.py` runs in CI without a model. It fails if:

- a third rating can be saved
- the text sent to the model, or an example, changed without a new saved run
- the saved run breaks an expected result

**A green check is not proof that the rule held.** CI can't notice someone editing the saved run by hand, loosening an example's `expect`, or removing an example. Any change to those two files needs a person to read it.

The examples run the main grader and the follow-up check. The code quiz in the terminal and the optional local grader, `jev.py`, are fingerprinted but not run.

To change a prompt without changing this rule, edit it, raise `PROMPT_VERSION` or `PROBE_VERSION` in `grading.py` if it is one of theirs, run the command and commit the new run. To change an expected result, get approval first.
