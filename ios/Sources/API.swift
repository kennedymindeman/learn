import Foundation
import UIKit

enum APIError: LocalizedError {
  case badURL(String)
  case status(Int, String)
  /// Grading gave up on this attempt; he must grade it before moving on (HTTP 409).
  case needsGrade(Int)
  /// The question already has this attempt: an answer resent after a lost response.
  case answered(Int)
  /// The book already has a vocab card for this word: that card (HTTP 409).
  case exists(Int)

  var errorDescription: String? {
    switch self {
    case .badURL(let s): return "Bad server address: \(s)"
    case .status(_, let text): return text
    case .needsGrade: return "Pick a grade to move on."
    case .answered: return "That answer was already saved."
    case .exists: return "You already have a card for this word."
    }
  }
}

// MARK: - Payloads (snake_case on the wire)

struct Segment: Codable, Equatable {
  var title: String
  var share: Double
}

struct LessonBar: Codable, Equatable {
  var lessonId: Int
  var title: String
  var segments: [Segment]
  /// On Today's bar: "now", or "tomorrow" when the review cap or the budget holds it back.
  var opens: String?
  /// On Today's bar: the review-time budget and the forecast it was weighed against.
  var budget: Budget?

  /// The item being taught: the last one that has started. Items never interleave.
  var current: Int { segments.lastIndex { $0.share > 0 } ?? 0 }
  var share: Double {
    segments.isEmpty ? 0 : segments.map(\.share).reduce(0, +) / Double(segments.count)
  }
}

/// The gate between lessons (session.fits): the busiest coming week's forecast daily review
/// time, with this lesson's or break's new cards, against a budget that follows how often
/// due reviews get done. On Progress, the budget alone, with no forecast.
struct Budget: Codable, Equatable {
  var minutes: Int
  var reason: String
  var forecast: Forecast?

  /// The budget, why it last changed, and the forecast's working with `what`'s cards,
  /// until numbers are tappable (learn#66).
  func summary(_ what: String) -> String {
    "Review budget: \(minutes) min a day. \(reason)"
      + (forecast.map { " Forecast with \(what): \($0.working)" } ?? "")
  }
}

/// Minutes and their working only, never a count of cards (the API's no_counts rule).
struct Forecast: Codable, Equatable {
  var minutes: Int  // a day, in the busiest week of the next four
  var secondsPerReview: Int
  var weekFrom: String  // that week's first day, yyyy-MM-dd

  /// The working behind `minutes`, until numbers are tappable (learn#66).
  var working: String {
    "about \(minutes) min a day in the busiest week ahead (from \(weekFrom)), at \(secondsPerReview) s a review."
  }
}

/// One answer of `POST /sessions/{id}/next`: a step, or `done` when nothing is left now.
struct Step: Codable, Equatable {
  var done: Bool?
  var sessionId: Int?
  var stepId: Int?
  var kind: String?  // explain | example | synthesis | question
  var body: String?
  var cardId: Int?
  var prompt: String?
  var type: String?  // free | exact | mc
  var options: [String]?
  var lesson: Bool?
  var finalBlock: Bool?
  var retry: Bool?
  /// A guess before the card that teaches it: one tap among `options`, not scored.
  var guess: Bool?
  /// A section break's part: line_finish | recall | line_who | line_why | concept | preview.
  var role: String?
  /// A guess whose answer waits until its section is read.
  var held: Bool?
  /// The break's step that shows his guesses beside their answers (kind "guesses").
  var guesses: [CheckedGuess]?
  var reviewMinutes: Int
  var lessonMinutes: Int
  var lessonBar: LessonBar?
  /// Done, but a read section's break isn't: its words step waits on a grade, a retry or
  /// another live break. Asked again until it comes.
  var breakWaiting: Bool?
  /// A book card's book title, for its header.
  var book: String?

  var isQuestion: Bool { kind == "question" }
  var isGuess: Bool { isQuestion && guess == true }

