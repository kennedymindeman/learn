# Checking an answer to an old question

- Tested commit: `cbeb2f29b17d30b521abcd7bb90c6c9e39e44024`. The first flow ran just before the last edit to `WebCourseTests.swift`. All other files were the same.
- Device: iPhone 17 simulator, iOS 27.0.
- Data: synthetic, from `ios/UITests/fake_serve.py`. It runs the real server code on a scratch database.

## The answer

Driven by `PolishTests.testAnOldQuestionIsChecked`, which passed.

1. Open a review and type an answer. ![Before](o01-old-question.png)
2. The server marks the session idle for an hour and takes the card back.
3. Tap Check answer once. The answer is graded, and no notice shows. Final screenshot: ![Checked](o02-checked.png)

The server's log for that one tap:

```
POST /test/idle-sessions 200
POST /sessions/2/attempts 409
POST /sessions/2/next 200
POST /sessions/2/attempts 201
```

## Lessons in the app

Driven by `WebCourseTests`, both of which passed.

1. Tap a link to another site inside an embedded page. Safari opens it, and the lesson is still there on return.
2. Tap a button that asks `confirm()`. The dialog shows, and the page gets the answer. ![Confirm](c14-confirm.png)
3. Answer OK. The page's `alert()` shows next. ![Alert](c15-alert.png)
