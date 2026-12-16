# Flow: a shared term edited while a review page is open

Tested commit: c76ab59 (branch `agent/issue-62-glossary`).
Data: synthetic. A scratch test database from the suite's `conn` fixture, the fake grader, and `learn review` started as the terminal would, on its own port. The live database and service were not touched.

Steps (Chromium through Playwright, 390 x 844):

1. Two flash cards are due: "What does a mutex guard?" (answer "Shared state") and "What does a mutex do while held?" (answer "Blocks other threads").
2. The shared term Mutex is defined "A lock that guards shared state: while held it blocks other threads." That definition gives both answers away.
3. `learn review` opens the page. The first card shows; "mutex" is plain text there, because the server hides it. Screenshot: `1-first-card-before-edit.png`.
4. While that card is open, Mutex is edited to "A lock one thread holds at a time." The page has the old definition from its load.
5. The first card is answered and graded, and Next serves the second card.
6. Before answering, hovering "mutex" opens its tooltip. It shows the new definition, "A lock one thread holds at a time.", and not the old one, which holds the answer. Screenshot: `2-second-card-after-edit.png` (the final screenshot).

On the base commit (b60daac) step 6 shows the old definition, "...while held it blocks other threads.", before the answer. The suite test `test_a_term_edited_mid_review_never_shows_its_old_spoiling_definition` drives the same flow and fails there.
