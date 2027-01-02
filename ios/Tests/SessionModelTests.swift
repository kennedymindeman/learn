import XCTest

/// A scripted server: each call takes the next canned reply for its endpoint.
@testable import Learn

/// On the main actor, as the model is: off it, a poll and a test appended to `calls` at once.
@MainActor
final class FakeAPI: SessionAPI {
  var nexts: [Result<Step, Error>] = []
  var submits: [Result<Submitted, Error>] = []
  var feedbacks: [Int: Feedback] = [:]
  var grades: [Feedback] = []
  var sentGrades: [String] = []
  var lostGradeReply = false
  var lessons: [Int: LessonStatus] = [:]
  var ungraded: [Ungraded] = []
  var calls: [String] = []
  var beforeNeedsGradeReply: (() async -> Void)?

  func needsGrade() async throws -> [Ungraded] {
    calls.append("needsGrade")
    if let hook = beforeNeedsGradeReply {
      beforeNeedsGradeReply = nil
      await hook()
    }
    return ungraded
  }

  /// GET /today's reply; nil is a server without it.
  var todayStatus: TodayStatus?
  var todayCalls = 0
  func today() async throws -> TodayStatus {
    todayCalls += 1
    guard let todayStatus else { throw APIError.status(404, "not found") }
    return todayStatus
  }

  var unknownSessions: Set<Int> = []
  func startSession(replacing old: Int?, section: Int?) async throws -> Int {
    calls.append("start \(old.map(String.init) ?? "-")" + (section.map { " section \($0)" } ?? ""))
    if let old, unknownSessions.contains(old) { throw APIError.status(404, "not found") }
    return 1
  }
  var startOneErrors: [Error] = []
  func startOneCard(replacing old: Int?, card: Int?) async throws -> Int {
    calls.append(
      "startOne \(old.map(String.init) ?? "-") card \(card.map(String.init) ?? "-")")
    if !startOneErrors.isEmpty { throw startOneErrors.removeFirst() }
    return 1
  }
  /// GET /reviews/upcoming's reply; nil is a server that can't be reached.
  var cards: [OneCard.Card]?
  var upcomingCalls = 0
  var beforeUpcomingReply: (() async -> Void)?
  func upcoming(until: Date, limit: Int) async throws -> [OneCard.Card] {
    upcomingCalls += 1
    if let hook = beforeUpcomingReply {
      beforeUpcomingReply = nil
      await hook()
    }
    guard let cards else { throw URLError(.notConnectedToInternet) }
    return cards
  }
  func endSession(_ id: Int) async throws { calls.append("end") }
  func sessionExists(_ id: Int) async throws -> Bool {
    calls.append("exists \(id)")
    return !unknownSessions.contains(id)
  }
  var beforeNextReply: (() async -> Void)?
  var leaving: [Int?] = []
  func next(_ session: Int, leaving: Int?) async throws -> Step {
    calls.append("next")
    self.leaving.append(leaving)
    await beforeNextReply?()
    return try nexts.removeFirst().get()
  }
  var lastClient: [String: Any] = [:]
  /// Every answer that reached the server, with the step it was for.
  var sent: [String] = []
  var beforeSubmitReply: (() async -> Void)?
  func submit(_ session: Int, step: Int, answer: String, client: [String: Any]) async throws
    -> Submitted
  {
    calls.append("submit")
    sent.append("\(step) \(answer)")
    lastClient = client
    await beforeSubmitReply?()
    return try submits.removeFirst().get()
  }
  var beforeFeedbackReply: (() async -> Void)?
  var beforeGradeReply: (() async -> Void)?
  func feedback(_ attempt: Int) async throws -> Feedback {
    calls.append("feedback \(attempt)")
    guard let fb = feedbacks[attempt] else { throw APIError.status(404, "not found") }
    await beforeFeedbackReply?()
    return fb
  }
  var replies: [Result<Feedback, Error>] = []
  var beforeReplyReply: (() async -> Void)?
  func answerFollowUp(_ attempt: Int, _ answer: String) async throws -> Feedback {
    calls.append("reply \(attempt) \(answer)")
    await beforeReplyReply?()
    return try replies.removeFirst().get()
  }
  func grade(_ attempt: Int, _ grade: String, client: [String: Any]) async throws -> Feedback {
    calls.append("grade \(attempt)")
    sentGrades.append(grade)
    await beforeGradeReply?()
    if lostGradeReply {
      feedbacks[attempt] = grades.removeFirst()
      throw URLError(.networkConnectionLost)
    }
    return grades.removeFirst()
  }
  func editCard(_ id: Int, _ fields: [String: String]) async throws {}
  var confusings: [[Retelling]] = []
  /// "I don't know the answer" before answering: the miss the next reply carries.
  var missed: Submitted?
  /// The miss recorded, but its explanation failed: the next reply says why.
  var replyError: String?
  var beforeConfusingReply: (() async -> Void)?
  var confusingError: Error?
  func confusing(_ step: Int, _ body: [String: String]) async throws -> Confused {
    calls.append("confusing \(step) \(body["deeper"] ?? body["question"] ?? body["reason"] ?? "-")")
    await beforeConfusingReply?()
    if let confusingError { throw confusingError }
    defer {
      missed = nil
      replyError = nil
    }
    return Confused(sections: confusings.removeFirst(), submitted: missed, error: replyError)
  }
  func helped(_ confusion: Int, index: Int) async throws {
    calls.append("helped \(confusion) \(index)")
  }
  func addCard(_ confusion: Int, index: Int) async throws {
    calls.append("addCard \(confusion) \(index)")
  }
  var lessonErrors: [Int: Error] = [:]
  func lesson(_ id: Int) async throws -> LessonStatus {
    if let e = lessonErrors[id] { throw e }
    return lessons[id]!
  }
  func continueLesson(from id: Int) async throws -> LessonStatus { lessons[id]! }
  var transcribes: [Result<String, Error>] = []
  var beforeTranscribeReply: (() async -> Void)?
  func transcribe(_ step: Int, wav: Data) async throws -> String {
    calls.append("transcribe \(step) \(wav.count)")
    await beforeTranscribeReply?()
    return try transcribes.removeFirst().get()
  }
}
final class FakeRecorder: AudioRecorder {
  var stops = 0
  var log: [String] = []
  /// A start that takes this long, as the permission prompt can.
  var startDelay: Duration?
  /// The recording came back with no file.
  var nothing = false
  var startError: Error?
  /// The recording in the temporary files.
  var file: Data?
  func start() async throws {
    log.append("start")
    if let startDelay { try? await Task.sleep(for: startDelay) }
    if let startError { throw startError }
    log.append("started")
  }
  func stop() -> Data? {
    stops += 1
    log.append("stop")
    file = nothing ? nil : Data(count: 4)
    return file
  }
  func kept() -> Data? { file }
  func discard() { file = nil }
  var onCut: (() -> Void)?
}
func question(step: Int, card: Int) -> Step {
  Step(
    sessionId: 1, stepId: step, kind: "question", cardId: card, prompt: "Why?", type: "free",
    reviewMinutes: 1, lessonMinutes: 0)
}
func feedback(_ aid: Int, final: String? = "good") -> Feedback {
  Feedback(
    attemptId: aid, gradeStatus: final == nil ? "pending" : "done", proposed: final, final: final,
    needsGrade: false, applied: false, reference: "R", explanation: "E")
}
@MainActor
final class SessionModelTests: XCTestCase {
  override func setUp() { clear() }
  override func tearDown() { clear() }

  func clear() {
    for k in [SessionModel.key, SessionModel.unsentKey] {
      UserDefaults.standard.removeObject(forKey: k)
    }
  }

  func model(
    _ api: FakeAPI, on step: Step, draft: String = "",
    recorder: AudioRecorder = FakeRecorder()
  ) -> SessionModel {
    var snap = Snapshot(sessionId: 1, step: step)
    snap.draft = draft
    if let card = step.cardId, !draft.isEmpty { snap.drafts[card] = draft }  // as setDraft keeps it
    UserDefaults.standard.set(try! JSONEncoder().encode(snap), forKey: SessionModel.key)
    return SessionModel(client: api, recorder: recorder)
  }

  /// Relaunched while a submit was in flight: the server kept the answer, so the resend
  /// shows that attempt's feedback instead of leaving the question stuck.
  func testResentAnswerShowsTheRecordedAttempt() async {
    let api = FakeAPI()
    api.submits = [.failure(APIError.answered(7))]
    var recorded = feedback(7)
    recorded.answer = "what was graded"
    api.feedbacks[7] = recorded
    let m = model(api, on: question(step: 3, card: 5), draft: "my answer, edited since")
    await m.submit("my answer, edited since")
    XCTAssertNil(m.error)
    XCTAssertEqual(m.snap?.submitted?.attemptId, 7)
    XCTAssertEqual(m.snap?.answer, "what was graded")  // the server's, not the resend
    XCTAssertEqual(m.snap?.feedback?.final, "good")
  }