  /// The same question served again as another step, so an answer to one answers the other.
  func asksAgain(_ old: Step) -> Bool {
    isQuestion && cardId != nil && cardId == old.cardId && prompt == old.prompt
      && type == old.type && options == old.options && !isGuess && !old.isGuess
  }

  var isReading: Bool { ["explain", "example", "synthesis"].contains(kind ?? "") }
}

/// A guess made before reading a section, beside its answer at the section's break.
struct CheckedGuess: Codable, Equatable {
  var prompt: String
  var guess: String
  var answer: String
  /// A pick: whether it was the answer. A typed guess: nil.
  var right: Bool?
}

/// One way of telling a card again after "I don't get this".
struct Retelling: Codable, Equatable {
  var title: String
  var text: String
  /// scenario | analogy | prerequisite | why | wrong | rewrite | deeper | answer, or a card
  /// offered to add: background | contrast
  var kind: String
  /// The reply it came in and its place there, for "This helped" and adding a card.
  var confusionId: Int?
  var index: Int?
  var helped: Bool?
  /// Slower takes built on it, from "Closer, but still lost".
  var deeper: [Retelling]?
  /// A card offered: `text` is its question, this its answer.
  var answer: String?
  /// The offered card is in his reviews.
  var added: Bool?
  /// A rewording of a card that asks two things: says it's flagged to be split.
  var note: String?

  var isCard: Bool { answer != nil }
}

/// The reply to "I don't get this": its sections, and, for "I don't know the answer" before
/// answering, the miss the server recorded, shown like a submitted answer.
struct Confused: Equatable {
  var sections: [Retelling]
  var submitted: Submitted?
  /// The miss is recorded but the explanation failed: why.
  var error: String?
}

struct Submitted: Codable, Equatable {
  var attemptId: Int
  /// nil for a guess whose answer waits until its section is read.
  var reference: String?
  var explanation: String
}

struct IdeaUnit: Codable, Equatable {
  var unit: String
  var present: Bool
}

extension IdeaUnit {
  /// Lenient: a malformed mark decodes as an empty unit (dropped by `Feedback.marks`)
  /// rather than failing the whole feedback.
  init(from decoder: Decoder) throws {
    enum K: String, CodingKey { case unit, present }
    let c = try? decoder.container(keyedBy: K.self)
    unit = (try? c?.decode(String.self, forKey: .unit)) ?? ""
    present = (try? c?.decode(Bool.self, forKey: .present)) ?? false
  }
}

/// One question on a close answer, asked before its result shows.
struct FollowUp: Codable, Equatable {
  var question: String
  /// His reply, as recorded.
  var answer: String?
  var status: String  // open | checking | right | wrong | failed | skipped
}

struct Feedback: Codable, Equatable {
  var attemptId: Int
  var gradeStatus: String  // pending | done | failed
  var proposed: String?
  var final: String?
  var needsGrade: Bool
  var applied: Bool
  var note: String?
  var ideaUnits: [IdeaUnit]?
  /// The answer as recorded and graded.
  var answer: String?
  var reference: String?
  var explanation: String
  var incomplete: Bool?
  /// correct | incorrect. nil without a grade and while a follow-up is open or being checked.
  /// An older server may say almost, or nothing.
  var result: String?
  /// Ideas he left out that the question didn't ask for: an addition, not a correction.
  var details: [String]?
  var probe: FollowUp?

  /// The server is still working on it: ask again.
  var settling: Bool { gradeStatus == "pending" || probe?.status == "checking" }

  /// The grader's well-formed marks.
  var marks: [IdeaUnit] { (ideaUnits ?? []).filter { !$0.unit.isEmpty } }
}

/// An answer the grader gave up on after he moved on; its card waits for his grade.
struct Ungraded: Codable, Equatable, Identifiable {
  var attemptId: Int
  var prompt: String
  var answer: String
  var reference: String
  var explanation: String
  var note: String?
  var id: Int { attemptId }
}

