import SwiftUI

@main
struct LearnApp: App {
  @UIApplicationDelegateAdaptor(AppDelegate.self) private var delegate

  var body: some Scene {
    WindowGroup { RootView().preferredColorScheme(.dark) }
  }
}

struct RootView: View {
  // `simctl launch … -baseURL http://127.0.0.1:8791` lands in the argument domain and
  // overrides the stored value for that launch.
  @AppStorage("baseURL") private var baseURL = APIClient.defaultBaseURL
  @Environment(\.scenePhase) private var scenePhase
  @ObservedObject private var taps = Taps.shared
  @State private var cover: Cover?
  @State private var tab = 0
  @State private var closed = 0  // sessions and courses closed: Today reloads after each

  var client: APIClient { APIClient(baseURL: baseURL) }

  var body: some View {
    TabView(selection: $tab) {
      TodayView(
        client: client, openSession: { open() }, openBreak: { open(section: $0) },
        openCourse: openCourse, closed: closed, covered: cover != nil
      )
      .tabItem { Label("Today", systemImage: "sun.max") }.tag(0)
      LearnedView(client: client)
        .tabItem { Label("Learned", systemImage: "leaf") }.tag(1)
      SettingsView(baseURL: $baseURL)
        .tabItem { Label("Settings", systemImage: "gearshape") }.tag(2)
    }
    .tint(.sage)
    .id(baseURL)
    .fullScreenCover(
      item: $cover,
      onDismiss: openTapped  // a ping tapped as the last session closed, or a link held by it
    ) { cover in
      switch cover {
      case .session(let model): SessionView(model: model, lookups: client, close: close)
      case .course(let site): CourseView(site: site, close: close)
      }
    }
    .onOpenURL { taps.opened($0) }
    .onChange(of: scenePhase) { _, phase in
      // A review the server recorded while the app wasn't looking: skip tonight's.
      // No answer to the timezone: the check's GET would only wait out a second timeout.
      if phase != .inactive, !TestHost.active {
        let time = phase == .background && OneCard.on ? BackgroundTime() : nil
        Task {
          defer { time?.end() }
          do { try await client.sendTimezone() } catch is URLError {
            if OneCard.on { await Reminder.refresh() }  // from the saved cards
            return
          } catch {}
          await Reminder.check(client)
        }
      }
    }
    .onChange(of: taps.card) { _, _ in openTapped() }
    .onChange(of: taps.course) { _, _ in openTapped() }
    .onAppear {
      // Relaunched mid-session: go straight back to the card he was on.
      // (Not as the unit tests' host: they own the saved session.)
      if cover == nil, taps.card == nil, !TestHost.active, SessionModel.saved() != nil { open() }
      openTapped()
      KeyboardDismisser.install()
      UITabBar.appearance().backgroundColor = UIColor(
        red: 18 / 255, green: 17 / 255, blue: 16 / 255, alpha: 0.94)
    }
  }

  /// With `section`, that book section's break.
  func open(section: BookBreak? = nil) {
    cover = .session(SessionModel(client: client, section: section))
  }

  /// Nothing opens when the server in Settings isn't an address.
  func openCourse() { cover = CourseSite(baseURL: baseURL).map(Cover.course) }

  func close() {
    cover = nil
    tab = 0
    closed += 1
  }

  /// Open the tapped ping's card. An unfinished session wins, open or saved: SessionModel
  /// goes back to it. One that is closing, or an open course, keeps the tap for onDismiss.
  /// Then the course, if its link was opened. As the unit tests' host, their taps aren't for
  /// this app.
  func openTapped() {
    guard !TestHost.active else { return }
    if let card = taps.card {
      switch cover {
      case .session(let model) where !model.closing:
        taps.card = nil
        Task { await model.one(card) }
      case nil:
        taps.card = nil
        cover = .session(SessionModel(client: client, one: .init(card: card)))
      default: break
      }
    }
    if taps.takeCourse(over: cover) { openCourse() }
  }
}

/// What covers the tabs.
enum Cover: Identifiable {
  case session(SessionModel)
  case course(CourseSite)

  var id: ObjectIdentifier? {
    if case .session(let model) = self { return ObjectIdentifier(model) }
    return nil
  }
}

struct SettingsView: View {
  @Binding var baseURL: String
  @State private var draft = ""

  var body: some View {
    NavigationStack {
      Form {
        Section {
          TextField("Server", text: $draft)
            .keyboardType(.URL).textInputAutocapitalization(.never).autocorrectionDisabled()
            .onSubmit { baseURL = draft.trimmingCharacters(in: .whitespaces) }
            .accessibilityIdentifier("serverField")
          if baseURL != APIClient.defaultBaseURL {
            Button("Use \(APIClient.defaultBaseURL)") { baseURL = APIClient.defaultBaseURL }
          }
        } header: {
          Text("Server")
        } footer: {
          Text("The phone must be able to reach the server running `learn serve`.")
        }
        Section {
          LabeledContent(
            "Version",
            value: Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "")
        }
      }
      .scrollContentBackground(.hidden)
      .scrollDismissesKeyboard(.interactively)
      .background(Color.bg)
      .navigationTitle("Settings")
    }
    .onAppear { draft = baseURL }
  }
}