  /// A guess is one tap and has no grade to wait for: moving on leaves nothing pending.
  func testAGuessHasNoGradeToWaitFor() async {
    let api = FakeAPI()
    var guess = question(step: 3, card: 5)
    guess.type = "mc"
    guess.options = ["a", "b", "c"]
    guess.guess = true
    api.submits = [.success(Submitted(attemptId: 8, reference: "b", explanation: ""))]
    api.nexts = [
      .success(
        Step(
          sessionId: 1, stepId: 4, kind: "explain", body: "Teaches it",
          reviewMinutes: 0, lessonMinutes: 1))
    ]
    let m = model(api, on: guess)
    await m.submit("a")
    XCTAssertEqual(m.snap?.answer, "a")
    XCTAssertEqual(m.snap?.submitted?.reference, "b")
    await m.next()
    XCTAssertEqual(m.step?.kind, "explain")
    XCTAssertEqual(m.snap?.gradesPending, [])
    XCTAssertFalse(api.calls.contains { $0.hasPrefix("feedback") })
  }

  /// A section's break starts as a session of its own and keeps its chapters for the top
  /// bar, across a relaunch.
  func testABreakStartsWithItsSection() async {
    let api = FakeAPI()
    api.nexts = [.success(question(step: 3, card: 5))]
    let m = SessionModel(
      client: api, recorder: FakeRecorder(),
      section: BookBreak(id: 9, label: "ch. 1–7", guessesOnly: true))
    await m.begin()
    XCTAssertTrue(api.calls.first { $0.hasPrefix("start") }?.hasSuffix("section 9") == true)
    XCTAssertEqual(m.snap?.book, "ch. 1–7")
    let relaunched = SessionModel(client: api, recorder: FakeRecorder()).snap
    XCTAssertEqual(relaunched?.book, "ch. 1–7")
    XCTAssertEqual(relaunched?.guessesOnly, true)  // its done screen says no cards joined reviews
  }

  /// The break started but its first card failed to arrive: a relaunch asks that same
  /// session again instead of starting a normal one.
  func testABreakWhoseFirstCardFailedResumesAfterRelaunch() async {
    let api = FakeAPI()
    api.nexts = [.failure(URLError(.notConnectedToInternet))]
    let m = SessionModel(
      client: api, recorder: FakeRecorder(),
      section: BookBreak(id: 9, label: "ch. 1–7", guessesOnly: false))
    await m.begin()
    XCTAssertNotNil(m.error)
    api.nexts = [.success(question(step: 3, card: 5))]
    let relaunched = SessionModel(client: api, recorder: FakeRecorder())  // no section given
    XCTAssertEqual(relaunched.snap?.book, "ch. 1–7")
    await relaunched.begin()
    XCTAssertEqual(api.calls.filter { $0.hasPrefix("start") }.count, 1)
    XCTAssertEqual(relaunched.step?.stepId, 3)
    XCTAssertEqual(relaunched.snap?.book, "ch. 1–7")
    XCTAssertEqual(relaunched.snap?.guessesOnly, false)
  }

  /// A saved break the server no longer has (a reset database): resuming it drops the
  /// saved session and goes back to Today, instead of retrying it forever.
  func testAResumedBreakTheServerLostGoesBackToToday() async {
    let api = FakeAPI()
    api.nexts = [.failure(APIError.status(404, "not found"))]
    api.unknownSessions = [4]
    let saved = Snapshot(sessionId: 4, book: "ch. 1–7", guessesOnly: false)
    UserDefaults.standard.set(try! JSONEncoder().encode(saved), forKey: SessionModel.key)
    let m = SessionModel(client: api, recorder: FakeRecorder())
    await m.begin()
    XCTAssertTrue(m.gone)
    XCTAssertNil(m.error)
    XCTAssertNil(m.snap)
    XCTAssertNil(SessionModel.saved())  // a relaunch lands on Today
    XCTAssertFalse(api.calls.contains { $0.hasPrefix("start") })  // no normal session in its place
  }

  /// Resumed at an unanswered question whose session the server lost: the answer is
  /// refused with 404, the server confirms the session is gone, and the app goes back to
  /// Today. In a normal session and in a break.
  func testAnAnswerToASessionTheServerLostGoesBackToToday() async {
    for book in [nil, "ch. 1–7"] {
      UserDefaults.standard.removeObject(forKey: SessionModel.key)
      let api = FakeAPI()
      api.submits = [.failure(APIError.status(404, "not found"))]
      api.unknownSessions = [1]
      let saved = Snapshot(
        sessionId: 1, step: question(step: 3, card: 5), book: book,
        guessesOnly: book.map { _ in false }, bookId: book.map { _ in 2 })
      UserDefaults.standard.set(try! JSONEncoder().encode(saved), forKey: SessionModel.key)
      let m = SessionModel(client: api, recorder: FakeRecorder())
      await m.begin()  // back on the question, as saved
      XCTAssertEqual(m.step?.stepId, 3)
      await m.submit("my answer")
      XCTAssertTrue(m.gone, "\(book ?? "normal")")
      XCTAssertNil(m.error)
      XCTAssertNil(SessionModel.saved())  // a relaunch lands on Today
      XCTAssertEqual(api.calls.filter { $0 != "needsGrade" }, ["submit", "exists 1"])
    }
  }

  /// A 404 while the session is still there (a card gone, say) is shown as an error, not
  /// taken for a lost session.
  func testA404WhileTheSessionExistsIsAnError() async {
    let api = FakeAPI()
    api.submits = [.failure(APIError.status(404, "not found"))]
    api.nexts = [.failure(APIError.status(404, "not found"))]
    let m = model(api, on: question(step: 3, card: 5), draft: "x")
    await m.submit("x")
    XCTAssertFalse(m.gone)
    XCTAssertEqual(m.error, "not found")
    XCTAssertEqual(m.step?.stepId, 3)
    await m.next()
    XCTAssertFalse(m.gone)
    XCTAssertEqual(m.error, "not found")
    XCTAssertNotNil(SessionModel.saved())
    XCTAssertEqual(
      api.calls.filter { $0 != "needsGrade" }, ["submit", "exists 1", "next", "exists 1"])
  }

  /// The server's words step is the step on screen, with the break's book for its
  /// lookups, across a relaunch; moving on asks for the next.
  func testABreaksWordsStepKeepsItsBook() async {
    let api = FakeAPI()
    let words = Step(
      sessionId: 1, stepId: 7, kind: "words", body: "", reviewMinutes: 0, lessonMinutes: 0)
    api.nexts = [.success(words), .success(question(step: 8, card: 5))]
    let m = SessionModel(
      client: api, recorder: FakeRecorder(),
      section: BookBreak(id: 9, label: "ch. 1–7", guessesOnly: false, bookId: 2))
    await m.begin()
    XCTAssertEqual(m.step?.kind, "words")
    let relaunched = SessionModel(client: api, recorder: FakeRecorder()).snap
    XCTAssertEqual(relaunched?.step?.kind, "words")
    XCTAssertEqual(relaunched?.bookId, 2)
    await m.next()
    XCTAssertEqual(m.step?.stepId, 8)
  }

  /// The break's last card moved on from before its grade: the server holds the words
  /// step until it lands, and says so; the app asks again until it comes, whatever its
  /// own list of pending grades says.
  func testABreakWaitingOnItsLastGradeGetsItsWordsStep() async {
    let api = FakeAPI()
    let words = Step(
      sessionId: 1, stepId: 9, kind: "words", body: "", reviewMinutes: 0, lessonMinutes: 0)
    let waiting = Step(done: true, reviewMinutes: 0, lessonMinutes: 0, breakWaiting: true)
    api.nexts = [.success(waiting), .success(waiting), .success(words)]
    var snap = Snapshot(
      sessionId: 1, step: question(step: 3, card: 5), book: "ch. 1–7", guessesOnly: false, bookId: 2
    )
    snap.submitted = Submitted(attemptId: 8, reference: "R", explanation: "E")
    snap.feedback = feedback(8, final: "good")  // graded here: nothing pending on this device
    UserDefaults.standard.set(try! JSONEncoder().encode(snap), forKey: SessionModel.key)
    let m = SessionModel(client: api, recorder: FakeRecorder())
    await m.next()
    XCTAssertTrue(m.done)
    XCTAssertEqual(m.snap?.gradesPending, [])
    XCTAssertTrue(m.checking)  // the done screen says it is checking
    await m.poll()
    XCTAssertTrue(m.checking)  // still held
    await m.poll()
    XCTAssertEqual(m.step?.kind, "words")
    XCTAssertFalse(m.checking)
  }

  /// The server says the break is done: no checking, though a grade is still pending here.
  func testABreakTheServerCallsDoneIsDone() async {
    let api = FakeAPI()
    api.nexts = [
      .success(Step(done: true, reviewMinutes: 0, lessonMinutes: 0, breakWaiting: false))
    ]
    var snap = Snapshot(
      sessionId: 1, step: question(step: 3, card: 5), book: "ch. 1–7", guessesOnly: false, bookId: 2
    )
    snap.submitted = Submitted(attemptId: 8, reference: "R", explanation: "E")
    UserDefaults.standard.set(try! JSONEncoder().encode(snap), forKey: SessionModel.key)
    let m = SessionModel(client: api, recorder: FakeRecorder())
    m.late = true  // the 20-second way out
    await m.next()
    XCTAssertEqual(m.snap?.gradesPending, [8])
    XCTAssertFalse(m.checking)
    await m.poll()
    XCTAssertEqual(api.calls.filter { $0 == "next" }.count, 1)  // not asked again
  }

