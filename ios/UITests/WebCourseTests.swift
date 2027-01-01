/// The course page and its lesson inside the app (#170), on fake_serve's stand-in course. Named
/// to run after PolishTests: it starts a course, whose button then stays on Today.
import XCTest

final class WebCourseTests: XCTestCase {
  var app = XCUIApplication()
  let env = ProcessInfo.processInfo.environment
  var base: String { env["BASE_URL"] ?? "http://127.0.0.1:8791" }
  let link = URL(string: "kennedylearn://course")!

  override func setUp() {
    continueAfterFailure = false
    app.launchArguments = ["-baseURL", base, "-reminder.on", "NO"]
  }

  func shot(_ name: String) {
    Thread.sleep(forTimeInterval: 0.8)
    let png = XCUIScreen.main.screenshot().pngRepresentation
    if let dir = env["SHOTS"] {
      try? png.write(to: URL(fileURLWithPath: dir).appendingPathComponent("\(name).png"))
    }
  }

  func el(_ id: String) -> XCUIElement { app.descendants(matching: .any)[id].firstMatch }

  func text(_ s: String) -> XCUIElement {
    app.staticTexts.containing(NSPredicate(format: "label CONTAINS %@", s)).firstMatch
  }

  func wait(
    _ e: XCUIElement, _ t: TimeInterval = 20, file: StaticString = #filePath, line: UInt = #line
  ) {
    XCTAssertTrue(e.waitForExistence(timeout: t), "never appeared: \(e)", file: file, line: line)
  }

  func post(_ path: String) {
    var req = URLRequest(url: URL(string: "\(base)/test/\(path)")!)
    req.httpMethod = "POST"
    req.setValue("application/json", forHTTPHeaderField: "Content-Type")
    req.httpBody = Data("{}".utf8)
    let done = expectation(description: "POST /test/\(path)")
    URLSession.shared.dataTask(with: req) { _, _, _ in done.fulfill() }.resume()
    wait(for: [done], timeout: 10)
  }

  func openLesson() {
    wait(text("lessons finished"))
    app.webViews.links["Continue"].tap()
    wait(text("Stand-in lesson"))
  }

