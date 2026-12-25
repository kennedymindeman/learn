# Next after a lost reply, in the web page

Tested commit: b08f2427ee605e249111333fe71bb1dc03a5e171. Data: synthetic, in a temporary database. App: `learn review` in headless Chromium, 390 by 844.

1. Opened a review with four cards that have only an import log. The page showed card 0 with its answer.
2. Waited 1.5 seconds, so the one-second rule no longer applied.
3. Chose Next card and dropped the reply after the server had served card 1. The page showed an error and stayed on card 0.
4. Waited 1.5 seconds and chose Next card again. The page showed card 1, the one it had missed. Both calls sent `{"leaving": 1}`, and the server had served two steps.
5. Chose Back, which showed card 0, then Next card, which returned to card 1 without another call.
6. Ended the review. The page said "Session ended."

Screenshot after step 4: `.pr-assets/issue-137/missed-card.png`
