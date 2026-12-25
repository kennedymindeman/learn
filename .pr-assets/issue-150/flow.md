# A new card is shown, tapped, then recalled the next day

Tested commit: 0f89ed12f18174785eb92fa4d60d4db7f1f895bf. Data: synthetic, five made-up cards in a temporary database. The options came from the real model CLI. App: `learn review` in headless Chromium, 390 by 844.

1. Opened a review with five cards that have only an import log. The page showed four of them with their answers. I waited 4 seconds on each.
2. Chose Next card. The first card came back as "Pick one" with three options.
3. Reloaded the page. The same options came back in the same order.
4. Tapped the right option. The page said "Correct" and showed the card's full answer. Next card said it was due 2026-12-26, one day later.
5. Pressed a number key for a wrong option on the second card. The page said "Incorrect" and marked both options.
6. Chose Next card, then Back. The second card kept its options, my pick and the right one.
7. Went on until the second card returned with a text box, and answered it.
8. Ended the review. All five cards were still free-recall cards with no options stored on them.
9. Started a second review with the server's clock moved on by 25 hours. It asked a tapped card with a text box.

There were no console errors.

Final screenshot, after step 9: `.pr-assets/issue-150/next-day.png`

After step 2: `.pr-assets/issue-150/asked.png`. After step 4: `.pr-assets/issue-150/right-tap.png`.