  /// Today, the course page, its lesson and back: the microphone, a new window, a link out of
  /// the app, one in an embedded page, the page's dialogs, a page that fails, and the new count
  /// after closing.
  func testACourse() {
    app.launch()
    wait(el("streakPill"))
    XCTAssertFalse(el("continueCourse").exists, "a button with no course active")
    shot("c01-no-course")
    post("course")
    app.terminate()
    app.launch()
    wait(el("continueCourse"))
    XCTAssertEqual(el("continueCourse").label, "Continue Chart design, 0 of 3")
    shot("c02-today")
    el("continueCourse").tap()
    wait(text("0 of 3 lessons finished"))
    XCTAssertFalse(el("courseBack").exists)
    shot("c03-course-page")
    openLesson()
    shot("c04-lesson")

    let field = app.webViews.textViews["Your answer"]
    field.tap()
    wait(app.keyboards.firstMatch)
    field.tap()
    Thread.sleep(forTimeInterval: 1)
    XCTAssertTrue(app.keyboards.firstMatch.exists, "a tap in the page's field hid its keyboard")
    field.typeText("A bar starts at zero")
    shot("c05-typing")
    app.webViews.staticTexts["Stand-in lesson"].firstMatch.tap()

    app.webViews.buttons["Use the microphone"].tap()
    let allow = XCUIApplication(bundleIdentifier: "com.apple.springboard").buttons["Allow"]
    if allow.waitForExistence(timeout: 10) {
      shot("c06-microphone-prompt")
      allow.tap()
    }
    let heard = app.webViews.staticTexts.matching(
      NSPredicate(format: "label BEGINSWITH 'Recorded' OR label BEGINSWITH 'Refused'")
    ).firstMatch
    wait(heard)
    shot("c07-microphone")
    XCTAssertEqual(heard.label, "Recorded true")
    XCTAssertFalse(app.alerts.firstMatch.exists, "WebKit asked too")

    app.webViews.links["More in a new window"].tap()
    wait(text("The new window's page"))
    // Not the swipe: XCUITest's never completes in a web view on iOS 27.0's simulator, Safari's too.
    el("courseBack").tap()
    wait(text("Stand-in lesson"))

    app.webViews.links["A page elsewhere"].tap()
    let safari = XCUIApplication(bundleIdentifier: "com.apple.mobilesafari")
    XCTAssertTrue(safari.wait(for: .runningForeground, timeout: 20))
    shot("c08-safari")
    app.activate()
    wait(text("Stand-in lesson"))

    // XCUITest doesn't list what is inside a frame: its link is right above this button.
    app.webViews.buttons["Start over"].coordinate(withNormalizedOffset: .zero)
      .withOffset(CGVector(dx: 40, dy: -90)).tap()
    XCTAssertTrue(
      safari.wait(for: .runningForeground, timeout: 20), "the embedded link did nothing")
    app.activate()
    wait(text("Stand-in lesson"))

    app.webViews.buttons["Start over"].tap()
    wait(app.alerts.staticTexts["Start this lesson over?"])
    shot("c14-confirm")
    app.alerts.buttons["Cancel"].tap()
    wait(text("Kept going"))
    app.webViews.buttons["Start over"].tap()
    wait(app.alerts.staticTexts["Start this lesson over?"])
    app.alerts.buttons["OK"].tap()
    wait(app.alerts.staticTexts["Your answers are cleared."])
    XCTAssertFalse(app.alerts.buttons["Cancel"].exists)
    shot("c15-alert")
    app.alerts.buttons["OK"].tap()
    wait(text("Started over"))

    app.webViews.links["A page that fails once"].tap()
    wait(el("courseFailed"))
    shot("c09-failed")
    el("courseRetry").tap()
    wait(text("It loaded this time"))
    el("courseBack").tap()
    wait(text("Stand-in lesson"))
    app.webViews.links["A page that fails once"].tap()
    wait(el("courseFailed"))
    el("courseBack").tap()
    wait(text("Stand-in lesson"))
    XCTAssertFalse(el("courseFailed").exists)

    app.webViews.buttons["Finish lesson 1"].tap()
    wait(text("Lesson 1 saved"))
    el("courseBack").tap()
    wait(text("1 of 3 lessons finished"))
    el("closeCourse").tap()
    wait(el("continueCourse"))
    let one = NSPredicate(format: "label == 'Continue Chart design, 1 of 3'")
    XCTAssertEqual(
      XCTWaiter.wait(
        for: [expectation(for: one, evaluatedWith: el("continueCourse"))], timeout: 15), .completed)
    shot("c10-today-after")
  }

  /// The link with the app closed, then during a half-typed answer, which stays.
  func testTheLink() {
    post("course")
    post("review-cards")
    app.launch()
    // Saved, so that no launch without this test's arguments can reach the default server.
    app.tabBars.buttons["Settings"].tap()
    let server = el("serverField")
    wait(server)
    server.coordinate(withNormalizedOffset: CGVector(dx: 0.98, dy: 0.5)).tap()
    server.typeText(" \n")
    app.terminate()
    app.open(link)
    wait(text("0 of 3 lessons finished"))
    shot("c11-link-cold")
    XCUIDevice.shared.press(.home)
    app.open(link)  // already open: closing it once is enough
    el("closeCourse").tap()
    wait(el("review"))
    Thread.sleep(forTimeInterval: 1)
    XCTAssertFalse(el("closeCourse").exists, "the course opened again")

    el("review").tap()
    wait(el("answerField"))
    el("answerField").tap()
    el("answerField").typeText("half an answer")
    XCUIDevice.shared.press(.home)
    app.activate()
    XCUIDevice.shared.system.open(link)
    let open = XCUIApplication(bundleIdentifier: "com.apple.springboard").buttons["Open"]
    if open.waitForExistence(timeout: 3) { open.tap() }
    Thread.sleep(forTimeInterval: 2)
    XCTAssertEqual(el("answerField").value as? String, "half an answer")
    XCTAssertFalse(el("closeCourse").exists, "the course covered the session")
    shot("c12-session-stays")
    el("endSession").tap()
    wait(text("0 of 3 lessons finished"))
    shot("c13-course-after-session")
    el("closeCourse").tap()
    wait(el("continueCourse"))
  }
}
