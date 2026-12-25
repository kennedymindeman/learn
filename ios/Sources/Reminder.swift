import SwiftUI
import UserNotifications

/// The parts of UNUserNotificationCenter the reminder uses, so tests can stand in for it.
protocol ReminderCenter {
  func requestAuthorization(options: UNAuthorizationOptions) async throws -> Bool
  func add(_ request: UNNotificationRequest) async throws
  func removePendingNotificationRequests(withIdentifiers: [String])
  func pendingIds() async -> Set<String>
}

extension UNUserNotificationCenter: ReminderCenter {
  func pendingIds() async -> Set<String> {
    Set(await pendingNotificationRequests().map(\.identifier))
  }
}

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
  static var on: Bool {
    d.object(forKey: "reminder.on") == nil ? true : d.bool(forKey: "reminder.on")
  }
  static var hour: Int {
    d.object(forKey: "reminder.hour") == nil ? 21 : d.integer(forKey: "reminder.hour")
  }
  static var minute: Int {
    d.object(forKey: "reminder.minute") == nil ? 30 : d.integer(forKey: "reminder.minute")
  }

  static var time: String {
    DateComponents(calendar: .current, hour: hour, minute: minute).date?.formatted(
      date: .omitted, time: .shortened) ?? ""
  }

  static var summary: String {
    if OneCard.on { return "One card, \(OneCard.settings.perDay) a day" }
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
  static func fireDates(
    now: Date, hour: Int, minute: Int, reviewedToday: Bool, cal: Calendar = .current
  ) -> [Date] {
    let today = reviewDay(now, cal)
    return (0..<ahead).compactMap { i in
      guard let day = cal.date(byAdding: .day, value: i, to: today),
        let fire = cal.date(bySettingHour: hour, minute: minute, second: 0, of: day),
        fire > now, !(reviewedToday && reviewDay(fire, cal) == today)
      else { return nil }
      return fire
    }
  }

  /// Whether he has reviewed in today's review day, from GET /today.
  static func setReviewed(_ yes: Bool, now: Date = .now) {
    d.set(yes ? reviewDay(now).timeIntervalSince1970 : 0, forKey: "reminder.reviewedDay")
  }

  /// Skip tonight's once the server counts a review today. Called as grades land and as the
  /// app comes and goes, not only when Today reloads. One-card pings are queued again each time.
  @MainActor static func check(_ client: any SessionAPI) async {
    let reviewed = (try? await client.today())?.reviewedToday == true
    if reviewed { setReviewed(true) }
    guard reviewed || OneCard.on else { return }
    await refresh(client)
  }

  @MainActor private static var queue: Task<Void, Never>?

  /// One change to the queue at a time, in the order asked for. Nothing in it waits for the
  /// server or for him.
  @MainActor @discardableResult
  static func inTurn(_ work: @escaping @MainActor () async -> Void) -> Task<Void, Never> {
    let before = queue
    let task = Task { @MainActor in
      await before?.value
      await work()
    }
    queue = task
    return task
  }

  @MainActor private static var asks = 0
  @MainActor private static var landed = 0

  /// Queue the reminders again from the current settings. False when notifications are
  /// turned off for learn in iOS Settings. Removing and adding run one call at a time, so an
  /// earlier call still queueing can't add tonight's back after a later one saw the review;
  /// the permission ask comes first, so a prompt left open doesn't hold the calls after it.
  /// One-card pings are queued at once from the saved cards, then again if `client` has newer.
  @MainActor @discardableResult
  static func refresh(_ client: (any SessionAPI)? = nil, now: Date? = nil) async -> Bool {
    var allowed = true
    if on || OneCard.on {
      allowed = (try? await center.requestAuthorization(options: [.alert, .sound])) == true
    }
    await inTurn { await requeue(now: now ?? .now, allowed: allowed) }.value
    guard allowed, OneCard.on, let client else { return allowed }
    asks += 1
    let ask = asks
    let until = (now ?? .now).addingTimeInterval(Double(OneCard.ahead) * 86400)
    // Turned off, or a later ask answered, while these were on their way: not these.
    guard let cards = try? await client.upcoming(until: until, limit: 30), OneCard.on, ask > landed
    else { return allowed }
    landed = ask
    OneCard.cards = cards
    await inTurn { await requeue(now: now ?? .now, allowed: allowed) }.value
    return allowed
  }

  @MainActor private static func requeue(now: Date, allowed: Bool) async {
    center.removePendingNotificationRequests(
      withIdentifiers: [id] + (0..<ahead).map { "\(id).\($0)" })
    await OneCard.clear(now: now)
    if !OneCard.on { OneCard.cards = nil }  // old by the time it is on again
    if allowed, OneCard.on, let cards = OneCard.cards {
      return await OneCard.queue(cards, now: now)
    }
    guard on, allowed else { return }
    let cue = d.string(forKey: "reminder.cue") ?? ""
    let reviewed = d.double(forKey: "reminder.reviewedDay") == reviewDay(now).timeIntervalSince1970
    let cal = Calendar.current
    for (i, fire) in fireDates(now: now, hour: hour, minute: minute, reviewedToday: reviewed)
      .enumerated()
    {
      let content = UNMutableNotificationContent()
      content.title = cue.isEmpty ? "Time to learn something?" : cue
      content.body = bodies[(cal.ordinality(of: .day, in: .era, for: fire) ?? 0) % bodies.count]
      let when = cal.dateComponents([.year, .month, .day, .hour, .minute], from: fire)
      let trigger = UNCalendarNotificationTrigger(dateMatching: when, repeats: false)
      try? await center.add(
        UNNotificationRequest(identifier: "\(id).\(i)", content: content, trigger: trigger))
    }
  }
}