  /// A guess at a section not read yet comes back with no answer, and nothing to wait for.
  func testAHeldGuessHasNoAnswerAndNoGrade() async {
    let api = FakeAPI()
    var guess = question(step: 3, card: 5)
    guess.guess = true
    guess.held = true
    guess.role = "preview"
    api.submits = [.success(Submitted(attemptId: 8, reference: nil, explanation: ""))]
    api.nexts = [.success(Step(done: true, reviewMinutes: 0, lessonMinutes: 0))]
    let m = model(api, on: guess)
    await m.submit("they marry")
    XCTAssertEqual(m.snap?.answer, "they marry")
    XCTAssertNil(m.snap?.submitted?.reference)
    await m.next()
    XCTAssertTrue(m.done)
    XCTAssertEqual(m.snap?.gradesPending, [])
    XCTAssertFalse(api.calls.contains { $0.hasPrefix("feedback") })
  }

  static let refused = APIError.status(409, "no open question with that id in this session")
  static let taken = Submitted(attemptId: 8, reference: "R", explanation: "E")

  /// The question went back to the queue and is served again as another step: the answer goes
  /// there by itself, once, and nothing is said about it.
  func testARefusedAnswerIsSentToTheSameQuestion() async {
    for type in ["free", "mc"] {
      clear()
      let api = FakeAPI()
      var (old, new) = (question(step: 3, card: 5), question(step: 9, card: 5))
      (old.type, new.type) = (type, type)
      if type == "mc" { (old.options, new.options) = (["my answer", "b"], ["my answer", "b"]) }
      api.submits = [.failure(Self.refused), .success(Self.taken)]
      api.nexts = [.success(new)]
      api.feedbacks[8] = feedback(8)
      let m = model(api, on: old)
      m.setDraft("my answer")
      var notices: [String?] = []
      var kept: [String?] = []
      api.beforeNextReply = {
        notices.append(m.notice)
        kept.append(SessionModel.saved()?.drafts[5])
      }
      api.beforeSubmitReply = {
        notices.append(m.notice)
        kept.append(SessionModel.saved()?.drafts[5])
      }
      await m.submit("my answer")
      XCTAssertEqual(api.sent, ["3 my answer", "9 my answer"])
      XCTAssertEqual(api.lastClient["input_mode"] as? String, type == "mc" ? "tap" : "keyboard")
      XCTAssertEqual(notices, [nil, nil, nil])
      XCTAssertEqual(kept, ["my answer", "my answer", "my answer"], "lost if the app dies here")
      XCTAssertNil(m.error)
      XCTAssertNil(m.notice)
      XCTAssertFalse(m.busy)
      XCTAssertEqual(m.step?.stepId, 9)
      XCTAssertEqual(m.snap?.submitted?.attemptId, 8)
      XCTAssertEqual(m.snap?.answer, "my answer")
      XCTAssertEqual(m.snap?.drafts, [:])
      XCTAssertNil(m.snap?.lastRejectedCard)
    }
  }

  /// Another card, or the same one asking something else, never gets the answer.
  func testARefusedAnswerIsNotSentToAnotherQuestion() async {
    var reworded = question(step: 9, card: 5)
    reworded.prompt = "Why not?"
    var tapped = question(step: 9, card: 5)
    tapped.type = "mc"
    tapped.options = ["a", "b"]
    var guess = question(step: 9, card: 5)
    guess.guess = true
    let taught = Step(
      sessionId: 1, stepId: 9, kind: "explain", body: "Why", cardId: 5, prompt: "Why?",
      type: "free", reviewMinutes: 0, lessonMinutes: 1)
    let done = Step(done: true, reviewMinutes: 0, lessonMinutes: 0)
    for next in [question(step: 9, card: 6), reworded, tapped, guess, taught, done] {
      clear()
      let api = FakeAPI()
      api.submits = [.failure(Self.refused)]
      api.nexts = [.success(next)]
      let m = model(api, on: question(step: 3, card: 5))
      m.setDraft("my answer")
      await m.submit("my answer")
      XCTAssertEqual(api.sent, ["3 my answer"], "\(next)")
      XCTAssertEqual(m.step, next)
      XCTAssertNil(m.snap?.submitted)
      XCTAssertEqual(m.snap?.drafts[5], "my answer")
      XCTAssertTrue(m.notice?.contains("wasn't checked") == true, "\(next)")
    }
  }

  /// A guess isn't sent again, to another guess or to the card's real question.
  func testARefusedGuessIsNotSentAgain() async {
    var guess = question(step: 3, card: 5)
    guess.guess = true
    var again = guess
    again.stepId = 9
    for next in [again, question(step: 9, card: 5)] {
      clear()
      let api = FakeAPI()
      api.submits = [.failure(Self.refused)]
      api.nexts = [.success(next)]
      let m = model(api, on: guess)
      await m.submit("a guess")
      XCTAssertEqual(api.sent, ["3 a guess"])
      XCTAssertEqual(m.step?.stepId, 9)
      XCTAssertNil(m.snap?.submitted)
    }
  }

  /// Only a refusal says the answer wasn't recorded. After a lost reply, or any other error,
  /// it waits for his tap, and goes to the same step, where the server takes it once.
  func testALostReplyIsNotSentAgain() async {
    for error in [URLError(.timedOut), APIError.status(500, "x")] as [Error] {
      clear()
      let api = FakeAPI()
      api.submits = [.failure(error), .failure(APIError.answered(8))]
      api.feedbacks[8] = feedback(8)
      let m = model(api, on: question(step: 3, card: 5))
      m.setDraft("my answer")
      await m.submit("my answer")
      XCTAssertEqual(api.calls, ["submit"])
      XCTAssertNotNil(m.error)
      XCTAssertEqual(m.snap?.maybeSent, [5: 3])
      await m.submit("my answer")
      XCTAssertEqual(api.sent, ["3 my answer", "3 my answer"])
      XCTAssertEqual(m.snap?.submitted?.attemptId, 8)
    }
  }

  /// The reply to the second send is lost: the same rule, for the step it went to.
  func testALostReplyToTheSecondSend() async {
    let api = FakeAPI()
    api.submits = [
      .failure(Self.refused), .failure(URLError(.timedOut)), .failure(APIError.answered(8)),
    ]
    api.nexts = [.success(question(step: 9, card: 5))]
    api.feedbacks[8] = feedback(8)
    let m = model(api, on: question(step: 3, card: 5))
    m.setDraft("my answer")
    await m.submit("my answer")
    XCTAssertEqual(api.calls, ["submit", "next", "submit"])
    XCTAssertNotNil(m.error)
    XCTAssertEqual(SessionModel.saved()?.maybeSent, [5: 9])
    XCTAssertEqual(SessionModel.saved()?.draft, "my answer")
    let restored = SessionModel(client: api, recorder: FakeRecorder())
    await restored.begin()
    await restored.submit("my answer")
    XCTAssertEqual(api.sent, ["3 my answer", "9 my answer", "9 my answer"])
    XCTAssertEqual(restored.snap?.submitted?.attemptId, 8)
  }

  /// The reply to the same text, sent for an earlier step, was lost: it may be recorded, and a
  /// refusal of this step doesn't say. It waits for his tap.
  func testAnAnswerThatMayBeSavedIsNotSentAgain() async {
    let api = FakeAPI()
    api.submits = [.failure(Self.refused)]
    api.nexts = [.success(question(step: 9, card: 5))]
    let m = model(api, on: question(step: 3, card: 5))
    m.setDraft("my answer")
    m.snap?.maybeSent = [5: 1]
    await m.submit("my answer")
    XCTAssertEqual(api.sent, ["3 my answer"])
    XCTAssertEqual(m.snap?.draft, "my answer")
  }

  /// He typed more while the answer was on its way: the edit stays, unsent.
  func testAnEditWhileTheAnswerIsSentStays() async {
    let api = FakeAPI()
    api.submits = [.failure(Self.refused)]
    api.nexts = [.success(question(step: 9, card: 5))]
    let m = model(api, on: question(step: 3, card: 5))
    m.setDraft("my answer")
    api.beforeSubmitReply = { m.setDraft("my answer, and more") }
    await m.submit("my answer")
    XCTAssertEqual(api.sent, ["3 my answer"])
    XCTAssertEqual(m.snap?.draft, "my answer, and more")
    XCTAssertTrue(m.notice?.contains("Tap Check answer") == true)
  }

