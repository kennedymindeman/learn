import SwiftUI
import UserNotifications

/// A few notifications spread through the day, each asking one card that is due by then.
/// Off by default; while on, they replace the evening reminder. iOS doesn't tell a closed
/// app that a notification was ignored, so no more than two unanswered ones are ever queued
/// for a day: answering a card queues more of today's. Every change plans the whole queue
/// again from the last cards the server gave, so it needs no server to take effect.
enum OneCard {
  static let id = "learn.onecard"
  static let ahead = 7  // days queued at a time
  static let quietAfter = 2  // unanswered pings in a day
  /// Every hour the window can start or end at. All of them fall in one review day, which
  /// ends at 04:00.
  static let hours = 4...23
  static let perDayRange = 2...4

  struct Settings: Equatable {
    var perDay = 3
    var start = 10
    var end = 20

    var valid: Bool {
      start < end && hours.contains(start) && hours.contains(end) && perDayRange.contains(perDay)
    }

    static func hour(_ h: Int) -> String {
      DateComponents(calendar: .current, hour: h).date?
        .formatted(date: .omitted, time: .shortened) ?? ""
    }

    var summary: String { "\(perDay) a day, \(Self.hour(start)) to \(Self.hour(end))" }
  }

  /// A card due by the ping's time, from GET /reviews/upcoming.
  struct Card: Codable, Equatable {
    var id: Int
    var prompt: String
    var due: Date
  }

  /// A date on the wall calendar, the same one in every time zone.
  struct Day: Codable, Hashable {
    var year: Int
    var month: Int
    var day: Int

    init(_ date: Date, _ cal: Calendar) {
      let c = cal.dateComponents([.year, .month, .day], from: date)
      (year, month, day) = (c.year ?? 0, c.month ?? 0, c.day ?? 0)
    }
  }

  /// It goes off by the clock on the wall wherever the phone is then, so that is what is kept.
  struct Ping: Codable, Equatable {
    var day: Day
    var minute: Int
    var card: Int
    var prompt: String
    var answered = false

    init(_ fire: Date, _ card: Card, _ cal: Calendar = .current) {
      day = Day(fire, cal)
      minute = cal.component(.hour, from: fire) * 60 + cal.component(.minute, from: fire)
      self.card = card.id
      prompt = card.prompt
    }

    var when: DateComponents {
      DateComponents(
        year: day.year, month: day.month, day: day.day, hour: minute / 60, minute: minute % 60)
    }

    func fire(_ cal: Calendar = .current) -> Date { cal.date(from: when) ?? .distantPast }
  }

  // MARK: - What to queue

  /// A day's ping times by the clock on the wall, evenly from the start hour to the end hour.
  static func times(on day: Date, _ s: Settings, _ cal: Calendar = .current) -> [Date] {
    guard s.valid else { return [] }
    return (0..<s.perDay).compactMap { i in
      let minute = s.start * 60 + i * (s.end - s.start) * 60 / (s.perDay - 1)
      return cal.date(bySettingHour: minute / 60, minute: minute % 60, second: 0, of: day)
    }
  }

  /// The pings to have queued at `now`, given those that went off lately. The one rule for
  /// every day: no more than `perDay` in all, and no more than two without an answer. A time
  /// when no card will be due gets none, and a card is asked once a day at most. `cards` are
  /// in the order a session would serve them; one not queued for another day goes first.
  static func plan(
    now: Date, settings: Settings, sent: [Ping], cards: [Card], cal: Calendar = .current
  ) -> [Ping] {
    let today = Reminder.reviewDay(now, cal)
    var out: [Ping] = []
    for i in 0..<ahead {
      guard let date = cal.date(byAdding: .day, value: i, to: today) else { continue }
      let gone = sent.filter { $0.day == Day(date, cal) }
      var left = min(
        settings.perDay - gone.count, quietAfter - gone.filter { !$0.answered }.count)
      var asked = Set(gone.map(\.card))
      for fire in times(on: date, settings, cal) where fire > now && left > 0 {
        let due = cards.filter { $0.due <= fire && !asked.contains($0.id) }
        let queued = Set((sent + out).map(\.card))
        guard let card = due.first(where: { !queued.contains($0.id) }) ?? due.first else {
          continue
        }
        out.append(Ping(fire, card, cal))
        asked.insert(card.id)
        left -= 1
      }
    }
    return out
  }

  // MARK: - Saved

  static var d: UserDefaults { .standard }
  static var on: Bool { d.bool(forKey: "onecard.on") }
  static var settings: Settings {
    func int(_ key: String, _ standard: Int) -> Int {
      d.object(forKey: key) == nil ? standard : d.integer(forKey: key)
    }
    let s = Settings()
    return Settings(
      perDay: int("onecard.perDay", s.perDay), start: int("onecard.start", s.start),
      end: int("onecard.end", s.end))
  }

  /// The last cards the server gave, to plan from when it can't be reached. nil until it has
  /// given any since this was turned on; the evening reminder stays until then.
  static let cardsKey = "oneCardList"
  static var cards: [Card]? {
    get { d.data(forKey: cardsKey).flatMap { try? JSONDecoder().decode([Card].self, from: $0) } }
    set { d.set(newValue.flatMap { try? JSONEncoder().encode($0) }, forKey: cardsKey) }
  }

