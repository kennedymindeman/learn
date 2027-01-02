import SwiftUI
import XCTest

@testable import Learn

/// #149: a near miss's follow-up question, asked before the result shows, and the results
/// themselves.
@MainActor
final class FollowUpTests: XCTestCase {
  let api = FakeAPI()

  override func setUp() { clear() }
  override func tearDown() { clear() }

  func clear() {
    for k in [SessionModel.key, SessionModel.unsentKey] {
      UserDefaults.standard.removeObject(forKey: k)
    }
  }

  func probed(_ status: String, answer: String? = nil, final: String = "again", result: String?)
    -> Feedback
  {
    var fb = feedback(8, final: final)
    fb.probe = FollowUp(question: "Which name?", answer: answer, status: status)
    fb.result = result
    return fb
  }

  /// On feedback with the follow-up open, as saved by the session before.
  func asked(recorder: AudioRecorder = FakeRecorder()) -> SessionModel {
    var snap = Snapshot(sessionId: 1, step: question(step: 3, card: 5))
    snap.answer = "it has its own name"
    snap.submitted = Submitted(attemptId: 8, reference: "R", explanation: "E")
    snap.feedback = probed("open", result: nil)
    api.feedbacks[8] = snap.feedback
    UserDefaults.standard.set(try! JSONEncoder().encode(snap), forKey: SessionModel.key)
    return SessionModel(client: api, recorder: recorder)
  }

  func until(_ met: () -> Bool, file: StaticString = #filePath, line: UInt = #line) async throws {
    for _ in 0..<300 where !met() { try await Task.sleep(for: .milliseconds(10)) }
    XCTAssertTrue(met(), "never happened", file: file, line: line)
  }

  var sent: [String] { api.calls.filter { $0.hasPrefix("reply") } }

  // MARK: 1 and 2: asked first, answered or skipped, and kept beside the result

  /// The grade comes with a question: no verdict or reference until his reply is checked, then
  /// the server's result, with the question and what it recorded.
  func testTheFollowUpComesBeforeTheResult() async throws {
    let m = asked()
    XCTAssertEqual(m.snap?.followUp, .open)
    XCTAssertNil(m.snap?.verdict)
    XCTAssertEqual(m.snap?.hidesReference, true)
    m.setReply("  billing.now ")
    api.replies = [.success(probed("checking", answer: "billing.now", result: nil))]
    api.feedbacks[8] = probed("checking", answer: "billing.now", result: nil)
    await m.sendReply()
    XCTAssertEqual(sent, ["reply 8 billing.now"])
    XCTAssertEqual(m.snap?.followUp, .checking)
    XCTAssertNil(m.snap?.verdict)
    XCTAssertEqual(m.snap?.hidesReference, true)
    try await until { api.calls.contains("feedback 8") }
    XCTAssertNil(m.snap?.verdict)
    api.feedbacks[8] = probed("right", answer: "billing.now", final: "good", result: "correct")
    try await until { m.snap?.verdict != nil }
    XCTAssertEqual(m.snap?.verdict, "Correct")
    XCTAssertEqual(m.snap?.hidesReference, false)
    XCTAssertEqual(m.snap?.feedback?.probe?.question, "Which name?")
    XCTAssertEqual(m.snap?.feedback?.probe?.answer, "billing.now")
    XCTAssertEqual(m.snap?.answer, "it has its own name")
    XCTAssertNil(m.error)
    XCTAssertEqual(SessionModel.saved()?.verdict, "Correct")
  }

  /// Skipped: Incorrect at once, nothing sent, and not asked again after a relaunch.
  func testSkippingIsIncorrect() async {
    let m = asked()
    await m.skipFollowUp()
    XCTAssertEqual(m.snap?.verdict, "Incorrect")
    XCTAssertEqual(m.snap?.hidesReference, false)
    XCTAssertEqual(sent, [])
    XCTAssertTrue(api.sentGrades.isEmpty)
    let again = SessionModel(client: api, recorder: FakeRecorder())
    await again.begin()
    XCTAssertNil(again.snap?.followUp)
    XCTAssertEqual(again.snap?.verdict, "Incorrect")
    // The next card starts clean.
    api.nexts = [.success(question(step: 4, card: 6))]
    await again.next()
    XCTAssertNil(again.snap?.skipped)
    XCTAssertEqual(again.snap?.gradesPending, [])
  }