  /// Refused twice: the question is served again with the draft, and he sends it.
  func testUnservedQuestionIsServedAgainWithTheDraft() async {
    let api = FakeAPI()
    api.submits = [.failure(Self.refused), .failure(Self.refused)]
    api.nexts = [.success(question(step: 7, card: 5)), .success(question(step: 9, card: 5))]
    let m = model(api, on: question(step: 3, card: 5), draft: "half typed")
    await m.submit("half typed")
    XCTAssertNil(m.error)
    XCTAssertEqual(m.step?.stepId, 9)
    XCTAssertEqual(m.snap?.draft, "half typed")
    XCTAssertNil(m.snap?.submitted)
    XCTAssertEqual(
      m.notice,
      "This question was from an earlier session, so your answer wasn't checked. It's still here. Tap Check answer."
    )

    let restored = SessionModel(client: api)
    await restored.begin()
    XCTAssertEqual(restored.snap?.draft, "half typed")
    XCTAssertTrue(restored.snap?.draftNotice?.contains("Check answer") == true)
    XCTAssertNil(restored.snap?.feedback)
    XCTAssertEqual(api.calls, ["submit", "next", "submit", "next", "needsGrade"])

    // A lost response to the retry: the server's recorded answer wins.
    api.submits = [.failure(URLError(.timedOut)), .failure(APIError.answered(7))]
    var saved = feedback(7)
    saved.answer = "half typed"
    api.feedbacks[7] = saved
    await restored.submit("half typed")
    XCTAssertNotNil(restored.error)
    XCTAssertNil(restored.snap?.draftNotice)
    XCTAssertEqual(restored.snap?.draft, "half typed")
    restored.setDraft("edited")
    await restored.submit("edited")
    XCTAssertEqual(restored.snap?.answer, "half typed")
    XCTAssertEqual(restored.final, "good")
    XCTAssertNil(restored.snap?.draftNotice)
    XCTAssertNil(restored.snap?.drafts[5])
  }

  func testRefreshAfterRejectionResumesWithoutSubmittingAgain() async {
    let api = FakeAPI()
    api.submits = [.failure(APIError.status(409, "question expired"))]
    api.nexts = [.failure(URLError(.notConnectedToInternet)), .success(question(step: 9, card: 5))]
    let m = model(api, on: question(step: 3, card: 5), draft: "my answer")
    await m.submit("my answer")
    XCTAssertNotNil(m.error)
    XCTAssertNil(m.step)
    XCTAssertEqual(m.snap?.drafts[5], "my answer")
    XCTAssertTrue(m.notice?.contains("wasn't checked") == true)

    let restored = SessionModel(client: api)
    await restored.begin()
    XCTAssertEqual(restored.step?.stepId, 9)
    XCTAssertEqual(restored.snap?.draft, "my answer")
    XCTAssertTrue(restored.snap?.draftNotice?.contains("Check answer") == true)
    XCTAssertEqual(api.calls, ["submit", "next", "next", "needsGrade"])
  }

  /// A reclaimed question may come back after other cards; its draft waits for it.
  func testDraftComesBackWhenItsCardIsServedAgain() async {
    let api = FakeAPI()
    api.submits = [.failure(APIError.status(409, "no open question with that id in this session"))]
    api.nexts = [.success(question(step: 9, card: 6)), .success(question(step: 10, card: 5))]
    let m = model(api, on: question(step: 3, card: 5))
    m.setDraft("half typed")
    await m.submit("half typed")
    XCTAssertEqual(m.step?.cardId, 6)
    XCTAssertEqual(m.snap?.draft, "")
    m.setDraft("import requests")  // a multiple-choice pick is a draft too
    await m.next()  // card 6 unanswered is served again by the server; here card 5 returns
    XCTAssertEqual(m.step?.cardId, 5)
    XCTAssertEqual(m.snap?.draft, "half typed")
  }

  func testRestoringAnotherCardKeepsTheRejectedDraftSeparate() async {
    let api = FakeAPI()
    api.submits = [.failure(APIError.status(409, "question expired"))]
    api.nexts = [.success(question(step: 9, card: 6)), .success(question(step: 10, card: 5))]
    let m = model(api, on: question(step: 3, card: 5), draft: "half typed")
    await m.submit("half typed")
    XCTAssertTrue(m.snap?.draftNotice?.contains("last question") == true)
    XCTAssertFalse(m.snap?.draftNotice?.contains("Check answer") == true)
    m.setDraft("import requests")
    let restored = SessionModel(client: api)
    await restored.begin()
    XCTAssertEqual(restored.snap?.draft, "import requests")
    XCTAssertEqual(restored.snap?.draftNotice, m.snap?.draftNotice)
    XCTAssertEqual(api.calls, ["submit", "next", "needsGrade"])
    api.submits = [.failure(APIError.answered(8))]
    api.feedbacks[8] = feedback(8)
    await restored.submit("import requests")
    XCTAssertNil(restored.snap?.draftNotice)
    await restored.next()
    XCTAssertEqual(restored.step?.cardId, 5)
    XCTAssertEqual(restored.snap?.draft, "half typed")
    XCTAssertTrue(restored.snap?.draftNotice?.contains("Check answer") == true)
    XCTAssertNil(restored.snap?.submitted)
    XCTAssertNil(restored.snap?.feedback)
    restored.setDraft("")
    XCTAssertNil(restored.snap?.draftNotice)
    XCTAssertNil(SessionModel.saved()?.drafts[5])
  }

  func testRejectedAnswerWithNoNextCardStaysUngraded() async {
    let api = FakeAPI()
    api.submits = [.failure(APIError.status(409, "question expired"))]
    api.nexts = [.success(Step(done: true, reviewMinutes: 0, lessonMinutes: 0))]
    let m = model(api, on: question(step: 3, card: 5), draft: "my answer")
    await m.submit("my answer")
    XCTAssertTrue(m.done)
    XCTAssertEqual(SessionModel.saved()?.drafts[5], "my answer")
    XCTAssertTrue(m.snap?.draftNotice?.contains("wasn't checked") == true)
    XCTAssertFalse(m.snap?.draftNotice?.contains("Check answer") == true)
    XCTAssertEqual(m.snap?.gradesPending, [])
    XCTAssertEqual(api.calls, ["submit", "next"])
  }

  /// Grades that failed after he moved on keep their cards out of the queue until he
  /// grades them, so a session opens with them.
  func testUngradedAttemptsAreOfferedAtStart() async {
    let api = FakeAPI()
    api.ungraded = [
      Ungraded(attemptId: 4, prompt: "Q", answer: "a", reference: "R", explanation: "E", note: nil)
    ]
    api.nexts = [.success(question(step: 1, card: 5))]
    api.grades = [feedback(4, final: "good")]
    let m = SessionModel(client: api)
    await m.begin()
    XCTAssertEqual(m.snap?.ungraded.map(\.attemptId), [4])
    await m.gradeLater(4, "good")
    XCTAssertTrue(api.calls.contains("grade 4"))
    XCTAssertEqual(m.snap?.ungraded, [])
  }

  /// Starting a session re-grades failed attempts on the server, so one can turn up
  /// ungraded only later: every move asks again.
  func testAnAnswerThatFailsLaterIsOfferedOnTheNextMove() async {
    let api = FakeAPI()
    api.nexts = [.success(question(step: 1, card: 5)), .success(question(step: 2, card: 6))]
    let m = SessionModel(client: api)
    await m.begin()
    XCTAssertEqual(m.snap?.ungraded, [])
    api.ungraded = [
      Ungraded(attemptId: 4, prompt: "Q", answer: "a", reference: "R", explanation: "E", note: nil)
    ]
    await m.next()
    XCTAssertEqual(m.snap?.ungraded.map(\.attemptId), [4])
  }

  /// The session it last replaced is gone (a reset database): start anyway.
  func testAStaleSessionToReplaceDoesNotBlockStarting() async {
    let api = FakeAPI()
    api.unknownSessions = [41]
    api.nexts = [.success(question(step: 1, card: 5))]
    UserDefaults.standard.set(41, forKey: "session.last")
    let m = SessionModel(client: api)
    await m.begin()
    XCTAssertNil(m.error)
    XCTAssertEqual(m.step?.stepId, 1)
    XCTAssertEqual(api.calls.prefix(2), ["start 41", "start -"])
  }

  /// He answered the last card wrong and moved on while it was graded: the Again lands
  /// once the session is done, and the done screen asks again so the retry is served.
  func testDoneAsksAgainOnceAPendingGradeSettles() async {
    let api = FakeAPI()
    let done = Step(done: true, reviewMinutes: 0, lessonMinutes: 0)
    api.nexts = [.success(done), .success(question(step: 7, card: 5))]
    let m = model(api, on: question(step: 3, card: 5))
    m.snap?.submitted = Submitted(attemptId: 8, reference: "R", explanation: "E")
    m.snap?.feedback = feedback(8, final: nil)
    m.late = true  // the 20-second way out
    await m.next()
    XCTAssertEqual(m.step?.done, true)
    api.feedbacks[8] = feedback(8, final: nil)
    await m.settle()
    XCTAssertEqual(m.step?.done, true)  // still pending: nothing to ask yet
    api.feedbacks[8] = feedback(8, final: "again")
    await m.settle()
    XCTAssertEqual(m.step?.stepId, 7)  // the retry
  }

  func testGradingLaterOnTheDoneScreenAsksAgain() async {
    let api = FakeAPI()
    api.nexts = [.success(question(step: 7, card: 5))]
    api.grades = [feedback(4, final: "again")]
    let m = model(api, on: Step(done: true, reviewMinutes: 0, lessonMinutes: 0))
    m.snap?.ungraded = [
      Ungraded(attemptId: 4, prompt: "Q", answer: "a", reference: "R", explanation: "E", note: nil)
    ]
    await m.gradeLater(4, "again")
    XCTAssertEqual(m.step?.stepId, 7)
  }

