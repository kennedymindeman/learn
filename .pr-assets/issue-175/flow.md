# Speaking an answer, and Continue while it's graded (#175, #176)

- Tested commit: `da02d81`, no uncommitted changes to tracked files. The pictures marked (earlier) are from `eefe5ac2` or `2504fd0`, and show screens that haven't changed since.
- Devices: iPhone 17, and iPhone SE (2nd generation), the smallest the app supports. Both simulators on iOS 27.0.
- Data: synthetic, from `ios/UITests/fake_serve.py`. It runs the real server code on a scratch database. The recording is a canned file.

## Speak an answer

Driven by `PolishTests.testSpeakAnswer`, which passed on both phones.

1. A question opens with the mic at the foot of the screen (earlier). ![Ready](1-ready.png)
2. Tap it. It becomes Stop and send, in the same place, with Cancel above (earlier). ![Recording](2-recording.png)
3. Tap it again. The words are written out and sent. Cancel still works. ![Writing it out](3-writing-it-out.png)
4. The result shows what was heard (earlier). Final screenshot: ![Result](4-result.png)

## When a recording isn't sent

1. He leaves the app while he speaks (`testARecordingCutShort`). The words wait in the box. ![Cut short](17-cut-short.png)
2. The words can't be written out (`testTryAgainAfterAFailedWriteOut`). Try again sends the same recording. ![Not written out](18-not-written-out.png)
3. He cancels a follow-up reply while it's written out (`testFollowUpRecordingKeepsContinueOff`). Continue is off until then. ![Writing out a reply](19-follow-up-writing-it-out.png)
4. A line takes Cancel's place, so a second tap there does nothing. ![Canceled](20-follow-up-canceled.png)

## Wait for the grade, then continue

Driven by `PolishTests.testContinueWaitsForTheGrade`, which passed on both phones. These pictures are earlier.

1. Send an answer. Continue reads Grading and takes no taps. ![Grading](5-grading.png)
2. The grade shows, and the button is Continue in the same frame. ![Graded](6-graded.png)
3. Tap it with the next card held back 4 seconds. It stays pressed with a spinner. ![Tapped](7-continue-tapped.png)
4. With the 20-second limit shortened to 2, a slow grade gives Continue back. ![Slow grade](8-slow-grade.png)

## Other states

- Follow-up ready (earlier): ![Follow-up](9-follow-up.png)
- Follow-up reply being checked (earlier): ![Checking](10-follow-up-checking.png)
- Typing (earlier): ![Typing](11-typing.png)
- Largest text size, Reduce Motion on (earlier): ![Largest text](12-largest-text.png)
- iPhone SE, typing (earlier): ![SE typing](13-se-typing.png)
- iPhone SE, long question, recording (earlier): ![SE recording](14-se-recording.png)
- iPhone SE, largest text (earlier): ![SE largest text](15-se-largest-text.png)
- iPhone SE, follow-up (earlier): ![SE follow-up](16-se-follow-up.png)
- iPhone SE, recording a reply to a follow-up: ![SE follow-up recording](21-se-follow-up-recording.png)

The app is always dark, so there is no light version.
