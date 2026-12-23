import UserNotifications
import XCTest

@testable import Learn

/// The scheduling rule, with fixed clocks.
final class OneCardPlanTests: XCTestCase {
  let cal: Calendar = {
    var c = Calendar(identifier: .gregorian)
    c.timeZone = TimeZone(identifier: "America/Chicago")!
    return c
  }()

  func at(_ mo: Int, _ d: Int, _ h: Int, _ mi: Int = 0, year: Int = 2026) -> Date {
    cal.date(from: DateComponents(year: year, month: mo, day: d, hour: h, minute: mi))!
  }

  func cards(_ n: Int, due: Date) -> [OneCard.Card] {
    (1...n).map { OneCard.Card(id: $0, prompt: "Q\($0)", due: due) }
  }

  func plan(
    _ now: Date, _ s: OneCard.Settings = .init(), sent: [OneCard.Ping] = [], answered: Int = 0,
    cards: [OneCard.Card]
  ) -> [OneCard.Ping] {
    OneCard.plan(now: now, settings: s, sent: sent, answered: answered, cards: cards, cal: cal)
  }

  func on(_ mo: Int, _ d: Int, _ pings: [OneCard.Ping]) -> [Date] {
    pings.map(\.fire).filter { Reminder.reviewDay($0, cal) == at(mo, d, 0) }
  }

  /// Behavior 1: evenly from the start hour to the end hour.
  func testPingsAreSpreadEvenly() {
    let day = at(11, 10, 0)
    XCTAssertEqual(
      OneCard.times(on: day, .init(), cal), [at(11, 10, 10), at(11, 10, 15), at(11, 10, 20)])
    XCTAssertEqual(
      OneCard.times(on: day, .init(perDay: 2, start: 9, end: 17), cal),
      [at(11, 10, 9), at(11, 10, 17)])
    XCTAssertEqual(
      OneCard.times(on: day, .init(perDay: 4, start: 10, end: 20), cal),
      [at(11, 10, 10), at(11, 10, 13, 20), at(11, 10, 16, 40), at(11, 10, 20)])
  }

  /// Behavior 1: an end at or before the start isn't a window.
  func testAnEndBeforeTheStartIsInvalid() {
    for s in [OneCard.Settings(start: 20, end: 10), .init(start: 12, end: 12)] {
      XCTAssertFalse(s.valid)
      XCTAssertEqual(OneCard.times(on: at(11, 10, 0), s, cal), [])
      XCTAssertEqual(plan(at(11, 10, 8), s, cards: cards(9, due: at(11, 1, 0))), [])
    }
    XCTAssertTrue(OneCard.Settings().valid)
  }

  /// Behavior 2: two a day at most, today and every later day, far under iOS's 64.
  func testTwoADayUntilHeAnswers() {
    let got = plan(at(11, 10, 8), .init(perDay: 4), cards: cards(30, due: at(11, 1, 0)))
    for d in 10..<17 {
      XCTAssertEqual(on(11, d, got), [at(11, d, 10), at(11, d, 13, 20)])
    }
    XCTAssertEqual(got.count, OneCard.ahead * 2)
  }

  /// Behavior 2: those that went off count until an answer makes up for them.
  func testAnAnswerAllowsMoreOfToday() {
    let all = cards(30, due: at(11, 1, 0))
    let s = OneCard.Settings(perDay: 4)
    let sent = [
      OneCard.Ping(fire: at(11, 10, 10), card: 1, prompt: "Q1"),
      OneCard.Ping(fire: at(11, 10, 13, 20), card: 2, prompt: "Q2"),
    ]
    let now = at(11, 10, 14)
    XCTAssertEqual(on(11, 10, plan(now, s, sent: sent, answered: 0, cards: all)), [])
    XCTAssertEqual(
      on(11, 10, plan(now, s, sent: sent, answered: 1, cards: all)), [at(11, 10, 16, 40)])
    XCTAssertEqual(
      on(11, 10, plan(now, s, sent: sent, answered: 2, cards: all)),
      [at(11, 10, 16, 40), at(11, 10, 20)])
    // One of two went off: one more, not two.
    XCTAssertEqual(
      on(11, 10, plan(at(11, 10, 11), s, sent: [sent[0]], cards: all)), [at(11, 10, 13, 20)])
  }

