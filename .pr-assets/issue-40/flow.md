# Issue 40 flow: a lesson and a review in the browser

Data: synthetic. A scratch database (`LEARN_DB` in a scratch directory) and a fake `copilot` CLI on `PATH` (`LEARN_LLM=copilot`). The fake answers with `tests/conftest.py`'s `FakeLLM`, so no real model was called. `BROWSER` pointed at a stub that hands the opened URL to Playwright (Chromium, viewport at deviceScaleFactor 1).

Recorded by `record.py` in this directory:

```sh
uv run --locked python .pr-assets/issue-40/record.py SCRATCH_DIR
```

The script runs `cli.main([...])` in a subprocess, as the `learn` entry point does. The command never contacts a `learn serve`, so one running on this machine against the real database is left alone.

Before driving each page, the script loaded the same URL without its `&token=` part. The server answered 403 both times.

## Lesson: `learn lesson "monkey patching" --context context.txt` (1280 x 900)

1. The terminal printed "Writing a lesson on 'monkey patching' ...", then the page URL with its session and token, then waited.
2. First explanation card (`lesson-1-explain-card.png`). "I don't get this" gave three other ways. "This helped" on the first one, then "Closer, but still lost" on it, then a question of my own (`lesson-2-dont-get-this-explain.png`).
3. First free-recall question: "I don't get this" offered the reasons (`lesson-3-why-reasons.png`). "The question is unclear" gave a rewording.
4. Typed a wrong free-text answer (`lesson-4-free-text-typed.png`). It was graded Again, with the missing idea unit listed (`lesson-5-free-text-graded-again.png`).
5. The next free question: "I don't know the answer" recorded a miss and showed why. Then "This is obvious to me" offered a contrast card, which "Add to reviews" added (`lesson-6-dont-know-then-contrast-added.png`).
6. A free-text answer graded Good (`lesson-7-free-text-graded-good.png`).
7. Every other card was answered right, including the two missed cards when they came back as retries and the added contrast card. The page showed "Nothing more to do right now." and ended the session (`lesson-done.png`).
8. The command printed "Session ended." and exited 0. The page's server refused connections afterwards.

## Review: `learn review` (390 x 844)

Two cards were seeded as due (reviewed three days earlier).

1. First card: a free-text answer graded Good, changed to Easy before Next (`review-1-graded-good-changed-to-easy.png`).
2. Second card: "I don't get this" offered the reasons (`review-2-why-reasons.png`). "I don't know the answer" was graded Again, with why (`review-3-dont-know.png`).
3. The second card came back as a retry and was answered right. The page showed "Nothing more to do right now." (`review-done.png`, the final screenshot).
4. The command printed "Session ended." and exited 0. The server was gone.

Result printed by the script: exit 0, no page errors, the page refused without its token, and the server gone after each session.

Tested commit: b927ada (the token and no-reuse fix on top of 9d96941; the commit after it changes only this directory).