  func testEarlierFailuresRetryUnlessAlreadyResolved() async {
    for recovered in [false, true] {
      let api = FakeAPI()
      let m = model(api, on: question(step: 3, card: 5))
      m.snap?.ungraded = [
        Ungraded(
          attemptId: 4, prompt: "Q", answer: "a", reference: "R", explanation: "E", note: nil)
      ]
      var fb = feedback(4, final: recovered ? "good" : nil)
      fb.needsGrade = !recovered
      fb.gradeStatus = recovered ? "done" : "failed"
      api.feedbacks[4] = fb
      api.grades = [feedback(4, final: "again")]
      await m.gradeLater(4)
      XCTAssertEqual(api.sentGrades, recovered ? [] : ["again"])
      XCTAssertEqual(m.snap?.ungraded, [])
    }
  }

  func testASecondTapWhileBusyIsIgnored() async {
    let api = FakeAPI()
    let m = model(api, on: question(step: 3, card: 5), draft: "x")
    m.busy = true
    await m.submit("x")
    await m.next()
    XCTAssertEqual(api.calls, [])
  }

  func testServerReportsMissingIdeasEvenWhenAllReturnedMarksArePositive() throws {
    let wire = """
      {"attempt_id":7,"grade_status":"done","proposed":"hard","final":"hard",
       "needs_grade":false,"applied":false,"incomplete":true,"explanation":"",
       "idea_units":[{"unit":"X","present":true}]}
      """
    var fb = try APIClient.decoder.decode(Feedback.self, from: Data(wire.utf8))
    XCTAssertTrue(fb.isIncomplete)
    XCTAssertEqual(fb.verdict, "Incorrect")
    fb.incomplete = false
    fb.ideaUnits = [IdeaUnit(unit: "Missing under one reading", present: false)]
    XCTAssertEqual(fb.verdict, "Correct")
  }

  func testAskTutorFromFeedbackKeepsAnswerAndGrade() async {
    let api = FakeAPI()
    let m = model(api, on: question(step: 3, card: 5))
    let original = feedback(7, final: "again")
    m.snap?.submitted = Submitted(attemptId: 7, reference: "R", explanation: "E")
    m.snap?.feedback = original
    api.nexts = [.success(question(step: 4, card: 6))]
    api.beforeConfusingReply = { [weak m] in await m?.next() }
    api.confusings = [
      [way("Y was missing.", "answer", 4, 0)], [way("For example.", "answer", 5, 0)],
    ]
    let first = await m.ask("What did I miss?")
    let second = await m.ask("Show me an example.")
    XCTAssertTrue(first && second)
    XCTAssertEqual(m.step?.stepId, 3)
    XCTAssertEqual(m.snap?.submitted?.attemptId, 7)
    XCTAssertEqual(m.snap?.feedback, original)
    XCTAssertEqual(m.snap?.asked?.map(\.text), ["Y was missing.", "For example."])
    XCTAssertEqual(api.calls, ["confusing 3 What did I miss?", "confusing 3 Show me an example."])
    XCTAssertTrue(api.sentGrades.isEmpty)
  }

  func testOnlyTwoVerdictsAcrossAllRatings() {
    for grade in ["good", "easy", "hard", "again"] {
      let fb = feedback(7, final: grade)
      XCTAssertEqual(fb.verdict, grade == "again" ? "Incorrect" : "Correct")
    }
    var partial = feedback(7, final: "hard")
    partial.ideaUnits = [IdeaUnit(unit: "Missing idea", present: false)]
    XCTAssertEqual(partial.verdict, "Incorrect")
    partial.final = "good"
    XCTAssertEqual(partial.verdict, "Correct")
  }

  func testMissingMarksAndAlternateReadings() {
    var fb = feedback(8, final: "hard")
    fb.ideaUnits = [IdeaUnit(unit: "X", present: true)]
    for note in ["1 of 2 ideas; not marked as stated: Y.", "1 of 2 ideas. Missing Y."] {
      fb.note = note
      XCTAssertEqual(fb.verdict, "Incorrect")
    }
    fb.note = "2 of 2 ideas. Accurate, but uncertain."
    XCTAssertEqual(fb.verdict, "Correct")
    fb.ideaUnits?.append(IdeaUnit(unit: "Y", present: false))
    for prefix in ["", "1 of 2 ideas. "] {
      fb.note = prefix + "Right under another reading: X is enough."
      XCTAssertEqual(fb.verdict, "Correct")
    }
  }

  func testWaitingAndFailedGradesHaveNoVerdict() {
    var fb = feedback(8, final: nil)
    fb.gradeStatus = "pending"
    XCTAssertNil(fb.verdict)
    fb.gradeStatus = "failed"
    fb.needsGrade = true
    XCTAssertNil(fb.verdict)
  }

  func testLostCorrectionShowsTheRecoveredGradeEvenIfItDiffers() async {
    let api = FakeAPI()
    let m = model(api, on: question(step: 3, card: 5))
    m.snap?.submitted = Submitted(attemptId: 8, reference: "R", explanation: "E")
    m.snap?.feedback = feedback(8)
    var latest = feedback(8)
    latest.note = "recovered"
    api.lostGradeReply = true
    api.grades = [latest]
    await m.override("again")
    XCTAssertEqual(api.calls, ["grade 8", "feedback 8"])
    XCTAssertNotNil(m.error)
    XCTAssertEqual(m.snap?.feedback, latest)
    XCTAssertEqual(SessionModel.saved()?.feedback, latest)
  }

  func testContinueOffersReloadWhenTheRecoveryReadFails() async throws {
    let api = FakeAPI()
    let m = model(api, on: question(step: 3, card: 5))
    api.submits = [submitted()]
    api.feedbacks[7] = feedback(7, final: nil)
    await m.submit("test")
    for _ in 0..<50 where m.snap?.feedback == nil {
      try await Task.sleep(for: .milliseconds(10))
    }
    XCTAssertEqual(m.snap?.feedback?.gradeStatus, "pending")
    api.nexts = [.failure(APIError.needsGrade(7))]
    api.feedbacks[7] = nil
    m.late = true  // the 20-second way out
    await m.next()
    XCTAssertNotNil(m.error)
    XCTAssertTrue(m.feedbackUnavailable)
    api.feedbacks[7] = feedback(7)
    m.retryFeedback()
    for _ in 0..<50 where m.final == nil {
      try await Task.sleep(for: .milliseconds(10))
    }
    XCTAssertEqual(m.final, "good")
    XCTAssertFalse(m.feedbackUnavailable)
    await m.end()
  }

  func testContinueWaitsForTheOutstandingPollBeforeRecovering() async {
    let api = FakeAPI()
    let m = model(api, on: question(step: 3, card: 5))
    m.snap?.submitted = Submitted(attemptId: 8, reference: "R", explanation: "E")
    var failed = feedback(8, final: nil)
    failed.gradeStatus = "failed"
    failed.needsGrade = true
    api.feedbacks[8] = failed
    api.grades = [feedback(8, final: "again")]
    api.nexts = [.failure(APIError.needsGrade(8)), .success(question(step: 7, card: 6))]
    api.beforeFeedbackReply = {
      api.beforeFeedbackReply = nil
      m.late = true  // the 20-second way out
      await m.next()
      XCTAssertEqual(api.calls.filter { $0 == "feedback 8" }.count, 1)
      XCTAssertTrue(api.sentGrades.isEmpty)
    }
    await m.refresh(8)
    XCTAssertEqual(api.sentGrades, ["again"])
    XCTAssertEqual(m.step?.stepId, 7)
    XCTAssertFalse(m.busy)
  }

  func testNoPollDuringACorrection() async {
    let api = FakeAPI()
    let m = model(api, on: question(step: 3, card: 5))
    m.snap?.submitted = Submitted(attemptId: 8, reference: "R", explanation: "E")
    api.feedbacks[8] = feedback(8)
    api.grades = [feedback(8, final: "again")]
    api.beforeGradeReply = { _ = await m.refresh(8) }
    await m.override("again")
    XCTAssertEqual(api.calls, ["grade 8"])
    XCTAssertEqual(m.final, "again")
  }

  func testOnlyPendingRepliesCountTowardThePollInterval() {
    var pending = feedback(7, final: nil)
    func delay(_ reply: Feedback?, _ elapsed: Duration) -> Duration {
      SessionModel.pollDelay(reply, for: 7, elapsed: elapsed)
    }
    XCTAssertEqual(delay(pending, .zero), .seconds(1))
    XCTAssertEqual(delay(pending, .milliseconds(700)), .milliseconds(300))
    XCTAssertEqual(delay(pending, .seconds(4)), .zero)
    XCTAssertEqual(delay(nil, .seconds(4)), .seconds(1))
    XCTAssertEqual(delay(feedback(8, final: nil), .seconds(4)), .seconds(1))
    pending.applied = true
    XCTAssertEqual(delay(pending, .seconds(4)), .seconds(1))
    pending.applied = false
    pending.needsGrade = true
    XCTAssertEqual(delay(pending, .seconds(4)), .seconds(1))
  }

