import SwiftUI

/// The daily streak, its freezes, and pauses set ahead. A broken run is never announced:
/// with none running, the card names the rule instead of a zero.
struct StreakView: View {
    var client: APIClient
    @AppStorage("showStreak") private var showStreak = true
    @State private var progress: Progress?
    @State private var today: TodayStatus?
    @State private var error: String?
    @State private var addingPause = false

    var body: some View {
        ScrollView {
            VStack(spacing: 10) {
                if let error { ErrorNote(text: error) }
                if let p = progress {
                    if let t = today {
                        dayCard(t)
                        freezes(t.freezes)
                    }
                    pauses(p.pauses)
                }
                settings
            }
            .padding(.horizontal, 16).padding(.top, 6).padding(.bottom, 24)
        }
        .background(Color.bg.ignoresSafeArea())
        .navigationTitle("Streak")
        .navigationBarTitleDisplayMode(.inline)
        .toolbarBackground(Color.bg, for: .navigationBar)
        .task { await load() }
        .sheet(isPresented: $addingPause) {
            PauseSheet { start, end in
                try await client.addPause(start: start, end: end)
                await load()
            }
        }
    }

    func dayCard(_ t: TodayStatus) -> some View {
        HStack {
            HStack(spacing: 10) {
                IconTile(symbol: "flame.fill", fg: .amber, fill: .amberBg)
                VStack(alignment: .leading, spacing: 1) {
                    Text(t.streak == 0 ? "Daily streak" : t.streak == 1 ? "1 day" : "\(t.streak) days")
                        .font(.system(size: 22, weight: .semibold)).foregroundStyle(Color.text1)
                    Text("One review a day; a day ends at 4 AM").font(.system(size: 13)).foregroundStyle(Color.text2)
                }
            }
            Spacer()
            VStack(alignment: .trailing, spacing: 1) {
                Image(systemName: t.reviewedToday ? "checkmark.circle.fill" : "circle")
                    .font(.system(size: 18)).foregroundStyle(t.reviewedToday ? Color.sage : .text3)
                Text(t.reviewedToday ? "Done today" : "Not yet today").font(.system(size: 13)).foregroundStyle(Color.text3)
            }
        }
        .padding(16).card()
        .accessibilityIdentifier("dayCard")
    }

    func freezes(_ held: Int) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                Text("Freezes").font(.system(size: 17, weight: .semibold)).foregroundStyle(Color.text1)
                Spacer()
                Text("\(held) of 2 held").font(.system(size: 13)).foregroundStyle(Color.text3)
            }
            HStack(spacing: 10) {
                ForEach(0..<2, id: \.self) { i in
                    Image(systemName: "snowflake").font(.system(size: 22))
                        .foregroundStyle(i < held ? Color(hex: 0xa9c8de) : .text3)
                        .frame(width: 52, height: 52)
                        .background(i < held ? Color.s2 : .clear, in: RoundedRectangle(cornerRadius: 17, style: .continuous))
                        .overlay(RoundedRectangle(cornerRadius: 17, style: .continuous).strokeBorder(i < held ? .clear : Color.line2, lineWidth: 1.5))
                }
                Text("A freeze covers a missed day. You earn one back for every 7 days in a row.")
                    .font(.system(size: 13)).foregroundStyle(Color.text2)
            }
        }
        .padding(16).card()
    }

    func pauses(_ list: [Pause]) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            ForEach(list) { p in
                HStack(spacing: 10) {
                    IconTile(symbol: "calendar")
                    VStack(alignment: .leading, spacing: 1) {
                        Text(Self.started(p) ? "Paused now" : "Pause ahead").font(.system(size: 17, weight: .semibold)).foregroundStyle(Color.text1)
                        Text("\(Self.range(p)) · your streak waits").font(.system(size: 13)).foregroundStyle(Color.text2)
                    }
                    Spacer()
                    if !Self.started(p) {
                        Button("Remove") {
                            Task {
                                do {
                                    try await client.clearPause(p.id)
                                    await load()
                                } catch {
                                    self.error = "Couldn't remove the pause: \(error.localizedDescription)"
                                }
                            }
                        }
                            .font(.system(size: 15, weight: .semibold)).foregroundStyle(Color.sage)
                    }
                }
            }
            Button { addingPause = true } label: {
                Label(list.isEmpty ? "Pause your streak" : "Add another pause", systemImage: "pause.fill")
            }
            .buttonStyle(QuietButtonStyle(color: .sage))
            .accessibilityIdentifier("addPause")
            if list.isEmpty {
                Text("Going away? Set a pause ahead of time and your streak waits.")
                    .font(.system(size: 13)).foregroundStyle(Color.text3)
            }
        }
        .padding(16).frame(maxWidth: .infinity, alignment: .leading).card()
    }

    var settings: some View {
        VStack(spacing: 0) {
            Toggle("Show streak on Today", isOn: $showStreak)
                .tint(.sageStrong).font(.system(size: 16)).foregroundStyle(Color.text1)
                .padding(.horizontal, 14).frame(minHeight: 48)
            Rectangle().fill(Color.line).frame(height: 1)
            NavigationLink { ReminderView(client: client) } label: {
                HStack {
                    Text("Reminder").foregroundStyle(Color.text1)
                    Spacer()
                    Text(Reminder.summary).foregroundStyle(Color.text2)
                    Image(systemName: "chevron.right").font(.system(size: 13)).foregroundStyle(Color.text3)
                }
                .font(.system(size: 16)).padding(.horizontal, 14).frame(minHeight: 48)
            }
        }
        .card()
    }

    static let day: DateFormatter = {
        let f = DateFormatter()
        f.locale = Locale(identifier: "en_US_POSIX")
        f.calendar = Calendar(identifier: .gregorian)
        f.dateFormat = "yyyy-MM-dd"
        return f
    }()

    static func started(_ p: Pause) -> Bool {
        p.start <= day.string(from: .now)
    }

    static func range(_ p: Pause) -> String {
        let show = { (s: String) in day.date(from: s)?.formatted(.dateTime.month(.abbreviated).day()) ?? s }
        return p.start == p.end ? show(p.start) : "\(show(p.start)) – \(show(p.end))"
    }

    func load() async {
        do {
            progress = try await client.progress()
            today = try await client.today()
            error = nil
        } catch {
            self.error = "Can't reach learn: \(error.localizedDescription)"
        }
    }
}

private struct PauseSheet: View {
    var save: (String, String) async throws -> Void
    @Environment(\.dismiss) private var dismiss
    @State private var start = Date.now
    @State private var end = Date.now.addingTimeInterval(6 * 86400)
    @State private var error: String?

    var body: some View {
        NavigationStack {
            Form {
                DatePicker("From", selection: $start, in: Calendar.current.startOfDay(for: .now)..., displayedComponents: .date)
                DatePicker("Until", selection: $end, in: start..., displayedComponents: .date)
                if let error { Text(error).foregroundStyle(Color.coral) }
            }
            .scrollContentBackground(.hidden)
            .background(Color.bg)
            .navigationTitle("Pause")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Save") {
                        Task {
                            do {
                                try await save(StreakView.day.string(from: start), StreakView.day.string(from: max(start, end)))
                                dismiss()
                            } catch { self.error = error.localizedDescription }
                        }
                    }
                }
            }
        }
        .tint(.sage)
        .presentationDetents([.medium])
    }
}