/// What the done screen offers for the pieces a lesson left over.
enum FollowUpCard: Equatable {
  case hidden, offer, writing
  case failed(String)
  case start, tomorrow, later

  init(leftover: [String], followUp: LessonStatus?) {
    guard !leftover.isEmpty else {
      self = .hidden
      return
    }
    guard let f = followUp else {
      self = .offer
      return
    }
    switch (f.status, f.opens) {
    case ("generating", _): self = .writing
    case ("failed", _): self = .failed(f.error ?? "unknown error")
    case (_, "now"): self = .start
    case (_, "tomorrow"): self = .tomorrow
    case (_, "later"): self = .later
    default: self = .hidden  // its cards were all served already
    }
  }
}

/// GET /reviews/upcoming: a card a session would serve by `due`, an ISO 8601 time.
struct Upcoming: Codable, Equatable {
  var cardId: Int
  var prompt: String
  var due: String

  /// nil for a time that can't be read. ISO8601DateFormatter takes no microseconds.
  var card: OneCard.Card? {
    let whole = due.replacingOccurrences(of: #"\.\d+"#, with: "", options: .regularExpression)
    return ISO8601DateFormatter().date(from: whole).map {
      OneCard.Card(id: cardId, prompt: prompt, due: $0)
    }
  }
}

/// GET /today: the daily streak. A day ends at 04:00 local.
struct TodayStatus: Codable, Equatable {
  var reviewedToday: Bool
  var streak: Int
  var freezes: Int
}

struct Pause: Codable, Equatable, Identifiable {
  var id: Int
  var start: String
  var end: String
}

struct Learned: Codable, Equatable, Identifiable {
  var cardId: Int
  var prompt: String
  var source: String
  var id: Int { cardId }
}

struct Progress: Codable, Equatable {
  var pauses: [Pause]
  var learned: [Learned]
  var reviewMinutes: Int
  var lessonMinutes: Int
  var lessonBar: LessonBar?
  /// Today's review budget and why it last changed, lesson or not.
  var budget: Budget?
}

struct LessonStatus: Codable, Equatable {
  var lessonId: Int
  var status: String  // generating | ready | failed
  var error: String?
  /// Essential pieces past what one lesson teaches, left for a follow-up lesson.
  var leftoverPieces: [String]?
  /// The lesson already begun on those pieces, if any.
  var followUp: Int?
  /// "now", "tomorrow" (reviews are behind or there's no room in the budget), or nil
  /// when nothing is left.
  var opens: String?
}

/// What a session needs from the server; the seam SessionModel's tests fake.
protocol SessionAPI {
  /// With `section`, that book section's break instead of a normal session.
  func startSession(replacing old: Int?, section: Int?) async throws -> Int
  /// A session of one review: `card` if it can still be reviewed, else the next one due.
  func startOneCard(replacing old: Int?, card: Int?) async throws -> Int
  /// The cards due by `until`, in the order a session would serve them. Serves nothing.
  func upcoming(until: Date, limit: Int) async throws -> [OneCard.Card]
  func endSession(_ id: Int) async throws
  /// Whether the server still has the session: a 404 from a session call may be about
  /// something else, such as a card.
  func sessionExists(_ id: Int) async throws -> Bool
  /// `leaving`: the step on screen, nil before the first. A server that already served a later
  /// one, whose reply was lost, gives that one again.
  func next(_ session: Int, leaving: Int?) async throws -> Step
  func submit(_ session: Int, step: Int, answer: String, client: [String: Any]) async throws
    -> Submitted
  func feedback(_ attempt: Int) async throws -> Feedback
  /// His reply to the attempt's follow-up question. The server takes one, and refuses any other.
  func answerFollowUp(_ attempt: Int, _ answer: String) async throws -> Feedback
  func grade(_ attempt: Int, _ grade: String, client: [String: Any]) async throws -> Feedback
  func editCard(_ id: Int, _ fields: [String: String]) async throws
  func confusing(_ step: Int, _ body: [String: String]) async throws -> Confused
  func helped(_ confusion: Int, index: Int) async throws
  func addCard(_ confusion: Int, index: Int) async throws
  func lesson(_ id: Int) async throws -> LessonStatus
  func continueLesson(from id: Int) async throws -> LessonStatus
  func needsGrade() async throws -> [Ungraded]
  func today() async throws -> TodayStatus
  func transcribe(_ step: Int, wav: Data) async throws -> String
}

extension APIClient: SessionAPI {}

// MARK: - Client

/// The unit tests run inside the real app, whose saved or default server can be a real one.
enum TestHost {
  static var active: Bool {
    ProcessInfo.processInfo.environment["XCTestConfigurationFilePath"] != nil
      || NSClassFromString("XCTestCase") != nil
  }