  /// An older server grades the first answer before the follow-up is settled: not shown until
  /// he skips, and then by whether a required idea is missing.
  func testAnOlderServersFollowUp() async {
    for (incomplete, verdict) in [(true, "Incorrect"), (false, "Correct")] {
      let m = asked()
      var older = probed("open", final: "hard", result: "almost")
      older.incomplete = incomplete
      api.feedbacks[8] = older
      await m.refresh(8)
      XCTAssertEqual(m.snap?.followUp, .open)
      XCTAssertNil(m.snap?.verdict)
      await m.skipFollowUp()
      XCTAssertEqual(m.snap?.verdict, verdict)
    }
  }

  /// The check failed, which isn't his fault: the server passes the answer.
  func testAFollowUpThatCouldNotBeCheckedIsCorrect() async {
    let m = asked()
    m.setReply("billing.now")
    let failed = probed("failed", answer: "billing.now", final: "good", result: "correct")
    api.replies = [.success(failed)]
    await m.sendReply()
    XCTAssertEqual(m.snap?.verdict, "Correct")
    XCTAssertEqual(m.snap?.hidesReference, false)
  }

  func testAnEmptyReplyIsNotSent() async {
    let m = asked()
    m.setReply(" \n")
    await m.sendReply()
    XCTAssertEqual(sent, [])
  }

  /// Speech goes to the reply, not the answer, and stops when he skips.
  func testTheReplyCanBeSpoken() async {
    let rec = FakeRecorder()
    let m = asked(recorder: rec)
    m.setReply("I think")
    api.transcribes = [.success("billing.now"), .success("too late")]
    api.replies = [.failure(URLError(.notConnectedToInternet))]
    await m.toggleMic()
    XCTAssertEqual(m.mic, .recording)
    await m.toggleMic()
    XCTAssertEqual(m.snap?.reply, "I think billing.now")
    XCTAssertEqual(m.snap?.draft, "")
    XCTAssertEqual(m.snap?.drafts, [:])
    await m.toggleMic()
    await m.skipFollowUp()
    XCTAssertEqual(m.mic, .idle)
    XCTAssertEqual(rec.stops, 2)
    await m.toggleMic()  // settled: nothing left to dictate into
    XCTAssertEqual(m.mic, .idle)
  }

  /// A reply half typed is still there after a relaunch.
  func testAHalfTypedReplySurvivesARelaunch() async {
    asked().setReply("billing")
    let m = SessionModel(client: api, recorder: FakeRecorder())
    XCTAssertEqual(m.snap?.reply, "billing")
    XCTAssertEqual(m.snap?.followUp, .open)
  }

  /// Only a free answer waits: the others can't get a follow-up. A failed grade shows it too.
  func testTheReferenceWaitsForTheGradeOfAFreeAnswer() {
    var s = Snapshot(sessionId: 1, step: question(step: 3, card: 5))
    s.submitted = Submitted(attemptId: 8, reference: "R", explanation: "E")
    XCTAssertTrue(s.hidesReference)
    s.feedback = feedback(8, final: nil)
    XCTAssertTrue(s.hidesReference)
    s.feedback?.needsGrade = true
    XCTAssertFalse(s.hidesReference)
    s.feedback = nil
    s.step?.type = "exact"
    XCTAssertFalse(s.hidesReference)
  }

  // MARK: The failure model

  /// The reply landed but its response was lost: the attempt is read again and shows it.
  func testALostResponseShowsWhatTheServerHas() async {
    let m = asked()
    m.setReply("billing.now")
    api.replies = [.failure(URLError(.networkConnectionLost))]
    api.feedbacks[8] = probed("right", answer: "billing.now", final: "good", result: "correct")
    await m.sendReply()
    XCTAssertNil(m.error)
    XCTAssertEqual(m.snap?.verdict, "Correct")
    XCTAssertEqual(sent.count, 1)
  }

  /// It never landed: the question stays, with his text and an error, and he can send again.
  func testAReplyThatNeverLandedCanBeSentAgain() async {
    for readable in [true, false] {
      let m = asked()
      m.setReply("billing.now")
      if !readable { api.feedbacks[8] = nil }
      api.replies = [.failure(URLError(.timedOut))]
      await m.sendReply()
      XCTAssertNotNil(m.error)
      XCTAssertEqual(m.snap?.followUp, .open)
      XCTAssertEqual(m.snap?.reply, "billing.now")
      XCTAssertNil(m.replying)
      let right = probed("right", answer: "billing.now", final: "good", result: "correct")
      api.replies = [.success(right)]
      await m.sendReply()
      XCTAssertNil(m.error)
      XCTAssertEqual(m.snap?.verdict, "Correct")
    }
  }

