# Review page, pass or fail

Tested commit: 0cadde8. Data: made-up cards in a temporary database, graded by the real model.

`learn review` was driven in Chromium at 390 x 844 and at 1280 x 800, with the same steps at both sizes.

1. "What does HTTP status 404 mean?" answered "page not found". Shows Correct.
2. "What does `git stash` do?" answered without `git stash pop`. Shows Correct, and the left-out detail as "Also worth knowing".
3. "Why does bread rise?" answered "the water boils off". Shows Incorrect with a short correction.
4. A stack and queue question answered for the stack only. Shows one follow-up, with no result and no reference: [open](followup-open-390.png).
5. Answered "the oldest one". Shows Correct: [passed](followup-passed-390.png).
6. A second stack and queue question, follow-up answered "the newest one, same as a stack". Shows Incorrect and the missing part.

Final screen: [failed follow-up](followup-failed-390.png)