  /// Behavior 2: at 03:00 it is still the day before, and today's pings are the new day's.
  func testTheDayEndsAtFour() {
    let sent = [10, 15].map { OneCard.Ping(fire: at(11, 10, $0), card: $0, prompt: "") }
    let got = plan(at(11, 11, 3), sent: sent, cards: cards(30, due: at(11, 1, 0)))
    XCTAssertEqual(on(11, 10, got), [])
    XCTAssertEqual(on(11, 11, got), [at(11, 11, 10), at(11, 11, 15)])
  }

  /// Behavior 3: no ping before a card is due, and none at all with no cards.
  func testNoPingWhenNothingWillBeDue() {
    let got = plan(
      at(11, 10, 8), cards: [OneCard.Card(id: 1, prompt: "Q1", due: at(11, 10, 14))])
    XCTAssertEqual(on(11, 10, got), [at(11, 10, 15)])
    XCTAssertEqual(plan(at(11, 10, 8), cards: []), [])
  }

  /// A card is asked once a day at most, counting those that already went off.
  func testNoCardTwiceInADay() {
    let one = cards(1, due: at(11, 1, 0))
    let got = plan(at(11, 10, 8), cards: one)
    for d in 10..<17 { XCTAssertEqual(on(11, d, got).count, 1) }
    let sent = [OneCard.Ping(fire: at(11, 10, 10), card: 1, prompt: "Q1")]
    XCTAssertEqual(on(11, 10, plan(at(11, 10, 11), sent: sent, answered: 1, cards: one)), [])
    // With enough cards, days don't repeat each other's.
    let many = plan(at(11, 10, 8), cards: cards(30, due: at(11, 1, 0))).map(\.card)
    XCTAssertEqual(Set(many).count, many.count)
  }

  /// The clock on the wall holds over both DST changes.
  func testDSTKeepsTheWallClock() {
    let fall = plan(at(10, 31, 8), cards: cards(30, due: at(10, 1, 0)))
    XCTAssertEqual(on(11, 1, fall), [at(11, 1, 10), at(11, 1, 15)])
    let spring = plan(at(3, 13, 8, year: 2027), cards: cards(30, due: at(10, 1, 0)))
    XCTAssertTrue(spring.map(\.fire).contains(at(3, 14, 10, year: 2027)))
    XCTAssertTrue(spring.map(\.fire).contains(at(3, 14, 15, year: 2027)))
    for p in fall + spring {
      XCTAssertTrue([10, 15].contains(cal.component(.hour, from: p.fire)))
    }
  }

  /// `due` as Python writes it, with and without microseconds.
  func testUpcomingDecodes() throws {
    let base = Upcoming(cardId: 7, prompt: "Why?", due: "2026-11-10T16:00:00+00:00")
    XCTAssertEqual(base.card?.due, at(11, 10, 10))
    let micro = Upcoming(cardId: 7, prompt: "Why?", due: "2026-11-10T16:00:00.123456+00:00")
    XCTAssertEqual(micro.card?.due, at(11, 10, 10))
    XCTAssertNil(Upcoming(cardId: 7, prompt: "Why?", due: "soon").card)
  }
}

/// The queue, with a fake notification center and a fixed clock.
@MainActor
final class OneCardQueueTests: XCTestCase {
  var fake: FakeCenter!
  let api = FakeAPI()
  let morning = Calendar.current.date(
    from: DateComponents(year: 2030, month: 6, day: 10, hour: 8))!

  func hour(_ h: Int) -> Date {
    Calendar.current.date(bySettingHour: h, minute: 0, second: 0, of: morning)!
  }