  func testUnavailableFeedbackRetriesThenOffersManualRetry() async throws {
    let api = FakeAPI()
    let m = model(api, on: question(step: 3, card: 5))
    api.submits = [submitted()]
    await m.submit("answer")
    for _ in 0..<80 where !m.feedbackUnavailable {
      try await Task.sleep(for: .milliseconds(50))
    }
    XCTAssertTrue(m.feedbackUnavailable)
    XCTAssertEqual(api.calls.filter { $0 == "feedback 7" }.count, 3)
    api.feedbacks[7] = feedback(7)
    m.retryFeedback()
    for _ in 0..<20 where m.final == nil { try await Task.sleep(for: .milliseconds(50)) }
    XCTAssertEqual(m.final, "good")
    XCTAssertFalse(m.feedbackUnavailable)
    await m.end()
  }

  func testFailedGradeContinuesWithoutARatingEvenIfTheReplyIsLost() async {
    for failureBeforeNext in [true, false] {
      let api = FakeAPI()
      var failed = feedback(8, final: nil)
      failed.gradeStatus = "failed"
      failed.needsGrade = true
      api.feedbacks[8] = failed
      api.grades = [feedback(8, final: "again")]
      api.nexts = [.success(question(step: 7, card: 6))]
      let m = model(api, on: question(step: 3, card: 5))
      m.snap?.submitted = Submitted(attemptId: 8, reference: "R", explanation: "E")
      if failureBeforeNext {
        m.snap?.feedback = failed
        api.lostGradeReply = true
      } else {
        api.nexts.insert(.failure(APIError.needsGrade(8)), at: 0)
      }
      m.late = true  // the 20-second way out
      await m.next()
      XCTAssertNil(m.error)
      XCTAssertEqual(api.sentGrades, ["again"])
      XCTAssertEqual(m.step?.stepId, 7)
      XCTAssertEqual(m.snap?.gradesPending, [])
    }
  }

  func testTypedRecallAndInterruptedRecall() async {
    for interruption in ["none", "background", "help", "restored"] {
      let api = FakeAPI()
      api.nexts = [.success(question(step: 3, card: 5))]
      api.submits = [submitted()]
      let m = SessionModel(client: api, recorder: FakeRecorder())
      await m.begin()
      m.setDraft("answer")
      switch interruption {
      case "background":
        m.scene(.background)
        m.scene(.active)
      case "help": m.snap?.tried = ["unclear"]
      case "restored": await m.begin()
      default: break
      }
      await m.submit("answer")
      XCTAssertEqual(api.lastClient["first_input_at"] != nil, interruption == "none")
      XCTAssertNotNil(api.lastClient["recall_end_at"])
      XCTAssertEqual(
        api.lastClient["recall_end_at"] as? Double, api.lastClient["submitted_at"] as? Double)
      await m.end()
    }
  }

  func testMicrophoneTimingEndsBeforeTranscriptionUnlessEdited() async throws {
    for edited in [false, true] {
      let api = FakeAPI()
      api.nexts = [.success(question(step: 3, card: 5))]
      api.transcribes = [.success("spoken answer")]
      api.submits = edited ? [.failure(URLError(.timedOut)), submitted()] : [submitted()]
      let m = SessionModel(client: api, recorder: FakeRecorder())
      await m.begin()
      await m.toggleMic()
      let recording = monotonic()
      await m.toggleMic()
      let transcribed = monotonic()
      if edited {
        m.setDraft("spoken answer edited")
        await m.submit(m.snap!.draft)
      }
      let end = try XCTUnwrap(api.lastClient["recall_end_at"] as? Double)
      if edited {
        XCTAssertNil(api.lastClient["first_input_at"])
        XCTAssertEqual(end, api.lastClient["submitted_at"] as? Double)
      } else {
        XCTAssertLessThanOrEqual(
          try XCTUnwrap(api.lastClient["first_input_at"] as? Double), recording)
        XCTAssertGreaterThanOrEqual(end, recording)
        XCTAssertLessThanOrEqual(end, transcribed)
      }
      await m.end()
    }
  }

  func testOnlyAppendingTextKeepsTheFirstKeystroke() async {
    for drafts in [["x", "", "y"], ["xy", "x"], ["x", "y"], ["x", "xyz"]] {
      let api = FakeAPI()
      api.nexts = [.success(question(step: 3, card: 5))]
      api.submits = [submitted()]
      let m = SessionModel(client: api, recorder: FakeRecorder())
      await m.begin()
      for draft in drafts { m.setDraft(draft) }
      await m.submit(m.snap!.draft)
      let appended = drafts.last == "xyz"
      XCTAssertEqual(api.lastClient["first_input_at"] != nil, appended)
      XCTAssertEqual(api.lastClient["edits"] as? Int ?? 0, appended ? 0 : 1)
      await m.end()
    }
  }

  /// The server counts a review once he moves on from a graded answer (not when the grade
  /// lands on screen): tonight's ping goes then, not on the next Today reload.
  func testMovingOnFromAGradedAnswerSkipsTonightsPing() async {
    let fake = FakeCenter.install()
    defer { FakeCenter.reset() }
    let api = FakeAPI()
    api.todayStatus = TodayStatus(reviewedToday: true, streak: 1, freezes: 2)
    api.feedbacks[8] = feedback(8, final: "good")
    api.nexts = [.success(question(step: 4, card: 6))]
    let m = model(api, on: question(step: 3, card: 5))
    m.snap?.submitted = Submitted(attemptId: 8, reference: "R", explanation: "E")
    await m.refresh(8)
    XCTAssertEqual(api.todayCalls, 0)  // graded, but not counted until he moves on
    await m.next()
    XCTAssertEqual(api.todayCalls, 1)
    XCTAssertGreaterThan(fake.removals, 0)
    XCTAssertFalse(
      fake.pending.values.contains { Reminder.reviewDay($0) == Reminder.reviewDay(.now) })
    XCTAssertFalse(fake.pending.isEmpty)  // the evenings after stay queued
  }

  /// Moving on from an answer the server didn't count (a guess, a retry) leaves tonight's
  /// ping alone; moving on from a step with no answer doesn't ask.
  func testMovingOnWithoutACountedReviewKeepsTheQueue() async {
    let fake = FakeCenter.install()
    defer { FakeCenter.reset() }
    let api = FakeAPI()
    api.todayStatus = TodayStatus(reviewedToday: false, streak: 0, freezes: 2)
    api.nexts = [.success(question(step: 4, card: 6)), .success(question(step: 5, card: 7))]
    let m = model(api, on: question(step: 3, card: 5))
    m.snap?.submitted = Submitted(attemptId: 8, reference: "R", explanation: "E")
    m.snap?.feedback = feedback(8, final: "again")
    await m.next()
    XCTAssertEqual(api.todayCalls, 1)
    XCTAssertEqual(fake.removals, 0)
    await m.next()  // step 4 was never answered
    XCTAssertEqual(api.todayCalls, 1)
  }

  /// A grade he moved on from settles on the done screen: tonight's ping goes then.
  func testASettledPendingGradeSkipsTonightsPing() async {
    let fake = FakeCenter.install()
    defer { FakeCenter.reset() }
    let api = FakeAPI()
    api.todayStatus = TodayStatus(reviewedToday: true, streak: 1, freezes: 2)
    let m = model(api, on: Step(done: true, reviewMinutes: 0, lessonMinutes: 0))
    m.snap?.gradesPending = [8]
    api.feedbacks[8] = feedback(8, final: "good")
    api.nexts = [.success(Step(done: true, reviewMinutes: 0, lessonMinutes: 0))]
    await m.settle()
    XCTAssertEqual(api.todayCalls, 1)
    XCTAssertGreaterThan(fake.removals, 0)
  }

  /// Grading one he moved on from, on the done screen, is a review too.
  func testGradingLaterSkipsTonightsPing() async {
    let fake = FakeCenter.install()
    defer { FakeCenter.reset() }
    let api = FakeAPI()
    api.todayStatus = TodayStatus(reviewedToday: true, streak: 1, freezes: 2)
    api.grades = [feedback(4, final: "good")]
    let m = model(api, on: Step(done: true, reviewMinutes: 0, lessonMinutes: 0))
    api.nexts = [.success(Step(done: true, reviewMinutes: 0, lessonMinutes: 0))]
    await m.gradeLater(4, "good")
    XCTAssertEqual(api.todayCalls, 1)
    XCTAssertGreaterThan(fake.removals, 0)
  }

  /// A poll answered after an override carries the grade from before it.
  func testAPollReplyFromBeforeAnOverrideIsIgnored() async {
    let api = FakeAPI()
    api.feedbacks[8] = feedback(8, final: "good")
    api.grades = [feedback(8, final: "again")]
    let m = model(api, on: question(step: 3, card: 5))
    m.snap?.submitted = Submitted(attemptId: 8, reference: "R", explanation: "E")
    api.beforeFeedbackReply = { await m.override("again") }
    await m.refresh(8)
    XCTAssertEqual(m.snap?.feedback?.final, "again")
  }