  /// In a test host only names that can't exist (RFC 6761), which tests answer themselves.
  static func mayReach(_ url: URL) -> Bool {
    !active || url.host()?.hasSuffix(".invalid") == true
  }
}

struct APIClient {
  var baseURL: String

  static let defaultBaseURL = "https://learn.kennedymindeman.dev"

  static let decoder: JSONDecoder = {
    let d = JSONDecoder()
    d.keyDecodingStrategy = .convertFromSnakeCase
    return d
  }()

  func progress() async throws -> Progress { try await call("GET", "progress") }

  func today() async throws -> TodayStatus { try await call("GET", "today") }

  /// Nil when no course is active.
  func course() async throws -> Course? {
    struct Active: Decodable { var course: Course? }
    let a: Active = try await call("GET", "course")
    return a.course
  }

  /// The phone's timezone, in call()'s X-Timezone header: the server stores it from a
  /// POST only, so this goes first when only GETs follow, as on Today after a trip.
  func sendTimezone() async throws {
    struct Zone: Decodable { var timezone: String? }
    let _: Zone = try await call("POST", "timezone")
  }

  /// `requestId`: the same for a resend, so a lost response doesn't make two lessons.
  func startLesson(_ target: String, requestId: String) async throws -> LessonStatus {
    try await call("POST", "lessons", ["target": target, "request_id": requestId])
  }

  func needsGrade() async throws -> [Ungraded] {
    struct List: Decodable { var attempts: [Ungraded] }
    let l: List = try await call("GET", "attempts?needs_grade=1")
    return l.attempts
  }

  func lesson(_ id: Int) async throws -> LessonStatus { try await call("GET", "lessons/\(id)") }

  /// A follow-up lesson on the pieces lesson `id` left over (also answers 202).
  func continueLesson(from id: Int) async throws -> LessonStatus {
    try await call("POST", "lessons", ["continue_from": id])
  }

  struct Started: Decodable { var sessionId: Int }

  func startSession(replacing old: Int?, section: Int?) async throws -> Int {
    var body: [String: Any] = [:]
    body["replaces"] = old
    body["section"] = section
    let s: Started = try await call("POST", "sessions", body)
    return s.sessionId
  }

  func startOneCard(replacing old: Int?, card: Int?) async throws -> Int {
    var body: [String: Any] = ["single": true]
    body["replaces"] = old
    body["card_id"] = card
    let s: Started = try await call("POST", "sessions", body)
    return s.sessionId
  }

  func upcoming(until: Date, limit: Int) async throws -> [OneCard.Card] {
    struct List: Decodable { var cards: [Upcoming] }
    // A plus sign in a query reads as a space.
    let time = until.ISO8601Format().replacingOccurrences(of: "Z", with: "%2B00:00")
    let l: List = try await call("GET", "reviews/upcoming?until=\(time)&limit=\(limit)")
    let cards = l.cards.compactMap(\.card)
    // Not one time could be read: that isn't "nothing due".
    if cards.isEmpty, !l.cards.isEmpty { throw URLError(.cannotParseResponse) }
    return cards
  }