  override func setUp() {
    fake = FakeCenter.install()
    UserDefaults.standard.set(true, forKey: "onecard.on")
    api.cards = (1...30).map { OneCard.Card(id: $0, prompt: "Q\($0)", due: .distantPast) }
  }

  override func tearDown() { FakeCenter.reset() }

  var today: [Date] {
    fake.pending.values.filter { Reminder.reviewDay($0) == Reminder.reviewDay(morning) }.sorted()
  }

  /// Behavior 1: on, it replaces the evening reminder; off again, that is back as it was set.
  func testItReplacesTheEveningReminderAndGivesItBack() async {
    UserDefaults.standard.set(false, forKey: "onecard.on")
    await Reminder.refresh(api, now: morning)
    let evenings = fake.pending
    XCTAssertEqual(evenings.count, Reminder.ahead)
    UserDefaults.standard.set(true, forKey: "onecard.on")
    await Reminder.refresh(api, now: morning)
    XCTAssertEqual(fake.pending.count, OneCard.ahead * 2)
    XCTAssertTrue(fake.pending.keys.allSatisfy { $0.hasPrefix(OneCard.id) })
    XCTAssertEqual(today, [hour(10), hour(15)])
    UserDefaults.standard.set(false, forKey: "onecard.on")
    await Reminder.refresh(api, now: morning)
    XCTAssertEqual(fake.pending, evenings)
  }

  /// Behavior 1: it is off until he turns it on, at three a day from 10:00 to 20:00.
  func testDefaults() {
    UserDefaults.standard.removeObject(forKey: "onecard.on")
    XCTAssertFalse(OneCard.on)
    XCTAssertEqual(OneCard.settings, OneCard.Settings(perDay: 3, start: 10, end: 20))
  }

  /// Behavior 2: after two unanswered, opening the app adds nothing; an answer does.
  func testOnlyAnAnswerQueuesMoreOfToday() async {
    await Reminder.refresh(api, now: morning)
    fake.fire(until: hour(16))
    await Reminder.refresh(api, now: hour(16))
    await Reminder.refresh(api, now: hour(16))
    XCTAssertEqual(today, [])
    OneCard.answered(now: hour(16))
    await Reminder.refresh(api, now: hour(16))
    XCTAssertEqual(today, [hour(20)])
  }

  /// Behavior 2: answers before any ping went off aren't saved up.
  func testEarlyAnswersAreNotSavedUp() async {
    for _ in 0..<5 { OneCard.answered(now: morning) }
    await Reminder.refresh(api, now: morning)
    XCTAssertEqual(today, [hour(10), hour(15)])
    fake.fire(until: hour(16))
    await Reminder.refresh(api, now: hour(16))
    XCTAssertEqual(today, [])
  }

  /// Behavior 3: the question alone, and the card a tap opens.
  func testTheNotificationShowsOnlyTheQuestion() async throws {
    api.cards = [OneCard.Card(id: 7, prompt: "What does `patch` do?", due: .distantPast)]
    await Reminder.refresh(api, now: morning)
    let content = try XCTUnwrap(fake.contents.first)
    XCTAssertEqual(content.title, "One card")
    XCTAssertEqual(content.body, "What does patch do?")
    XCTAssertEqual(content.subtitle, "")
    XCTAssertEqual(content.userInfo as? [String: Int], ["card_id": 7])
  }

  /// Offline, the pings already queued stay.
  func testAFailedFetchKeepsTheQueue() async {
    await Reminder.refresh(api, now: morning)
    let before = fake.pending
    api.cards = nil
    await Reminder.refresh(api, now: morning)
    await Reminder.refresh(now: morning)
    XCTAssertEqual(fake.pending, before)
  }

  /// Turned off while a fetch is under way: that fetch queues nothing.
  func testTurnedOffDuringAFetch() async {
    var off: Task<Bool, Never>?
    api.beforeUpcomingReply = {
      UserDefaults.standard.set(false, forKey: "onecard.on")
      off = Task { await Reminder.refresh(self.api, now: self.morning) }
    }
    await Reminder.refresh(api, now: morning)
    _ = await off?.value
    XCTAssertEqual(fake.pending.count, Reminder.ahead)
    XCTAssertFalse(fake.pending.keys.contains { $0.hasPrefix(OneCard.id) })
  }
}

