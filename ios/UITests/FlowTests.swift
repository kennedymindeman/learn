import XCTest

/// Drives one whole session against a local synthetic server and saves a screenshot of
/// every state. Run it with `ios/UITests/run_ui.sh <simulator-udid> [shots-dir]`, which
/// starts fake_serve.py and passes TEST_RUNNER_BASE_URL, TEST_RUNNER_SHOTS and
/// TEST_RUNNER_CANNED_AUDIO, the WAV the mic button sends instead of recording.
final class FlowTests: XCTestCase {
    var app = XCUIApplication()
    let env = ProcessInfo.processInfo.environment

    override func setUp() {
        continueAfterFailure = false
        app.launchArguments = ["-baseURL", env["BASE_URL"] ?? "http://127.0.0.1:8791"]
        if let audio = env["CANNED_AUDIO"] { app.launchArguments += ["-cannedAudio", audio] }
        // No notification permission prompt over other tests' screens; testAFreshInstallReminder
        // launches without this.
        app.launchArguments += ["-reminder.on", "NO"]
    }

    func shot(_ name: String) {
        Thread.sleep(forTimeInterval: 0.8)
        let png = XCUIScreen.main.screenshot().pngRepresentation
        if let dir = env["SHOTS"] {
            try? png.write(to: URL(fileURLWithPath: dir).appendingPathComponent("\(name).png"))
        }
        let a = XCTAttachment(data: png, uniformTypeIdentifier: "public.png")
        a.name = name
        a.lifetime = .keepAlways
        add(a)
    }

    func el(_ id: String) -> XCUIElement { app.descendants(matching: .any)[id].firstMatch }

    func text(_ s: String) -> XCUIElement {
        app.staticTexts.containing(NSPredicate(format: "label CONTAINS %@", s)).firstMatch
    }

    func wait(_ e: XCUIElement, _ t: TimeInterval = 30, file: StaticString = #filePath, line: UInt = #line) {
        XCTAssertTrue(e.waitForExistence(timeout: t), "never appeared: \(e)", file: file, line: line)
    }

    /// Open the streak screen; a tap that lands while Today re-renders is tried once more.
    func openStreak() {
        el("streakPill").tap()
        if !el("dayCard").waitForExistence(timeout: 8) { el("streakPill").tap() }
        wait(el("dayCard"))
    }

