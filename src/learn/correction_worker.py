"""Run under the separate MLX interpreter. Only the private pipes carry card text."""

import json
import os
import sys
from pathlib import Path

INSTRUCTION = (
    "Write one correction directly to the learner in at most 28 words. "
    "The grade is already fixed. Explain the specific mistake and why the correction "
    "works using only the given facts. Preserve what was right. Do not assume how "
    "the learner reasoned. If the learner says they don't know, simply give the "
    "answer. No praise, scores or introductions."
)


def prompt(tokenizer, question, key, answer, missing):
    content = (
        f"{INSTRUCTION}\n\nQuestion: {question}\nOfficial answer: {key}\n"
        f"Learner answer: {answer}\nRequired correction: {'; '.join(missing)}"
    )
    tokens = tokenizer.apply_chat_template(
        [{"role": "user", "content": content}],
        tokenize=True,
        add_generation_prompt=True,
        enable_thinking=False,
    )
    return getattr(tokens, "input_ids", tokens)


def main(directory):
    if not directory.is_absolute() or not directory.is_dir():
        raise ValueError("expected a local model directory")
    os.environ.update(
        HF_HUB_OFFLINE="1",
        HF_HUB_DISABLE_TELEMETRY="1",
        HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
        TRANSFORMERS_OFFLINE="1",
    )
    from mlx_lm import generate, load
    from mlx_lm.sample_utils import make_sampler

    model, tokenizer = load(
        str(directory), tokenizer_config={"trust_remote_code": False}
    )
    sampler = make_sampler(temp=0)
    prime = prompt(tokenizer, "Two plus two?", "Four", "Three", ["Four"])
    generate(
        model, tokenizer, prompt=prime, sampler=sampler, max_tokens=2, verbose=False
    )
    print(json.dumps("ready"), flush=True)
    for line in sys.stdin:
        tokens = prompt(tokenizer, **json.loads(line))
        result = None
        if len(tokens) <= 2048:
            result = generate(
                model,
                tokenizer,
                prompt=tokens,
                sampler=sampler,
                max_tokens=120,
                verbose=False,
            )
        print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
