import WebKit
import XCTest

@testable import Learn

@MainActor
final class CourseTests: XCTestCase {
  func url(_ s: String) throws -> URL { try XCTUnwrap(URL(string: s), s) }

  func site(_ baseURL: String = APIClient.defaultBaseURL) throws -> CourseSite {
    try XCTUnwrap(CourseSite(baseURL: baseURL))
  }

  func testOnlyTheCourseLinkOpensTheCourse() throws {
    for s in ["kennedylearn://course", "kennedylearn://course/", "KennedyLearn://Course"] {
      XCTAssertTrue(CourseSite.isLink(try url(s)), s)
    }
    for s in [
      "kennedylearn://", "kennedylearn://courses", "kennedylearn://course/page",
      "kennedylearn:course",
      "https://course", "https://learn.kennedymindeman.dev/course",
    ] {
      XCTAssertFalse(CourseSite.isLink(try url(s)), s)
    }
  }

  func testTheAppRegistersTheLink() throws {
    let types = try XCTUnwrap(
      Bundle.main.infoDictionary?["CFBundleURLTypes"] as? [[String: Any]])
    XCTAssertEqual(types.flatMap { $0["CFBundleURLSchemes"] as? [String] ?? [] }, ["kennedylearn"])
  }

  func testTheCoursePageIsOnTheAppsServer() throws {
    XCTAssertEqual(
      try site().page.absoluteString, "https://learn.kennedymindeman.dev/course/page")
    for base in ["http://192.168.1.4:8791", "http://192.168.1.4:8791/"] {
      XCTAssertEqual(try site(base).page.absoluteString, "http://192.168.1.4:8791/course/page")
    }
    XCTAssertNil(CourseSite(baseURL: ""))
  }

  func testWhichPagesLoadInside() throws {
    let site = try site()
    for s in [
      "https://learn.kennedymindeman.dev/course/page",
      "https://demo.kennedymindeman.dev/p/some-lesson/index.html?a=1#b",
      "https://kennedymindeman.dev", "https://Demo.KennedyMindeman.dev/",
    ] {
      XCTAssertTrue(site.loads(try url(s)), s)
    }
    for s in [
      "http://demo.kennedymindeman.dev/", "http://learn.kennedymindeman.dev/course/page",
      "https://example.com/", "https://notkennedymindeman.dev/",
      "https://kennedymindeman.dev.example.com/", "https://kennedymindeman.dev@example.com/",
      "https://example.com/?u=https://demo.kennedymindeman.dev/", "http://192.168.1.4:8791/",
      "mailto:someone@kennedymindeman.dev", "kennedylearn://course", "about:blank",
      "file:///etc/hosts", "javascript:alert(1)",
    ] {
      XCTAssertFalse(site.loads(try url(s)), s)
    }
  }

  func testACustomServersHostLoadsToo() throws {
    let site = try site("http://My-Mac.local:8791")
    XCTAssertTrue(site.loads(try url("http://my-mac.local:8791/course/page")))
    XCTAssertTrue(site.loads(try url("https://demo.kennedymindeman.dev/p/some-lesson/")))
    XCTAssertFalse(site.loads(try url("http://other.local:8791/")))
    XCTAssertFalse(site.loads(try url("ftp://my-mac.local/")))
  }

  /// The button reads what GET /course says; none is active, or no answer: no button.
  func testTheButton() async throws {
    URLProtocol.registerClass(StubProtocol.self)
    defer { URLProtocol.unregisterClass(StubProtocol.self) }
    let api = APIClient(baseURL: "http://stub.invalid")
    StubProtocol.reply = (
      200,
      #"{"course": {"title": "Chart design", "lessons_done": 0, "lessons_total": 3, "path": "/course/page"}}"#
    )
    let active = try await api.course()
    XCTAssertEqual(active?.button, "Continue Chart design, 0 of 3")
    XCTAssertEqual(StubProtocol.last?.url?.path(), "/course")
    StubProtocol.reply = (200, #"{"course": null}"#)
    let none = try await api.course()
    XCTAssertNil(none)
    for reply in [(404, #"{"error": "not found"}"#), (200, "<html>"), (200, #"{"course": {}}"#)] {
      StubProtocol.reply = reply
      let failed = try? await api.course()
      XCTAssertNil(failed, "\(reply)")
    }
  }

  /// A link that arrives during a session waits for it to close, and opens the course once.
  func testALinkWaitsForTheOpenSession() throws {
    let taps = Taps()
    let session = Cover.session(SessionModel(client: FakeAPI(), recorder: FakeRecorder()))
    XCTAssertFalse(taps.takeCourse(over: nil), "no link")
    taps.opened(try url("kennedylearn://other"))
    XCTAssertFalse(taps.takeCourse(over: nil))
    taps.opened(try url("kennedylearn://course"))
    XCTAssertFalse(taps.takeCourse(over: session))
    XCTAssertFalse(taps.takeCourse(over: session))
    XCTAssertTrue(taps.takeCourse(over: nil))
    XCTAssertFalse(taps.takeCourse(over: nil), "opened twice")
  }

  /// The course is already open: closing it must not open it again.
  func testALinkDuringTheCourseIsDone() throws {
    let taps = Taps()
    taps.opened(try url("kennedylearn://course"))
    XCTAssertFalse(taps.takeCourse(over: .course(try site())))
    XCTAssertFalse(taps.takeCourse(over: nil))
  }

  /// A page's own fields need the keyboard the app's tap-outside recognizer would hide.
  func testTapsInAWebPageAreLeftToIt() {
    final class Touch: UITouch {
      var on: UIView?
      override var view: UIView? { on }
      override func location(in view: UIView?) -> CGPoint { CGPoint(x: 50, y: 50) }
    }
    let window = UIWindow(frame: CGRect(x: 0, y: 0, width: 300, height: 300))
    let web = WKWebView(frame: window.bounds)
    let plain = UIView(frame: window.bounds)
    window.addSubview(plain)
    window.addSubview(web)
    let tap = UITapGestureRecognizer()
    window.addGestureRecognizer(tap)
    let touch = Touch()
    touch.on = web.scrollView
    XCTAssertFalse(KeyboardDismisser.shared.gestureRecognizer(tap, shouldReceive: touch))
    touch.on = plain
    XCTAssertTrue(KeyboardDismisser.shared.gestureRecognizer(tap, shouldReceive: touch))
  }
}
