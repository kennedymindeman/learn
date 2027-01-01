import AVFoundation
import SwiftUI
import WebKit

/// The course being taken, from GET /course.
struct Course: Codable, Equatable {
  var title: String
  var lessonsDone: Int
  var lessonsTotal: Int

  var button: String { "Continue \(title), \(lessonsDone) of \(lessonsTotal)" }
}

/// Which pages open inside the app, and may use the microphone: https pages on
/// kennedymindeman.dev and its subdomains, and the server the app is set to.
struct CourseSite {
  var server: URL

  init?(baseURL: String) {
    guard let url = URL(string: baseURL), url.host() != nil else { return nil }
    server = url
  }

  var page: URL { server.appending(path: "course/page") }

  /// `kennedylearn://course`, the link other apps open the course page with.
  static func isLink(_ url: URL) -> Bool {
    url.scheme?.lowercased() == "kennedylearn" && url.host()?.lowercased() == "course"
      && ["", "/"].contains(url.path())
  }

  func loads(_ url: URL) -> Bool { loads(scheme: url.scheme, host: url.host()) }

  func loads(scheme: String?, host: String?) -> Bool {
    guard let scheme = scheme?.lowercased(), let host = host?.lowercased() else { return false }
    if host == "kennedymindeman.dev" || host.hasSuffix(".kennedymindeman.dev") {
      return scheme == "https"
    }
    return ["http", "https"].contains(scheme) && host == server.host()?.lowercased()
  }
}

/// The course page and the lessons it links to. The pages save their own answers.
struct CourseView: View {
  @StateObject private var page: CoursePage
  var close: () -> Void

  init(site: CourseSite, close: @escaping () -> Void) {
    _page = StateObject(wrappedValue: CoursePage(site: site))
    self.close = close
  }

  var body: some View {
    VStack(spacing: 0) {
      HStack {
        if page.canGoBack {
          Button(action: page.back) {
            Label("Back", systemImage: "chevron.left").padding(.horizontal, 12).frame(minHeight: 44)
              .contentShape(Rectangle())
          }
          .accessibilityIdentifier("courseBack")
        }
        Spacer()
        if page.loading { ProgressView().tint(.text2) }
        Button(action: close) {
          Text("Close").padding(.horizontal, 12).frame(minHeight: 44).contentShape(Rectangle())
        }
        .accessibilityIdentifier("closeCourse")
      }
      .font(.system(size: 17, weight: .medium)).foregroundStyle(Color.text1)
      .padding(.horizontal, 4)
      // The page handles the home bar and the keyboard itself.
      WebView(web: page.web).opacity(page.state == .shown ? 1 : 0)
        .ignoresSafeArea(edges: .bottom)
        .overlay { if page.state == .failed { failure } }
    }
    .background(Color.bg.ignoresSafeArea())
  }

  private var failure: some View {
    VStack(spacing: 14) {
      Text("This page didn't load.").font(.system(size: 17)).foregroundStyle(Color.text1)
        .accessibilityIdentifier("courseFailed")
      Button("Try again", action: page.load).buttonStyle(QuietButtonStyle(color: .sage))
        .accessibilityIdentifier("courseRetry")
    }
  }

  private struct WebView: UIViewRepresentable {
    var web: WKWebView
    func makeUIView(context: Context) -> WKWebView { web }
    func updateUIView(_ view: WKWebView, context: Context) {}
  }
}

@MainActor
final class CoursePage: NSObject, ObservableObject, WKNavigationDelegate, WKUIDelegate {
  enum State { case opening, shown, failed }
  @Published private(set) var state = State.opening
  @Published private(set) var loading = false
  @Published private var hasPrevious = false
  let web: WKWebView
  private let site: CourseSite
  /// The last page asked for, which Try again loads.
  private var wanted: URL

  init(site: CourseSite) {
    self.site = site
    wanted = site.page
    let config = WKWebViewConfiguration()
    config.allowsInlineMediaPlayback = true
    web = WKWebView(frame: .zero, configuration: config)
    super.init()
    web.navigationDelegate = self
    web.uiDelegate = self
    web.allowsBackForwardNavigationGestures = true
    web.publisher(for: \.isLoading).assign(to: &$loading)
    web.publisher(for: \.canGoBack).assign(to: &$hasPrevious)
    load()
  }

