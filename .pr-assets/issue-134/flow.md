# One card at a time: tap to Done

Driven by `PolishTests.testOneCardPing` on the `learn-onecard` simulator (iPhone 18 Pro, iOS 27.0).
Tested commit: d9d2d5f. Data: synthetic (`fake_serve.py`, the real server code with a fake model).

1. Streak, Reminder: turn on "One card at a time" (`p01-one-card-off.png`, `p02-one-card-on.png`).
2. Close the app, send a notification with `simctl push`, tap its banner. The app opens on that card (`p04-one-card.png`).
3. Answer, see the grade, Continue: Done, with "One more" second (`p05-done.png`).
4. One more: a different card. Type half an answer, go to the Home Screen.
5. Tap another notification (`p03-ping.png`): the half answer is still there (`p06-draft-kept.png`).

Final screenshot: `p06-draft-kept.png`. The notifications were pushed, not the app's own queued ones.
