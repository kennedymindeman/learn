# Review flow for issue 148

Tested commit: 256f727. Data: six made-up cards in a temporary database, with a fake grader reply for each.

1. Started the real `learn review` command and opened its page in Chromium at 390 x 700.
2. Typed "page not found". The page showed **Correct**: `correct.png`.
3. Typed "ls -a", which leaves out a detail. The page showed **Correct** and "Also worth knowing: -a stands for all": `correct-detail.png`.
4. Gave only the stack side of "How do a stack and a queue differ?". The page showed **Almost** and the missing side: `almost.png`.
5. Gave a wrong cause for "Why does bread rise?". The page showed **Incorrect** and the correction: `incorrect.png`.
6. Answered "Which vitamin prevents scurvy?" with "a vitamin you get from food". The page showed **Incorrect** and the answer: `incorrect-nonanswer.png`.
7. Gave the whole idea of "What does a conductor do?" with a wrong comparison, and left out a detail. The page showed **Almost** and the correction: `almost-correction.png`.
8. Ended the session. The stored grades were Good, Good, Hard, Again, Hard and Hard.

Final screenshot: `.pr-assets/issue-148/almost-correction.png`.
