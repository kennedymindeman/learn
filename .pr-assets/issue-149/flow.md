# Follow-up question before the result

Driven by `testFollowUpTyped`, `testFollowUpSpoken`, `testFollowUpSkipped` and `testFollowUpContinue` in `PolishTests` on the `learn-149` simulator (iOS 27).
Tested commit: fd4d013. Data: synthetic (`fake_serve.py` with made-up cards and a fake model, running the server code from #140 at a365fb3).

1. Open a review, give half of a two-part answer, tap Check answer. The follow-up is asked, with no result and no reference (`q01-follow-up.png`).
2. Type a wrong reply (`q02-follow-up-typed.png`) and send it. The screen says it is checking, and the reference stays hidden (`q03-follow-up-checking.png`).
3. The result is Almost, with the question, the reply and the reference (`q04-almost.png`).
4. On another card, speak the right reply. The result is Correct (`q05-correct.png`).
5. On another card, skip. Today's grade stays, and the box says Skipped (`q07-skipped.png`).
6. Tap Continue with a follow-up open, and again while a reply is being checked. The next card opens both times.
7. Answer a card wrong with no follow-up. The result is Incorrect (`q06-incorrect.png`).

Final screenshot: `q07-skipped.png`.