  func testPendingLessonsThatAreGoneOrUnreadable() async {
    let api = FakeAPI()
    api.lessonErrors[1] = APIError.status(404, "not found")
    api.lessonErrors[2] = DecodingError.dataCorrupted(.init(codingPath: [], debugDescription: "x"))
    api.lessonErrors[3] = URLError(.timedOut)
    let list = [
      PendingLesson(id: 1, target: "a"), PendingLesson(id: 2, target: "b"),
      PendingLesson(id: 3, target: "c"),
    ]
    let out = await Pending.check(api, list)
    XCTAssertEqual(out?.map(\.id), [2, 3])  // 404: gone
    XCTAssertNotNil(out?.first?.failed)  // unreadable: can be dismissed
    XCTAssertNil(out?.last?.failed)  // offline: keep polling
  }

  func testMalformedIdeaUnitsDecodeLeniently() throws {
    let fb = try APIClient.decoder.decode(
      Feedback.self,
      from: Data(
        """
        {"attempt_id": 4, "grade_status": "done", "proposed": "again", "final": "again", "needs_grade": false,
         "applied": false, "note": null, "idea_units": [{"unit": "u", "present": false}, {"unit": 3}, "x"],
         "reference": "R", "explanation": "E", "graduated": false, "next_review": null}
        """.utf8))
    XCTAssertEqual(fb.marks, [IdeaUnit(unit: "u", present: false)])
  }

  func testFollowUpCard() {
    func status(_ s: String, opens: String? = nil) -> LessonStatus {
      LessonStatus(lessonId: 2, status: s, error: s == "failed" ? "boom" : nil, opens: opens)
    }
    XCTAssertEqual(FollowUpCard(leftover: [], followUp: nil), .hidden)
    XCTAssertEqual(FollowUpCard(leftover: ["p"], followUp: nil), .offer)
    XCTAssertEqual(FollowUpCard(leftover: ["p"], followUp: status("generating")), .writing)
    XCTAssertEqual(FollowUpCard(leftover: ["p"], followUp: status("failed")), .failed("boom"))
    XCTAssertEqual(FollowUpCard(leftover: ["p"], followUp: status("ready", opens: "now")), .start)
    // No room in today's review budget: no dead button, it says when it opens.
    XCTAssertEqual(
      FollowUpCard(leftover: ["p"], followUp: status("ready", opens: "tomorrow")), .tomorrow)
    XCTAssertEqual(FollowUpCard(leftover: ["p"], followUp: status("ready", opens: "later")), .later)
    XCTAssertEqual(FollowUpCard(leftover: ["p"], followUp: status("ready", opens: nil)), .hidden)
  }

  func testPauseDatesUsePOSIXGregorian() {
    XCTAssertEqual(StreakView.day.locale.identifier, "en_US_POSIX")
    XCTAssertEqual(StreakView.day.calendar.identifier, .gregorian)
  }

  func way(_ text: String, _ kind: String, _ cid: Int, _ i: Int) -> Retelling {
    Retelling(title: kind, text: text, kind: kind, confusionId: cid, index: i)
  }

  /// "I don't get this", then two slower takes on one version and a typed question,
  /// each "This helped"-able; the next card starts clean.
  func testIDontGetThisDeeperAskAndHelped() async {
    let api = FakeAPI()
    api.confusings = [
      [way("a", "scenario", 1, 0), way("b", "analogy", 1, 1)],
      [way("a1", "deeper", 2, 0)], [way("a2", "deeper", 3, 0)],
      [way("because", "answer", 4, 0)],
    ]
    let explain = Step(
      sessionId: 1, stepId: 4, kind: "explain", body: "A fact.", reviewMinutes: 0, lessonMinutes: 1)
    let m = model(api, on: explain)
    await m.dontGetIt()
    XCTAssertEqual(m.snap?.retellings?.map(\.text), ["a", "b"])
    await m.deeper(0)
    await m.deeper(0)  // built on the last slower take
    XCTAssertEqual(m.snap?.retellings?[0].deeper?.map(\.text), ["a1", "a2"])
    let answered = await m.ask("  why?  ")
    XCTAssertTrue(answered)
    XCTAssertEqual(m.snap?.asked?.map(\.text), ["because"])
    await m.helped(m.snap!.retellings![0].deeper![1])
    await m.helped(m.snap!.retellings![0].deeper![1])  // once is enough
    XCTAssertEqual(m.snap?.retellings?[0].deeper?[1].helped, true)
    XCTAssertNil(m.snap?.retellings?[0].helped)
    XCTAssertEqual(
      api.calls,
      ["confusing 4 -", "confusing 4 a", "confusing 4 a1", "confusing 4 why?", "helped 3 0"])
    XCTAssertNil(m.explaining)
    XCTAssertEqual(m.step?.stepId, 4)  // still on the card
    api.nexts = [.success(question(step: 5, card: 9))]
    await m.next()
    XCTAssertNil(m.snap?.retellings)
    XCTAssertNil(m.snap?.asked)
  }

  /// "I don't know the answer" before answering: the miss shows like a graded answer, with
  /// its grade already there, and the draft is gone.
  func testIDontKnowBeforeAnsweringShowsTheMiss() async {
    let api = FakeAPI()
    api.missed = Submitted(attemptId: 9, reference: "R", explanation: "E")
    var missed = feedback(9, final: "again")
    missed.answer = "I don't know"
    api.feedbacks[9] = missed
    var offered = way("What is a name?", "background", 1, 1)
    offered.answer = "A label."
    api.confusings = [[way("because", "why", 1, 0), offered]]
    let m = model(api, on: question(step: 3, card: 5), draft: "half an")
    await m.dontGetIt("unknown")
    XCTAssertEqual(m.snap?.submitted?.attemptId, 9)
    XCTAssertEqual(m.snap?.feedback?.final, "again")  // never "Checking your answer"
    XCTAssertEqual(m.snap?.answer, "I don't know")
    XCTAssertEqual(m.snap?.draft, "")
    XCTAssertNil(m.snap?.drafts[5])
    XCTAssertEqual(m.snap?.retellings?.map(\.kind), ["why", "background"])
    XCTAssertEqual(api.calls, ["confusing 3 unknown", "feedback 9"])
    // One tap adds the offered card; a second sends nothing.
    await m.addCard(m.snap!.retellings![1])
    await m.addCard(m.snap!.retellings![1])
    XCTAssertEqual(m.snap?.retellings?[1].added, true)
    XCTAssertEqual(api.calls.filter { $0.hasPrefix("addCard") }, ["addCard 1 1"])
  }

  /// "The question is unclear": the rewording takes the question's place, stays once he
  /// answers, can be marked "This helped", and goes with the card.
  func testTheRewordingShowsInPlaceUntilTheNextCard() async {
    let api = FakeAPI()
    api.confusings = [[way("Which function runs?", "rewrite", 1, 0)]]
    api.submits = [.success(Submitted(attemptId: 7, reference: "R", explanation: "E"))]
    api.feedbacks[7] = feedback(7)
    let m = model(api, on: question(step: 3, card: 5))
    await m.dontGetIt("unclear")
    XCTAssertEqual(m.snap?.reworded?.text, "Which function runs?")
    XCTAssertEqual(m.snap?.retellings, [])  // the box for his own question, nothing else
    await m.submit("my answer")
    XCTAssertEqual(m.snap?.reworded?.text, "Which function runs?")
    await m.helped(m.snap!.reworded!)
    XCTAssertEqual(m.snap?.reworded?.helped, true)
    api.nexts = [.success(question(step: 4, card: 6))]
    m.late = true  // the 20-second way out
    await m.next()
    XCTAssertNil(m.snap?.reworded)
  }

  /// Rephrasings before answering give way to "why" once the answer is in.
  func testAnsweringClearsTheRephrasings() async {
    let api = FakeAPI()
    api.confusings = [[way("put another way", "scenario", 1, 0)]]
    api.submits = [.success(Submitted(attemptId: 7, reference: "R", explanation: "E"))]
    api.feedbacks[7] = feedback(7)
    let m = model(api, on: question(step: 3, card: 5))
    await m.dontGetIt()
    XCTAssertEqual(m.snap?.retellings?.count, 1)
    await m.submit("my answer")
    XCTAssertNil(m.snap?.retellings)
  }

  /// Next while the first reply loads: the new card shows no spinner and offers the
  /// button, and the late reply stays off it.
  func testMovingOnWhileExplainingLeavesTheNextCardClean() async {
    let api = FakeAPI()
    api.confusings = [[way("late", "scenario", 1, 0)]]
    let explain = Step(
      sessionId: 1, stepId: 4, kind: "explain", body: "A fact.", reviewMinutes: 0, lessonMinutes: 1)
    let m = model(api, on: explain)
    api.nexts = [.success(question(step: 5, card: 9))]
    var during: String?? = .none
    api.beforeConfusingReply = {
      await m.next()
      during = .some(m.explaining)
    }
    await m.dontGetIt()
    XCTAssertEqual(m.step?.stepId, 5)
    XCTAssertEqual(during, .some(nil))
    XCTAssertNil(m.snap?.retellings)
  }

