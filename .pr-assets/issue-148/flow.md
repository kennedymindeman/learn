# Review flow for issue 148

Tested commit: 5417117. Data: four made-up cards in a temporary database, with a fake grader reply for each.

1. Started the real `learn review` command and opened its page in Chromium at 390 x 700.
2. Typed "page not found" and pressed Enter. The page showed **Correct**: `correct.png`.
3. Typed "ls -a", which leaves out a detail. The page showed **Correct** and "Also worth knowing: -a stands for all": `correct-detail.png`.
4. Gave only the stack side of "How do a stack and a queue differ?". The page showed **Almost** and the missing side: `almost.png`.
5. Gave a wrong cause for "Why does bread rise?". The page showed **Incorrect** and the correction: `incorrect.png`.
6. Ended the session. The stored grades were Good, Good, Hard and Again.

Final screenshot: `.pr-assets/issue-148/incorrect.png`.
