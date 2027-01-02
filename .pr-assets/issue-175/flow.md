# Speaking an answer, and Continue while it's graded (#175, #176)

- Tested commit: `eefe5ac2`, no uncommitted changes, except the iPhone SE pictures noted below.
- Devices: iPhone 17, and iPhone SE (2nd generation), the smallest the app supports. Both simulators on iOS 27.0.
- Data: synthetic, from `ios/UITests/fake_serve.py`. It runs the real server code on a scratch database. The recording is a canned file.

## Speak an answer

Driven by `PolishTests.testSpeakAnswer`, which passed on both phones (on the SE at `2504fd0`).

1. A question opens with the mic at the foot of the screen. ![Ready](1-ready.png)
2. Tap it. It becomes Stop and send, in the same place, with Cancel above. ![Recording](2-recording.png)
3. Tap it again. The words are written out and sent. ![Writing it out](3-writing-it-out.png)
4. The result shows what was heard. Final screenshot: ![Result](4-result.png)

## Wait for the grade, then continue

Driven by `PolishTests.testContinueWaitsForTheGrade`, which passed on both phones (on the SE at `2504fd0`).

1. Send an answer. Continue reads Grading and takes no taps. ![Grading](5-grading.png)
2. The grade shows, and the button is Continue in the same frame. ![Graded](6-graded.png)
3. Tap it with the next card held back 4 seconds. It stays pressed with a spinner. ![Tapped](7-continue-tapped.png)
4. With the 20-second limit shortened to 2, a slow grade gives Continue back. ![Slow grade](8-slow-grade.png)

## Other states

- Follow-up ready: ![Follow-up](9-follow-up.png)
- Follow-up reply being checked: ![Checking](10-follow-up-checking.png)
- Typing: ![Typing](11-typing.png)
- Largest text size, Reduce Motion on: ![Largest text](12-largest-text.png)
- iPhone SE, typing: ![SE typing](13-se-typing.png)
- iPhone SE, long question, recording (taken at `2504fd0`): ![SE recording](14-se-recording.png)
- iPhone SE, largest text (taken at `2504fd0`): ![SE largest text](15-se-largest-text.png)
- iPhone SE, follow-up (taken at `2504fd0`): ![SE follow-up](16-se-follow-up.png)

The iPhone SE ran with the system set to light. The app is always dark, so there is no light version.
