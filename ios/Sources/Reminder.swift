import SwiftUI
import UserNotifications

/// The parts of UNUserNotificationCenter the reminder uses, so tests can stand in for it.
protocol ReminderCenter {
    func requestAuthorization(options: UNAuthorizationOptions) async throws -> Bool
    func add(_ request: UNNotificationRequest) async throws
    func removePendingNotificationRequests(withIdentifiers: [String])
}

extension UNUserNotificationCenter: ReminderCenter {}

/// At most one reminder a day, in the evening, at a time and cue he picks, never loss-framed.
/// It is skipped for a day once he has reviewed in it (GET /today), and queued a week ahead,
/// so it keeps coming on days he doesn't open the app. On by default.
enum Reminder {
    static let id = "learn.reminder"
    @MainActor static var center: any ReminderCenter = UNUserNotificationCenter.current()
    static let ahead = 7  // evenings queued at a time
    /// Rotated by day, so the same words don't arrive every evening.
    static let bodies = [
        "A few minutes of review, whenever you're ready.",
        "Your cards are ready for a quick look.",
        "One quick round of recall, then you're done for the day.",
        "A short review before bed helps it stick.",
        "What do you still remember from this week? Find out.",
        "Ready for a few questions?",
        "Two minutes now makes tomorrow's reviews lighter.",
        "Pick up where you left off: one short round.",
        "A little recall tonight goes a long way.",
    ]

    static var d: UserDefaults { .standard }
    static var on: Bool { d.object(forKey: "reminder.on") == nil ? true : d.bool(forKey: "reminder.on") }
    static var hour: Int { d.object(forKey: "reminder.hour") == nil ? 21 : d.integer(forKey: "reminder.hour") }
    static var minute: Int { d.object(forKey: "reminder.minute") == nil ? 30 : d.integer(forKey: "reminder.minute") }

    static var time: String {
        DateComponents(calendar: .current, hour: hour, minute: minute).date?.formatted(date: .omitted, time: .shortened) ?? ""
    }

    static var summary: String {
        guard on else { return "Off" }
        let cue = d.string(forKey: "reminder.cue") ?? ""
        return cue.isEmpty ? time : "\(cue), \(time)"
    }

    /// The day reviews count for, as the server's streak.review_day counts it: it ends at 04:00
    /// wall-clock, so a DST night still ends at 04:00.
    static func reviewDay(_ now: Date, _ cal: Calendar = .current) -> Date {
        let day = cal.startOfDay(for: now)
        guard cal.component(.hour, from: now) < 4 else { return day }
        return cal.startOfDay(for: cal.date(byAdding: .day, value: -1, to: day) ?? day)
    }

    /// The next `ahead` evenings at hour:minute still to come, without the one in today's
    /// review day when he has already reviewed in it (a 01:00 reminder belongs to the day before).
    static func fireDates(now: Date, hour: Int, minute: Int, reviewedToday: Bool, cal: Calendar = .current) -> [Date] {
        let today = reviewDay(now, cal)
        return (0..<ahead).compactMap { i in
            guard let day = cal.date(byAdding: .day, value: i, to: today),
                  let fire = cal.date(bySettingHour: hour, minute: minute, second: 0, of: day),
                  fire > now, !(reviewedToday && reviewDay(fire, cal) == today) else { return nil }
            return fire
        }
    }

    /// Whether he has reviewed in today's review day, from GET /today.
    static func setReviewed(_ yes: Bool, now: Date = .now) {
        d.set(yes ? reviewDay(now).timeIntervalSince1970 : 0, forKey: "reminder.reviewedDay")
    }

    /// Skip tonight's once the server counts a review today. Called as grades land and as the
    /// app comes and goes, not only when Today reloads.
    @MainActor static func check(_ client: any SessionAPI) async {
        guard let day = try? await client.today(), day.reviewedToday else { return }
        setReviewed(true)
        await refresh()
    }

    @MainActor private static var queue: Task<Void, Never>?

    /// Queue the reminders again from the current settings. False when notifications are
    /// turned off for learn in iOS Settings. Removing and adding run one call at a time, so an
    /// earlier call still queueing can't add tonight's back after a later one saw the review;
    /// the permission ask comes first, so a prompt left open doesn't hold the calls after it.
    @MainActor @discardableResult
    static func refresh(now: Date = .now) async -> Bool {
        var allowed = true
        if on { allowed = (try? await center.requestAuthorization(options: [.alert, .sound])) == true }
        let before = queue
        let task = Task { @MainActor in
            _ = await before?.value
            await requeue(now: now, allowed: allowed)
        }
        queue = task
        await task.value
        return allowed
    }

    @MainActor private static func requeue(now: Date, allowed: Bool) async {
        center.removePendingNotificationRequests(withIdentifiers: [id] + (0..<ahead).map { "\(id).\($0)" })
        guard on, allowed else { return }
        let cue = d.string(forKey: "reminder.cue") ?? ""
        let reviewed = d.double(forKey: "reminder.reviewedDay") == reviewDay(now).timeIntervalSince1970
        let cal = Calendar.current
        for (i, fire) in fireDates(now: now, hour: hour, minute: minute, reviewedToday: reviewed).enumerated() {
            let content = UNMutableNotificationContent()
            content.title = cue.isEmpty ? "Time to learn something?" : cue
            content.body = bodies[(cal.ordinality(of: .day, in: .era, for: fire) ?? 0) % bodies.count]
            let when = cal.dateComponents([.year, .month, .day, .hour, .minute], from: fire)
            let trigger = UNCalendarNotificationTrigger(dateMatching: when, repeats: false)
            try? await center.add(UNNotificationRequest(identifier: "\(id).\(i)", content: content, trigger: trigger))
        }
    }
}

struct ReminderView: View {
    @AppStorage("reminder.on") private var on = true
    @AppStorage("reminder.hour") private var hour = 21
    @AppStorage("reminder.minute") private var minute = 30
    @AppStorage("reminder.cue") private var cue = ""
    @State private var denied = false

    var time: Binding<Date> {
        Binding(get: { DateComponents(calendar: .current, hour: hour, minute: minute).date ?? .now },
                set: { let c = Calendar.current.dateComponents([.hour, .minute], from: $0); hour = c.hour ?? 21; minute = c.minute ?? 0 })
    }

    var body: some View {
        Form {
            Section {
                Toggle("Evening reminder", isOn: $on).tint(.sageStrong)
                if on {
                    DatePicker("Time", selection: time, displayedComponents: .hourAndMinute)
                    TextField("Cue, like \"After dinner\"", text: $cue)
                        .accessibilityIdentifier("cueField")
                }
            } footer: {
                Text(denied ? "Notifications are off for learn. Turn them on in iOS Settings." : "One reminder a day at most, skipped once you've reviewed that day.")
            }
        }
        .scrollContentBackground(.hidden)
        .scrollDismissesKeyboard(.interactively)
        .background(Color.bg)
        .navigationTitle("Reminder")
        .navigationBarTitleDisplayMode(.inline)
        .onChange(of: "\(on) \(hour) \(minute) \(cue)") { _, _ in
            Task { denied = !(await Reminder.refresh()) }
        }
    }
}
