/// Tap outside a field hides the keyboard on every screen with one (#74), a review's
/// wrong answer, its Why and the next card read well with and without Reduce Motion (#79),
/// and "I don't get this" asks why and helps by the reason, with and without it (#77).
/// Runs after FlowTests (class names run in order), so each review test adds its own due
/// cards through fake_serve's /test/review-cards; run alone, it answers the seeded ones too.
import XCTest

final class PolishTests: XCTestCase {
  var app = XCUIApplication()
  let env = ProcessInfo.processInfo.environment
  var base: String { env["BASE_URL"] ?? "http://127.0.0.1:8791" }

  override func setUp() {
    continueAfterFailure = false
    app.launchArguments = ["-baseURL", base, "-reminder.on", "NO"]
    if let audio = env["CANNED_AUDIO"] { app.launchArguments += ["-cannedAudio", audio] }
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

  /// A question waiting for its answer: the box, or the options. Check answer shows only once
  /// there is something to check.
  var unanswered: XCUIElement {
    app.descendants(matching: .any).matching(
      NSPredicate(format: "identifier IN {'answerField', 'option'}")
    ).firstMatch
  }

  /// Tap Continue once the grade is in: until then it says Grading and takes no taps.
  func moveOn(file: StaticString = #filePath, line: UInt = #line) {
    let ready = NSPredicate(format: "label == 'Continue' AND enabled == true")
    XCTAssertEqual(
      XCTWaiter.wait(for: [expectation(for: ready, evaluatedWith: el("continue"))], timeout: 45),
      .completed, "Continue never came", file: file, line: line)
    el("continue").tap()
  }

  func text(_ s: String) -> XCUIElement {
    app.staticTexts.containing(NSPredicate(format: "label CONTAINS %@", s)).firstMatch
  }

  func wait(
    _ e: XCUIElement, _ t: TimeInterval = 30, file: StaticString = #filePath, line: UInt = #line
  ) {
    XCTAssertTrue(e.waitForExistence(timeout: t), "never appeared: \(e)", file: file, line: line)
  }

  func gone(_ e: XCUIElement, file: StaticString = #filePath, line: UInt = #line) {
    let missing = NSPredicate(format: "exists == false")
    XCTAssertEqual(
      XCTWaiter.wait(for: [expectation(for: missing, evaluatedWith: e)], timeout: 10),
      .completed, "never went: \(e)", file: file, line: line)
  }

  var keyboard: XCUIElement { app.keyboards.firstMatch }

  /// The keyboard's top, counting the Done bar that floats above it and takes taps
  /// (isHittable doesn't see it: it is in the keyboard's window).
  var keyboardEdge: CGFloat {
    ([keyboard.frame.minY]
      + app.toolbars.allElementsBoundByIndex
      .map(\.frame).filter { $0.height < 100 && $0.minY > 100 }.map(\.minY)).min()!
  }

  func keyboardUp(file: StaticString = #filePath, line: UInt = #line) {
    wait(keyboard, 10, file: file, line: line)
  }

  func focused(_ e: XCUIElement) -> Bool { (e.value(forKey: "hasKeyboardFocus") as? Bool) ?? false }

  /// A tap inside a field that already has the keyboard keeps it there.
  func retap(_ field: XCUIElement, file: StaticString = #filePath, line: UInt = #line) {
    field.coordinate(withNormalizedOffset: CGVector(dx: 0.2, dy: 0.5)).tap()
    Thread.sleep(forTimeInterval: 1)
    XCTAssertTrue(
      keyboard.exists, "a tap inside the focused field hid the keyboard", file: file, line: line)
    XCTAssertTrue(
      focused(field), "a tap inside the focused field dropped its focus", file: file, line: line)
  }

  /// Empty space: the left margin beside the cards, above where the keyboard sits.
  func tapEmptySpace() { app.coordinate(withNormalizedOffset: CGVector(dx: 0.02, dy: 0.3)).tap() }

  /// POST to one of fake_serve's /test/ switches; its JSON reply.
  @discardableResult
  func post(_ path: String, _ body: String = "{}") -> [String: Any] {
    var req = URLRequest(url: URL(string: "\(base)/test/\(path)")!)
    req.httpMethod = "POST"
    req.setValue("application/json", forHTTPHeaderField: "Content-Type")
    req.httpBody = Data(body.utf8)
    var out: [String: Any] = [:]
    let done = expectation(description: "POST /test/\(path)")
    URLSession.shared.dataTask(with: req) { data, _, _ in
      out = (try? JSONSerialization.jsonObject(with: data ?? Data())) as? [String: Any] ?? [:]
      done.fulfill()
    }.resume()
    wait(for: [done], timeout: 10)
    return out
  }

  /// Today → Review, answering any card that isn't one of the added ones until one is up.
  /// `seed` adds them; `until` is in their prompts.
  func openReview(seed: String = "review-cards", until: String = "Polish card") {
    post(seed)
    app.launch()
    if el("endSession").waitForExistence(timeout: 3) { el("endSession").tap() }  // left by a failed test
    wait(el("review"), 45)
    el("review").tap()
    let seeded = [
      ("A card has stability", "About 10 days"),
      (
        "Why should a test patch",
        "billing holds its own reference to now, so patching clock.now doesn't change the name billing looks up."
      ),
      // Left by tests before. Answered wrong, they would come back before the one wanted.
      ("Polish card", "billing.now, because billing holds its own reference to the function."),
    ]
    let deadline = Date().addingTimeInterval(300)  // each grade is waited for
    while Date() < deadline {
      if text("earlier answer").exists {
        XCTAssertFalse(el("correctVerdict").exists)
        moveOn()
        continue
      }
      guard unanswered.waitForExistence(timeout: 2) else { continue }
      if text(until).exists { return }
      answer(seeded.first { text($0.0).exists }?.1 ?? "no idea")
      el("checkAnswer").tap()
      moveOn()
    }
    XCTFail("no \(until) came up")
  }

  /// In place of any text a test before left unsent on this card.
  func answer(_ s: String) {
    el("answerField").tap()
    el("answerField").typeKey("a", modifierFlags: .command)
    el("answerField").typeText(s)
  }

  func endSession() {
    el("endSession").tap()
    wait(el("targetField"))
  }

  // MARK: - #74: tap outside hides the keyboard

  func testKeyboardToday() {
    app.launch()
    let field = el("targetField")
    wait(field)
    field.tap()
    keyboardUp()
    tapEmptySpace()
    gone(keyboard)
    field.tap()
    keyboardUp()
    text("type a topic").tap()  // text that isn't a control
    gone(keyboard)
    XCTAssertTrue(field.exists)
    field.tap()
    keyboardUp()
    XCTAssertTrue(focused(field), "the first tap on the field did not focus it")
    field.typeText("Rust lifetimes and borrowing")
    retap(field)
    // A button with the keyboard up acts on the first tap.
    el("streakPill").tap()
    wait(el("dayCard"), 8)
    app.navigationBars.buttons.firstMatch.tap()
    wait(field)
  }

  func testKeyboardLookup() {
    app.launch()
    if el("endSession").waitForExistence(timeout: 3) { el("endSession").tap() }
    wait(el("lookUpWord"))
    el("lookUpWord").tap()
    let word = el("lookupField")
    wait(word)
    keyboardUp()  // focused as it opens
    tapEmptySpace()
    gone(keyboard)
    word.tap()
    keyboardUp()
    word.typeText("felicity")
    el("lookUp").tap()  // one tap, keyboard up
    wait(el("meaning"))
    let def = el("definitionField")
    def.tap()
    keyboardUp()
    XCTAssertTrue(focused(def), "definition not focused after one tap")
    retap(def)
    word.tap()  // from one field straight to the other
    Thread.sleep(forTimeInterval: 1)
    XCTAssertTrue(keyboard.exists, "switching definition → word hid the keyboard")
    XCTAssertTrue(focused(word), "switching definition → word: word not focused")
    el("meaning").tap()  // the meaning's text, not a control
    gone(keyboard)
    XCTAssertTrue(el("makeCard").exists)
    el("lookupCancel").tap()
    gone(word)
  }

  func testKeyboardSession() {
    openReview()
    let field = el("answerField")
    field.tap()
    keyboardUp()
    tapEmptySpace()
    gone(keyboard)
    field.tap()
    keyboardUp()
    text("Polish card").tap()  // the prompt
    gone(keyboard)
    // The answer box's own padding, below the text: it focuses the box.
    field.coordinate(withNormalizedOffset: CGVector(dx: 0.6, dy: 1)).withOffset(
      CGVector(dx: 0, dy: 8)
    ).tap()
    keyboardUp()
    XCTAssertTrue(focused(field), "a tap on the answer box's padding didn't focus it")
    tapEmptySpace()
    gone(keyboard)
    answer("billing holds a reference")
    retap(field)
    // "What's still unclear?" after "I don't get this", tapped with the keyboard up.
    el("dontGetIt").tap()
    wait(app.buttons["The question is unclear"], 10)
    app.buttons["The question is unclear"].tap()
    let unclear = el("unclearField")
    wait(unclear)
    unclear.tap()
    keyboardUp()
    XCTAssertTrue(focused(unclear), "switching answer → unclear: unclear not focused")
    tapEmptySpace()
    gone(keyboard)
    unclear.tap()
    unclear.typeText("Why billing?")
    unclear.typeKey("m", modifierFlags: [.command, .shift])
    unclear.typeKey(.return, modifierFlags: .command)
    XCTAssertFalse(el("micStop").exists)  // the shortcut is the answer box's
    XCTAssertFalse(el("mic").exists)  // aside while the keyboard is up
    XCTAssertTrue(el("checkAnswer").exists)
    XCTAssertTrue(focused(unclear))
    retap(unclear)
    el("helped").tap()  // one tap with the keyboard up
    wait(el("helpedDone"))
    // Back up to the answer box: it takes the keyboard on one tap.
    app.swipeDown()
    field.tap()
    Thread.sleep(forTimeInterval: 1)
    XCTAssertTrue(keyboard.exists, "switching unclear → answer hid the keyboard")
    XCTAssertTrue(focused(field), "switching unclear → answer: answer not focused")
    // Drag-dismiss and Done still work on the answer box.
    app.buttons["Done"].firstMatch.tap()
    gone(keyboard)
    endSession()
  }

  func testKeyboardSettings() {
    app.launch()
    app.tabBars.buttons["Settings"].tap()
    let field = el("serverField")
    wait(field, 10)
    field.tap()
    keyboardUp()
    app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.45)).tap()  // the empty form below
    gone(keyboard)
    field.tap()
    keyboardUp()
    app.navigationBars["Settings"].tap()  // the title, not a control
    gone(keyboard)
    app.tabBars.buttons["Today"].tap()  // a tab with the keyboard up: one tap
    wait(el("targetField"))
  }

  func testKeyboardEditCard() {
    openReview()
    answer("no idea")
    el("checkAnswer").tap()
    wait(el("reference"))  // until then the reference can't be edited: that would show it
    el("more").tap()
    app.buttons["Edit card"].tap()
    let prompt = el("editPrompt")
    let reference = el("editAnswer")
    wait(prompt, 10)
    prompt.tap()
    keyboardUp()
    app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.56)).tap()  // the empty form below
    gone(keyboard)
    reference.tap()
    keyboardUp()
    prompt.tap()  // from one field straight to the other
    Thread.sleep(forTimeInterval: 1)
    XCTAssertTrue(
      keyboard.exists && focused(prompt), "switching fields in Edit card dropped the keyboard")
    app.navigationBars["Edit card"].staticTexts["Edit card"].tap()
    gone(keyboard)
    reference.tap()
    keyboardUp()
    app.buttons["Cancel"].tap()  // one tap with the keyboard up closes the sheet
    gone(prompt)
    endSession()
  }

  /// The reminder's cue. A reminder that's on asks for notifications, so the prompt is
  /// answered first.
  func testKeyboardReminder() {
    app.launchArguments = ["-baseURL", base, "-reminder.on", "YES"]
    app.launch()
    let allow = XCUIApplication(bundleIdentifier: "com.apple.springboard").buttons["Allow"]
    if allow.waitForExistence(timeout: 8) { allow.tap() }
    wait(el("streakPill"))
    el("streakPill").tap()
    if !el("dayCard").waitForExistence(timeout: 8) { el("streakPill").tap() }  // a tap while Today redrew
    wait(el("dayCard"), 8)
    let row = app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Reminder'")).firstMatch
    app.swipeUp()
    wait(row, 10)
    row.tap()
    let cue = el("cueField")
    wait(cue, 10)
    cue.tap()
    keyboardUp()
    app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.6)).tap()  // the empty form below
    gone(keyboard)
    cue.coordinate(withNormalizedOffset: CGVector(dx: 0.98, dy: 0.5)).tap()  // the end of the text
    let old = (cue.value as? String) ?? ""
    let placeholder = cue.placeholderValue ?? ""
    cue.typeText(
      String(repeating: XCUIKeyboardKey.delete.rawValue, count: old == placeholder ? 0 : old.count))
    cue.typeText("After dinner")
    retap(cue)
    app.navigationBars["Reminder"].staticTexts["Reminder"].tap()
    gone(keyboard)
    XCTAssertEqual(cue.value as? String, "After dinner")
  }

  // MARK: - #134: one card at a time

  /// Tap the pushed ping's banner; the server sends none until the app has saved its URL.
  func tapPing() -> String {
    let springboard = XCUIApplication(bundleIdentifier: "com.apple.springboard")
    for _ in 0..<10 {
      if let prompt = post("ping")["prompt"] as? String {
        let banner = springboard.descendants(matching: .any).matching(
          NSPredicate(format: "label CONTAINS %@", String(prompt.prefix(15)))
        ).firstMatch
        if banner.waitForExistence(timeout: 8) {
          if banner.isHittable { shot("p03-ping") }
          banner.tap()
          return prompt
        }
      }
      Thread.sleep(forTimeInterval: 2)
    }
    XCTFail("no ping came")
    return ""
  }

  /// Open the app and its Reminder screen, and return the one-card switch, still off.
  func openReminder() -> XCUIElement {
    app.launch()
    // Saved for the launches a ping makes, which get no arguments. The space is trimmed: an
    // address other than the argument's would flip back to it later and reset every screen.
    app.tabBars.buttons["Settings"].tap()
    let server = el("serverField")
    wait(server)
    server.coordinate(withNormalizedOffset: CGVector(dx: 0.98, dy: 0.5)).tap()
    server.typeText(" \n")
    app.tabBars.buttons["Today"].tap()
    wait(el("streakPill"))
    el("streakPill").tap()
    if !el("dayCard").waitForExistence(timeout: 8) { el("streakPill").tap() }
    let row = app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Reminder'")).firstMatch
    app.swipeUp()
    wait(row, 10)
    row.tap()
    let toggle = app.switches["oneCardToggle"].firstMatch
    wait(toggle, 10)
    if toggle.value as? String == "1" { flip(toggle) }  // left on by the test before
    return toggle
  }

  func flip(_ toggle: XCUIElement) {
    let inner = toggle.switches.firstMatch
    (inner.exists ? inner : toggle).tap()
    let allow = XCUIApplication(bundleIdentifier: "com.apple.springboard").buttons["Allow"]
    if allow.waitForExistence(timeout: 8) { allow.tap() }
  }

  /// Turn it on, tap a ping with the app closed, answer that one card, take one more, and
  /// tap another ping over a half-typed answer, which stays.
  func testOneCardPing() {
    let toggle = openReminder()
    XCTAssertEqual(toggle.value as? String, "0")
    shot("p01-one-card-off")
    flip(toggle)
    wait(el("oneCardPerDay"))
    XCTAssertEqual(toggle.value as? String, "1")
    shot("p02-one-card-on")

    post("review-cards")
    app.terminate()
    let asked = tapPing()
    wait(unanswered)
    XCTAssertTrue(text(asked).exists, "another card than the ping's")
    shot("p04-one-card")
    answer("no idea")
    el("checkAnswer").tap()
    wait(text("Incorrect"))
    moveOn()
    wait(el("oneMore"))
    XCTAssertTrue(text("That was your one card.").exists)
    shot("p05-done")
    el("oneMore").tap()
    wait(unanswered)
    XCTAssertFalse(text(asked).exists)
    answer("half an answer")
    let open = app.staticTexts.containing(NSPredicate(format: "label CONTAINS 'card'")).firstMatch
      .label

    XCUIDevice.shared.press(.home)
    _ = tapPing()
    wait(el("answerField"))
    XCTAssertEqual(el("answerField").value as? String, "half an answer")
    XCTAssertTrue(text(String(open.prefix(40))).exists)
    XCTAssertTrue(text("still open, so it comes before").exists)
    shot("p06-draft-kept")
    endSession()
  }

  /// Turned on while the server has no cards to give: the screen says so until they come.
  /// Then a ping tapped with a sheet open, on Streak and on Today, still opens its card.
  func testOneCardPingOverASheet() {
    let toggle = openReminder()
    post("upcoming-down")
    flip(toggle)
    wait(text("Waiting for the server to send your cards."), 10)
    shot("p07-waiting")
    post("upcoming-down")
    XCUIDevice.shared.press(.home)
    app.activate()
    wait(text("Each notification asks one card"))

    app.navigationBars.buttons.firstMatch.tap()
    for (button, sheet, name) in [
      ("addPause", app.navigationBars["Pause"], "streak"),
      ("lookUpWord", el("lookupField"), "today"),
    ] {
      post("review-cards")
      for _ in 0..<4 where !(el(button).exists && el(button).isHittable) { app.swipeUp() }
      el(button).tap()
      wait(sheet, 10)
      shot("p08-sheet-\(name)")
      XCUIDevice.shared.press(.home)
      let asked = tapPing()
      wait(unanswered, 20)
      XCTAssertTrue(el("answerField").isHittable, "the card is under the sheet")
      XCTAssertTrue(text(asked).exists, "another card than the ping's")
      XCTAssertFalse(sheet.exists)
      shot("p09-card-\(name)")
      el("endSession").tap()
      if name == "streak" {
        wait(el("addPause"))
        app.navigationBars.buttons.firstMatch.tap()  // back to Today
      }
    }
  }

  // MARK: - #79: the review flow, with and without motion

  /// `measure` read as fast as XCUITest allows while `act` runs and for `seconds` after.
  /// A spring shows up as values between the first and the last; Reduce Motion as none.
  func trace(
    _ seconds: TimeInterval, _ measure: () -> CGFloat?, until done: () -> Bool = { true },
    _ act: () -> Void
  ) -> [CGFloat] {
    var out: [CGFloat] = []
    if let v = measure() { out.append(v) }
    act()
    var end = Date().addingTimeInterval(seconds)
    var finished = false
    while Date() < end {
      if let v = measure() { out.append(v) }
      if !finished, done() {
        finished = true
        end = Date().addingTimeInterval(seconds)
      } else if !finished {
        end = Date().addingTimeInterval(seconds)
      }
    }
    return out
  }

  /// Values that sit clearly between where it started and where it settled.
  func between(_ v: [CGFloat]) -> [CGFloat] {
    guard let first = v.first, let last = v.last else { return [] }
    return v.filter { abs($0 - first) > 1 && abs($0 - last) > 1 }
  }

  func check(
    _ what: String, _ v: [CGFloat], reduce: Bool, file: StaticString = #filePath, line: UInt = #line
  ) {
    XCTAssertGreaterThan(v.count, 3, "\(what): too few samples \(v)", file: file, line: line)
    XCTAssertGreaterThan(
      abs((v.first ?? 0) - (v.last ?? 0)), 5, "\(what) didn't move: \(v)", file: file, line: line)
    if reduce {
      XCTAssertEqual(
        between(v), [], "\(what) passed through in-between positions under Reduce Motion: \(v)",
        file: file, line: line)
    } else {
      XCTAssertFalse(
        between(v).isEmpty, "\(what) jumped instead of moving: \(v)", file: file, line: line)
    }
  }

  /// Start a review, focus the answer box, tap outside to dismiss, answer wrong, read the
  /// Why panel, continue to the next card. Along the way, the grade's arrival, the Why
  /// opening and the card change are traced: they move under motion and snap or fade, never
  /// slide, under Reduce Motion.
  func reviewFlow(_ tag: String, reduce: Bool) {
    if reduce { app.launchArguments += ["-reduceMotion", "YES"] }
    openReview()
    let prompt = app.staticTexts.containing(NSPredicate(format: "label BEGINSWITH 'Polish card'"))
      .firstMatch.label
    let field = el("answerField")
    let startX = field.frame.minX
    shot("\(tag)01-review-card")
    field.tap()
    keyboardUp()
    shot("\(tag)02-answer-focused")
    tapEmptySpace()
    gone(keyboard)
    shot("\(tag)03-tapped-outside")
    answer("no idea at all")
    el("checkAnswer").tap()
    wait(text("Checking your answer"))
    XCTAssertFalse(el("reference").exists)  // a follow-up may ask about what it says
    shot("\(tag)04-checking")
    // The grade arrives: the reference shows, its idea unit opens under the answer and pushes everything below
    // down. Track the tutor button because its frame follows the animation.
    let grade = el("askTutor")
    let before = grade.frame.minY
    var latest = before
    let graded = trace(
      0.8,
      {
        latest = grade.frame.minY
        return latest
      }, until: { abs(latest - before) > 1 }
    ) {}
    XCTAssertTrue(text("Incorrect").exists)
    check("Tutor button as the grade arrived", graded, reduce: reduce)
    shot("\(tag)05-wrong")
    // The Why: long, so held short with Show more, and never under the bottom buttons.
    let more = el("explanation.more")
    wait(more)
    XCTAssertEqual(more.label, "Show more")
    check(
      "Tutor button as the Why opened", trace(0.8, { grade.frame.minY }) { more.tap() },
      reduce: reduce
    )
    XCTAssertEqual(more.label, "Show less")
    XCTAssertTrue(text("Step 6").exists)
    app.swipeUp()
    let why = el("explanation")
    let cont = el("continue")
    XCTAssertTrue(more.isHittable)
    XCTAssertLessThanOrEqual(
      why.frame.maxY, el("dontGetIt").frame.minY, "the Why runs under the bottom buttons")
    XCTAssertLessThanOrEqual(why.frame.maxY, cont.frame.minY)
    shot("\(tag)06-why-expanded")
    // The card change: the next card's answer box slides in from the right, or under
    // Reduce Motion fades in where it ends up.
    let next = trace(1.0, { field.exists ? field.frame.minX : nil }, until: { field.exists }) {
      cont.tap()
    }
    XCTAssertFalse(text(prompt).exists, "still on the same card")
    // Under load the samples can miss the slide itself and catch only the spring's last
    // overshoot (a point either side), so anything off by more than half a point counts.
    let moved = next.filter { abs($0 - startX) > 0.5 }
    if reduce {
      XCTAssertEqual(moved, [], "the next card slid in under Reduce Motion: \(next)")
    } else {
      XCTAssertFalse(moved.isEmpty, "the next card didn't slide in: \(next)")
    }
    shot("\(tag)07-next-card")
    // Answered wrong too, then left: the card going keeps its own state. It must never
    // show the next card's "Checking your answer" or "Waiting" on its way out.
    answer("no idea")
    el("checkAnswer").tap()
    // The verdict, tutor button and footnote should each appear only once.
    let verdicts = app.staticTexts.matching(
      NSPredicate(format: "label IN %@", ["Checking your answer", "Incorrect", "Correct"]))
    let tutors = app.buttons.matching(identifier: "askTutor")
    let footnotes = app.staticTexts.matching(identifier: "footnote")
    var doubled: [String] = []
    let settle = Date().addingTimeInterval(30)
    var settledAt: Date?
    while Date() < settle, settledAt.map({ Date().timeIntervalSince($0) < 1 }) ?? true {
      if verdicts.count > 1 { doubled.append("verdict") }
      if tutors.count > 1 || footnotes.count > 1 { doubled.append("tutor button or footnote") }
      if settledAt == nil, text("Incorrect").exists { settledAt = Date() }
    }
    XCTAssertNotNil(settledAt, "the grade never arrived")
    XCTAssertEqual(doubled, [], "a status line showed two strings at once")
    XCTAssertEqual(tutors.firstMatch.label, "Ask tutor")
    XCTAssertTrue(tutors.firstMatch.isEnabled)
    let leftover = app.staticTexts.matching(
      NSPredicate(format: "label == 'Checking your answer' OR label == 'Waiting'"))
    XCTAssertEqual(leftover.count, 0)
    var seen = 0
    _ = trace(
      1.0,
      {
        seen = max(seen, leftover.count)
        return 0
      }
    ) { el("continue").tap() }
    XCTAssertEqual(seen, 0, "the leaving card showed the next card's state")
    endSession()
  }

  // MARK: - #149: the follow-up question on a near miss

  /// Answer the follow-up card with one of its two ideas, which brings the question.
  func openFollowUp() {
    openReview(seed: "follow-up-card", until: "Follow-up card")
    answer("billing has its own name for it")
    Thread.sleep(forTimeInterval: 1.2)  // the scroll waits for the keyboard
    el("checkAnswer").tap()
    wait(el("followUpQuestion"))
    XCTAssertTrue(text("which name should the test patch").exists)
    XCTAssertTrue(text("billing has its own name for it").exists)
    XCTAssertFalse(el("reference").exists)
    for verdict in ["Correct", "Incorrect"] {
      XCTAssertFalse(app.staticTexts[verdict].exists)
    }
    XCTAssertTrue(el("continue").isEnabled)
    XCTAssertFalse(el("sendReply").exists)  // nothing typed yet
    XCTAssertTrue(el("mic").exists)
    el("more").tap()
    wait(app.buttons["Edit card"])
    XCTAssertFalse(app.buttons["Edit card"].isEnabled)  // it would show the reference
    app.coordinate(withNormalizedOffset: CGVector(dx: 0.02, dy: 0.5)).tap()
    gone(app.buttons["Edit card"])
  }

  /// The question and his reply beside the first answer, with the reference.
  func settled(_ verdict: String, reply: String) {
    wait(app.staticTexts[verdict])
    XCTAssertTrue(text("billing has its own name for it").exists)
    XCTAssertTrue(text("which name should the test patch").exists)
    XCTAssertTrue(app.staticTexts[reply].exists)
    wait(el("reference"))
    if verdict == "Correct" {
      XCTAssertFalse(el("reason").exists)
    } else {
      XCTAssertEqual(el("reason").label, "The test has to replace the name billing looks up.")
    }
  }

  func testFollowUpTyped() {
    openFollowUp()
    shot("q01-follow-up")
    let field = el("followUpField")
    field.tap()
    keyboardUp()
    field.typeText("clock.now")
    Thread.sleep(forTimeInterval: 1.2)  // the scroll waits for the keyboard
    XCTAssertTrue(el("sendReply").isHittable)
    XCTAssertLessThanOrEqual(el("sendReply").frame.maxY, el("continue").frame.minY)
    XCTAssertLessThanOrEqual(el("continue").frame.maxY, keyboard.frame.minY)
    shot("q02-follow-up-typed")
    el("sendReply").tap()
    wait(text("Checking your follow-up"))
    XCTAssertFalse(el("reference").exists)
    XCTAssertTrue(app.staticTexts["clock.now"].exists)
    XCTAssertFalse(el("continue").isEnabled)
    XCTAssertEqual(el("continue").label, "Grading")
    XCTAssertFalse(text("see this one again").exists)  // not settled yet
    shot("q03-follow-up-checking")
    settled("Incorrect", reply: "clock.now")
    XCTAssertFalse(text("Also worth knowing").exists)
    shot("q04-wrong-follow-up")
    moveOn()
    gone(el("reference"))
    endSession()
  }

  /// Spoken in two taps, and right: Correct. A wrong answer beside it: Incorrect, with no
  /// question.
  func testFollowUpSpoken() {
    openFollowUp()
    if keyboard.exists { tapEmptySpace() }
    wait(el("mic"))
    shot("m10-follow-up-ready")
    XCTAssertLessThanOrEqual(el("continue").frame.maxY + 16, el("mic").frame.minY)
    let place = el("mic").frame
    el("mic").tap()
    wait(el("micStop"))
    XCTAssertEqual(el("micStop").frame, place)
    shot("m11-follow-up-recording")
    el("micStop").tap()
    wait(el("transcribing"))
    shot("m12-follow-up-writing-it-out")
    settled("Correct", reply: "billing.now")
    XCTAssertTrue(text("Also worth knowing: a from-import").exists)
    shot("q05-correct")
    moveOn()
    gone(el("reference"))
    endSession()
    openReview(seed: "follow-up-card", until: "Follow-up card")
    answer("no idea")
    el("checkAnswer").tap()
    wait(app.staticTexts["Incorrect"])
    XCTAssertFalse(el("followUpQuestion").exists)
    XCTAssertEqual(el("reason").label, "Misses that the module holds its own name.")
    shot("q06-incorrect")
    moveOn()
    endSession()
  }

  func testFollowUpSkipped() {
    openFollowUp()
    el("skipFollowUp").tap()
    settled("Incorrect", reply: "Skipped")
    shot("q07-skipped")
    // Not asked again after a relaunch.
    app.terminate()
    app.launch()
    settled("Incorrect", reply: "Skipped")
    XCTAssertFalse(el("followUpQuestion").exists)
    moveOn()
    gone(el("reference"))
    endSession()
  }

  /// Continue with the question open, then with the reply being checked, once that took too long.
  func testFollowUpContinue() {
    app.launchArguments += ["-gradeLimit", "1"]
    openFollowUp()
    moveOn()
    gone(el("followUpQuestion"))
    endSession()
    openFollowUp()
    el("followUpField").tap()
    el("followUpField").typeText("billing.now")
    el("sendReply").tap()
    wait(text("Checking your follow-up"))
    moveOn()
    gone(text("Checking your follow-up"))
    endSession()
  }

  // MARK: - #77: "I don't get this" asks why

  /// fake_serve's reason cards answer this well enough to pass.
  let reasonAnswer = "billing.now, the name billing looks up; clock's attribute now"

  /// Answer a card, tap "I don't get this", pick "The question is unclear", read the
  /// rewording in the question's place, continue; answer the next card, pick "This is obvious
  /// to me" and add the contrast card; on a book card see the book's title. Opening the
  /// contrast card's answer moves what's below it under motion and snaps under Reduce Motion.
  func reasonFlow(_ tag: String, reduce: Bool) {
    if reduce { app.launchArguments += ["-reduceMotion", "YES"] }
    openReview(seed: "reason-cards", until: "Reason")
    var reworded = false
    var contrast = false
    var book = false
    let deadline = Date().addingTimeInterval(240)
    while !(reworded && contrast && book), Date() < deadline {
      if text("earlier answer").exists {
        XCTAssertFalse(el("correctVerdict").exists)
        moveOn()
        continue
      }
      guard unanswered.waitForExistence(timeout: 2) else {
        if el("continue").exists { moveOn() }
        continue
      }
      if text("Reason book card").exists, !book {
        XCTAssertEqual(el("bookTitle").label, "Pride and Prejudice · In your own words")
        shot("\(tag)06-book-title")
        book = true
        dontKnowBeforeAnswering(tag)
        continue
      } else if text("Reason card").exists, !reworded {
        unclearAfterAnswering(tag)
        reworded = true
        continue
      } else if text("Reason card").exists, !contrast {
        obviousAfterAnswering(tag, reduce: reduce)
        contrast = true
        continue
      } else {
        if !text("Reason book card").exists {
          XCTAssertFalse(el("bookTitle").exists, "a card from no book shows a book title")
        }
        answer("no idea")
      }
      el("checkAnswer").tap()
      moveOn()
    }
    XCTAssertTrue(
      reworded && contrast && book, "reworded \(reworded), contrast \(contrast), book \(book)")
    // What the server kept: each reason logged, the card flagged unclear, the contrast card added.
    let log = post("reasons")
    let modes = log["modes"] as? [String] ?? []
    XCTAssertTrue(modes.contains("unclear") && modes.contains("obvious"), "\(modes)")
    XCTAssertFalse((log["unclear"] as? [String] ?? []).isEmpty, "\(log)")
    XCTAssertFalse((log["added"] as? [String] ?? []).isEmpty, "\(log)")
    endSession()
  }

  func unclearAfterAnswering(_ tag: String) {
    answer(reasonAnswer)
    el("checkAnswer").tap()
    wait(text("Correct"))
    shot("\(tag)01-answered")
    el("dontGetIt").tap()
    let unclear = app.buttons["The question is unclear"]
    wait(unclear, 10)
    XCTAssertFalse(app.buttons["I don't know the answer"].exists)  // its answer is on screen
    XCTAssertTrue(app.buttons["This is obvious to me"].exists)
    shot("\(tag)02-reason-picker")
    unclear.tap()
    wait(text("Put plainly"))  // the rewording, in the question's place
    XCTAssertTrue(el("rewordedLabel").exists)  // marked as reworded
    XCTAssertFalse(el("splitNote").exists)
    XCTAssertTrue(el("dontGetIt").exists)  // the reason not tried yet is still on offer
    shot("\(tag)03-reworded")
    XCTAssertGreaterThanOrEqual(el("originalWording").frame.height.rounded(), 44)
    el("originalWording").tap()
    wait(text("Reason card"))
    XCTAssertFalse(text("Put plainly").exists)
    el("originalWording").tap()
    wait(text("Put plainly"))
    moveOn()
  }

  func obviousAfterAnswering(_ tag: String, reduce: Bool) {
    answer(reasonAnswer)
    el("checkAnswer").tap()
    wait(text("Correct"))
    el("dontGetIt").tap()
    let obvious = app.buttons["This is obvious to me"]
    wait(obvious, 10)
    obvious.tap()
    wait(el("offeredCard"))
    XCTAssertFalse(el("offeredAnswerText").exists)
    shot("\(tag)04-contrast-offered")
    let add = el("addCard")
    let opened = trace(0.8, { add.frame.minY }) { el("offeredAnswer").tap() }
    if reduce {
      check("Add to reviews as the answer opened", opened, reduce: true)
    } else {
      // A snap gives exactly two values; any other means it moved, even if the samples
      // only caught the spring settling within a point of where it ends.
      XCTAssertTrue(
        opened.contains { abs($0 - opened[0]) > 0.01 && abs($0 - opened.last!) > 0.01 },
        "Add to reviews jumped instead of moving: \(opened)")
    }
    XCTAssertTrue(el("offeredAnswerText").exists)
    XCTAssertGreaterThanOrEqual(add.frame.height.rounded(), 44)
    add.tap()
    wait(el("cardAdded"))
    XCTAssertFalse(el("addCard").exists)
    shot("\(tag)05-contrast-added")
    moveOn()
  }

  /// Asking the tutor after a miss keeps the original outcome and the background card.
  func dontKnowBeforeAnswering(_ tag: String) {
    el("dontGetIt").tap()
    let dontKnow = app.buttons["I don't know the answer"]
    wait(dontKnow, 10)
    XCTAssertFalse(app.buttons["This is obvious to me"].exists)  // offered once answered
    dontKnow.tap()
    wait(text("Incorrect"))
    XCTAssertTrue(el("reference").exists)
    wait(el("offeredCard"))
    shot("\(tag)07-dont-know-miss")
    XCTAssertFalse(el("correctVerdict").exists)
    el("askTutor").tap()
    wait(el("unclearField"))
    el("unclearField").typeText("What did I miss?")
    el("askUnclear").tap()
    wait(text("never reads"))
    XCTAssertTrue(text("Incorrect").exists)
    XCTAssertTrue(el("offeredCard").exists)
    shot("\(tag)08-dont-know-tutor")
    moveOn()
  }

  /// A 60-word question: with the keyboard up, the answer box and Check answer sit above it,
  /// before and after "The question is unclear" rewords it, and Check answer acts from
  /// there. The scroll that brings them up passes through no in-between position under
  /// Reduce Motion.
  func longQuestion(_ tag: String, reduce: Bool) {
    if reduce { app.launchArguments += ["-reduceMotion", "YES"] }
    openReview(seed: "long-card", until: "Reason long card")
    let field = el("answerField")
    let checkButton = el("checkAnswer")
    answer("b")  // Check answer shows once there's something to check
    Thread.sleep(forTimeInterval: 1.2)  // typing a shortcut hides the keyboard for a moment
    app.buttons["Done"].firstMatch.tap()
    gone(keyboard)
    app.swipeDown()
    Thread.sleep(forTimeInterval: 1)
    func above(_ what: String, file: StaticString = #filePath, line: UInt = #line) {
      keyboardUp(file: file, line: line)
      Thread.sleep(forTimeInterval: 1.2)  // the scroll waits for the keyboard
      let top = keyboardEdge
      XCTAssertTrue(
        checkButton.isHittable, "\(what): Check answer not hittable", file: file, line: line)
      XCTAssertLessThanOrEqual(
        checkButton.frame.maxY, top, "\(what): Check answer under the keyboard",
        file: file, line: line)
      XCTAssertLessThanOrEqual(
        field.frame.maxY, top, "\(what): answer box under the keyboard",
        file: file, line: line)
    }
    let start = checkButton.frame.minY
    var latest = start
    let moved = trace(
      2.0,
      {
        latest = checkButton.frame.minY
        return latest
      },
      until: { abs(latest - start) > 1 }
    ) { field.tap() }
    if reduce {
      check("Check answer as the keyboard came up", moved, reduce: true)
    } else {  // the 0.3 s spring is quicker than XCUITest can sample: it must at least move
      XCTAssertGreaterThan(
        abs((moved.first ?? 0) - (moved.last ?? 0)), 5, "Check answer didn't move: \(moved)")
    }
    above("the 60-word question")
    shot("\(tag)01-long-question-keyboard")
    tapEmptySpace()
    gone(keyboard)
    app.swipeDown()
    el("dontGetIt").tap()
    wait(app.buttons["The question is unclear"], 10)
    app.buttons["The question is unclear"].tap()
    wait(text("Put plainly"))
    app.swipeDown()
    field.tap()
    above("the reworded question")
    shot("\(tag)02-reworded-keyboard")
    // A long answer grows the box line by line: Check answer keeps clear of the Done bar.
    field.typeText(
      "billing.now, the name billing looks up, because billing ran from clock import now at"
        + " import and holds its own reference to the function, so a patch on clock.now"
        + " rebinds a different name and never reaches the charge code")
    above("a 35-word answer")
    shot("\(tag)03-long-answer-keyboard")
    checkButton.tap()  // straight from the keyboard
    wait(el("continue"))
    endSession()
  }

  /// A card that asks two things (live card 25): every rewording asks two things too, so the
  /// best one shows with a plain note that the card is flagged to be split. There is no Try
  /// again that can't succeed, and the other reasons stay on offer.
  func testTwoPartCard() {
    openReview(seed: "two-part-card", until: "Reason two-part card")
    el("dontGetIt").tap()
    wait(app.buttons["The question is unclear"], 10)
    app.buttons["The question is unclear"].tap()
    wait(el("splitNote"))
    XCTAssertTrue(el("splitNote").label.contains("asks two things"))
    XCTAssertTrue(el("rewordedLabel").exists)
    XCTAssertTrue(text("Put plainly").exists)
    XCTAssertFalse(el("tryAgain").exists)
    XCTAssertTrue(el("dontGetIt").exists)
    shot("t01-two-part-card")
    let log = post("reasons")
    XCTAssertFalse((log["two_part"] as? [String] ?? []).isEmpty, "\(log)")
    endSession()
  }

  /// The server took the question back while it sat on screen (#171): one tap still checks the
  /// answer, with nothing said about it.
  func testAnOldQuestionIsChecked() {
    openReview()
    answer("billing holds its own reference to the function")
    shot("o01-old-question")
    post("idle-sessions")
    el("checkAnswer").tap()
    wait(app.staticTexts["Correct"])
    XCTAssertFalse(el("draftNotice").exists)
    XCTAssertTrue(text("billing holds its own reference to the function").exists)
    shot("o02-checked")
    endSession()
  }

  // MARK: - #175: the mic is the main button, and stopping it sends

  /// What fake_serve hears for a Polish card and for the long one.
  let heard = "billing.now, because billing holds its own reference."
  let heardLong = "billing.now, the name billing looks up."

  /// Speak an answer in two taps. The button keeps its place from the first tap to the words
  /// being sent; the result shows what was heard. Returns the button's frame.
  @discardableResult
  func speakAnAnswer(_ tag: String, seed: String, until: String, heard: String)
    -> CGRect
  {
    openReview(seed: seed, until: until)
    wait(el("mic"))
    if el("clearAnswer").exists { el("clearAnswer").tap() }  // left unsent by a test before
    let place = el("mic").frame
    let screen = app.windows.firstMatch.frame
    XCTAssertGreaterThanOrEqual(place.height, 64)
    XCTAssertGreaterThanOrEqual(place.width, screen.width - 40)
    XCTAssertLessThanOrEqual(place.maxY, screen.maxY)
    XCTAssertEqual(el("mic").label, "Speak your answer")
    XCTAssertFalse(el("checkAnswer").exists)  // nothing to check yet
    shot("\(tag)1-ready")
    el("mic").tap()
    wait(el("micStop"))
    XCTAssertEqual(el("micStop").frame, place)
    XCTAssertEqual(el("micStop").label, "Stop and send")
    XCTAssertEqual(el("micStop").value as? String, "Recording")
    let cancel = el("micCancel").frame
    XCTAssertLessThanOrEqual(cancel.maxY + 20, place.minY, "Cancel is too close")
    XCTAssertGreaterThanOrEqual(cancel.height.rounded(), 44)
    XCTAssertLessThan(cancel.width, place.width / 2)
    shot("\(tag)2-recording")
    el("micStop").tap()
    wait(el("transcribing"))
    XCTAssertEqual(el("transcribing").frame, place)
    XCTAssertEqual(el("transcribing").label, "Writing it out")
    XCTAssertEqual(el("micCancel").frame, cancel)
    shot("\(tag)3-writing-it-out")
    wait(app.staticTexts["Correct"])
    XCTAssertTrue(app.staticTexts[heard].exists, "the result doesn't show what was heard")
    shot("\(tag)4-result")
    endSession()
    return place
  }

  /// The same place whatever the question's length.
  func testSpeakAnswer() {
    let short = speakAnAnswer("m-short-", seed: "review-cards", until: "Polish card", heard: heard)
    let long = speakAnAnswer(
      "m-long-", seed: "long-card", until: "Reason long card", heard: heardLong)
    XCTAssertEqual(short, long)
  }

  func testSpeakAnswerLargestTextReduceMotion() {
    app.launchArguments += [
      "-UIPreferredContentSizeCategoryName", "UICTContentSizeCategoryAccessibilityXXXL",
      "-reduceMotion", "YES",
    ]
    speakAnAnswer(
      "m-largest-", seed: "long-card", until: "Reason long card", heard: heardLong)
  }

  /// Cancel sends nothing and keeps typed text. The shortcut starts and sends from the keyboard.
  func testCancelRecording() {
    openReview()
    answer("It is ")
    Thread.sleep(forTimeInterval: 1.2)  // the scroll waits for the keyboard
    shot("m20-typing")
    XCTAssertTrue(el("checkAnswer").isHittable)
    XCTAssertLessThanOrEqual(
      el("checkAnswer").frame.maxY, keyboardEdge, "Check answer under the keyboard")
    XCTAssertGreaterThanOrEqual(el("checkAnswer").frame.height.rounded(), 50)  // not cut off
    XCTAssertFalse(el("mic").exists, el("mic").debugDescription)
    tapEmptySpace()
    gone(keyboard)
    wait(el("mic"))
    shot("m21-typed")
    el("mic").tap()
    wait(el("micCancel"))
    let cancel = el("micCancel").frame
    tap(cancel)
    tap(cancel)
    wait(el("mic"))
    XCTAssertFalse(el("micCancel").exists)
    XCTAssertTrue(el("micCanceled").frame.contains(CGPoint(x: cancel.midX, y: cancel.midY)))
    Thread.sleep(forTimeInterval: 4)  // longer than the words take
    XCTAssertEqual(el("answerField").value as? String, "It is ")
    XCTAssertTrue(el("checkAnswer").isEnabled)
    XCTAssertTrue(el("dontGetIt").isHittable)
    shot("m22-canceled")
    el("answerField").tap()
    keyboardUp()
    el("answerField").typeKey("m", modifierFlags: [.command, .shift])
    wait(el("micStop"))
    gone(keyboard)
    app.typeKey("m", modifierFlags: [.command, .shift])
    wait(app.staticTexts["Correct"])
    XCTAssertTrue(app.staticTexts["It is \(heard)"].exists)
    endSession()
  }

  /// A tap on a place, whatever is there by now.
  func tap(_ place: CGRect) {
    app.coordinate(withNormalizedOffset: .zero)
      .withOffset(CGVector(dx: place.midX, dy: place.midY)).tap()
  }

  /// On a follow-up, Continue is off from the first tap on the mic until the reply is checked.
  /// Cancel works while the words are written out too, and a second tap on it does nothing.
  func testFollowUpRecordingKeepsContinueOff() {
    openFollowUp()
    if keyboard.exists { tapEmptySpace() }
    wait(el("mic"))
    let button = el("continue")
    let place = button.frame
    for written in [false, true] {
      el("mic").tap()
      wait(el("micStop"))
      if written {
        el("micStop").tap()
        wait(el("transcribing"))
      }
      XCTAssertFalse(button.isEnabled)
      XCTAssertEqual(button.frame, place)
      let cancel = el("micCancel").frame
      XCTAssertFalse(cancel.intersects(place), "Cancel is where Continue is")
      if written { shot("m13-follow-up-cancel") }
      tap(place)  // nothing
      tap(cancel)
      tap(cancel)
      wait(el("micCanceled"))
      XCTAssertTrue(button.isEnabled)
      XCTAssertEqual(button.frame, place)
      Thread.sleep(forTimeInterval: 4)  // longer than the words take
      XCTAssertTrue(el("followUpQuestion").exists, "moved on, or sent the reply")
      XCTAssertFalse(el("sendReply").exists)
    }
    shot("m14-follow-up-canceled")
    endSession()
  }

  /// He leaves the app while he speaks. The recording stops, its words wait in the box, and a
  /// line says why they weren't sent.
  func testARecordingCutShort() {
    openReview()
    if el("clearAnswer").exists { el("clearAnswer").tap() }
    el("mic").tap()
    wait(el("micStop"))
    XCUIDevice.shared.press(.home)
    Thread.sleep(forTimeInterval: 2)
    app.activate()
    wait(el("micNote"))
    XCTAssertEqual(el("micNote").label, "Your recording was cut short, so it wasn't sent.")
    XCTAssertEqual(el("answerField").value as? String, heard)
    XCTAssertTrue(el("mic").exists)
    shot("m30-cut-short")
    Thread.sleep(forTimeInterval: 2)
    XCTAssertFalse(el("continue").exists, "it was sent")
    el("checkAnswer").tap()
    wait(app.staticTexts["Correct"])
    XCTAssertTrue(app.staticTexts[heard].exists)
    endSession()
  }

  /// The words couldn't be written out: Try again sends the same recording, one tap.
  func testTryAgainAfterAFailedWriteOut() {
    openReview()
    if el("clearAnswer").exists { el("clearAnswer").tap() }
    let place = el("mic").frame
    post("fail-transcription")
    el("mic").tap()
    wait(el("micStop"))
    el("micStop").tap()
    wait(el("micRetry"))
    XCTAssertTrue(text("Couldn't write that out. Try again, or type it.").exists)
    XCTAssertEqual(el("mic").frame, place)
    XCTAssertGreaterThanOrEqual(el("micRetry").frame.height.rounded(), 44)
    XCTAssertTrue(el("answerField").isEnabled)
    shot("m31-not-written-out")
    el("micRetry").tap()
    wait(el("transcribing"))
    XCTAssertTrue(el("micCancel").exists)
    wait(app.staticTexts["Correct"])
    XCTAssertTrue(app.staticTexts[heard].exists)
    endSession()
  }

  // MARK: - #176: Continue waits for the grade, and a tap on it shows at once

  /// The next card is there before the second tap of a double tap, which lands on its mic.
  func testADoubleTapOnContinueStartsNoRecording() {
    openReview()
    post("slow-next", #"{"seconds": 0.2}"#)
    answer("no idea")
    el("checkAnswer").tap()
    wait(app.staticTexts["Incorrect"])
    let asked = el("prompt").label
    let place = el("continue").frame
    tap(place)
    tap(place)
    wait(unanswered)
    post("slow-next", #"{"seconds": 0}"#)
    Thread.sleep(forTimeInterval: 1)
    XCTAssertNotEqual(el("prompt").label, asked)
    XCTAssertTrue(el("mic").exists, "the second tap started a recording")
    el("mic").tap()  // and a later one does
    wait(el("micStop"))
    el("micCancel").tap()
    endSession()
  }

  /// Grading, in Continue's place and size, until the grade shows. Then one tap shows a spinner
  /// while the next card is on its way, and more taps do nothing.
  func testContinueWaitsForTheGrade() {
    openReview()
    answer("no idea")
    el("checkAnswer").tap()
    let button = el("continue")
    wait(button)
    XCTAssertEqual(button.label, "Grading")
    XCTAssertFalse(button.isEnabled)
    XCTAssertFalse(text("move on").exists)
    let place = button.frame
    shot("g01-grading")
    XCTAssertEqual(button.label, "Grading")
    button.tap()  // nothing
    wait(app.staticTexts["Incorrect"])
    XCTAssertEqual(button.label, "Continue")
    XCTAssertTrue(button.isEnabled)
    XCTAssertEqual(button.frame, place)
    shot("g02-graded")
    let asked = el("prompt").label
    post("slow-next", #"{"seconds": 4}"#)
    button.tap()
    XCTAssertEqual(button.value as? String, "Loading")
    XCTAssertFalse(button.isEnabled)
    XCTAssertEqual(el("prompt").label, asked)
    shot("g03-continue-tapped")
    button.tap()
    wait(unanswered)
    post("slow-next", #"{"seconds": 0}"#)
    XCTAssertNotEqual(el("prompt").label, asked)
    endSession()
  }

  /// A grade that takes too long gives Continue back, and says so.
  func testContinueWithoutASlowGrade() {
    app.launchArguments += ["-gradeLimit", "2"]
    openReview()
    answer("no idea")
    el("checkAnswer").tap()
    wait(el("continue"))
    XCTAssertEqual(el("continue").label, "Grading")
    wait(text("Your answer is saved. The grade will come later"), 10)
    XCTAssertTrue(text("Checking your answer").exists)
    shot("g04-slow-grade")
    moveOn()
    gone(text("Checking your answer"))
    endSession()
  }

  func testLongQuestion() { longQuestion("l", reduce: false) }

  func testLongQuestionReduceMotion() { longQuestion("lm", reduce: true) }

  func testReasonPicker() { reasonFlow("w", reduce: false) }

  func testReasonPickerReduceMotion() { reasonFlow("wm", reduce: true) }

  func testReviewFlow() { reviewFlow("r", reduce: false) }

  func testReviewFlowReduceMotion() { reviewFlow("rm", reduce: true) }
}
