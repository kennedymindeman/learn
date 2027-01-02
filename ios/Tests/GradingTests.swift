import SwiftUI
import XCTest

@testable import Learn

/// #176: Continue waits for the grade, and a tap on it is taken once.
@MainActor
final class GradingTests: XCTestCase {
  let api = FakeAPI()

  override func setUp() { clear() }
  override func tearDown() { clear() }

  func clear() {
    for k in [SessionModel.key, SessionModel.unsentKey] {
      UserDefaults.standard.removeObject(forKey: k)
    }
  }

  func probed(_ status: String, answer: String? = nil, final: String = "again") -> Feedback {
    var fb = feedback(7, final: final)
    fb.probe = FollowUp(question: "Which name?", answer: answer, status: status)
    return fb
  }

  /// An answer just sent, its grade pending; or with `followUp` its follow-up, open.
  func answered(followUp: Bool = false) async -> SessionModel {
    var s = Snapshot(sessionId: 1, step: question(step: 3, card: 5))
    if followUp {
      s.answer = "an answer"
      s.submitted = Submitted(attemptId: 7, reference: "R", explanation: "E")
      s.feedback = probed("open")
    }
    UserDefaults.standard.set(try! JSONEncoder().encode(s), forKey: SessionModel.key)
    let m = SessionModel(client: api, recorder: FakeRecorder())
    api.feedbacks[7] = followUp ? s.feedback : feedback(7, final: nil)
    api.nexts = [.success(question(step: 4, card: 6))]
    if !followUp {
      api.submits = [.success(Submitted(attemptId: 7, reference: "R", explanation: "E"))]
      await m.submit("an answer")
    }
    return m
  }

  func until(_ met: () -> Bool, file: StaticString = #filePath, line: UInt = #line) async throws {
    for _ in 0..<500 where !met() { try await Task.sleep(for: .milliseconds(10)) }
    XCTAssertTrue(met(), "never happened", file: file, line: line)
  }

  func refused(_ m: SessionModel, file: StaticString = #filePath, line: UInt = #line) async {
    XCTAssertTrue(m.grading, file: file, line: line)
    await m.next()
    XCTAssertEqual(m.step?.stepId, 3, file: file, line: line)
    XCTAssertFalse(api.calls.contains("next"), file: file, line: line)
    XCTAssertFalse(m.movingOn, file: file, line: line)
  }

  func allowed(_ m: SessionModel, file: StaticString = #filePath, line: UInt = #line) async {
    XCTAssertFalse(m.grading, file: file, line: line)
    await m.next()
    XCTAssertEqual(m.step?.stepId, 4, file: file, line: line)
    await m.end()
  }

  func testContinueWaitsForTheGrade() async throws {
    let m = await answered()
    await refused(m)  // before the first reply
    try await until { m.snap?.feedback != nil }
    await refused(m)
    api.feedbacks[7] = feedback(7)
    try await until { m.final != nil }
    await allowed(m)
  }

  func testAFailedGradeLetsHimMoveOn() async throws {
    let m = await answered()
    await refused(m)
    var failed = feedback(7, final: nil)
    failed.gradeStatus = "failed"
    failed.needsGrade = true
    api.feedbacks[7] = failed
    api.grades = [feedback(7, final: "again")]
    try await until { m.snap?.feedback?.needsGrade == true }
    await allowed(m)
  }

  func testAGradeThatCannotBeLoadedLetsHimMoveOn() async throws {
    let m = await answered()
    api.feedbacks[7] = nil
    await refused(m)
    try await until { m.feedbackUnavailable }
    await allowed(m)
  }

  /// The grade is still on its way, and counts once it lands.
  func testASlowGradeLetsHimMoveOn() async throws {
    XCTAssertEqual(SessionModel(client: api).gradeLimit, .seconds(20))
    var s = Snapshot(sessionId: 1, step: question(step: 3, card: 5))
    s.submitted = Submitted(attemptId: 7, reference: "R", explanation: "E")
    UserDefaults.standard.set(try! JSONEncoder().encode(s), forKey: SessionModel.key)
    let m = SessionModel(client: api, recorder: FakeRecorder())
    m.gradeLimit = .milliseconds(300)
    api.feedbacks[7] = feedback(7, final: nil)
    api.nexts = [.success(question(step: 4, card: 6))]
    await m.begin()  // relaunched on it: the wait starts again
    await refused(m)
    try await until { m.late }
    m.retryFeedback()  // asking again doesn't take Continue away
    await m.next()
    XCTAssertEqual(m.step?.stepId, 4)
    XCTAssertEqual(m.snap?.gradesPending, [7])
    await m.end()
  }

