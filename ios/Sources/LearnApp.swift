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
    @State private var model: SessionModel?
    @State private var tab = 0
    @State private var closed = 0  // sessions closed: Today reloads after each

    var client: APIClient { APIClient(baseURL: baseURL) }

    var body: some View {
        TabView(selection: $tab) {
            TodayView(client: client, openSession: { open() }, openBreak: { open(section: $0) }, closed: closed)
                .tabItem { Label("Today", systemImage: "sun.max") }.tag(0)
            LearnedView(client: client)
                .tabItem { Label("Learned", systemImage: "leaf") }.tag(1)
            SettingsView(baseURL: $baseURL)
                .tabItem { Label("Settings", systemImage: "gearshape") }.tag(2)
        }
        .tint(.sage)
        .id(baseURL)
        .fullScreenCover(
            item: Binding(get: { model.map(Box.init) }, set: { if $0 == nil { model = nil } }),
            onDismiss: openTapped  // a ping tapped as the last session closed
        ) { box in
            SessionView(model: box.model, lookups: client) {
                model = nil
                tab = 0
                closed += 1
            }
        }
        .onChange(of: scenePhase) { _, phase in
            // A review the server recorded while the app wasn't looking: skip tonight's.
            // No answer to the timezone: the check's GET would only wait out a second timeout.
            if phase != .inactive {
                let time = phase == .background && OneCard.on ? BackgroundTime() : nil
                Task {
                    defer { time?.end() }
                    do { try await client.sendTimezone() } catch is URLError { return } catch {}
                    await Reminder.check(client)
                }
            }
        }
        .onChange(of: taps.card) { _, _ in openTapped() }
        .onAppear {
            openTapped()
            // Relaunched mid-session: go straight back to the card he was on.
            // (Not as the unit tests' host: they own the saved session.)
            let testHost = ProcessInfo.processInfo.environment["XCTestConfigurationFilePath"] != nil
            if model == nil, !testHost, SessionModel.saved() != nil { open() }
            KeyboardDismisser.install()
            UITabBar.appearance().backgroundColor = UIColor(red: 18 / 255, green: 17 / 255, blue: 16 / 255, alpha: 0.94)
        }
    }

    /// With `section`, that book section's break.
    func open(section: BookBreak? = nil) { model = SessionModel(client: client, section: section) }

    /// Open the tapped ping's card. An unfinished session wins, open or saved: SessionModel
    /// goes back to it. One that is closing keeps the tap for onDismiss.
    func openTapped() {
        guard let card = taps.card else { return }
        if let model {
            guard !model.closing else { return }
            Task { await model.one(card) }
        } else {
            model = SessionModel(client: client, one: .init(card: card))
        }
        taps.card = nil
    }

    struct Box: Identifiable {
        var model: SessionModel
        var id: ObjectIdentifier { ObjectIdentifier(model) }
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
                } header: { Text("Server") } footer: {
                    Text("The phone must be able to reach the server running `learn serve`.")
                }
                Section {
                    LabeledContent("Version", value: Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "")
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