  /// When a page fails, the one it was opened from is still there behind the message.
  var canGoBack: Bool {
    state == .failed ? web.backForwardList.currentItem != nil : hasPrevious
  }

  func back() {
    if state == .failed { state = .shown } else { web.goBack() }
  }

  func load() {
    state = .opening
    web.load(URLRequest(url: wanted, timeoutInterval: 20))
  }

  // MARK: Where links go

  func webView(
    _ web: WKWebView, decidePolicyFor action: WKNavigationAction
  ) async -> WKNavigationActionPolicy {
    // A link to a new window: createWebViewWith loads it here, which asks again.
    guard let frame = action.targetFrame else { return .allow }
    guard let url = action.request.url else { return .cancel }
    guard frame.isMainFrame else {
      if site.loads(url) || url.scheme == "about" { return .allow }
      // Only a tapped link leaves the app: a frame can't open Safari by loading.
      if action.navigationType == .linkActivated { _ = await UIApplication.shared.open(url) }
      return .cancel
    }
    guard site.loads(url) else {
      _ = await UIApplication.shared.open(url)
      return .cancel
    }
    wanted = url
    return .allow
  }

  func webView(
    _ web: WKWebView, createWebViewWith config: WKWebViewConfiguration,
    for action: WKNavigationAction, windowFeatures: WKWindowFeatures
  ) -> WKWebView? {
    web.load(action.request)
    return nil
  }

  // MARK: What loaded

  func webView(
    _ web: WKWebView, decidePolicyFor response: WKNavigationResponse
  ) async -> WKNavigationResponsePolicy {
    guard response.isForMainFrame, let http = response.response as? HTTPURLResponse,
      http.statusCode >= 400
    else { return .allow }
    state = .failed
    return .cancel
  }

  func webView(_ web: WKWebView, didCommit navigation: WKNavigation!) { state = .shown }

  func webView(
    _ web: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error
  ) { failed(error) }

  func webView(_ web: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
    failed(error)
  }

  private func failed(_ error: Error) {
    // Replaced by another page, or stopped by one of the decisions above: not a failure,
    // unless it leaves nothing to show.
    let e = error as NSError
    if e.domain == NSURLErrorDomain, e.code == NSURLErrorCancelled { return }
    if e.domain == "WebKitErrorDomain", e.code == 102, state != .opening { return }
    state = .failed
  }

  /// iOS can end the page's process to free memory while the app is away.
  func webViewWebContentProcessDidTerminate(_ web: WKWebView) { web.reload() }

  // MARK: A page's dialogs

  func webView(
    _ web: WKWebView, runJavaScriptAlertPanelWithMessage message: String,
    initiatedByFrame frame: WKFrameInfo
  ) async {
    _ = await ask(message, canCancel: false)
  }

  func webView(
    _ web: WKWebView, runJavaScriptConfirmPanelWithMessage message: String,
    initiatedByFrame frame: WKFrameInfo
  ) async -> Bool {
    await ask(message, canCancel: true)
  }

  /// The page waits for the answer, so with nowhere to show the dialog the answer is no.
  private func ask(_ message: String, canCancel: Bool) async -> Bool {
    guard var top = web.window?.rootViewController else { return false }
    while let next = top.presentedViewController { top = next }
    guard !top.isBeingDismissed else { return false }
    return await withCheckedContinuation { answer in
      let dialog = UIAlertController(title: nil, message: message, preferredStyle: .alert)
      if canCancel {
        dialog.addAction(
          UIAlertAction(title: "Cancel", style: .cancel) { _ in answer.resume(returning: false) })
      }
      dialog.addAction(
        UIAlertAction(title: "OK", style: .default) { _ in answer.resume(returning: true) })
      top.present(dialog, animated: true)
    }
  }

  // MARK: The microphone

  func webView(
    _ web: WKWebView, decideMediaCapturePermissionsFor origin: WKSecurityOrigin,
    initiatedBy frame: WKFrameInfo, type: WKMediaCaptureType
  ) async -> WKPermissionDecision {
    guard type == .microphone, site.loads(scheme: origin.protocol, host: origin.host),
      await AVAudioApplication.requestRecordPermission()
    else { return .deny }
    return .grant
  }
}
