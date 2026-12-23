import SwiftUI
import UserNotifications

/// A few notifications spread through the day, each asking one card that is due by then.
/// Off by default; while on, they replace the evening reminder. iOS doesn't tell a closed
/// app that a notification was ignored, so no more than two unanswered ones are ever queued
/// for a day: answering a card queues more of today's.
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
  struct Card: Equatable {
    var id: Int
    var prompt: String
    var due: Date
  }

  struct Ping: Codable, Equatable {
    var fire: Date
    var card: Int
    var prompt: String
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

  /// The pings to have queued at `now`. `sent`: today's that have already gone off;
  /// `answered`: how many of those an answered card has made up for. A time when no card
  /// will be due gets none, and a card is asked once a day at most. `cards` are in the order
  /// a session would serve them; one not queued for another day goes first.
  static func plan(
    now: Date, settings: Settings, sent: [Ping], answered: Int, cards: [Card],
    cal: Calendar = .current
  ) -> [Ping] {
    let today = Reminder.reviewDay(now, cal)
    var out: [Ping] = []
    for i in 0..<ahead {
      guard let day = cal.date(byAdding: .day, value: i, to: today) else { continue }
      var left = i == 0 ? quietAfter - max(0, sent.count - answered) : quietAfter
      var asked = Set(i == 0 ? sent.map(\.card) : [])
      for fire in times(on: day, settings, cal) where fire > now && left > 0 {
        let due = cards.filter { $0.due <= fire && !asked.contains($0.id) }
        let queued = Set((sent + out).map(\.card))
        guard let card = due.first(where: { !queued.contains($0.id) }) ?? due.first else {
          continue
        }
        out.append(Ping(fire: fire, card: card.id, prompt: card.prompt))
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

  /// The pings queued last, some of which have gone off since, and the answers of `day`.
  struct Log: Codable, Equatable {
    var pings: [Ping] = []
    var day = Date.distantPast
    var answered = 0

    /// Today's pings that have gone off, and how many of them are answered.
    func today(_ now: Date) -> (sent: [Ping], answered: Int) {
      let today = Reminder.reviewDay(now)
      let sent = pings.filter { $0.fire <= now && Reminder.reviewDay($0.fire) == today }
      return (sent, day == today ? answered : 0)
    }
  }

  static var log: Log {
    get {
      d.data(forKey: "onecard.log").flatMap { try? JSONDecoder().decode(Log.self, from: $0) }
        ?? Log()
    }
    set { d.set(try? JSONEncoder().encode(newValue), forKey: "onecard.log") }
  }

  /// The server took an answer to a card, in any session. It makes up for one ping that has
  /// gone off today; with none, there is nothing to save up for later.
  static func answered(now: Date = .now) {
    let (sent, before) = log.today(now)
    log.day = Reminder.reviewDay(now)
    log.answered = min(before + 1, sent.count)
  }

  // MARK: - Queueing, from Reminder's one-at-a-time queue

  /// Queue the pings again from the server's upcoming cards. When they can't be fetched, the
  /// pings already queued stay.
  @MainActor static func requeue(now: Date, client: (any SessionAPI)?) async {
    let s = settings
    let last = Calendar.current.date(byAdding: .day, value: ahead, to: now) ?? now
    guard let client, let cards = try? await client.upcoming(until: last, limit: 30) else { return }
    // Changed while the cards were on their way: the refresh for that change is next in line.
    guard on, s == settings else { return }
    let (sent, answered) = log.today(now)
    clear(now: now)
    for (i, ping) in plan(now: now, settings: s, sent: sent, answered: answered, cards: cards)
      .enumerated()
    {
      let content = UNMutableNotificationContent()
      content.title = "One card"
      content.body = String(RichText.inline(ping.prompt).characters)
      content.userInfo = ["card_id": ping.card]
      let when = Calendar.current.dateComponents(
        [.year, .month, .day, .hour, .minute], from: ping.fire)
      let trigger = UNCalendarNotificationTrigger(dateMatching: when, repeats: false)
      let request = UNNotificationRequest(
        identifier: "\(id).\(i)", content: content, trigger: trigger)
      if (try? await Reminder.center.add(request)) != nil { log.pings.append(ping) }
    }
  }

  /// Take back every ping still to come. Those that went off today still count.
  @MainActor static func clear(now: Date) {
    Reminder.center.removePendingNotificationRequests(
      withIdentifiers: (0..<ahead * quietAfter).map { "\(id).\($0)" })
    log.pings = log.today(now).sent
  }
}

/// A tapped ping, held until RootView opens its card: the tap can launch the app, before
/// there is any screen.
@MainActor
final class Taps: ObservableObject {
  static let shared = Taps()
  @Published var card: Int?

  /// Only a one-card ping names a card; the evening reminder just opens the app.
  func tapped(_ userInfo: [AnyHashable: Any]) {
    if let id = userInfo["card_id"] as? Int { card = id }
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