  /// His reply on its way, then being checked. It has a limit of its own.
  func testContinueWaitsForTheReplysCheck() async throws {
    for slow in [false, true] {
      api.calls = []
      let m = await answered(followUp: true)
      if slow { m.gradeLimit = .milliseconds(300) }
      m.late = true  // the grade took too long, then brought the question
      XCTAssertFalse(m.grading)
      m.setReply("billing.now")
      let checking = probed("checking", answer: "billing.now")
      api.replies = [.success(checking)]
      api.feedbacks[7] = checking
      api.beforeReplyReply = { await self.refused(m) }
      await m.sendReply()
      await refused(m)
      if !slow { api.feedbacks[7] = probed("right", answer: "billing.now", final: "good") }
      try await until { !m.grading }
      XCTAssertEqual(m.late, slow)
      await allowed(m)
    }
  }

  /// A reply that failed is sent again, before its 20 seconds ran out or after: each send has
  /// 20 of its own, and the first one's can't end the second's early.
  func testAReplySentAgainHasItsOwnLimit() async throws {
    for wait in [300, 700] {
      api.calls = []
      let m = await answered(followUp: true)
      m.gradeLimit = .milliseconds(500)
      m.setReply("billing.now")
      let checking = probed("checking", answer: "billing.now")
      api.replies = [.failure(URLError(.notConnectedToInternet)), .success(checking)]
      await m.sendReply()
      XCTAssertEqual(m.snap?.followUp, .open)
      try await Task.sleep(for: .milliseconds(wait))
      XCTAssertEqual(m.late, wait > 500)
      api.feedbacks[7] = checking
      api.beforeReplyReply = { await self.refused(m) }
      await m.sendReply()
      await refused(m)
      try await Task.sleep(for: .milliseconds(300))
      await refused(m)
      try await until { m.late }
      await allowed(m)
      api.beforeReplyReply = nil
    }
  }

  func testTwoQuickTapsMoveOnOnce() async {
    let m = await answered(followUp: true)
    api.nexts.append(.success(question(step: 9, card: 9)))
    api.beforeNextReply = {
      XCTAssertTrue(m.movingOn)
      try? await Task.sleep(for: .milliseconds(100))  // the second tap lands here
    }
    async let first: Void = m.next()
    async let second: Void = m.next()
    _ = await (first, second)
    XCTAssertEqual(api.calls.filter { $0 == "next" }.count, 1)
    XCTAssertEqual(m.step?.stepId, 4)
    XCTAssertFalse(m.movingOn)
  }

  /// The next card's foot, where Continue was, takes no taps just as it arrives, and does within
  /// half a second. PolishTests taps it.
  func testTheNextCardsFootTakesNoTapsAtFirst() async throws {
    let m = await answered(followUp: true)
    XCTAssertFalse(m.arriving)
    await m.next()
    XCTAssertEqual(m.step?.stepId, 4)
    XCTAssertTrue(m.arriving)
    let start = ContinuousClock.now
    while m.arriving { try await Task.sleep(for: .milliseconds(5)) }
    XCTAssertLessThan(start.duration(to: .now), .milliseconds(500))
    await m.end()
  }

  func testAFailedMoveCanBeTappedAgain() async {
    let m = await answered(followUp: true)
    api.nexts.insert(.failure(URLError(.timedOut)), at: 0)
    await m.next()
    XCTAssertFalse(m.movingOn)
    XCTAssertNotNil(m.error)
    await allowed(m)
  }

  /// VoiceOver hears that it's grading, then the result; or that he can move on without it.
  func testVoiceOverHearsTheGradeArrive() async throws {
    let say = Voice.say
    defer { Voice.say = say }
    for slow in [false, true] {
      var said: [String] = []
      Voice.say = { said.append($0) }
      let m = await answered()
      let scene = try XCTUnwrap(
        UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
      let window = UIWindow(windowScene: scene)
      window.rootViewController = UIHostingController(
        rootView: SessionView(model: m, lookups: APIClient(baseURL: "http://stub.invalid")) {})
      window.isHidden = false
      try await until { !said.isEmpty }
      XCTAssertEqual(said, ["Grading. Checking your answer"])
      if slow { m.late = true } else { api.feedbacks[7] = feedback(7) }
      try await until { said.count > 1 }
      try await Task.sleep(for: .milliseconds(300))
      XCTAssertEqual(
        said,
        [
          "Grading. Checking your answer",
          slow
            ? "Checking your answer. Your answer is saved. The grade will come later, so you can move on."
            : "Correct",
        ])
      window.isHidden = true
      await m.end()
    }
  }
}
