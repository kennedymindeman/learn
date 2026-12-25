import Foundation

@testable import Learn

struct SeededNumbers: RandomNumberGenerator {
  var state: UInt64
  mutating func next() -> UInt64 {  // SplitMix64
    state &+= 0x9E37_79B9_7F4A_7C15
    var z = state
    z = (z ^ (z >> 30)) &* 0xBF58_476D_1CE4_E5B9
    z = (z ^ (z >> 27)) &* 0x94D0_49BB_1331_11EB
    return z ^ (z >> 31)
  }
}

/// A phone over weeks of random answers, settings changes, outages and trips, using the real
/// rule (OneCard.plan and Log). It keeps its own record of what went off, and `problems` says
/// where that broke a promise.
struct OneCardSim {
  static let zones = [
    "America/Chicago", "Europe/London", "Asia/Tokyo", "America/Los_Angeles", "Pacific/Honolulu",
    "Pacific/Kiritimati", "Asia/Kolkata",
  ]

  var random: SeededNumbers
  var cal = Calendar(identifier: .gregorian)
  /// Late October, so a DST change is in every run.
  var now = Date(timeIntervalSince1970: 1_792_900_800)
  var on = true
  var settings = OneCard.Settings()
  var log = OneCard.Log()
  var cards: [OneCard.Card]?
  var pending: [Int: OneCard.Ping] = [:]
  var serverUp = true
  var attempts = 0
  var lastTrip = Date.distantPast

  struct DayRecord {
    var cards: [Int] = []
    var unanswered = 0
  }
  var days: [OneCard.Day: DayRecord] = [:]
  var problems: [String] = []
  var delivered = 0

  init(seed: UInt64) {
    random = SeededNumbers(state: seed)
    cal.timeZone = TimeZone(identifier: Self.zones[0])!
  }

  static func run(seed: UInt64, steps: Int = 200) -> OneCardSim {
    var sim = OneCardSim(seed: seed)
    sim.open()
    for _ in 0..<steps { sim.step() }
    return sim
  }

  mutating func step() {
    switch Int.random(in: 0..<20, using: &random) {
    case 0..<9: wait(minutes: Int.random(in: 1...600, using: &random))
    case 9..<14: answer()
    case 14: open()
    case 15, 16: changeSettings()
    case 17: serverUp.toggle()
    case 18: travel()
    default:
      on.toggle()
      open()
    }
  }

  mutating func wait(minutes: Int) {
    let end = now.addingTimeInterval(Double(minutes) * 60)
    // One whose time was already past, skipped by a trip, never goes off.
    let due = pending.filter { $0.value.fire(cal) > now && $0.value.fire(cal) <= end }
    for (i, ping) in due.sorted(by: { $0.value.fire(cal) < $1.value.fire(cal) }) {
      pending[i] = nil
      delivered += 1
      var day = days[ping.day] ?? DayRecord()
      if day.cards.contains(ping.card) { problems.append("card \(ping.card) twice on \(ping.day)") }
      day.cards.append(ping.card)
      day.unanswered += 1
      if day.cards.count > settings.perDay {
        problems.append("\(day.cards.count) on \(ping.day), chose \(settings.perDay)")
      }
      if day.unanswered > 2 { problems.append("\(day.unanswered) unanswered on \(ping.day)") }
      if !on { problems.append("a ping while off") }
      days[ping.day] = day
    }
    now = end
  }

  /// As Reminder.refresh: at once from the saved cards, then again if the server answers.
  mutating func open() {
    replan()
    guard on, serverUp else { return }
    let many = Bool.random(using: &random)
    cards = (0..<(many ? 30 : Int.random(in: 0...4, using: &random))).map { i in
      let wait = many ? -1 : Double.random(in: -24...72, using: &random)
      return OneCard.Card(
        id: Int.random(in: 1...200, using: &random) * 100 + i, prompt: "Q",
        due: now.addingTimeInterval(wait * 3600))
    }
    replan()
  }

  mutating func settle() {
    log.settle(pending: Set(pending.keys.map { OneCard.id($0) }), now: now, cal)
  }

  mutating func replan() {
    settle()
    if !on { cards = nil }
    let plan =
      on
      ? OneCard.plan(now: now, settings: settings, sent: log.sent, cards: cards ?? [], cal: cal)
      : []
    pending = Dictionary(uniqueKeysWithValues: plan.enumerated().map { ($0.offset, $0.element) })
    log.queued = pending

    let allowed = OneCard.times(on: now, settings, cal).map {
      cal.component(.hour, from: $0) * 60 + cal.component(.minute, from: $0)
    }
    for ping in plan {
      if !allowed.contains(ping.minute) { problems.append("\(ping.minute) isn't a chosen time") }
      let card = cards?.first { $0.id == ping.card }
      if card.map({ $0.due <= ping.fire(cal) }) != true { problems.append("nothing due then") }
    }
    // Quiet only when it should be. After a trip it may be quieter.
    guard on, let cards, cards.count > 20, now.timeIntervalSince(lastTrip) > 4 * 86400 else {
      return
    }
    let today = Reminder.reviewDay(now, cal)
    let key = OneCard.Day(today, cal)
    let day = days[key] ?? DayRecord()
    let want = min(
      OneCard.times(on: today, settings, cal).filter { $0 > now }.count,
      max(0, min(settings.perDay - day.cards.count, 2 - day.unanswered)))
    let got = plan.filter { $0.day == key }.count
    if got != want { problems.append("\(got) queued for \(key), want \(want)") }
  }

  mutating func answer() {
    guard serverUp else { return }
    settle()
    attempts += 1
    let resent = Bool.random(using: &random)
    for _ in 0..<(resent ? 2 : 1) { log.answer(attempt: attempts) }
    let today = OneCard.Day(Reminder.reviewDay(now, cal), cal)
    for day in days.keys where (days[day]?.unanswered ?? 0) > 0 {
      // Any other day's count only matters around the date line, where an answer may go to
      // either of the two days.
      if day == today || now.timeIntervalSince(lastTrip) < 4 * 86400 { days[day]?.unanswered -= 1 }
    }
    open()
  }

  mutating func changeSettings() {
    let start = Int.random(in: 4...22, using: &random)
    settings = OneCard.Settings(
      perDay: Int.random(in: 2...4, using: &random), start: start,
      end: Int.random(in: (start + 1)...23, using: &random))
    open()
  }

  /// Hours in the air, then another zone. A ping whose time the clock jumped over is lost or
  /// stays queued for nothing: iOS doesn't say which.
  mutating func travel() {
    wait(minutes: Int.random(in: 0...900, using: &random))
    cal.timeZone = TimeZone(identifier: Self.zones.randomElement(using: &random)!)!
    lastTrip = now
    if Bool.random(using: &random) { pending = pending.filter { $0.value.fire(cal) > now } }
    if Bool.random(using: &random) { open() }
  }
}