  func books() async throws -> [Book] {
    struct List: Decodable { var books: [Book] }
    let l: List = try await call("GET", "books")
    return l.books
  }

  /// `chapter`: the last chapter he finished, in the source text's numbering (0: none).
  /// With `join`, every section the move passes counts as read without its break, when
  /// none is passed yet: joining the book mid-way.
  func moveBookmark(_ book: Int, to chapter: Int, join: Bool = false) async throws -> Book {
    try await call(
      "POST", "books/\(book)/bookmark",
      join ? ["chapter": chapter, "join": true] : ["chapter": chapter])
  }

  func endSession(_ id: Int) async throws {
    struct Ended: Decodable { var ended: Bool }
    let _: Ended = try await call("POST", "sessions/\(id)/end")
  }

  /// GET /sessions/{id}: false only on its own 404, "no such session". Any other failure,
  /// an unknown route on an older server included, is thrown.
  func sessionExists(_ id: Int) async throws -> Bool {
    struct Found: Decodable { var sessionId: Int }
    do {
      let _: Found = try await call("GET", "sessions/\(id)")
      return true
    } catch APIError.status(404, Self.noSession) {
      return false
    }
  }

  static let noSession = "no such session"

  func next(_ session: Int, leaving: Int?) async throws -> Step {
    try await call(
      "POST", "sessions/\(session)/next", ["leaving": leaving.map { $0 as Any } ?? NSNull()])
  }

  func submit(_ session: Int, step: Int, answer: String, client: [String: Any]) async throws
    -> Submitted
  {
    try await call(
      "POST", "sessions/\(session)/attempts",
      ["step_id": step, "answer": answer, "client": client])
  }

  func feedback(_ attempt: Int) async throws -> Feedback {
    try await call("GET", "attempts/\(attempt)")
  }

  /// Answers at once, with the reply still to be checked. Continue waits for it, so not long.
  func answerFollowUp(_ attempt: Int, _ answer: String) async throws -> Feedback {
    try await call("POST", "attempts/\(attempt)/probe", ["answer": answer], timeout: 10)
  }

  func grade(_ attempt: Int, _ grade: String, client: [String: Any]) async throws -> Feedback {
    try await call("POST", "attempts/\(attempt)/grade", ["grade": grade, "client": client])
  }

  func editCard(_ id: Int, _ fields: [String: String]) async throws {
    struct Edited: Decodable { var cardId: Int }
    let _: Edited = try await call("POST", "cards/\(id)", fields)
  }

  /// "I don't get this" on a card: on a question, the fix for his "reason"; on an
  /// explanation card, other ways to tell it. With "deeper", a slower take on one of them;
  /// with "question", an answer to his. The model writes it while this waits, so it gets
  /// longer than other calls.
  func confusing(_ step: Int, _ body: [String: String]) async throws -> Confused {
    struct Reply: Decodable {
      var confusionId: Int?
      var sections: [Retelling]
      var submitted: Submitted?
      var error: String?
    }
    let r: Reply = try await call("POST", "steps/\(step)/confusing", body, timeout: 120)
    let sections = r.sections.enumerated().map { i, s in
      var s = s
      s.confusionId = r.confusionId
      s.index = i
      return s
    }
    return Confused(sections: sections, submitted: r.submitted, error: r.error)
  }

  /// The card offered in a reply, into his reviews; sent again, the same card.
  func addCard(_ confusion: Int, index: Int) async throws {
    struct Added: Decodable { var cardId: Int }
    let _: Added = try await call("POST", "confusions/\(confusion)/card", ["index": index])
  }

  /// Saved once for a rewrite of the card to start from; the card itself is unchanged.
  func helped(_ confusion: Int, index: Int) async throws {
    struct Helped: Decodable { var helped: Bool }
    let _: Helped = try await call("POST", "confusions/\(confusion)/helped", ["index": index])
  }

