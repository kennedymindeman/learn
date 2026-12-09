import SwiftUI

/// What he has learned: ideas recalled on three separate days since their last lapse.
/// A list, not a count; there are no points or levels.
struct LearnedView: View {
    var client: APIClient
    @State private var learned: [Learned]?
    @State private var error: String?

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 10) {
                Text("Learned").font(.system(size: 34, weight: .bold)).foregroundStyle(Color.text1)
                Text("Ideas you've recalled on three separate days. A lapse sends one back to practice.")
                    .font(.system(size: 15)).foregroundStyle(Color.text2)
                if let error { ErrorNote(text: error) }
                if let learned {
                    if learned.isEmpty {
                        VStack(spacing: 12) {
                            IconTile(symbol: "leaf", fg: .sage, fill: .sageBg, size: 56)
                            Text("Nothing here yet").font(.system(size: 17, weight: .semibold)).foregroundStyle(Color.text1)
                            Text("An idea lands here once you've recalled it on three separate days.")
                                .font(.system(size: 13)).foregroundStyle(Color.text2).multilineTextAlignment(.center)
                        }
                        .padding(24).frame(maxWidth: .infinity).card()
                        .padding(.top, 8)
                    } else {
                        VStack(spacing: 0) {
                            ForEach(Array(learned.reversed().enumerated()), id: \.element.id) { i, item in
                                HStack(alignment: .top, spacing: 12) {
                                    IconTile(symbol: "checkmark", fg: .sage, fill: .sageBg, size: 30)
                                    VStack(alignment: .leading, spacing: 2) {
                                        Text(RichText.inline(item.prompt)).font(.system(size: 15)).foregroundStyle(Color.text1)
                                        Text(Self.sourceLabel(item.source)).font(.system(size: 13)).foregroundStyle(Color.text3)
                                    }
                                    Spacer(minLength: 0)
                                }
                                .padding(.horizontal, 14).padding(.vertical, 12)
                                .overlay(alignment: .top) { if i > 0 { Rectangle().fill(Color.line).frame(height: 1) } }
                            }
                        }
                        .card()
                        .padding(.top, 8)
                    }
                }
            }
            .padding(.horizontal, 16).padding(.top, 6).padding(.bottom, 24)
        }
        .background(Color.bg.ignoresSafeArea())
        .refreshable { await load() }
        .task { await load() }
    }

    /// "lesson:7" or a URL becomes something readable.
    static func sourceLabel(_ s: String) -> String {
        if let host = URL(string: s)?.host { return host }
        return s.hasPrefix("lesson") ? "From a lesson" : s
    }

    func load() async {
        do {
            learned = try await client.progress().learned
            error = nil
        } catch {
            self.error = "Can't reach learn: \(error.localizedDescription)"
        }
    }
}