@MainActor
final class OneCardSessionTests: XCTestCase {
  let api = FakeAPI()
  let nothing = Step(done: true, reviewMinutes: 0, lessonMinutes: 0)

  override func setUp() { clear() }
  override func tearDown() {
    clear()
    FakeCenter.reset()
  }

  func clear() {
    for k in [SessionModel.key, "session.last"] { UserDefaults.standard.removeObject(forKey: k) }
    Taps.shared.card = nil
  }

  func save(_ s: Snapshot) {
    UserDefaults.standard.set(try! JSONEncoder().encode(s), forKey: SessionModel.key)
  }

  func tapped(_ card: Int?) -> SessionModel {
    SessionModel(client: api, recorder: FakeRecorder(), one: .init(card: card))
  }

  var starts: [String] { api.calls.filter { $0.hasPrefix("start") } }

  /// Behavior 4: a tap names its card, one answer ends in Done, and "One more" is another
  /// session of one card.
  func testATapAsksOneCardThenOffersOneMore() async {
    Taps.shared.tapped(["other": 1])  // the evening reminder: no card
    XCTAssertNil(Taps.shared.card)
    Taps.shared.tapped(["card_id": 7])
    XCTAssertEqual(Taps.shared.card, 7)
    api.nexts = [
      .success(question(step: 3, card: 7)), .success(nothing), .success(question(step: 4, card: 8)),
    ]
    api.submits = [.success(Submitted(attemptId: 8, reference: "R", explanation: "E"))]
    api.feedbacks[8] = feedback(8)
    let m = tapped(Taps.shared.card)
    await m.begin()
    XCTAssertEqual(starts, ["startOne - card 7"])
    XCTAssertEqual(m.step?.cardId, 7)
    await m.submit("an answer")
    await m.refresh(8)
    await m.next()
    XCTAssertTrue(m.done)
    XCTAssertEqual(m.snap?.single, true)
    XCTAssertEqual(m.snap?.served, true)
    await m.one(nil)
    XCTAssertEqual(starts, ["startOne - card 7", "startOne 1 card -"])
    XCTAssertEqual(m.step?.cardId, 8)
    XCTAssertNil(m.error)
  }

  /// Behavior 4: with nothing due, the session is done before any card.
  func testNothingDue() async {
    api.nexts = [.success(nothing)]
    let m = tapped(7)
    await m.begin()
    XCTAssertTrue(m.done)
    XCTAssertEqual(m.snap?.single, true)
    XCTAssertNil(m.snap?.served)
  }

  /// Behavior 5: a saved card wins, with its draft or its feedback, and so does an open one.
  func testAnUnfinishedSessionWins() async {
    var drafted = Snapshot(sessionId: 1, step: question(step: 3, card: 5))
    drafted.draft = "half an answer"
    drafted.drafts = [5: "half an answer"]
    var graded = Snapshot(sessionId: 1, step: question(step: 3, card: 5))
    graded.answer = "mine"
    graded.submitted = Submitted(attemptId: 8, reference: "R", explanation: "E")
    graded.feedback = feedback(8)
    api.feedbacks[8] = feedback(8)
    for saved in [drafted, graded] {
      save(saved)
      let m = tapped(7)
      await m.begin()
      XCTAssertEqual(m.snap, saved)
      await m.one(9)  // a second tap, with it open
      XCTAssertEqual(m.snap, saved)
      XCTAssertEqual(SessionModel.saved(), saved)
    }
    XCTAssertEqual(starts, [])
  }