  /// A spoken answer to text, by Whisper on the server: "" when it heard nothing.
  func transcribe(_ step: Int, wav: Data) async throws -> String {
    struct Heard: Decodable { var text: String }
    let h: Heard = try await call("POST", "steps/\(step)/transcribe", audio: wav, timeout: 60)
    return h.text
  }

  /// A word he marked while reading: its meaning as the book uses it, and the book's
  /// sentence using it. The model writes the meaning while this waits. `session`, a section
  /// break: up to that section's last chapter only, never the next section's, whose
  /// questions are to come.
  func lookup(_ book: Int, word: String, session: Int?) async throws -> Lookup {
    var body: [String: Any] = ["word": word]
    body["session"] = session
    return try await call("POST", "books/\(book)/lookups", body, timeout: 60)
  }

  /// The lookup as a vocab card; `definition` in place of the meaning when he edited it.
  /// APIError.exists when the book already has a card for the word.
  func accept(_ lookup: Int, definition: String?) async throws -> VocabCard {
    try await call("POST", "lookups/\(lookup)/accept", definition.map { ["definition": $0] } ?? [:])
  }

  /// Speech with no question, a word to look up, to text: "" when it heard nothing.
  func transcribe(wav: Data) async throws -> String {
    struct Heard: Decodable { var text: String }
    let h: Heard = try await call("POST", "transcribe", audio: wav, timeout: 60)
    return h.text
  }

  func addPause(start: String, end: String) async throws {
    struct Added: Decodable { var id: Int }
    let _: Added = try await call("POST", "pauses", ["start": start, "end": end])
  }

  func clearPause(_ id: Int) async throws {
    struct Cleared: Decodable { var cleared: Bool }
    let _: Cleared = try await call("DELETE", "pauses/\(id)")
  }

  private func call<T: Decodable>(
    _ method: String, _ path: String, _ body: [String: Any]? = nil,
    audio: Data? = nil, timeout: TimeInterval = 20
  ) async throws -> T {
    guard
      let url = URL(
        string: path, relativeTo: URL(string: baseURL.hasSuffix("/") ? baseURL : baseURL + "/"))
    else {
      throw APIError.badURL(baseURL)
    }
    guard TestHost.mayReach(url) else { throw URLError(.notConnectedToInternet) }
    var req = URLRequest(url: url, timeoutInterval: timeout)
    req.httpMethod = method
    req.setValue(TimeZone.current.identifier, forHTTPHeaderField: "X-Timezone")
    if method == "POST" {
      req.setValue(
        audio == nil ? "application/json" : "audio/wav", forHTTPHeaderField: "Content-Type")
      req.httpBody = try audio ?? JSONSerialization.data(withJSONObject: body ?? [:])
    }
    let (data, resp) = try await URLSession.shared.data(for: req)
    let code = (resp as? HTTPURLResponse)?.statusCode ?? 0
    guard (200..<300).contains(code) else {
      let obj = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any]
      if code == 409, let aid = obj?["attempt_id"] as? Int {
        throw obj?["answered"] as? Bool == true ? APIError.answered(aid) : APIError.needsGrade(aid)
      }
      if code == 409, let cid = obj?["card_id"] as? Int { throw APIError.exists(cid) }
      throw APIError.status(code, obj?["error"] as? String ?? "Server returned HTTP \(code)")
    }
    return try Self.decoder.decode(T.self, from: data)
  }
}

/// "about 6 min": time estimates are the only size the app ever shows.
func minutesText(_ minutes: Int) -> String {
  minutes <= 1 ? "about a minute" : "about \(minutes) min"
}

/// A monotonic clock for attempt timing signals (seconds since boot).
func monotonic() -> Double { ProcessInfo.processInfo.systemUptime }

var deviceModel: String {
  var info = utsname()
  uname(&info)
  let id = withUnsafeBytes(of: &info.machine) {
    String(decoding: $0.prefix { $0 != 0 }, as: UTF8.self)
  }
  return ProcessInfo.processInfo.environment["SIMULATOR_MODEL_IDENTIFIER"] ?? id
}