  /// Overriding the grade clears what was explained against the old one.
  /// Overriding the grade keeps the help on the card: it is about the question, not the grade.
  func testAnOverrideKeepsTheRetellings() async {
    let api = FakeAPI()
    api.confusings = [[way("why", "why", 1, 0)], [way("slower", "deeper", 2, 0)]]
    api.grades = [feedback(7, final: "again")]
    var snap = Snapshot(sessionId: 1, step: question(step: 3, card: 5))
    snap.submitted = Submitted(attemptId: 7, reference: "R", explanation: "E")
    snap.feedback = feedback(7)
    UserDefaults.standard.set(try! JSONEncoder().encode(snap), forKey: SessionModel.key)
    let m = SessionModel(client: api)
    await m.dontGetIt()
    await m.deeper(0)
    await m.override("again")
    XCTAssertEqual(m.snap?.feedback?.final, "again")
    XCTAssertEqual(m.snap?.retellings?.map(\.text), ["why"])
    XCTAssertEqual(m.snap?.retellings?[0].deeper?.map(\.text), ["slower"])
  }

  /// Each reason tried is kept for the card, and its help adds to what came before; a failed
  /// one can be tried again; the next card starts clean.
  /// "I don't know the answer": the miss is recorded but its explanation failed. The miss
  /// shows, and Try again asks for the explanation once more.
  func testAFailedExplanationOfAMissOffersTryAgain() async {
    let api = FakeAPI()
    api.missed = Submitted(attemptId: 9, reference: "R", explanation: "E")
    api.replyError = "Couldn't explain it further: model down"
    api.feedbacks[9] = feedback(9, final: "again")
    api.confusings = [[], [way("because", "why", 2, 0)]]
    let m = model(api, on: question(step: 3, card: 5))
    await m.dontGetIt("unknown")
    XCTAssertEqual(m.snap?.submitted?.attemptId, 9)
    XCTAssertEqual(m.error, "Couldn't explain it further: model down")
    XCTAssertEqual(m.retryReason, "unknown")
    await m.dontGetIt("unknown")
    XCTAssertNil(m.retryReason)
    XCTAssertNil(m.error)
    XCTAssertEqual(m.snap?.retellings?.map(\.text), ["because"])
    XCTAssertEqual(m.snap?.submitted?.attemptId, 9)  // the same miss
  }

  func testReasonsAddUpAndAFailureOffersTryAgain() async {
    let api = FakeAPI()
    api.confusings = [[way("Plainer?", "rewrite", 1, 0)], [way("A case", "contrast", 2, 0)]]
    api.submits = [.success(Submitted(attemptId: 7, reference: "R", explanation: "E"))]
    api.feedbacks[7] = feedback(7)
    let m = model(api, on: question(step: 3, card: 5))
    await m.dontGetIt("unclear")
    await m.submit("my answer")  // "This is obvious to me" is offered once answered
    api.confusingError = APIError.status(
      409, "Couldn't write a case that asks one thing. Try again.")
    await m.dontGetIt("obvious")
    XCTAssertEqual(m.retryReason, "obvious")
    XCTAssertNotNil(m.error)
    XCTAssertEqual(m.snap?.tried, ["unclear"])
    api.confusingError = nil
    await m.dontGetIt("obvious")
    XCTAssertNil(m.retryReason)
    XCTAssertEqual(m.snap?.tried, ["unclear", "obvious"])
    XCTAssertEqual(m.snap?.retellings?.map(\.text), ["A case"])
    XCTAssertEqual(m.snap?.reworded?.text, "Plainer?")
    api.nexts = [.success(question(step: 4, card: 6))]
    await m.refresh(7)  // the grade arrives
    await m.next()
    XCTAssertNil(m.snap?.tried)
    XCTAssertNil(m.retryReason)
  }

  /// What Whisper heard is added to the answer box, still editable, and the attempt
  /// says it was spoken.
  func testTranscribedTextIsAddedToTheDraft() async {
    let api = FakeAPI()
    api.transcribes = [.success("calls look it up"), .success("")]
    api.submits = [.success(Submitted(attemptId: 7, reference: "R", explanation: "E"))]
    let m = model(api, on: question(step: 3, card: 5), draft: "Because")
    await m.transcribe(Data(count: 4))
    XCTAssertEqual(m.snap?.draft, "Because calls look it up")
    XCTAssertEqual(m.snap?.drafts[5], "Because calls look it up")  // carried like typing
    XCTAssertEqual(m.mic, .idle)
    XCTAssertNil(m.micNote)
    await m.transcribe(Data(count: 4))  // silence: nothing added, and a note says so
    XCTAssertEqual(m.snap?.draft, "Because calls look it up")
    XCTAssertEqual(m.micNote, "Didn't catch anything. Try again.")
    m.setDraft("Because calls look it up.")  // a keystroke clears it
    XCTAssertNil(m.micNote)
    await m.submit("Because calls look it up.")
    XCTAssertEqual(
      api.calls.filter { $0.hasPrefix("transcribe") }, ["transcribe 3 4", "transcribe 3 4"])
    XCTAssertEqual(api.lastClient["input_mode"] as? String, "whisper")
  }

  /// A failed transcription shows its error and leaves the typed text alone.
  func testAFailedTranscriptionKeepsTheDraft() async {
    let api = FakeAPI()
    api.transcribes = [
      .failure(APIError.status(500, "internal error: transcription failed: no model"))
    ]
    api.submits = [.success(Submitted(attemptId: 7, reference: "R", explanation: "E"))]
    let m = model(api, on: question(step: 3, card: 5), draft: "half typed")
    await m.transcribe(Data(count: 4))
    XCTAssertEqual(m.snap?.draft, "half typed")
    // Keep server error text out of the message.
    XCTAssertEqual(m.error, "Couldn't write that out. Try again, or type it.")
    XCTAssertNil(m.micNote)
    XCTAssertEqual(m.mic, .idle)
    await m.submit("half typed")
    XCTAssertEqual(api.lastClient["input_mode"] as? String, "keyboard")
  }

  func submitted() -> Result<Submitted, Error> {
    .success(Submitted(attemptId: 7, reference: "R", explanation: "E"))
  }

  /// Spoken text he cleared or wholly retyped isn't a spoken answer any more.
  func testClearedOrRetypedSpeechIsKeyboard() async {
    for retype in [["", "typed instead"], ["something else entirely"]] {
      let api = FakeAPI()
      api.transcribes = [.success("calls look it up when they run")]
      api.submits = [submitted()]
      let m = model(api, on: question(step: 3, card: 5))
      await m.transcribe(Data(count: 4))
      for t in retype { m.setDraft(t) }
      await m.submit(retype.last!)
      XCTAssertEqual(api.lastClient["input_mode"] as? String, "keyboard", "\(retype)")
    }
  }

  /// A spoken draft carried over a relaunch, then touched up, is still spoken.
  func testACarriedSpokenDraftIsStillSpoken() async {
    let api = FakeAPI()
    api.transcribes = [.success("calls look it up when they run")]
    api.submits = [submitted()]
    let first = model(api, on: question(step: 3, card: 5))
    await first.transcribe(Data(count: 4))
    let m = SessionModel(client: api, recorder: FakeRecorder())  // relaunched
    await m.begin()  // renders the card again: its timing starts over
    m.setDraft("Calls look it up when they run.")
    await m.submit("Calls look it up when they run.")
    XCTAssertEqual(api.lastClient["input_mode"] as? String, "whisper")
    XCTAssertNil(m.snap?.spoken?[5])  // gone with the draft once sent
  }

  /// Closing the session mid-recording stops the recorder, which frees the audio session.
  func testEndingTheSessionStopsTheRecording() async {
    let rec = FakeRecorder()
    let m = model(FakeAPI(), on: question(step: 3, card: 5), recorder: rec)
    await m.toggleMic()
    XCTAssertEqual(m.mic, .recording)
    await m.end()
    XCTAssertEqual(rec.stops, 1)
    XCTAssertEqual(m.mic, .idle)
  }

  /// Spoken is the answer whose words mostly came from speech, counted with repeats.
  func testSpokenMeansMostOfTheAnswerWasHeard() async {
    let typed =
      (["fork"] + Array(repeating: "then the child process runs on", count: 7)
      + ["here"]).joined(separator: " ")  // 1 + 42 + 1 words
    for (heard, answer, mode) in [
      ("fork", typed, "keyboard"),
      ("calls look it up when they run", "Calls look it up when it runs.", "whisper"),
      ("it", "it it it", "keyboard"),
    ] {
      let api = FakeAPI()
      api.transcribes = [.success(heard)]
      api.submits = [submitted()]
      let m = model(api, on: question(step: 3, card: 5))
      await m.transcribe(Data(count: 4))
      m.setDraft(answer)
      await m.submit(answer)
      XCTAssertEqual(api.lastClient["input_mode"] as? String, mode, answer)
    }
  }

  /// A start still waiting (the permission prompt) when the session closes stops as
  /// soon as it finishes; a second tap meanwhile does nothing.
  func testEndingWhileTheMicStartsStopsIt() async {
    let rec = FakeRecorder()
    rec.startDelay = .milliseconds(300)
    let m = model(FakeAPI(), on: question(step: 3, card: 5), recorder: rec)
    let tap = Task { await m.toggleMic() }
    while rec.log.isEmpty { await Task.yield() }
    XCTAssertEqual(m.mic, .starting)
    await m.toggleMic()  // a second tap while starting
    XCTAssertEqual(rec.log, ["start"])
    await m.end()
    await tap.value
    XCTAssertEqual(rec.log, ["start", "stop", "started", "stop"])
    XCTAssertEqual(m.mic, .idle)
  }
}
