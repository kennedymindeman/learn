# Grading rule

Set on 2026-12-26 by Kennedy. **Changing this rule needs Kennedy's explicit approval.** An agent that thinks it should change asks first.

An answer passes or fails. There is no third result.

- **Pass:** it gives the main point the question asks for, in any wording. It is saved as Good, and the next review moves further out.
- **Fail:** it is wrong, blank, "I don't know", off topic, only restates the question, or is true but doesn't answer it. It is saved as Again, and the card comes back in the same session.
- **Unclear:** it is a real start that doesn't show whether he knows the rest, such as one part of a two-part question. Learn asks one follow-up and shows no result until that is decided. A right reply passes. A wrong, blank or skipped one fails. If the model can't write or check the follow-up, the answer passes.

These never change the result:

- How fast he answered.
- Rough wording or bad grammar.
- A missing detail the question doesn't ask for. The card shows it as an addition.

An answer that is right under another reasonable reading of the question passes, and the question is flagged for a rewrite.

Hard and Easy are not used. `store.record_review` refuses them. A client that sends `hard` or `easy` means a pass. Reviews saved before this rule keep their rating and due date. An old Hard shows as Correct if the answer had every idea the question asks for, and as Incorrect if not.

## Why

The grading kept changing, and four ratings made each result hard to explain. He either knows a card well enough to keep it, or he has to learn it again.

## How it is held in place

`tests/fixtures/grading-examples.json` holds made-up answers, each with the result the rule expects. A few allow two results, and say why. This command grades them with the real model and saves what it did:

```sh
uv run python scripts/grade_examples.py
```

The saved run, `tests/fixtures/grading-run.json`, also holds a fingerprint of every grading prompt. CI runs no model. `tests/test_grading_rule.py` fails if a third rating can be saved, if a prompt or an example changed without a new saved run, or if the saved run breaks an expected result.

The fingerprints cover the terminal drill's prompt and the optional Jev trial's too, but the examples only run the main grader and the follow-up check.

To change a prompt without changing this rule, edit it, bump its version in `grading.py`, run the command and commit the new run. To change an expected result, get approval first.
