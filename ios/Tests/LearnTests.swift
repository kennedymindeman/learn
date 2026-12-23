import UserNotifications
import XCTest
@testable import Learn

/// Answers every request with `reply`, so APIClient can be tested without a server.
final class StubProtocol: URLProtocol {
    static var reply: (Int, String) = (200, "{}")
    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {
        let resp = HTTPURLResponse(url: request.url!, statusCode: Self.reply.0, httpVersion: nil, headerFields: nil)!
        client?.urlProtocol(self, didReceive: resp, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(Self.reply.1.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }
    override func stopLoading() {}
}

final class LearnTests: XCTestCase {
    /// Only the session check's own 404 means the session is gone; an unknown route's 404
    /// (an older server) is an error, not a lost session.
    func testOnlyTheSessionChecksOwn404MeansGone() async throws {
        URLProtocol.registerClass(StubProtocol.self)
        defer { URLProtocol.unregisterClass(StubProtocol.self) }
        let api = APIClient(baseURL: "http://stub.invalid")
        StubProtocol.reply = (200, #"{"session_id": 4, "ended": true}"#)
        let found = try await api.sessionExists(4)
        XCTAssertTrue(found)
        StubProtocol.reply = (404, #"{"error": "no such session"}"#)
        let gone = try await api.sessionExists(4)
        XCTAssertFalse(gone)
        StubProtocol.reply = (404, #"{"error": "not found"}"#)
        do {
            _ = try await api.sessionExists(4)
            XCTFail("an unknown route's 404 isn't a lost session")
        } catch APIError.status(404, let text) {
            XCTAssertEqual(text, "not found")
        }
    }

    func decode<T: Decodable>(_ type: T.Type, _ json: String) throws -> T {
        try APIClient.decoder.decode(T.self, from: Data(json.utf8))
    }

    func testQuestionStepWithLessonBar() throws {
        let step = try decode(Step.self, """
        {"session_id": 3, "step_id": 12, "kind": "question", "review_minutes": 0, "lesson_minutes": 4,
         "card_id": 7, "prompt": "Why?", "type": "free", "lesson": true, "final_block": false, "retry": false,
         "lesson_bar": {"lesson_id": 1, "title": "monkey patching", "segments": [
            {"title": "Names", "share": 1}, {"title": "Patching", "share": 0.25},
            {"title": "Wrapping", "share": 0}, {"title": "Closing questions", "share": 0}]}}
        """)
        XCTAssertTrue(step.isQuestion)
        XCTAssertEqual(step.lessonBar?.current, 1)
        XCTAssertEqual(step.lessonBar?.share ?? 0, 0.3125, accuracy: 1e-9)
    }

    func testGuessStep() throws {
        let step = try decode(Step.self, """
        {"session_id": 3, "step_id": 13, "kind": "question", "review_minutes": 0, "lesson_minutes": 4,
         "card_id": 7, "prompt": "Why?", "type": "mc", "options": ["a", "b", "c"], "lesson": true,
         "final_block": false, "retry": false, "guess": true}
        """)
        XCTAssertTrue(step.isGuess)
        let old = try decode(Step.self, """
        {"kind": "question", "type": "free", "review_minutes": 0, "lesson_minutes": 0}
        """)
        XCTAssertFalse(old.isGuess)  // a server from before guesses sends no flag
    }

    /// A book card's step names its book, for the card's header.
    func testBookCardStepCarriesItsTitle() throws {
        let step = try decode(Step.self, """
        {"session_id": 3, "step_id": 14, "kind": "question", "review_minutes": 1, "lesson_minutes": 0,
         "card_id": 9, "prompt": "Who?", "type": "free", "book": "Pride and Prejudice"}
        """)
        XCTAssertEqual(step.book, "Pride and Prejudice")
        XCTAssertNil(try decode(Step.self, #"{"kind": "question", "review_minutes": 0, "lesson_minutes": 0}"#).book)
    }

    /// An offered card's answer and idea units come along; a reply's id may be null.
    func testOfferedCardDecodes() throws {
        let r = try decode(Retelling.self, """
        {"title": "A case you could get wrong", "text": "Why?", "kind": "contrast", "answer": "Because.",
         "idea_units": ["because"]}
        """)
        XCTAssertTrue(r.isCard)
        XCTAssertFalse(try decode(Retelling.self, #"{"title": "Why", "text": "x", "kind": "why"}"#).isCard)
    }

    func testReadingStepAndDone() throws {
        let read = try decode(Step.self, """
        {"session_id": 3, "step_id": 2, "kind": "explain", "review_minutes": 0, "lesson_minutes": 4,
         "body": "Text", "lesson_bar": null}
        """)
        XCTAssertTrue(read.isReading)
        XCTAssertNil(read.lessonBar)
        let done = try decode(Step.self, #"{"done": true, "review_minutes": 0, "lesson_minutes": 0}"#)
        XCTAssertEqual(done.done, true)
    }

    func testFeedbackPendingThenGraded() throws {
        let pending = try decode(Feedback.self, """
        {"attempt_id": 4, "grade_status": "pending", "proposed": null, "final": null, "needs_grade": false,
         "applied": false, "note": null, "idea_units": null, "reference": "R", "explanation": "E",
         "graduated": false, "next_review": null}
        """)
        XCTAssertNil(pending.final)
        let done = try decode(Feedback.self, """
        {"attempt_id": 4, "grade_status": "done", "proposed": "again", "final": "again", "needs_grade": false,
         "applied": false, "note": "missing", "idea_units": [{"unit": "u", "present": false}],
         "reference": "R", "explanation": "E", "graduated": false, "next_review": null}
        """)
        XCTAssertEqual(done.ideaUnits, [IdeaUnit(unit: "u", present: false)])
    }

    func testProgress() throws {
        let p = try decode(Progress.self, """
        {"pauses": [{"id": 1, "start": "2026-10-23", "end": "2026-10-30"}],
         "learned": [{"card_id": 2, "prompt": "P", "source": "lesson:1"}],
         "review_minutes": 3, "lesson_minutes": 0, "lesson_bar": null}
        """)
        let t = try decode(TodayStatus.self, #"{"reviewed_today": true, "streak": 6, "freezes": 1}"#)
        XCTAssertEqual(t, TodayStatus(reviewedToday: true, streak: 6, freezes: 1))
        XCTAssertEqual(p.pauses.first?.end, "2026-10-30")
    }

    /// GET /books as reading.view sends it; chapters read in his copy's numbering.
    func testBookInItsNumbering() throws {
        let b = try decode(Book.self, """
        {"book_id": 1, "slug": "pp", "title": "Pride and Prejudice", "author": "Jane Austen",
         "numbering": "volumes", "volumes": [23, 19, 19], "chapters": 61, "bookmark": 6,
         "bookmark_label": "Vol. I, ch. 6", "sections": [
           {"section_id": 1, "first_ch": 1, "last_ch": 6, "label": "Vol. I, ch. 1 to Vol. I, ch. 6",
            "passed": true, "joined": false, "summary": "S", "break": true},
           {"section_id": 2, "first_ch": 7, "last_ch": 12, "label": "x", "passed": false,
            "joined": false, "summary": null, "break": false},
           {"section_id": 3, "first_ch": 20, "last_ch": 26, "label": "x", "passed": false,
            "joined": false, "summary": null, "break": false}], "passed": [1]}
        """)
        XCTAssertEqual(b.label(6), "Vol. I, ch. 6")
        XCTAssertEqual(b.label(24), "Vol. II, ch. 1")
        XCTAssertEqual(b.span(b.sections[0]), "Vol. I, ch. 1–6")
        XCTAssertEqual(b.span(b.sections[2]), "Vol. I, ch. 20 to Vol. II, ch. 3")
        XCTAssertEqual(b.nextBreak?.sectionId, 2)
        XCTAssertEqual(b.note, "The break for Vol. I, ch. 7–12 opens when you finish Vol. I, ch. 12.")
        // Moved back into a passed section: the next break is still the unread one's.
        var back = b
        back.bookmark = 3
        XCTAssertEqual(back.nextBreak?.sectionId, 2)
        XCTAssertEqual(back.plusLabel, "Finished Vol. I, ch. 4")  // ch. 6 won't open section 1's break again
        back.bookmark = 5
        XCTAssertEqual(back.plusLabel, "Finished Vol. I, ch. 6")
        back.bookmark = 11
        XCTAssertEqual(back.plusLabel, "Finished Vol. I, ch. 12. Opens the break for Vol. I, ch. 7–12")
        XCTAssertEqual(b.offered?.sectionId, 1)
        XCTAssertEqual(b.rail, 1...23)
        XCTAssertEqual(b.passed, [1])
        var straight = b
        straight.numbering = "straight"
        XCTAssertEqual(straight.label(24), "Chapter 24")
        XCTAssertEqual(straight.span(b.sections[0]), "Chapters 1–6")
        XCTAssertEqual(straight.rail, 1...6)
        XCTAssertEqual(straight.note, "The break for Chapters 7–12 opens when you finish chapter 12.")
        straight.bookmark = 61
        XCTAssertNil(straight.nextBreak)  // the last chapter: no section left to read
        XCTAssertEqual(straight.note, Book.lastChapter)
        XCTAssertEqual(straight.plusLabel, Book.lastChapter)  // + is disabled: no chapter 62
        // Setup until a bookmark was ever set, even one moved back to 0 since.
        var fresh = b
        fresh.bookmark = 0
        XCTAssertEqual(fresh.label(0), "Not started")
        fresh.started = false
        XCTAssertTrue(fresh.needsSetup)
        fresh.started = true
        XCTAssertFalse(fresh.needsSetup)
        fresh.started = nil  // a server from before the flag
        XCTAssertTrue(fresh.needsSetup)
        XCTAssertFalse(b.needsSetup)
    }

    /// Moved back behind sections already passed, the note says what became of their
    /// breaks: joined past, still waiting, or run.
    func testNoteBehindPassedSections() {
        func s(_ id: Int, _ first: Int, _ last: Int, joined: Bool = false, waiting: Bool = false) -> BookSection {
            BookSection(sectionId: id, firstCh: first, lastCh: last, passed: true, joined: joined, break: waiting)
        }
        var b = Book(bookId: 1, title: "P", numbering: "volumes", volumes: [7, 5], chapters: 12, bookmark: 2,
                     sections: [s(1, 1, 7), s(2, 8, 12)])
        XCTAssertNil(b.nextBreak)
        XCTAssertEqual(b.note, "You've read past here already; those breaks have run.")
        b.sections = [s(1, 1, 7, joined: true), s(2, 8, 12, joined: true)]
        XCTAssertEqual(b.note, "You've read past here already: you joined the book after these chapters, so they have no break.")
        b.sections = [s(1, 1, 7, joined: true), s(2, 8, 12, waiting: true)]
        XCTAssertEqual(b.note, "You've read past here already. The break for Vol. II, ch. 1–5 is still waiting.")
        b.sections = [s(1, 1, 7, joined: true), s(2, 8, 12)]
        XCTAssertEqual(b.note, "You've read past here already; those sections are done.")
        b.bookmark = 8  // only what's ahead counts
        XCTAssertEqual(b.note, "You've read past here already; those breaks have run.")
    }

    /// The offer names what the server says the break has left.
    func testBreakOfferNamesWhatIsLeft() throws {
        XCTAssertEqual(Book.waiting(["line_finish", "recall", "line_who", "line_why", "concept", "words"]),
                       "recall, key lines, concepts and words to look up")
        XCTAssertEqual(Book.waiting(["words"]), "words to look up")
        XCTAssertEqual(Book.waiting(["recall", "guesses", "words"]),
                       "recall, your guesses beside their answers and words to look up")
        XCTAssertEqual(Book.waiting(["preview"]), "guesses for the next section")
        XCTAssertEqual(Book.waiting(nil), "recall, key lines and concepts")  // a server without parts
        let s = try decode(BookSection.self, """
            {"section_id": 3, "first_ch": 1, "last_ch": 7, "passed": true, "joined": false, "break": true, "parts": ["words"]}
            """)
        XCTAssertEqual(s.parts, ["words"])
        let done = try decode(Step.self, """
            {"done": true, "break_waiting": true, "review_minutes": 0, "lesson_minutes": 0}
            """)
        XCTAssertEqual(done.breakWaiting, true)
    }

    /// A break that waits says when it opens, and shows the forecast against the budget
    /// like a waiting lesson.
    func testWaitingBreakSaysWhenItOpensAndWhy() throws {
        let b = Book(bookId: 1, title: "P", numbering: "volumes", volumes: [7, 5], chapters: 12, bookmark: 7, sections: [])
        func section(_ opens: String, _ forecast: Int) throws -> BookSection {
            try decode(BookSection.self, """
                {"section_id": 1, "first_ch": 1, "last_ch": 7, "passed": true, "joined": false, "break": true,
                 "opens": "\(opens)", "budget": {"minutes": 15, "reason": "Starting budget: no change yet.",
                 "forecast": {"minutes": \(forecast), "seconds_per_review": 45, "week_from": "2026-11-07"}}}
                """)
        }
        let later = try section("later", 9)
        XCTAssertEqual(b.offerText(later), "The break for Vol. I, ch. 1–7 opens later today, after today's lesson. With it, reviews would take about 9 min a day, within your 15-min budget.")
        XCTAssertEqual(later.budget?.summary("this break"), "Review budget: 15 min a day. Starting budget: no change yet. Forecast with this break: about 9 min a day in the busiest week ahead (from 2026-11-07), at 45 s a review.")
        XCTAssertEqual(b.offerText(try section("tomorrow", 21)), "The break for Vol. I, ch. 1–7 opens tomorrow. With it, reviews would take about 21 min a day, over your 15-min budget.")
        let now = try decode(BookSection.self, """
            {"section_id": 1, "first_ch": 1, "last_ch": 7, "passed": true, "joined": false, "break": true, "opens": "now"}
            """)
        XCTAssertEqual(b.offerText(now), "The break for Vol. I, ch. 1–7 is waiting: recall, key lines and concepts.")
        XCTAssertNil(now.budget)
    }

    /// Today shows the budget and why it last changed even with no lesson ahead.
    func testProgressCarriesTheBudgetWithoutALesson() throws {
        let p = try decode(Progress.self, """
        {"pauses": [], "learned": [], "review_minutes": 0, "lesson_minutes": 0, "lesson_bar": null,
         "budget": {"minutes": 12, "reason": "Lowered from 15 to 12 min: reviews were left undone on Nov 2."}}
        """)
        XCTAssertEqual(p.budget?.summary("this lesson"), "Review budget: 12 min a day. Lowered from 15 to 12 min: reviews were left undone on Nov 2.")
    }

    /// POST /books/{id}/lookups as lookups.lookup sends it, with and without a sentence.
    func testLookup() throws {
        let l = try decode(Lookup.self, """
        {"lookup_id": 3, "word": "caprice", "meaning": "A sudden change of mind.",
         "sentence": "Mr. Bennet was so odd a mixture of quick parts, sarcastic humour, reserve, and caprice.",
         "chapter": "Vol. I, ch. 1", "section_id": 1}
        """)
        XCTAssertEqual(l.chapter, "Vol. I, ch. 1")
        let none = try decode(Lookup.self, """
        {"lookup_id": 4, "word": "entail", "meaning": "M", "sentence": null, "chapter": null, "section_id": 1}
        """)
        XCTAssertNil(none.sentence)
        let card = try decode(VocabCard.self, """
        {"card_id": 9, "prompt": "entail", "answer": "M", "explanation": ""}
        """)
        XCTAssertEqual(card.prompt, "entail")
    }

    /// A break's guesses step, and a guess whose answer is held (reference null).
    func testBreakSteps() throws {
        let step = try decode(Step.self, """
        {"session_id": 2, "step_id": 9, "kind": "guesses", "review_minutes": 0, "lesson_minutes": 0,
         "guesses": [{"prompt": "P", "guess": "g", "answer": "a", "right": false},
                     {"prompt": "Q", "guess": "h", "answer": "b", "right": null}]}
        """)
        XCTAssertEqual(step.guesses?.map(\.right), [false, nil])
        let held = try decode(Submitted.self, #"{"attempt_id": 3, "reference": null, "explanation": "", "held": true}"#)
        XCTAssertNil(held.reference)
    }

    func testMinutesNeverCount() {
        XCTAssertEqual(minutesText(0), "about a minute")
        XCTAssertEqual(minutesText(6), "about 6 min")
    }

    func testRichTextSplitsFences() {
        let blocks = RichText.blocks("Before\n```python\nx = 1\n```\nAfter")
        XCTAssertEqual(blocks, [.init(text: "Before", code: false), .init(text: "x = 1", code: true),
                                .init(text: "After", code: false)])
    }

    /// Steps run together in one paragraph read one to a line; code keeps its text.
    func testRichTextPutsEachStepOnItsOwnLine() {
        XCTAssertEqual(RichText.blocks("Step 1: import it. Step 2: patch it.  Step 3: done."),
                       [.init(text: "Step 1: import it.\nStep 2: patch it.\nStep 3: done.", code: false)])
        // Bold labels, and none of the space a model sometimes leaves out after the period.
        XCTAssertEqual(RichText.steps("**Step 1:** import it.**Step 2:** patch it. **Step 3**: done."),
                       "**Step 1:** import it.\n**Step 2:** patch it.\n**Step 3**: done.")
        XCTAssertEqual(RichText.steps("Step 1: import it.Step 2: patch it."), "Step 1: import it.\nStep 2: patch it.")
        // A step named in a sentence, or labels not counting up from 1, stay put.
        XCTAssertEqual(RichText.steps("Step 1: import it, then see Step 2. Step 2: patch it."),
                       "Step 1: import it, then see Step 2.\nStep 2: patch it.")
        XCTAssertEqual(RichText.steps("As in Step 2: patch it. Step 3: done."), "As in Step 2: patch it. Step 3: done.")
        XCTAssertEqual(RichText.steps("Step 1: only one."), "Step 1: only one.")
        // Steps already on lines of their own stay as they are.
        XCTAssertEqual(RichText.steps("**Step 1:** a.\n**Step 2:** b."), "**Step 1:** a.\n**Step 2:** b.")
        XCTAssertEqual(RichText.steps("Step 1: a.\n  Step 2: b. Step 3: c."), "Step 1: a.\n  Step 2: b.\nStep 3: c.")
        XCTAssertEqual(RichText.blocks("```\na = 1  Step 2: b\n```"), [.init(text: "a = 1  Step 2: b", code: true)])
        XCTAssertEqual(RichText.blocks("The Step 2 key"), [.init(text: "The Step 2 key", code: false)])
    }

    func testSnapshotRoundTrips() throws {
        var s = Snapshot(sessionId: 1)
        s.draft = "half an answer"
        s.submitted = Submitted(attemptId: 2, reference: "R", explanation: "")
        let back = try JSONDecoder().decode(Snapshot.self, from: JSONEncoder().encode(s))
        XCTAssertEqual(back, s)
    }

    /// The mic button asks for the microphone; iOS kills an app that asks without this.
    func testMicrophoneUsageIsDescribed() {
        let text = Bundle.main.object(forInfoDictionaryKey: "NSMicrophoneUsageDescription") as? String
        XCTAssertFalse((text ?? "").isEmpty)
    }
}

final class ReminderTests: XCTestCase {
    let cal: Calendar = {
        var c = Calendar(identifier: .gregorian)
        c.timeZone = TimeZone(identifier: "America/Chicago")!
        return c
    }()

    func at(_ day: Int, _ hour: Int, _ minute: Int = 0) -> Date {
        cal.date(from: DateComponents(year: 2026, month: 11, day: day, hour: hour, minute: minute))!
    }

    /// Tonight's 21:30 is skipped once he has reviewed today; the week ahead stays queued.
    func testTonightIsSkippedOnceReviewed() {
        let open = Reminder.fireDates(now: at(10, 18), hour: 21, minute: 30, reviewedToday: false, cal: cal)
        XCTAssertEqual(open.first, at(10, 21, 30))
        XCTAssertEqual(open.count, Reminder.ahead)
        let done = Reminder.fireDates(now: at(10, 18), hour: 21, minute: 30, reviewedToday: true, cal: cal)
        XCTAssertEqual(done.first, at(11, 21, 30))
        XCTAssertEqual(done.count, Reminder.ahead - 1)
    }

    /// At 01:00 the review day is still yesterday's, whose 21:30 has passed: the next is tonight's,
    /// even when he reviewed a minute ago (that counted for yesterday).
    func testPastMidnightTheNextIsTonight() {
        XCTAssertEqual(Reminder.reviewDay(at(11, 1), cal), at(10, 0))
        XCTAssertEqual(Reminder.reviewDay(at(11, 4), cal), at(11, 0))
        let dates = Reminder.fireDates(now: at(11, 1), hour: 21, minute: 30, reviewedToday: true, cal: cal)
        XCTAssertEqual(dates.first, at(11, 21, 30))
    }

    func testAtLeastEightBodies() {
        XCTAssertGreaterThanOrEqual(Set(Reminder.bodies).count, 8)
    }

    func local(_ y: Int, _ mo: Int, _ d: Int, _ h: Int, _ mi: Int = 0) -> Date {
        cal.date(from: DateComponents(year: y, month: mo, day: d, hour: h, minute: mi))!
    }

    /// As the server's streak.review_day: the day ends at 04:00 wall-clock, DST nights included.
    func testSpringForwardDayEndsAtFourLocal() {
        XCTAssertEqual(Reminder.reviewDay(local(2027, 3, 14, 4, 30), cal), local(2027, 3, 14, 0))
        XCTAssertEqual(Reminder.reviewDay(local(2027, 3, 14, 3, 30), cal), local(2027, 3, 13, 0))
    }

    func testFallBackDayEndsAtFourLocal() {
        XCTAssertEqual(Reminder.reviewDay(local(2026, 11, 1, 3, 30), cal), local(2026, 10, 31, 0))
        XCTAssertEqual(Reminder.reviewDay(local(2026, 11, 1, 4, 30), cal), local(2026, 11, 1, 0))
    }

    /// A 01:00 reminder belongs to the review day before it: a review at 18:00 skips the next 01:00.
    func testAnEarlyMorningReminderIsSkippedForTheReviewedDay() {
        let dates = Reminder.fireDates(now: at(10, 18), hour: 1, minute: 0, reviewedToday: true, cal: cal)
        XCTAssertFalse(dates.contains(at(11, 1)))
        XCTAssertEqual(dates.first, at(12, 1))
        let open = Reminder.fireDates(now: at(10, 18), hour: 1, minute: 0, reviewedToday: false, cal: cal)
        XCTAssertEqual(open.first, at(11, 1))
    }
}

/// Stands in for UNUserNotificationCenter: pending requests by id, with their local fire time.
final class FakeCenter: ReminderCenter {
    var pending: [String: Date] = [:]
    var contents: [UNNotificationContent] = []
    var removals = 0
    /// Runs inside the next add, before it lands.
    var onAdd: (() async -> Void)?
    func requestAuthorization(options: UNAuthorizationOptions) async throws -> Bool { true }
    func add(_ request: UNNotificationRequest) async throws {
        if let hook = onAdd { onAdd = nil; await hook() }
        let when = (request.trigger as! UNCalendarNotificationTrigger).dateComponents
        pending[request.identifier] = Calendar.current.date(from: when)
        contents.append(request.content)
    }
    /// The clock reaches `now`: requests due by then have gone off.
    func fire(until now: Date) { pending = pending.filter { $0.value > now } }
    func removePendingNotificationRequests(withIdentifiers ids: [String]) {
        removals += 1
        for id in ids { pending[id] = nil }
    }

    /// Install a fresh fake with the reminder on at 21:30; undone in `reset`.
    @MainActor static func install() -> FakeCenter {
        let fake = FakeCenter()
        Reminder.center = fake
        for (k, v) in ["reminder.on": true, "reminder.hour": 21, "reminder.minute": 30] as [String: Any] {
            UserDefaults.standard.set(v, forKey: k)
        }
        return fake
    }

    @MainActor static func reset() {
        Reminder.center = UNUserNotificationCenter.current()
        for k in ["reminder.on", "reminder.hour", "reminder.minute", "reminder.reviewedDay", "onecard.on", "onecard.log"] {
            UserDefaults.standard.removeObject(forKey: k)
        }
    }
}

@MainActor
final class ReminderQueueTests: XCTestCase {
    override func tearDown() { FakeCenter.reset() }

    /// A review lands while an earlier refresh is still queueing: the later refresh runs after
    /// it, so tonight's ping doesn't survive and nothing is queued twice.
    func testOverlappingRefreshesLeaveNoPingOnAReviewedDay() async {
        let fake = FakeCenter.install()
        let now = Calendar.current.date(from: DateComponents(year: 2030, month: 6, day: 10, hour: 12))!
        let tonight = Calendar.current.date(bySettingHour: 21, minute: 30, second: 0, of: now)!
        Reminder.setReviewed(false, now: now)
        var second: Task<Bool, Never>?
        fake.onAdd = {
            Reminder.setReviewed(true, now: now)
            second = Task { await Reminder.refresh(now: now) }
            try? await Task.sleep(for: .milliseconds(200))
        }
        await Reminder.refresh(now: now)
        _ = await second?.value
        XCTAssertFalse(fake.pending.values.contains(tonight))
        XCTAssertEqual(fake.pending.count, Reminder.ahead - 1)
        XCTAssertEqual(Set(fake.pending.values).count, fake.pending.count)
    }
}