  /// An earlier answer waiting for its grade is on screen too, over a done step.
  func testAnAnswerWaitingForAGradeWins() async {
    var s = Snapshot(sessionId: 1, step: nothing)
    s.ungraded = [Ungraded(attemptId: 4, prompt: "P", answer: "A", reference: "R", explanation: "")]
    api.ungraded = s.ungraded
    save(s)
    let m = tapped(7)
    await m.begin()
    XCTAssertEqual(starts, [])
    XCTAssertEqual(m.snap?.ungraded.map(\.attemptId), [4])
  }

  /// A finished session gives way, and its unsent drafts carry over. Offline, it stays saved
  /// and "Try again" still asks the tapped card.
  func testAFinishedSessionGivesWay() async {
    var s = Snapshot(sessionId: 1, step: nothing)
    s.drafts = [7: "half an answer"]
    save(s)
    UserDefaults.standard.set(1, forKey: "session.last")
    api.startOneErrors = [URLError(.notConnectedToInternet)]
    let m = tapped(7)
    await m.begin()
    XCTAssertNotNil(m.error)
    XCTAssertEqual(SessionModel.saved(), s)
    api.nexts = [.success(question(step: 3, card: 7))]
    await m.begin()
    XCTAssertEqual(starts, ["startOne 1 card 7", "startOne 1 card 7"])
    XCTAssertEqual(m.snap?.draft, "half an answer")
  }

  /// The question expired while the session sat idle: the same session serves again, and
  /// the typed answer is there to send, whichever card comes or none.
  func testARefusedAnswerKeepsItsDraft() async {
    let typed = "a long answer"
    for (reply, card) in [
      (question(step: 9, card: 7), 7), (question(step: 9, card: 8), 8), (nothing, nil),
    ]
      as [(Step, Int?)]
    {
      clear()
      api.calls = []
      api.nexts = [.success(question(step: 3, card: 7)), .success(reply)]
      api.submits = [.failure(APIError.status(409, "expired"))]
      let m = tapped(7)
      await m.begin()
      m.setDraft(typed)
      await m.submit(typed)
      // The pass before can still be polling for its grade.
      XCTAssertEqual(
        api.calls.filter { !$0.hasPrefix("feedback") },
        ["startOne - card 7", "next", "submit", "next"])
      XCTAssertEqual(m.step?.cardId, card)
      XCTAssertEqual(m.snap?.drafts[7], typed)
      XCTAssertEqual(SessionModel.saved()?.drafts[7], typed)
      XCTAssertNotNil(m.snap?.draftNotice)
      XCTAssertEqual(m.snap?.draft, card == 7 ? typed : "")
      if card == 7 {
        api.submits = [.success(Submitted(attemptId: 8, reference: "R", explanation: "E"))]
        api.feedbacks[8] = feedback(8)
        await m.submit(m.snap!.draft)
        XCTAssertEqual(m.snap?.answer, typed)
      } else if card == nil {
        // "Try again" asks for that card, its draft still there.
        api.nexts = [.success(question(step: 10, card: 7))]
        await m.one(m.snap?.lastRejectedCard)
        XCTAssertEqual(starts.last, "startOne 1 card 7")
        XCTAssertEqual(m.snap?.draft, typed)
      }
    }
  }

  /// The session is gone, found out by the answer or by the `next` after a refusal: a new
  /// one asks the same card with the draft kept, even when starting it fails once.
  func testALostSessionStartsOverOnTheSameCard() async {
    let typed = "a long answer"
    for (code, offline) in [(404, false), (409, false), (404, true)] {
      clear()
      api.calls = []
      let gone = APIError.status(404, "no such session")
      api.nexts = [.success(question(step: 3, card: 7))]
      if code == 409 { api.nexts.append(.failure(gone)) }
      api.nexts.append(.success(question(step: 9, card: 7)))
      api.submits = [.failure(APIError.status(code, "x"))]
      api.unknownSessions = [1]
      let m = tapped(7)
      await m.begin()
      m.setDraft(typed)
      if offline { api.startOneErrors = [URLError(.notConnectedToInternet)] }
      await m.submit(typed)
      if offline {
        XCTAssertNotNil(m.error)
        XCTAssertEqual(SessionModel.saved()?.drafts[7], typed)
        await m.begin()  // "Try again"
      }
      XCTAssertEqual(starts.last, "startOne 1 card 7")
      XCTAssertFalse(m.gone)
      XCTAssertNil(m.error)
      XCTAssertEqual(m.step?.stepId, 9)
      XCTAssertEqual(m.snap?.single, true)
      XCTAssertEqual(m.snap?.draft, typed)
    }
  }

