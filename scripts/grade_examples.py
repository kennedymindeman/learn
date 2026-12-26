"""Run the real grader on the made-up examples and save what it did.

    uv run python scripts/grade_examples.py

Run it after any change to a grading prompt and commit the saved run with the change.
docs/grading-rule.md says what may change and who has to agree. Exits 1, and saves
nothing, when a result breaks an example's expected outcome or the model fails.
"""

import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fsrs import Rating

from learn import cli, grading, jev

FIXTURES = Path(__file__).resolve().parent.parent / "tests/fixtures"
EXAMPLES = FIXTURES / "grading-examples.json"
RUN = FIXTURES / "grading-run.json"
WORKERS = 10


def fingerprints() -> dict:
    """A short hash of every prompt that can decide a grade."""
    prompts = {
        "rules": grading.RULES,
        "recall": grading.RECALL,
        "no_units": grading.NO_UNITS,
        "same_value": grading.SAME_VALUE,
        "wrong_pick": grading.WRONG_PICK,
        "follow_up_check": grading.PROBE_CHECK,
        "pr_drill": cli.GRADE_PROMPT,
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