  struct Log: Codable, Equatable {
    /// Those iOS was given, by the number in their id.
    var queued: [Int: Ping] = [:]
    /// Those that went off in the last few days, oldest first.
    var sent: [Ping] = []
    var lastAttempt: Int?

    /// iOS doesn't say when a ping goes off, but then it no longer holds it. This phone's
    /// clock can't tell: on a trip west, a ping went off by a clock ahead of the one here.
    mutating func settle(pending: Set<String>, now: Date, _ cal: Calendar = .current) {
      var first = cal  // where each day starts first
      first.timeZone = TimeZone(secondsFromGMT: 14 * 3600) ?? cal.timeZone
      let gone = queued.filter { !pending.contains(OneCard.id($0.key)) }.map(\.value)
      sent += gone.filter { $0.fire(first) <= now }.sorted { $0.fire(cal) < $1.fire(cal) }
      sent.removeAll { $0.fire(cal) < now.addingTimeInterval(-3 * 86400) }
      queued = queued.filter { pending.contains(OneCard.id($0.key)) }
    }

    /// An answer makes up for one ping that went off; with none, there is nothing to save up
    /// for later. An answer sent twice counts once.
    mutating func answer(attempt: Int) {
      guard attempt != lastAttempt else { return }
      lastAttempt = attempt
      if let i = sent.lastIndex(where: { !$0.answered }) { sent[i].answered = true }
    }
  }

  static var log: Log {
    get {
      d.data(forKey: "onecard.log").flatMap { try? JSONDecoder().decode(Log.self, from: $0) }
        ?? Log()
    }
    set { d.set(try? JSONEncoder().encode(newValue), forKey: "onecard.log") }
  }

  static func id(_ i: Int) -> String { "\(id).\(i)" }

  /// The server took an answer to a card, in any session.
  @MainActor @discardableResult
  static func answered(_ card: Int?, attempt: Int, now: Date? = nil) -> Task<Void, Never> {
    Reminder.inTurn {
      cards = cards?.filter { $0.id != card }  // not due again until the server says so
      var l = log
      l.settle(pending: await Reminder.center.pendingIds(), now: now ?? .now)
      l.answer(attempt: attempt)
      log = l
    }
  }

  // MARK: - Queueing, in Reminder's turn

  /// Take back every ping still to come. Those that went off still count.
  @MainActor static func clear(now: Date) async {
    var l = log
    l.settle(pending: await Reminder.center.pendingIds(), now: now)
    l.queued = [:]
    Reminder.center.removePendingNotificationRequests(
      withIdentifiers: (0..<ahead * quietAfter).map { id($0) })
    log = l
  }

  @MainActor static func queue(_ cards: [Card], now: Date) async {
    let pings = plan(now: now, settings: settings, sent: log.sent, cards: cards)
    for (i, ping) in pings.enumerated() {
      let content = UNMutableNotificationContent()
      content.title = "One card"
      content.body = String(RichText.inline(ping.prompt).characters)
      content.userInfo = ["card_id": ping.card]
      let trigger = UNCalendarNotificationTrigger(dateMatching: ping.when, repeats: false)
      let request = UNNotificationRequest(identifier: id(i), content: content, trigger: trigger)
      log.queued[i] = ping
      if (try? await Reminder.center.add(request)) == nil { log.queued[i] = nil }
    }
  }
}

/// A tapped ping or an opened course link, held until RootView opens it: the tap can launch
/// the app, before there is any screen.
@MainActor
final class Taps: ObservableObject {
  static let shared = Taps()
  @Published var card: Int?
  @Published private(set) var course = false

  /// Only a one-card ping names a card; the evening reminder just opens the app.
  func tapped(_ userInfo: [AnyHashable: Any]) {
    if let id = userInfo["card_id"] as? Int { card = id }
  }

  func opened(_ url: URL) { if CourseSite.isLink(url) { course = true } }

  /// Whether to open the course now. An open session keeps the link until it closes; an open
  /// course is what the link asked for.
  func takeCourse(over cover: Cover?) -> Bool {
    if case .session = cover { return false }
    defer { course = false }
    return course && cover == nil
  }
}

final class AppDelegate: NSObject, UIApplicationDelegate, UNUserNotificationCenterDelegate {
  /// Set before launch ends, or iOS drops the tap that launched the app.
  func application(
    _ application: UIApplication,
    didFinishLaunchingWithOptions options: [UIApplication.LaunchOptionsKey: Any]? = nil
  ) -> Bool {
    UNUserNotificationCenter.current().delegate = self
    return true
  }

  nonisolated func userNotificationCenter(
    _ center: UNUserNotificationCenter, didReceive response: UNNotificationResponse,
    withCompletionHandler done: @escaping () -> Void
  ) {
    let info = response.notification.request.content.userInfo
    DispatchQueue.main.async {
      Taps.shared.tapped(info)
      done()
    }
  }
}

/// Keeps the app running while it queues pings on its way to the background.
@MainActor
final class BackgroundTime {
  private var id = UIBackgroundTaskIdentifier.invalid

  init() { id = UIApplication.shared.beginBackgroundTask { [weak self] in self?.end() } }

  func end() {
    guard id != .invalid else { return }
    UIApplication.shared.endBackgroundTask(id)
    id = .invalid
  }
}