  /// Answered on another device: this reply is refused, and the one recorded shows.
  func testAFollowUpAnsweredElsewhereIsNotAskedAgain() async {
    let m = asked()
    m.setReply("mine")
    api.replies = [.failure(APIError.status(409, "the follow-up already has an answer"))]
    api.feedbacks[8] = probed("wrong", answer: "theirs", result: "incorrect")
    await m.sendReply()
    XCTAssertNil(m.error)
    XCTAssertNil(m.snap?.followUp)
    XCTAssertEqual(m.snap?.verdict, "Incorrect")
    XCTAssertEqual(m.snap?.feedback?.probe?.answer, "theirs")
  }

  /// Settled elsewhere while the app was closed or in the background: not asked again.
  func testSettledElsewhereBeforeHeComesBack() async throws {
    for relaunched in [true, false] {
      let m = asked()
      api.feedbacks[8] = probed("skipped", result: "incorrect")
      if relaunched { await m.begin() } else { m.scene(.active) }
      try await until { m.snap?.followUp == nil }
      XCTAssertEqual(m.snap?.verdict, "Incorrect")
      await m.end()
    }
  }

  /// The reply reached the server though the app heard nothing, then he skipped: the server's
  /// check still decides.
  func testSkippingAfterALostReplyFollowsTheServer() async throws {
    let m = asked()
    api.feedbacks[8] = probed("checking", answer: "billing.now", result: nil)
    await m.skipFollowUp()
    XCTAssertEqual(m.snap?.followUp, .checking)
    api.feedbacks[8] = probed("right", answer: "billing.now", final: "good", result: "correct")
    try await until { m.snap?.verdict == "Correct" }
  }

  /// A read begun before the reply went out says the question is still open. It is dropped.
  func testAReadFromBeforeTheReplyIsIgnored() async {
    let m = asked()
    m.setReply("billing.now")
    let right = probed("right", answer: "billing.now", final: "good", result: "correct")
    api.replies = [.success(right)]
    api.beforeFeedbackReply = {
      self.api.beforeFeedbackReply = nil
      await m.sendReply()
    }
    await m.refresh(8)
    XCTAssertEqual(m.snap?.feedback, right)
  }

  // MARK: 3 and 4: the result

  func testTheServersResultDecides() {
    for (result, verdict) in [("correct", "Correct"), ("incorrect", "Incorrect")] {
      for final in ["again", "hard", "good"] {
        var fb = feedback(8, final: final)
        fb.incomplete = true
        fb.result = result
        XCTAssertEqual(fb.verdict, verdict)
      }
    }
    // An older server: whether a required idea is missing decides.
    var fb = feedback(8, final: "hard")
    for older in [nil, "almost", "splendid"] {
      fb.result = older
      fb.incomplete = true
      XCTAssertEqual(fb.verdict, "Incorrect")
      fb.incomplete = false
      XCTAssertEqual(fb.verdict, "Correct")
    }
  }

  /// The marks already name the idea he missed, so the reason beside them doesn't.
  func testTheReasonDoesNotRepeatTheMarks() {
    var fb = feedback(8, final: "again")
    fb.ideaUnits = [IdeaUnit(unit: "patch billing.now", present: false)]
    let unshown = #"Your follow-up didn't show "patch billing.now"."#
    for (note, reason) in [
      (nil, nil), ("", nil), ("Missing: Patch billing.now.", nil), (unshown, nil),
      ("Missing: patch billing.now. " + unshown, nil),
      ("clock.now isn't the name it reads. " + unshown, "clock.now isn't the name it reads."),
      ("You swapped the two names.", "You swapped the two names."),
    ] {
      fb.note = note
      XCTAssertEqual(fb.reason, reason)
    }
  }

  func testTheFieldsDecode() throws {
    let wire = """
      {"attempt_id": 8, "grade_status": "done", "proposed": "good", "final": "good",
       "needs_grade": false, "applied": false, "explanation": "", "result": "correct", "details": ["one more thing"],
       "probe": {"question": "Which name?", "answer": "billing.now", "status": "right"}}
      """
    let fb = try APIClient.decoder.decode(Feedback.self, from: Data(wire.utf8))
    XCTAssertEqual(
      fb.probe, FollowUp(question: "Which name?", answer: "billing.now", status: "right"))
    XCTAssertEqual(fb.verdict, "Correct")
    XCTAssertEqual(fb.details, ["one more thing"])
  }

  func testEachVerdictHasItsHaptic() {
    XCTAssertEqual(Feedback.haptic(from: nil, to: "Incorrect"), .error)
    XCTAssertEqual(Feedback.haptic(from: nil, to: "Correct"), .success)
    XCTAssertNil(Feedback.haptic(from: "Correct", to: nil))
  }

  // MARK: 5: Continue

