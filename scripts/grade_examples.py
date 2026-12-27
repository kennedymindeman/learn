"""Run the real grader on the made-up examples and save what it did.

    uv run python scripts/grade_examples.py

Run it after any change to a grading prompt and commit the saved run with the change.
docs/grading-rule.md says what may change and who has to agree. Exits 1, and saves
nothing, when a result breaks an example's expected outcome or the model fails.
"""

import contextlib
import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from fsrs import Rating

from learn import cli, grading, jev, llm

FIXTURES = Path(__file__).resolve().parent.parent / "tests/fixtures"
EXAMPLES = FIXTURES / "grading-examples.json"
RUN = FIXTURES / "grading-run.json"
WORKERS = 10


def sent(grade, *args) -> str:
    """Every prompt `grade` sends the model, exactly as sent. No model runs."""
    prompts = []

    def ask(prompt, *rest, **options):
        prompts.append(json.dumps([prompt, rest, options], default=str, sort_keys=True))
        raise RuntimeError("no model here")

    with patch.object(llm, "ask", ask), contextlib.suppress(Exception):
        grade(*args)
    if not prompts:
        raise AssertionError(f"{grade.__name__} sent no prompt to fingerprint")
    return "\n".join(prompts)


def fingerprints() -> dict:
    """A short hash of what each way of grading sends the model, for made-up cards."""
    card = {"kind": "free", "prompt": "Q", "answer": "A", "options": '["A", "B"]'}
    card["idea_units"] = '["one", "two"]'
    probe = {"unit": "one", "question": "Which?", "expects": "this"}
    prompts = {
        "recall": sent(grading.grade, card, "given"),
        "recall_no_ideas": sent(grading.grade, card | {"idea_units": "[]"}, "given"),
        "exact": sent(grading.grade, card | {"kind": "exact"}, "given"),
        "wrong_pick": sent(grading.grade, card | {"kind": "mc"}, "B"),
        "follow_up_check": sent(grading.check_probe, card, probe, "given", "reply"),
        "pr_drill": sent(cli.propose_grade, "Q", "A", "given", "context", "cite"),
        "jev": json.dumps(jev.payload("q", "r", ["a", "b"], "s"), sort_keys=True),
    }
    return {k: hashlib.sha256(v.encode()).hexdigest()[:16] for k, v in prompts.items()}


def outcome(example) -> str:
    """pass, fail or follow-up, as the app would decide it."""
    card = {
        "kind": example.get("kind", "free"),
        "prompt": example["question"],
        "answer": example["answer"],
        "idea_units": json.dumps(example["ideas"]),
        "options": json.dumps(example.get("options")),
    }
    if asked := example.get("follow_up"):
        probe = {k: asked[k] for k in ("question", "expects")} | {"unit": asked["idea"]}
        right = grading.check_probe(card, probe, example["given"], example["reply"])
        return "pass" if right else "fail"
    grade = grading.grade(card, example["given"])
    if grade["proposed"] is None:
        raise RuntimeError(f"{example['id']}: {grade['reason']}")
    # A wrong pick still fails when the model is down, but that shows nothing.
    if card["kind"] == "mc" and not grade["reading_checked"]:
        raise RuntimeError(f"{example['id']}: the model didn't answer")
    if grade["probe"]:
        return "follow-up"
    return {Rating.Good: "pass", Rating.Again: "fail"}[grade["proposed"]]


def main():
    examples = json.loads(EXAMPLES.read_text(encoding="utf-8"))
    with ThreadPoolExecutor(WORKERS) as pool:
        got = list(pool.map(outcome, examples))
    broken = 0
    for example, result in zip(examples, got):
        ok = result in example["expect"]
        broken += not ok
        print(f"{'ok ' if ok else 'BAD'} {example['id']}: {result}")
    if broken:
        sys.exit(f"{broken} of {len(examples)} broke the rule. Nothing was saved.")
    run = {
        "prompts": fingerprints(),
        "outcomes": {
            e["id"]: {"example": digest(e), "got": g} for e, g in zip(examples, got)
        },
    }
    RUN.write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"All {len(examples)} kept the rule. Saved {RUN.name}.")


def digest(example) -> str:
    """Ties a saved outcome to the example as it was graded, expected outcome aside."""
    graded = {k: v for k, v in example.items() if k not in ("expect", "why_two")}
    return hashlib.sha256(json.dumps(graded, sort_keys=True).encode()).hexdigest()[:16]


if __name__ == "__main__":
    main()