struct ReminderView: View {
  var client: any SessionAPI
  @AppStorage("reminder.on") private var on = true
  @AppStorage("reminder.hour") private var hour = 21
  @AppStorage("reminder.minute") private var minute = 30
  @AppStorage("reminder.cue") private var cue = ""
  @AppStorage("onecard.on") private var oneCard = false
  @AppStorage("onecard.perDay") private var perDay = OneCard.Settings().perDay
  @AppStorage("onecard.start") private var start = OneCard.Settings().start
  @AppStorage("onecard.end") private var end = OneCard.Settings().end
  @AppStorage(OneCard.cardsKey) private var cards: Data?
  /// The hours on screen: saved only once the end is after the start.
  @State private var window = OneCard.settings
  @State private var denied = false

  static let off = "Notifications are off for learn. Turn them on in iOS Settings."

  var oneCardNote: String {
    if oneCard && !window.valid {
      return "Pick an end time after the start. Until then, your last times stay."
    }
    if oneCard && denied { return Self.off }
    if oneCard && cards == nil {
      return "Waiting for the server to send your cards. "
        + (on ? "The evening reminder stays until they come." : "Nothing will ask until they come.")
    }
    return
      "Each notification asks one card that's due. After two without an answer, it stays quiet until you answer a card or the next day starts."
  }

  var eveningNote: String {
    if oneCard && cards != nil { return "Waits while one card at a time is on." }
    return denied ? Self.off : "One reminder a day at most, skipped once you've reviewed that day."
  }

  func hourPicker(_ title: String, _ hour: Binding<Int>) -> some View {
    Picker(title, selection: hour) {
      ForEach(Array(OneCard.hours), id: \.self) { Text(OneCard.Settings.hour($0)).tag($0) }
    }
  }

  var time: Binding<Date> {
    Binding(
      get: { DateComponents(calendar: .current, hour: hour, minute: minute).date ?? .now },
      set: {
        let c = Calendar.current.dateComponents([.hour, .minute], from: $0)
        hour = c.hour ?? 21
        minute = c.minute ?? 0
      })
  }

  var body: some View {
    Form {
      Section {
        Toggle("One card at a time", isOn: $oneCard).tint(.sageStrong)
          .accessibilityIdentifier("oneCardToggle")
        if oneCard {
          Picker("Cards a day", selection: $perDay) {
            ForEach(Array(OneCard.perDayRange), id: \.self) { Text("\($0)").tag($0) }
          }
          .accessibilityIdentifier("oneCardPerDay")
          hourPicker("From", $window.start).accessibilityIdentifier("oneCardStart")
          hourPicker("Until", $window.end).accessibilityIdentifier("oneCardEnd")
        }
      } footer: {
        Text(oneCardNote).accessibilityIdentifier("oneCardNote")
      }
      Section {
        Toggle("Evening reminder", isOn: $on).tint(.sageStrong)
        if on {
          DatePicker("Time", selection: time, displayedComponents: .hourAndMinute)
          TextField("Cue, like \"After dinner\"", text: $cue)
            .accessibilityIdentifier("cueField")
        }
      } footer: {
        Text(eveningNote)
      }
      .disabled(oneCard)
    }
    .scrollContentBackground(.hidden)
    .scrollDismissesKeyboard(.interactively)
    .background(Color.bg)
    .navigationTitle("Reminder")
    .navigationBarTitleDisplayMode(.inline)
    .onChange(of: window) { _, w in
      if w.valid { (start, end) = (w.start, w.end) }
    }
    .onChange(of: "\(on) \(hour) \(minute) \(cue) \(oneCard) \(perDay) \(start) \(end)") { _, _ in
      Task { denied = !(await Reminder.refresh(client)) }
    }
  }
}