  /// A server that loses every session doesn't start over forever.
  func testStartingOverHappensOnce() async {
    let gone = APIError.status(404, "no such session")
    api.nexts = [.success(question(step: 3, card: 7)), .failure(gone)]
    api.submits = [.failure(gone)]
    api.unknownSessions = [1]
    let m = tapped(7)
    await m.begin()
    await m.submit("a long answer")
    XCTAssertEqual(starts.count, 2)
    XCTAssertTrue(m.gone)
  }

  /// A tap while the open session is still fetching its first card: that card wins.
  func testATapWhileASessionOpens() async {
    api.nexts = [.success(question(step: 3, card: 5))]
    let m = SessionModel(client: api, recorder: FakeRecorder())
    var tap: Task<Void, Never>?
    api.beforeNextReply = {
      tap = Task { await m.one(7) }
      await Task.yield()
    }
    await m.begin()
    await tap?.value
    XCTAssertEqual(starts, ["start -"])
    XCTAssertEqual(m.step?.cardId, 5)
  }

  /// The grade landing queues more of today's pings, before he moves on.
  func testAGradeQueuesThePingsAgain() async {
    let fake = FakeCenter.install()
    UserDefaults.standard.set(true, forKey: "onecard.on")
    api.cards = [OneCard.Card(id: 9, prompt: "Q", due: .distantPast)]
    var s = Snapshot(sessionId: 1, step: question(step: 3, card: 5))
    s.submitted = Submitted(attemptId: 8, reference: "R", explanation: "E")
    save(s)
    let m = SessionModel(client: api, recorder: FakeRecorder())
    api.feedbacks[8] = feedback(8, final: nil)
    await m.refresh(8)
    XCTAssertEqual(api.upcomingCalls, 0)
    api.feedbacks[8] = feedback(8)
    await m.refresh(8)
    XCTAssertEqual(api.upcomingCalls, 1)
    XCTAssertFalse(fake.pending.isEmpty)
  }

  /// Only an answer the server took counts, and only against pings that went off today.
  func testASubmittedAnswerCounts() async {
    _ = FakeCenter.install()
    let now = Date.now
    OneCard.log = OneCard.Log(pings: [OneCard.Ping(fire: now, card: 5, prompt: "Q")])
    save(Snapshot(sessionId: 1, step: question(step: 3, card: 5)))
    let m = SessionModel(client: api, recorder: FakeRecorder())
    api.submits = [
      .failure(URLError(.timedOut)),
      .success(Submitted(attemptId: 8, reference: "R", explanation: "E")),
    ]
    await m.submit("an answer")
    XCTAssertEqual(OneCard.log.today(now).answered, 0)
    await m.submit("an answer")
    XCTAssertEqual(OneCard.log.today(now).answered, 1)
  }

  /// A snapshot as the version before this one saved it, without the new keys.
  func testASnapshotFromTheLastVersionDecodes() throws {
    let old = """
      {"sessionId": 4, "draft": "half", "drafts": {"5": "half"}, "ungraded": [], "gradesPending": [],
       "step": {"sessionId": 4, "stepId": 3, "kind": "question", "cardId": 5, "prompt": "Why?",
                "type": "free", "reviewMinutes": 1, "lessonMinutes": 0}}
      """
    let s = try JSONDecoder().decode(Snapshot.self, from: Data(old.utf8))
    XCTAssertEqual(s.drafts, [5: "half"])
    XCTAssertTrue(s.onCard)
    XCTAssertNil(s.single)
  }
}