  func testContinueWhileTheFollowUpIsOpen() async {
    let m = asked()
    m.setReply("half")
    api.nexts = [.success(question(step: 4, card: 6))]
    await m.next()
    XCTAssertEqual(m.step?.stepId, 4)
    XCTAssertNil(m.snap?.reply)
    XCTAssertNil(m.snap?.followUp)
    XCTAssertEqual(sent, [])
  }

  /// Left while the reply is checked: the next card comes, and the grade counts as on its way.
  func testContinueWhileTheReplyIsChecked() async {
    let m = asked()
    m.setReply("billing.now")
    let checking = probed("checking", answer: "billing.now", result: nil)
    api.replies = [.success(checking)]
    api.feedbacks[8] = checking
    await m.sendReply()
    XCTAssertFalse(m.busy)
    api.nexts = [.success(Step(done: true, reviewMinutes: 0, lessonMinutes: 0))]
    m.late = true  // the 20-second way out
    await m.next()
    XCTAssertTrue(m.done)
    XCTAssertNil(m.snap?.feedback)
    XCTAssertEqual(m.snap?.gradesPending, [8])
    await m.settle()
    XCTAssertEqual(m.snap?.gradesPending, [8])  // still being checked
    api.feedbacks[8] = probed("right", answer: "billing.now", final: "good", result: "correct")
    api.nexts = [.success(Step(done: true, reviewMinutes: 0, lessonMinutes: 0))]
    await m.settle()
    XCTAssertEqual(m.snap?.gradesPending, [])
  }

  /// Tapped while the reply is on its way: the reply gets there first, taken or lost.
  func testContinueWaitsForTheReplyToLand() async {
    for lost in [false, true] {
      let m = asked()
      api.calls = []
      m.setReply("billing.now")
      api.replies = [
        lost
          ? .failure(URLError(.networkConnectionLost))
          : .success(probed("checking", answer: "billing.now", result: nil))
      ]
      api.nexts = [.success(question(step: 4, card: 6))]
      api.beforeReplyReply = {
        m.late = true  // the 20-second way out
        await m.next()
        XCTAssertFalse(self.api.calls.contains("next"))
      }
      await m.sendReply()
      XCTAssertEqual(m.step?.stepId, 4)
      XCTAssertFalse(m.busy)
      XCTAssertNil(m.replying)
      XCTAssertNil(m.error)
      XCTAssertEqual(m.snap?.gradesPending, [8])
      XCTAssertEqual(Array(api.calls.prefix(2)), ["reply 8 billing.now", "next"])
    }
  }

  // MARK: 6: the step being left

  func testNextNamesTheStepBeingLeft() async {
    let done = Step(done: true, reviewMinutes: 0, lessonMinutes: 0)
    api.nexts = [
      .success(question(step: 3, card: 5)), .failure(URLError(.networkConnectionLost)),
      .success(done), .success(question(step: 9, card: 6)),
    ]
    let m = SessionModel(client: api, recorder: FakeRecorder())
    await m.begin()
    await m.next()  // lost: asked again for the same step
    await m.next()
    XCTAssertTrue(m.done)
    await m.next()  // from the done screen, still the last step served
    XCTAssertEqual(api.leaving, [nil, 3, 3, 3])
    XCTAssertEqual(m.step?.stepId, 9)
  }

  func testTheRequests() async throws {
    URLProtocol.registerClass(StubProtocol.self)
    defer { URLProtocol.unregisterClass(StubProtocol.self) }
    let client = APIClient(baseURL: "http://stub.invalid")
    StubProtocol.reply = (200, #"{"done": true, "review_minutes": 0, "lesson_minutes": 0}"#)
    _ = try await client.next(4, leaving: 7)
    XCTAssertEqual(StubProtocol.last?.url?.path(), "/sessions/4/next")
    XCTAssertEqual(StubProtocol.body as? [String: Int], ["leaving": 7])
    _ = try await client.next(4, leaving: nil)
    XCTAssertTrue(StubProtocol.body?["leaving"] is NSNull)
    StubProtocol.reply = (
      202,
      """
      {"attempt_id": 8, "grade_status": "done", "final": "again", "result": null, "needs_grade": false,
       "applied": false, "explanation": "",
       "probe": {"question": "Which name?", "answer": "billing.now", "status": "checking"}}
      """
    )
    let fb = try await client.answerFollowUp(8, "billing.now")
    XCTAssertEqual(StubProtocol.last?.url?.path(), "/attempts/8/probe")
    XCTAssertEqual(StubProtocol.body as? [String: String], ["answer": "billing.now"])
    XCTAssertTrue(fb.settling)
    XCTAssertEqual(SessionModel.pollDelay(fb, for: 8, elapsed: .seconds(4)), .zero)
  }
}