    /// POST to one of fake_serve's /test/ switches.
    func post(_ path: String, _ body: String) {
        var req = URLRequest(url: URL(string: "\(env["BASE_URL"] ?? "http://127.0.0.1:8791")/test/\(path)")!)
        req.httpMethod = "POST"
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = Data(body.utf8)
        let done = expectation(description: "POST /test/\(path)")
        URLSession.shared.dataTask(with: req) { _, _, _ in done.fulfill() }.resume()
        wait(for: [done], timeout: 10)
    }

    /// fake_serve's review-time budget in minutes, which lessons and breaks share.
    func setBudget(_ minutes: Int) { post("budget", #"{"minutes": \#(minutes)}"#) }

    /// GET /today from the synthetic server.
    func todayStatus() -> [String: Any] {
        let url = URL(string: "\(env["BASE_URL"] ?? "http://127.0.0.1:8791")/today")!
        var out: [String: Any] = [:]
        let got = expectation(description: "GET /today")
        URLSession.shared.dataTask(with: url) { data, _, _ in
            out = (try? JSONSerialization.jsonObject(with: data ?? Data())) as? [String: Any] ?? [:]
            got.fulfill()
        }.resume()
        wait(for: [got], timeout: 10)
        return out
    }

    /// The pill reads the daily streak and its freezes (fake_serve seeds 6 days, 1 freeze).
    func checkPill(days: Int, freezes: String, file: StaticString = #filePath, line: UInt = #line) {
        let has = NSPredicate(format: "label CONTAINS %@ AND label CONTAINS %@", "\(days) days", freezes)
        XCTAssertEqual(XCTWaiter.wait(for: [expectation(for: has, evaluatedWith: el("streakPill"))], timeout: 30),
                       .completed, "pill reads \(el("streakPill").label)", file: file, line: line)
    }

    /// Seeded: 6 days and 1 freeze, since day -2 used one; any test that reviewed today first
    /// made it 7 days and earned the freeze back. The pill reads what the server says.
    func testDailyStreak() {
        let t = todayStatus()
        let streak = t["streak"] as? Int, freezes = t["freezes"] as? Int, done = t["reviewed_today"] as? Bool
        let fresh = streak == 6 && freezes == 1 && done == false
        XCTAssertTrue(fresh || streak == 7 && freezes == 2 && done == true, "\(t)")
        app.launch()
        wait(el("streakPill"))
        checkPill(days: fresh ? 6 : 7, freezes: fresh ? "1 freeze" : "2 freezes")
        shot("09-daily-streak")
        openStreak()  // the Streak screen tells the same: no weekly goal left
        XCTAssertTrue(text(fresh ? "6 days" : "7 days").exists)
        XCTAssertTrue(text(fresh ? "Not yet today" : "Done today").exists)
        XCTAssertTrue(text("\(fresh ? 1 : 2) of 2 held").exists)
        XCTAssertFalse(text("this week").exists)
        shot("09a-streak-screen")
    }

    /// A SwiftUI switch: some iOS versions take the tap only on the inner switch.
    func flip(_ toggle: XCUIElement) {
        let inner = toggle.switches.firstMatch
        (inner.exists ? inner : toggle).tap()
    }

    /// On by default for a new install: the first Today asks for notifications, and its
    /// switch turns the reminder off and on, as Streak › Reminder shows. Named to run first
    /// (XCTest runs in name order), while the install is fresh: other tests run with the
    /// reminder argument, which hides from them anything a stray tap writes.
    func testAFreshInstallReminder() {
        app.launchArguments.removeLast(2)
        app.launch()
        let allow = XCUIApplication(bundleIdentifier: "com.apple.springboard").buttons["Allow"]
        if allow.waitForExistence(timeout: 15) { allow.tap() }
        let toggle = el("reminderToggle")
        wait(toggle)
        toggle.swipeUp()  // into view above the tab bar
        XCTAssertEqual(toggle.value as? String, "1")
        XCTAssertTrue(text("skipped once you've reviewed").exists)  // "9:30\u{202F}PM" before it
        shot("09b-reminder-on")
        flip(toggle)
        XCTAssertEqual(toggle.value as? String, "0")
        shot("09c-reminder-off")
        app.swipeDown()
        openStreak()
        app.swipeUp()
        wait(text("Off"))
        app.navigationBars.buttons.firstMatch.tap()
        wait(toggle)
        flip(toggle)
        XCTAssertEqual(toggle.value as? String, "1")
    }

    func relaunch() {
        app.terminate()
        app.launch()
    }

    /// Synthetic answers, keyed by a phrase of each prompt (see fake_serve.py).
    let answers: [(String, String)] = [
        ("A card has stability", "About 10 days"),
        ("Why should a test patch", "billing holds its own reference to now, so patching clock.now doesn't change the name billing looks up."),
        ("Your test does", "from clock import now gave billing its own name, so patching clock.now doesn't touch it. Patch billing.now."),
        ("In one sentence", "The name the code under test looks up when it runs."),
        ("A test patches", "Yes. import requests keeps a reference to the module, and requests.get is read on each call, so the patched attribute runs."),
        ("You hold a module", "patch.object"),
        ("Which import style", "import requests"),
        ("Why prefer", "The context manager restores the original attribute when the block ends, so nothing leaks."),
        // "Honestly" makes the synthetic grader fail; he has moved on by then.
        ("A mock accepts", "Honestly, autospec=True, so the mock has the same signature as the object it replaces."),
        ("When is", "Honestly: when you already hold the object, so you skip spelling out its import path."),
    ]

    func testWholeSession() {
        app.launch()
        // Today
        wait(el("targetField"))
        wait(el("review"))
        // No lesson yet: Today still shows the budget and why it is what it is.
        wait(el("reviewBudget"))
        XCTAssertEqual(el("reviewBudget").label, "Review budget: 1000 min a day. Starting budget: no change yet.")
        shot("01-today")
        el("targetField").tap()
        shot("02-target-focused")
        el("targetField").typeText("Monkey patching in Python tests")
        shot("03-target-typed")
        el("startLesson").tap()
        wait(el("pendingLesson"))
        shot("04-lesson-generating")
        wait(el("continueLesson"), 90)
        wait(el("reviewBudget"))
        shot("05-today-lesson-ready")
        setBudget(0)  // no room in the review-time budget: the lesson waits and says why
        app.swipeDown()
        wait(el("lessonTomorrow"))
        wait(text("over your 0-min budget."))
        XCTAssertFalse(el("continueLesson").exists)
        shot("05a-today-lesson-opens-tomorrow")
        setBudget(1000)
        app.swipeDown()
        wait(el("continueLesson"))

        openStreak()
        shot("06-streak")
        app.navigationBars.buttons.firstMatch.tap()
        app.tabBars.buttons["Learned"].tap()
        shot("07-learned")
        app.tabBars.buttons["Settings"].tap()
        wait(text(env["VERSION"] ?? "VERSION unset"))
        shot("08-settings")
        app.tabBars.buttons["Today"].tap()

        el("continueLesson").tap()
        answerUntilDone()
        shot("60-done-leftover-pieces")
        el("continueFollowUp").tap()
        wait(el("followUpPending"))
        shot("63-follow-up-writing")
        wait(el("startFollowUp"), 90)
        shot("64-follow-up-ready")
        relaunch()  // back on the done screen: the server's follow-up, not a second Continue
        wait(el("startFollowUp"))
        XCTAssertFalse(el("continueFollowUp").exists)
        shot("66-relaunched-on-done")
        el("startFollowUp").tap()
        answerUntilDone()
        XCTAssertFalse(el("continueFollowUp").exists)  // the follow-up left nothing over
        shot("65-follow-up-done")
        el("backToToday").tap()
        wait(el("targetField"))
        // The grade that failed after he moved on waits for him on Today.
        wait(el("gradeAnswers"), 45)  // Today reloads every 20 s
        shot("67-today-answers-to-grade")
        el("gradeAnswers").tap()
        wait(text("earlier answer"))
        shot("68-review-again")
        XCTAssertTrue(el("continue").isEnabled)
        el("correctVerdict").tap()
        wait(el("done"))
        shot("69-after-grading")
        el("backToToday").tap()
        wait(el("targetField"))
        XCTAssertFalse(el("gradeAnswers").exists)
        checkPill(days: 7, freezes: "2 freezes")  // today's reviews: a 7th day earns a freeze back
        shot("61-today-after")
        openStreak()
        shot("62-streak-after")
    }

    // MARK: - Reading a book (fake_book.py)

    func waitBookmark(_ label: String, file: StaticString = #filePath, line: UInt = #line) {
        let has = NSPredicate(format: "label == %@", label)
        XCTAssertEqual(XCTWaiter.wait(for: [expectation(for: has, evaluatedWith: el("bookmarkLabel"))], timeout: 30),
                       .completed, "bookmark never read \(label)", file: file, line: line)
    }

    func pick(_ option: String) {
        app.buttons.matching(NSPredicate(format: "label == %@", option)).firstMatch.tap()
    }

    /// Seeded at Vol. I, ch. 6: − and + move the bookmark; + past ch. 7 opens that section's
    /// break, answered through to the next section's guesses, then back on Today at ch. 7.
    func testBookBreak() {
        app.launch()
        waitBookmark("Vol. I, ch. 6")
        XCTAssertTrue(text("opens when you finish Vol. I, ch. 7.").exists)
        shot("b01-book-normal")
        el("bookmarkMinus").tap()
        waitBookmark("Vol. I, ch. 5")
        shot("b02-book-minus-tapped")
        el("bookmarkPlus").tap()
        waitBookmark("Vol. I, ch. 6")
        XCTAssertFalse(el("answerField").exists)  // back at ch. 6: nothing passed
        XCTAssertTrue(el("bookmarkPlus").label.contains("Opens the break for Vol. I, ch. 1–7"))
        shot("b03-book-plus-tapped")
        el("bookmarkPlus").tap()  // finishes ch. 7, the section's last: its break opens
        wait(el("answerField"))
        XCTAssertTrue(el("sessionTitle").label.hasPrefix("Vol. I, ch. 1–7"))
        breakUntilDone()
        shot("b30-break-done")
        el("backToToday").tap()
        waitBookmark("Vol. I, ch. 7")
        XCTAssertFalse(el("breakOffer").exists)  // the break is finished
        shot("b31-today-after-break")

        // On to the book's last chapter, which passes the second section; its break is left
        // for later, so Today offers it.
        for label in ["Vol. II, ch. 1", "Vol. II, ch. 2", "Vol. II, ch. 3", "Vol. II, ch. 4"] {
            el("bookmarkPlus").tap()
            waitBookmark(label)
        }
        setBudget(0)  // no room in today's budget: passing the section doesn't open its break
        el("bookmarkPlus").tap()
        waitBookmark("Vol. II, ch. 5")
        wait(text("opens tomorrow. With it, reviews would take about"))
        XCTAssertTrue(text("over your 0-min budget.").exists)
        XCTAssertTrue(el("breakBudget").label.hasPrefix("Review budget: 0 min a day."))
        XCTAssertTrue(el("breakBudget").label.contains("Forecast with this break: about"))
        XCTAssertFalse(el("startBreak").exists)
        XCTAssertFalse(el("answerField").exists)
        shot("b32a-break-opens-tomorrow")
        setBudget(1000)  // room again, but a lesson ready today comes first
        post("lesson-ahead", #"{"on": true}"#)
        app.swipeDown()
        wait(text("opens later today, after today's lesson."))
        XCTAssertTrue(text("within your 1000-min budget.").exists)
        XCTAssertFalse(el("startBreak").exists)
        shot("b32b-break-opens-later-today")
        post("lesson-ahead", #"{"on": false}"#)  // the lesson gone: after a reload it can start
        app.swipeDown()
        wait(el("startBreak"))
        el("startBreak").tap()
        wait(el("answerField"))
        shot("b32-second-break-opened")
        // Its recall and guesses, then "Any words you marked?", and the break is ended there.
        type("To nurse Jane, who fell ill after riding there in the rain.")
        check()
        wait(el("continue"))
        el("continue").tap()
        wait(el("guessesChecked"))
        el("next").tap()
        wait(el("wordsStep"))
        XCTAssertTrue(el("sessionTitle").label.hasSuffix("· words"))
        shot("b35-words-step-second-break")
        el("endSession").tap()
        waitBookmark("Vol. II, ch. 5")
        wait(el("breakOffer"))  // its words step was never moved on from
        XCTAssertFalse(el("bookmarkPlus").isEnabled)
        XCTAssertEqual(el("bookmarkPlus").label, "That's the last chapter Learn has for this book.")
        XCTAssertTrue(text("last chapter Learn has").exists)
        shot("b33-last-chapter-break-offered")
        // Back in: the words step again, skipped with one tap, and the break is done.
        el("startBreak").tap()
        wait(el("wordsStep"))
        el("skipWords").tap()
        wait(el("done"))
        shot("b36-words-skipped")
        el("backToToday").tap()
        waitBookmark("Vol. II, ch. 5")
        XCTAssertFalse(el("breakOffer").waitForExistence(timeout: 3))
    }

    /// Never started: "Where are you?" sets the last chapter finished in one move that joins
    /// the book there. A chapter inside the second section joins the first, with no break
    /// for it. Moved back to 0 afterwards, the card stays a bookmark, not the setup.
    func testBookJoin() {
        app.launchArguments = ["-baseURL", "http://127.0.0.1:8792"]  // fake_serve's second server
        app.launch()
        if el("endSession").waitForExistence(timeout: 3) { el("endSession").tap() }  // left by a failed test
        wait(el("chapterPicker"))
        XCTAssertFalse(el("bookmarkLabel").exists)
        XCTAssertEqual(el("chapterPicker").label, "Last chapter finished")
        XCTAssertFalse(el("startBreak").exists)  // no guesses before setup: a join would strand them
        shot("b50-first-time-setup")
        el("chapterPicker").tap()
        pick("Vol. II, ch. 2")
        let chosen = NSPredicate(format: "value == %@", "Vol. II, ch. 2")
        XCTAssertEqual(XCTWaiter.wait(for: [expectation(for: chosen, evaluatedWith: el("chapterPicker"))], timeout: 10), .completed)
        shot("b51-setup-chapter-picked")
        el("setBookmark").tap()  // one post, with join
        waitBookmark("Vol. II, ch. 2")
        XCTAssertFalse(el("answerField").waitForExistence(timeout: 3))  // joined: no break opens
        wait(el("review"), 45)  // the first section's cards are due reviews
        XCTAssertTrue(text("Guesses for Vol. II, ch. 1–5").exists)  // the section he is reading
        XCTAssertFalse(text("Vol. I, ch. 1–7").exists)  // no break offered for the joined section
        shot("b52-joined-mid-book")

        // Its guesses: a break with nothing read, so nothing joins reviews.
        el("startBreak").tap()
        wait(el("guessOption"))
        pick("She catches a cold and has to stay there")
        wait(el("continue"))
        el("continue").tap()
        wait(el("answerField"))
        type("They sneer at her muddy petticoat")
        check()
        wait(el("guessNote"))
        el("continue").tap()
        wait(el("done"))
        XCTAssertTrue(text("Guesses saved").exists)
        XCTAssertFalse(text("join your reviews").exists)
        shot("b53-guesses-only-done")
        el("backToToday").tap()

        // Back to 0, then on again: still the bookmark card.
        for label in ["Vol. II, ch. 1", "Vol. I, ch. 7", "Vol. I, ch. 6", "Vol. I, ch. 5", "Vol. I, ch. 4",
                      "Vol. I, ch. 3", "Vol. I, ch. 2", "Vol. I, ch. 1", "Not started"] {
            el("bookmarkMinus").tap()
            waitBookmark(label)
        }
        XCTAssertFalse(el("chapterPicker").exists)
        XCTAssertFalse(el("bookmarkMinus").isEnabled)
        // The joined section won't open a break again: the note names the next one.
        XCTAssertTrue(text("The break for Vol. II, ch. 1–5 opens when you finish Vol. II, ch. 5.").exists)
        shot("b54-moved-back-to-not-started")
        el("bookmarkPlus").tap()
        waitBookmark("Vol. I, ch. 1")
        XCTAssertFalse(el("chapterPicker").exists)
        shot("b55-on-again-from-not-started")
    }

    /// At the first break, after every card of its own and before the next section's
    /// guesses: two words looked up in a row, one card each, then Done goes on with the break.
    func wordsBatch() {
        XCTAssertTrue(el("sessionTitle").label.hasSuffix("· words"))
        XCTAssertTrue(breakShots.contains("b27-concept-typed"))  // its own cards came first
        XCTAssertFalse(breakShots.contains("b40-next-guess-pick"))
        once("b15-words-step")
        el("lookUpWords").tap()
        wait(el("lookupField"))
        XCTAssertTrue(app.navigationBars["Words you marked"].exists)
        for (i, word) in ["tolerable", "felicity"].enumerated() {
            el("lookupField").tap()
            el("lookupField").typeText(word)
            el("lookUp").tap()
            wait(el("makeCard"))
            XCTAssertTrue(el("sentence").exists)  // both are in the chapters read
            if i == 0 { shot("b16-words-first-result") }
            el("makeCard").tap()
            wait(el("lookUp"))  // cleared for the next word
            XCTAssertFalse(el("clearWord").exists)  // the box is empty
            XCTAssertTrue(el("madeCards").label.contains(word))
            if i == 0 { shot("b17-words-one-made") }
        }
        XCTAssertTrue(el("madeCards").label.contains("2 cards made"))
        shot("b18-words-two-made")
        el("lookupDone").tap()
        gone(el("wordsStep"))  // the break goes on, to the next section's guesses
        XCTAssertFalse(el("wordsStep").exists)
    }

    func waitForValue(_ e: XCUIElement, _ s: String, file: StaticString = #filePath, line: UInt = #line) {
        let has = NSPredicate(format: "value == %@", s)
        XCTAssertEqual(XCTWaiter.wait(for: [expectation(for: has, evaluatedWith: e)], timeout: 30),
                       .completed, "never read \(s): \(e)", file: file, line: line)
    }

    func gone(_ e: XCUIElement, file: StaticString = #filePath, line: UInt = #line) {
        let missing = NSPredicate(format: "exists == false")
        XCTAssertEqual(XCTWaiter.wait(for: [expectation(for: missing, evaluatedWith: e)], timeout: 15),
                       .completed, "never went: \(e)", file: file, line: line)
    }

    /// Book card → Look up → "entail" → its meaning → Make a card: the sheet closes, and
    /// the same word again says the card exists. Then every other state of the sheet: typed,
    /// cleared and retyped, edited, said, a result with the book's sentence, and an error.
    /// Runs after testBookBreak: the bookmark is at the book's last chapter.
    func testLookup() {
        app.launch()
        if el("endSession").waitForExistence(timeout: 3) { el("endSession").tap() }  // left by a failed test
        wait(el("lookUpWord"))
        shot("l01-book-card-look-up")
        el("lookUpWord").tap()
        wait(el("lookupField"))
        XCTAssertFalse(el("lookUp").isEnabled)
        XCTAssertTrue(app.navigationBars["Look up a word"].exists)
        shot("l02-empty-focused")
        el("lookupField").typeText("ential")
        shot("l03-typed")
        el("clearWord").tap()
        gone(el("clearWord"))  // empty
        shot("l04-cleared")
        el("lookupField").typeText("entail")
        shot("l05-retyped")
        el("lookUp").tap()
        wait(el("lookingUp"), 5)
        shot("l06-loading")
        XCTAssertTrue(el("lookingUp").exists)  // still loading after the shot: it shows the spinner
        wait(el("meaning"))
        XCTAssertTrue(el("meaning").label.contains("fixed line of heirs"))
        XCTAssertTrue(el("noSentence").exists)  // not in what he has read
        shot("l07-result-without-sentence")
        let back = el("definitionField")
        back.coordinate(withNormalizedOffset: CGVector(dx: 0.98, dy: 0.85)).tap()  // the end of the text
        back.typeText(" Longbourn is entailed.")
        XCTAssertTrue((back.value as? String ?? "").hasSuffix("Longbourn is entailed."))
        XCTAssertTrue(el("cardNote").label.contains("Your edit goes on the back"))
        shot("l08-definition-edited")
        el("makeCard").tap()
        gone(el("lookupField"))  // the sheet closes: the card is made
        shot("l09-saved-sheet-closed")

        // The same word again: the book has its card already.
        el("lookUpWord").tap()
        wait(el("lookupField"))
        el("lookupField").typeText("entail")
        el("lookUp").tap()
        wait(el("makeCard"))
        el("makeCard").tap()
        wait(el("duplicate"))
        XCTAssertTrue(el("anotherWord").exists)
        shot("l10-duplicate")
        el("anotherWord").tap()

        // Said: the fake Whisper hears "Caprice.", which the book has in Vol. I, ch. 1.
        el("mic").tap()
        wait(el("micStop"))
        shot("l11-recording")
        el("micStop").tap()
        wait(el("transcribing"))
        shot("l12-transcribing")
        waitForValue(el("lookupField"), "Caprice")
        shot("l13-spoken")
        el("lookUp").tap()
        wait(el("sentence"))
        XCTAssertTrue(el("sentence").label.contains("caprice"))
        XCTAssertTrue(text("In the book · Vol. I, ch. 1").exists)
        XCTAssertEqual(el("lookupWord").label, "caprice")  // as the book writes it
        shot("l14-result-with-sentence")

        // A word the model can't explain: an error, and the word stays to try again.
        el("clearWord").tap()
        el("lookupField").typeText("blorft")
        el("lookUp").tap()
        wait(text("Couldn't look up “blorft”. Try again."))
        XCTAssertFalse(text("synthetic model outage").exists)  // the server's text stays in the log
        waitForValue(el("lookupField"), "blorft")
        shot("l15-error")
        el("lookupCancel").tap()
        gone(el("lookupField"))
    }

    /// Ask the synthetic server for something the app can't: here, to forget its sessions.
    func post(_ path: String, port: Int) {
        var req = URLRequest(url: URL(string: "http://127.0.0.1:\(port)\(path)")!)
        req.httpMethod = "POST"
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = Data("{}".utf8)
        let done = expectation(description: path)
        URLSession.shared.dataTask(with: req) { _, resp, error in
            XCTAssertNil(error)
            XCTAssertEqual((resp as? HTTPURLResponse)?.statusCode, 200)
            done.fulfill()
        }.resume()
        wait(for: [done], timeout: 10)
    }

    /// The server loses the session while the app is closed on an unanswered question:
    /// relaunched, it comes back on the question; Check answer finds the session gone and
    /// goes back to Today, where it stays. On fake_serve's second server, after testBookJoin.
    func testLostSession() {
        app.launchArguments = ["-baseURL", "http://127.0.0.1:8792"]
        app.launch()
        if el("chapterPicker").waitForExistence(timeout: 5) {  // run on its own: join the book first
            el("chapterPicker").tap()
            pick("Vol. II, ch. 2")
            el("setBookmark").tap()
        }
        wait(el("review"), 45)
        el("review").tap()
        wait(el("checkAnswer"))
        if el("answerField").exists { type("Half an answer") } else { el("option").tap() }
        shot("s01-question-before-loss")
        app.terminate()
        post("/test/lose-sessions", port: 8792)
        app.launch()
        wait(el("checkAnswer"))  // back on the question, as saved
        XCTAssertTrue(el("checkAnswer").isEnabled)
        shot("s02-resumed-on-lost-session")
        check()
        wait(el("targetField"))  // back on Today
        XCTAssertFalse(el("checkAnswer").exists)
        XCTAssertFalse(text("not found").exists)
        shot("s03-back-on-today")
        relaunch()
        wait(el("targetField"))
        XCTAssertFalse(el("checkAnswer").waitForExistence(timeout: 3))  // nothing saved to resume
    }

    var breakShots: Set<String> = []

    /// A screenshot taken only the first time it comes up.
    func once(_ name: String) {
        if breakShots.insert(name).inserted { shot(name) }
    }

    /// Synthetic answers to the first section's break, keyed by a phrase of each prompt.
    let breakAnswers: [(String, String)] = [
        ("Finish the line: “It is", "that a single man in possession of a good fortune must be in want of a wife"),
        ("Finish the line: “She is", "but not handsome enough to tempt me"),
        ("knighthood", ""),  // spoken
        ("Darcy started to notice", "Her fine eyes: her face is made intelligent by the beautiful expression of her dark eyes"),
        ("Who says it, and when? “It is", "The narrator, in the novel's opening sentence"),
        ("Who says it, and when? “She is", "Darcy, to Bingley at the Meryton assembly"),
        ("Why does this line matter? “It is", "It sets the ironic tone: the universal truth is what mothers like Mrs. Bennet want to believe"),
        ("Why does this line matter? “She is", "Elizabeth overhears it, and her dislike of Darcy starts here: his pride and her wounded vanity"),
        ("pride and vanity", "Pride is what you think of yourself; vanity is what you want others to think of you"),
        ("Elizabeth walks three miles", "They sneer at her muddy petticoat"),
    ]

    func breakUntilDone() {
        var relaunched = false
        var whoWrong = false
        let deadline = Date().addingTimeInterval(240)
        while true {
            if el("done").waitForExistence(timeout: 2) { break }
            if Date() > deadline {
                XCTFail("the break never finished; stuck on: \(app.staticTexts.allElementsBoundByIndex.prefix(8).map(\.label))")
                return
            }
            if el("wordsStep").exists {
                wordsBatch()
                continue
            }
            if el("checkingAnswers").exists {  // its last grades on their way: words come after
                XCTAssertFalse(breakShots.contains("b15-words-step"))
                once("b29-checking-last-answers")
                continue
            }
            if el("guessesChecked").exists {
                XCTAssertTrue(text("Your guess was right").exists)
                XCTAssertTrue(text("Your guess was wrong").exists)  // told by text, not only colour
                XCTAssertTrue(text("Amiable, lively and unreserved").exists)  // a wrong guess beside its answer
                once("b20-guesses-checked")
                app.swipeUp()
                once("b20b-guesses-checked-scrolled")
                el("next").tap()
                continue
            }
            if el("guessOption").exists {  // the next section's guess, a pick
                XCTAssertTrue(el("guessNote").label.contains("Answers after reading"))
                once("b40-next-guess-pick")
                pick("She catches a cold and has to stay there")
                wait(el("continue"))
                XCTAssertFalse(el("guessRight").exists)  // its answer is held
                shot("b41-next-guess-picked")
                el("continue").tap()
                continue
            }
            if el("continue").exists {
                el("continue").tap()  // feedback left over from a relaunch
                continue
            }
            guard el("checkAnswer").exists else { continue }
            guard let (key, answer) = breakAnswers.first(where: { text($0.0).exists }) else {
                XCTFail("unknown question"); return
            }
            if key.hasPrefix("Who says it"), !relaunched {
                relaunched = true  // mid-break, after the guesses
                relaunch()
                wait(el("checkAnswer"))
                XCTAssertTrue(el("sessionTitle").label.hasPrefix("Vol. I, ch. 1–7"))
                shot("b21-relaunched-mid-break")
            }
            switch key {
            case "Finish the line: “It is":
                shot("b10-finish-line-blank")
                type(answer)
                shot("b11-finish-line-typed")
                check()
                wait(el("reference"))
                shot("b12-finish-line-checked")
            case "knighthood":
                el("mic").tap()
                wait(el("micStop"))
                el("micStop").tap()
                waitForAnswer("knighted")
                shot("b14-recall-spoken")
                check()
            case "Darcy started to notice":
                type(answer)
                shot("b13-recall-typed")
                check()
            case "Who says it, and when? “It is" where !whoWrong:
                whoWrong = true
                once("b22-who-options")
                pick("Mrs. Bennet, to her husband, about Netherfield")
                check()
                wait(text("Not quite"))
                shot("b23-who-picked-wrong")
            case "Who says it, and when? “It is", "Who says it, and when? “She is":
                pick(answer)
                check()
                wait(text("That's it"))
                once(key.contains("She is") ? "b24-who-picked-right" : "b25-who-retry-right")
            case "Why does this line matter? “It is":
                type(answer)
                shot("b26-why-typed")
                check()
            case "pride and vanity":
                type(answer)
                once("b27-concept-typed")
                check()
            case "Elizabeth walks three miles":
                XCTAssertTrue(el("questionKind").label.contains("Guess first"))
                type(answer)
                shot("b42-next-guess-typed")
                check()
                wait(el("guessNote"))
                XCTAssertFalse(el("reference").exists)  // no answer until it's read
                shot("b43-next-guess-saved")
                el("more").tap()
                wait(app.buttons["Edit card"])
                XCTAssertFalse(app.buttons["Edit card"].isEnabled)  // its held answer can't be overwritten
                shot("b44-held-guess-edit-disabled")
                app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap()  // close the menu
            default:
                type(answer)
                check()
            }
            wait(el("continue"))
            el("continue").tap()
        }
    }

    var seen: [String: Int] = [:]
    var reading = 0

    var guesses = 0

    /// The first guess is tapped wrong (and relaunched on), the second right. Neither has
    /// a grade; each is followed by the card that teaches it.
    func guessStep() {
        guesses += 1
        let first = guesses == 1
        if el("guessOption").exists {
            shot(first ? "70-guess-unanswered" : "73-guess-unanswered-2")
            let pick = first ? "No: the module copied get at import" : "patch.object"
            app.buttons.matching(NSPredicate(format: "label == %@", pick)).firstMatch.tap()
        }
        wait(el("continue"))
        XCTAssertTrue(el("guessRight").exists)
        XCTAssertFalse(el("correctVerdict").exists)  // not scored: no grade
        shot(first ? "71-guess-tapped-wrong" : "74-guess-tapped-right")
        if first {
            relaunch()
            wait(el("continue"))
            XCTAssertTrue(el("guessRight").exists)
            shot("72-guess-relaunched")
        }
        el("continue").tap()
        wait(el("next"))
        shot(first ? "75-guess-teaching-card" : "76-guess-teaching-card-2")
    }

    /// "I don't get this" on the first explanation card: three versions on the same card,
    /// a slower take on one, a typed question, and "This helped".
    func dontGetIt() {
        shot("77-dont-get-it-before")
        XCTAssertGreaterThanOrEqual(el("dontGetIt").frame.height.rounded(), 44)
        el("dontGetIt").tap()
        wait(el("waiting"))
        shot("78-dont-get-it-loading")
        wait(text("stores that function"))
        XCTAssertFalse(el("dontGetIt").exists)  // its versions have their own buttons
        XCTAssertTrue(el("next").exists)  // still the same card
        shot("79-dont-get-it-versions")
        XCTAssertGreaterThanOrEqual(el("deeper").frame.height.rounded(), 44)
        XCTAssertGreaterThanOrEqual(el("helped").frame.height.rounded(), 44)
        el("deeper").tap()
        wait(text("Step 1"))
        app.swipeUp()
        shot("80-closer-but-still-lost")
        el("unclearField").tap()
        el("unclearField").typeText("Why doesn't billing see the patch?")
        shot("81-whats-still-unclear-typed")
        el("askUnclear").tap()
        wait(text("never reads"))
        app.swipeUp()
        shot("82-whats-still-unclear-answered")
        el("helped").tap()
        wait(el("helpedDone"))
        shot("83-this-helped")
    }

    func answerUntilDone() {
        while true {
            if el("done").waitForExistence(timeout: 2) { break }
            if el("guessLabel").exists {
                guessStep()
                continue
            }
            if el("next").exists {
                reading += 1
                if reading <= 3 { shot(String(format: "2%d-reading-%d", reading, reading)) }
                if reading == 1 { dontGetIt() }
                el("next").tap()
                continue
            }
            if el("continue").exists {
                el("continue").tap()  // feedback left over from a relaunch
                continue
            }
            guard el("checkAnswer").exists else { continue }
            guard let (key, answer) = answers.first(where: { text($0.0).exists }) else {
                XCTFail("unknown question"); return
            }
            seen[key, default: 0] += 1
            question(key, answer, first: seen[key] == 1)
        }
    }

    func type(_ s: String) {
        let f = el("answerField")
        f.tap()
        f.typeText(s)
    }

    func check() { el("checkAnswer").tap() }

    func waitForAnswer(_ s: String, file: StaticString = #filePath, line: UInt = #line) {
        let has = NSPredicate(format: "value CONTAINS %@", s)
        XCTAssertEqual(XCTWaiter.wait(for: [expectation(for: has, evaluatedWith: el("answerField"))], timeout: 30),
                       .completed, "answer never had: \(s)", file: file, line: line)
    }

    /// Speak the rest of the answer: the first transcription fails (fake_serve.py) and
    /// keeps the typed text, the second hears nothing, the third adds what Whisper heard.
    func speak() {
        type("Because")
        wait(el("mic"))
        shot("90-mic-idle")
        el("mic").tap()
        wait(el("micStop"))
        shot("91-mic-recording")
        el("micStop").tap()
        wait(el("transcribing"))
        shot("92-mic-transcribing")
        wait(text("Couldn't write that out. Try again, or type it."))
        XCTAssertFalse(text("synthetic model outage").exists)  // the server's text stays in the log
        waitForAnswer("Because")
        shot("93-mic-error")
        el("mic").tap()
        wait(el("micStop"))
        el("micStop").tap()
        wait(el("micNote"))
        XCTAssertTrue(text("Didn't catch anything. Try again.").exists)
        waitForAnswer("Because")
        shot("95-mic-nothing-heard")
        el("mic").tap()
        wait(el("micStop"))
        XCTAssertFalse(el("micNote").exists)  // cleared by the tap
        el("micStop").tap()
        waitForAnswer("restores the original attribute")
        XCTAssertFalse(text("Couldn't write that out").exists)
        shot("94-mic-text-filled")
    }

    func question(_ key: String, _ answer: String, first: Bool) {
        switch (key, first) {
        case ("A card has stability", true):
            shot("10-review-empty")
            el("answerField").tap()
            shot("11-review-focused")
            el("answerField").typeText(answer)
            shot("12-review-typed")
            check()
            wait(text("That's it"))
            shot("13-review-graded")
            el("continue").tap()
        case ("Why should a test patch", true):
            type(answer)
            check()
            wait(el("reference"))
            shot("14-review-free-pending")
            wait(text("That's it"))
            shot("15-review-free-graded")
            for grade in ["again", "hard", "good", "easy"] {
                XCTAssertFalse(el("grade.\(grade)").exists)
            }
            XCTAssertTrue(el("continue").isEnabled)
            XCTAssertEqual(el("correctVerdict").label, "Mark incorrect")
            el("correctVerdict").tap()
            wait(text("You changed it"))
            wait(text("Not quite"))
            shot("16-review-free-overridden")
            el("correctVerdict").tap()
            wait(text("That's it"))
            el("continue").tap()
        case ("Your test does", true):
            shot("30-question-empty")
            el("answerField").tap()
            shot("31-question-focused")
            el("answerField").typeText("patch replaces things")
            shot("32-question-typed")
            el("clearAnswer").tap()
            shot("33-question-cleared")
            el("answerField").tap()
            el("answerField").typeText("patch only works on functions defined at module level, and now is imported so it can't be patched.")
            shot("34-question-retyped")
            check()
            wait(el("reference"))
            shot("35-submitted-grade-pending")
            wait(text("Not quite"))
            shot("36-wrong-explanation")
            relaunch()
            wait(el("continue"))
            shot("37-relaunched-on-feedback")
            el("continue").tap()
        case ("Your test does", false):
            type(answer)
            check()
            wait(text("That's it"))
            shot("40-retry-right")
            el("continue").tap()
        case ("In one sentence", true):
            type("The name the code")
            shot("41-draft-before-relaunch")
            relaunch()
            wait(el("answerField"))
            shot("42-relaunched-draft-carried")
            el("answerField").tap()
            el("answerField").typeText(" under test looks up when it runs.")
            check()
            el("continue").tap()
        case ("A test patches", true):
            shot("84-question-dont-get-it-before")
            el("dontGetIt").tap()
            wait(app.buttons["The question is unclear"], 10)
            shot("84a-question-reason-picker")
            app.buttons["The question is unclear"].tap()
            wait(text("Which function runs"))  // reworded in the question's place
            shot("85-question-reworded")
            type(answer)
            check()
            wait(text("That's it"))
            XCTAssertTrue(text("Which function runs").exists)  // the rewording stays once answered
            shot("43-right-idea-units")
            // Answered, and already called unclear: only the reason not yet tried is offered.
            el("dontGetIt").tap()
            wait(app.buttons["This is obvious to me"], 10)
            XCTAssertFalse(app.buttons["I don't know the answer"].exists)
            XCTAssertFalse(app.buttons["The question is unclear"].exists)
            app.buttons["This is obvious to me"].tap()
            wait(el("offeredCard"))  // a case he could get wrong, offered as a card
            XCTAssertFalse(el("dontGetIt").exists)  // every reason tried
            app.swipeUp()
            shot("86-graded-contrast-offered")
            el("continue").tap()
        case ("You hold a module", true):
            type(answer)
            check()
            wait(text("That's it"))
            el("continue").tap()
        case ("When is", true):
            type(answer)
            check()
            wait(text("didn't finish"))
            shot("50-needs-grade")
            XCTAssertTrue(el("continue").isEnabled)
            el("correctVerdict").tap()
            wait(text("You changed it"))
            shot("51-needs-grade-picked")
            el("continue").tap()
        case ("Why prefer", true):
            speak()
            check()
            wait(text("That's it"))
            el("continue").tap()
        case ("Which import style", _):
            shot("44-mc-options")
            app.buttons.matching(NSPredicate(format: "label == %@", answer)).firstMatch.tap()
            shot("45-mc-picked")
            check()
            wait(text("Your pick"))
            shot("46-mc-graded")
            el("continue").tap()
        default:
            type(answer)
            check()
            el("continue").tap()
        }
    }
}
