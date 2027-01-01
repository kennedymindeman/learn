# Opening a lesson inside the Learn app

- Tested commit: `c71d9428a006a804769a2b3061651ddf08abfb4e`, nothing uncommitted.
- Device: iPhone 17 simulator, iOS 27.0.
- Data: synthetic. `ios/UITests/fake_serve.py` on this machine served a stand-in course and lesson. No real lesson, course or saved answer was opened.
- Driven by `ios/UITests/WebCourseTests.swift`, run with `ios/UITests/run_ui.sh`. Both tests passed.

## From Today to a lesson and back

1. With no course active, Today has no course button. With one, it says "Continue Chart design, 0 of 3". ![Today](c02-today.png)
2. Tap it. The course page opens in the app. ![Course page](c03-course-page.png)
3. Tap Continue. The lesson opens with a Back button. ![Lesson](c04-lesson.png)
4. Type in the lesson. A second tap in the field keeps the keyboard. ![Typing](c05-typing.png)
5. Use the microphone. iOS asks once, and the page then records sound without a second question. ![iOS asks](c06-microphone-prompt.png) ![Recorded](c07-microphone.png)
6. Open a link made for a new window. It loads in the same view, and Back returns to the lesson.
7. Open a link to another host. Safari opens it, and the lesson is still there on return.
8. Open a page that fails. One line and Try again show. Try again loads it, and Back returns to the lesson. ![Failed](c09-failed.png)
9. Finish lesson 1, go back and close. Today says "1 of 3". ![Today after](c10-today-after.png)

## From a link

1. With the app closed, `kennedylearn://course` opens the course page. Sending it again and closing once leaves the course closed. ![Cold start](c11-link-cold.png)
2. Send the link during a review with a half-typed answer. The review stays. ![Review stays](c12-session-stays.png)
3. Close the review. The course page opens. ![Course after the review](c13-course-after-session.png)

Not shown: the swipe back. The page follows the finger but snaps back when XCUITest lets go. Safari does the same with the same pages on this simulator, so it needs a real phone.
