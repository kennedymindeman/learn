# learn

Card lessons with check questions that feed spaced repetition (FSRS), a book reader with word lookups, and an explain-this-PR drill. A model writes lessons and grades answers; you learn in the browser (`learn lesson`, `learn review` open the page) or from the iPhone app in `ios/`, which talks to `learn serve`.

## Install

Learn needs Python 3.11+, [uv](https://docs.astral.sh/uv/), and one model CLI, logged in.

```sh
uv tool install git+https://github.com/OWNER/learn
learn lesson "how HTTP caching works"
learn review
```

The database lives at `~/.local/share/learn/learn.db`. Spoken answers and optional local corrections require Apple silicon.

## Choosing the model

`LEARN_LLM` picks the CLI for lessons, grading and tutoring. Prompts, grading, and JSON parsing are the same either way.

- `claude` (the default) runs [Claude Code](https://docs.claude.com/en/docs/claude-code) as `claude -p`, with no tools, MCP servers, or settings, and WebSearch only when finding sources for a lesson.
- `copilot` runs [GitHub Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli) 1.0.122 or later, with the prompt on stdin, no tools, no custom instructions, and only `web_search` when finding sources. `COPILOT_MODEL` picks its model. Older Copilot CLI versions read the empty tool list as every tool, so update first. Copilot hooks you've configured still run and see each prompt. Learn puts a word joiner after every `@` it sends, so text from a fetched page can't make Copilot attach a file with `@path`.

Each call runs in an empty temporary directory, so no project instructions load. Learn fetches cited pages itself; the model never does.

### Optional local corrections

On a scheduled free-recall review, a local model can explain a missed idea after grading. It changes only the feedback note. The usual grading calls still run. Complete answers and open follow-ups skip correction.

On the Mac running `learn serve` for the phone or `learn review` for the browser, install [MLX LM](https://github.com/ml-explore/mlx-lm) separately.

```sh
uv venv --python 3.11 ~/.local/share/learn/corrections
uv pip install --python ~/.local/share/learn/corrections/bin/python mlx-lm==0.32.2
```

Save a compatible chat model such as Gemma 4 E2B locally. Put its absolute directory path on one line in `~/.config/learn/correction-model`. The `LEARN_CORRECTION_MODEL` environment variable overrides that file. Leave both unset for the default feedback.

Learn loads the model offline when it shows a review question. A busy, loading or failed worker leaves the original note in place. Learn waits up to 0.8 seconds for a ready worker and releases it after two idle minutes. To switch models, change the path and restart Learn. To turn corrections off, remove the file and unset the variable, or set the variable to an empty string. Saved feedback stays as it was.

## Lessons and reviews in the browser

You answer every card in the browser; the terminal only starts the session. The flow is the same with either backend: set `LEARN_LLM=copilot` (or leave the `claude` default) before running the command, and that CLI writes the lesson and grades your answers.

- `learn lesson "TARGET"` writes the lesson first, printing its progress in the terminal, then opens its page. `learn lesson --continue ID` does the same for the pieces a lesson left for a follow-up.
- `learn review` opens the same page with due reviews first, then unfinished lesson cards. Cards you have answered before come first. A card you never answered in Learn is shown with its answer, then asked about three cards later. A card you miss comes back after three others, ahead of the remaining reviews.

During review, open the command palette with Ctrl+K or Command+K, or tap **Commands** at the top. Type a command and press Enter to run it. Escape returns to the card.

- Type your answer and press Enter to submit it. Shift+Enter adds a line. You can also choose **Dictate** or select a multiple-choice answer.
- Each answer shows **Correct** or **Incorrect**. If an answer is unclear, Learn asks one follow-up before it shows a result. [The grading rule](docs/grading-rule.md) says what passes and what fails.
- Read the correction on the card. Choose **Grading notes** for more detail when available, or **Ask tutor** to ask a question. Press Enter to advance. Missed cards come back later.
- If you mix up two ideas or miss the same card twice in a row, you may see a practice question below the correction. Choose **Reply to tutor** or press Enter for **Next card**. Your reply leaves the grade and review schedule alone.
- Choose **Back** to reread an earlier card and **Next card** to return. **End review** asks for confirmation. Unsent text can be lost.

You can also end a terminal session with Ctrl+C. The command serves the page from a server of its own on 127.0.0.1 and a free port, stopped when the session ends; it never uses a running `learn serve`. That server answers only requests carrying a random token made for the session, and the page sends it with every request, so other web pages and other local programs can't use the server. The URL the command opens in the browser doesn't hold the token: it is a one-time address that redirects to the page with the token, then answers 403, so a program that reads the browser's command line finds nothing it can use unless it fetches that address before the browser does. The page's own URL, token included, is printed in the terminal.

A card shows its own diagram beside it when it has one, else its item's. To attach a hand-drawn SVG, run `learn attach-diagram FILE.svg --step STEP_ID` for one card or `--item ITEM_ID` for every card of an item; the ids are in `GET /lessons/{id}/page`'s JSON. Attaching again replaces the diagram. The final "Check yourself" block shows only a card's own diagram.

## Serving the API

`learn serve` (port 8765 unless you pass `--port`) serves the JSON API on localhost with no auth. To reach it from a phone, put it behind a reverse proxy on a private network and pass that hostname with `--allow-host NAME`. Run it under launchd or systemd to keep it up.

## Courses

`learn serve` has a course page at `/course/page`: the active course, how many of its lessons are finished, one **Continue** button to it, your streak, and the courses you have finished. The active course is the first ready one in `src/learn/courses.json` that isn't finished. The rest wait out of sight.

Each entry has an `id`, `title`, `url`, results `slug` and `lessons` (their titles), in the order to take them. Set `ready` to true once the course's page is built and `url` and `slug` are filled in.

A course's page saves its progress to `~/.local/state/results/<slug>.json` (`LEARN_RESULTS_DIR` changes the folder), under `course-progress` in `values`. Learn only reads it. A missing or unreadable file counts as not started.

```json
{
  "lesson": 1,
  "step": 4,
  "lessonsDone": [],
  "finishedAt": null,
  "days": ["2026-12-30"]
}
```

A day counts toward the streak when any course has a step done that day (`days`). Missing one or two days in a week, Monday to Sunday, doesn't reset it. A third does.

`GET /course` is the short form for a button elsewhere: `{"course": {"title", "lessons_done", "lessons_total", "path"}}`, or `{"course": null}` when no course is active. `path` is the course page's path on this server.

The iPhone app opens the course page, and the lessons it links to, inside itself: from a button on Today, or from the link `kennedylearn://course` in another app.

## Pausing cards you haven't answered yet

`learn pause-cards 2027-01-12` keeps cards you have never answered in Learn out of due reviews through that day: cards from the old app, the earlier parts of a book you joined partway, words you looked up, and any other card you haven't tried yet. `learn pause-cards --off` ends the pause early. Both change one setting: every card keeps its history and schedule, and comes back when the pause ends. No restart is needed. Cards you have answered in Learn, lessons and book breaks carry on as usual. A book card that gives away a paused card's answer doesn't wait for that card until the pause ends.

`GET /today` reports the last day as `cards_paused_until`, or null when nothing is paused. A job or skill that posts cards on its own should skip them while a date is set.

## Adding an approved card (for agents)

Once the learner has approved a card, post it to the running API (`http://127.0.0.1:8765` by default). `prompt`, `answer` and `source` are required. `notes` is optional. The API returns `201 {"card_id": N}`, or an error if a card with that source and prompt already exists.

Each card asks for one thing. `idea_units` (a list of strings) are what an answer must contain to pass, and each must be something the question's wording asks for (on a card that lists one it doesn't ask for, the grader treats that idea as a detail and never holds it against an answer): a name, term or contrast case the question doesn't ask about belongs in `notes` or its own card. Leave `idea_units` out and the API derives them from the question (a model call, a few seconds); if the model can't be reached, the card is stored without units, and the grader then requires only what the question asks. A model checks every posted card, and a two-part question ("which X, and why?") or a unit the question doesn't ask for is refused with `400` and the reason. Mechanical checks only pass hints to the model: a card is never refused on a pattern match alone, or when the model can't be reached.

```sh
curl -s -X POST http://127.0.0.1:8765/cards -H 'Content-Type: application/json' \
  -d '{"prompt": "What is X?", "answer": "X is ...", "source": "Claude Code session 2026-11-04", "notes": "1. How it was taught."}'
```

If the API is unreachable, write a Markdown draft to `~/inbox/learning/` and run `learn import-cards`. Imported drafts move to `~/inbox/learning/imported/`, and re-importing one adds no duplicates. Import derives each card's idea units the same way and applies the same rules: a draft with a card the model judges two-part stays in the inbox, with the reason printed. Each draft has one or more pairs, written as `**Q:**` / `**A:**` or plain `Q:` / `A:` at the start of a line. If a draft has any `**Q:**`, plain lines are not pairs, and a bold answer ends at a blank line, a heading, or the next `**Q:**`. In a plain draft, each answer must follow its question directly and ends at a blank line, a heading, or a `Source:` / `Why:` line, and pairs in the teaching section are ignored. An optional `Source:` line becomes the card's source, and an optional `## Steps used to teach it` section becomes its notes.

```markdown
# SRS card: X

Source: Claude Code session 2026-11-04.

**Q:** What is X?

**A:** X is ...

## Steps used to teach it

1. ...
```

## Shared glossary

Terms you and the learner settle on go in one deck-wide glossary: `GET /glossary`, `POST /glossary` with `term` and `definition` (plus optional `aliases`, a list of other spellings, and `example`), and `POST /glossary/{id}` to change any of those fields. A card in a browser session (`learn review`, `learn lesson`) whose lesson item has no glossary of its own shows each shared term it mentions as a hover tooltip. Before the answer shows, a term stays plain text, in the question and inside other tooltips, when the term or an alias appears in the answer, or when its definition and example contain the answer or more than half of the answer's words of four letters or more: all of them, three or more, or two side by side. An answer with fewer than two such words is hidden only by the term, an alias, or the whole answer. Once the answer shows, every term gets its tooltip. Each served question carries the glossary as it was judged (`glossary`, beside `spoilers`), so a term edited while a page is open shows its new definition there.

## MCP server (for agents)

`learn mcp` runs a stdio MCP server over the API at `LEARN_URL` (default `http://127.0.0.1:8096`). Its tools read concepts (`list_concepts`), cards (`search_cards`, `get_card`) and the glossary (`list_glossary`), and write through the same endpoints as above (`add_card`, `edit_card`, `add_term`, `edit_term`). Register it with Claude Code:

```sh
claude mcp add --scope user learn -- uv run --project ~/learn learn mcp
```

## Auditing and repairing cards

In a scheduled browser review, Learn checks a missed or ambiguous answer against the question, any follow-up and your latest tutor exchange. You can press **Next card** while it checks. If you mistyped or misread the question, tap **I slipped**. Your grade and normal retry stay in place. Learn leaves the cause open when the evidence is weak.

An unclear question can get a rewrite. Two independent free-recall questions can become separate cards. Try each proposed question once, then compare your answers with the references. Practice is unscored. You can save the change only after the grader checks each answer for another valid reading. **Skip** keeps the original.

After you approve a change, the revised card takes priority over due reviews after three other answers. The second half of a split waits for three more. If you run out of cards, Learn carries the question to the next session and uses the available cards there first.

`learn audit-cards` checks every card, book cards included, against nine criteria: one concept, every required idea asked for, one clear answer, a non-trivial why, answerable without the source's wording (no "guess" prompts, no notes about the chat or lesson a card came from), correct, not trivial for an experienced software engineer, no duplicate in the deck, and no card that gives another's answer away (pairs the app already orders are fine: a book line's cards linked in the reveals graph, and a book preview, which is always asked before its section's other cards). "Not trivial" applies to software topics only; cards on physics, units, history, words or a book probe what the learner didn't know. A model judges each card, a second pass reads the whole deck for duplicates and giveaways, and deterministic checks back both up. The atomicity patterns (a possible two-part question or unasked idea unit) are hints the model weighs; they show under the table but never fail a card on their own. Correctness is a model judgment; the audit runs no code. It also has a model with no lesson or source answer each question cold; a miss is flagged for review, not failed, and is ignored for cards about the learner's own setup. It prints a table of the failed and flagged cards (`--json FILE` saves every result, `--ids 1,2` audits a few, `--no-cold` skips the cold screen) and exits 1 if any card failed.

`learn repair-cards PLAN` applies a reviewed repair plan, written as JSON. It is a dry run unless given `--apply`, which first backs the database up beside it. Each repair names a card by id and its current prompt (`was`), and either edits it (`set`), splits it (`set` plus new cards in `add`), or deletes it with its history. Edited cards keep their schedule, and an answer to the old wording that hasn't been applied yet never applies; a card not yet taught is asked again in its new wording. A split-off card follows its original: if that card is still untaught, the new one waits in the same lesson with its own step; otherwise it starts fresh, due now. The whole plan applies in one transaction. A plan with any problem, such as a card whose prompt changed since or a deletion that would leave a lesson item with no cards, changes nothing, and a grade later changed on an answer to a question the card no longer asks (its prompt, answer or options edited since) never moves the card's schedule; idea-unit and explanation edits leave overrides working. An unread book card can't be split: add the new question to the book's content instead. A book card's own wording, where it isn't the stock question, is in the content: `units` and `explanation` on a question, `units` on a concept, and on a key line `finish_q`, `finish_units`, `why_q`, `why_units` and `why_explanation`, `q` and `units` in its `who`, and no `why` for a line without a why card.

Run a plan before re-importing a book it touches. Each plan checks each card's prompt as it was when the plan was written; an import first can rewrite a book card's prompt from the content, and the plan then refuses to run.

## Versions and TestFlight uploads (for agents)

`version` in `pyproject.toml` is the app's one version, `major.minor.patch`; the API serves it at `GET /version` and the iPhone app shows it in Settings. Every TestFlight upload bumps it first, retries included: minor when you can do something new, patch for fixes, for changes to how existing things behave or look, and for retries. Commit the bump together with the `uv.lock` change it causes (run `uv lock`); otherwise the next `uv run` rewrites `uv.lock` and dirties the live clone. `ios/scripts/version.py` derives the build number (major × 10000 + minor × 100 + patch, so 0.2.0 is build 200), and every iOS build writes both into the app. `ios/scripts/testflight.sh` refuses a build not above the last upload's (`~/.config/learn-ios/last-upload`), and `--dry-run` prints the version and build without uploading.
