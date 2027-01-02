import Foundation
import OSLog
import SwiftUI

extension Feedback {
  var isIncomplete: Bool {
    guard final == "hard" else { return false }
    if let incomplete { return incomplete }
    let note = note ?? ""
    let parts = note.split(separator: " ", maxSplits: 3)
    // Older servers give the counts in the note but can omit missing units from the marks.
    if parts.count == 4, parts[1] == "of", parts[3].hasPrefix("ideas"),
      let stated = Int(parts[0]), let required = Int(parts[2])
    {
      if parts[3].hasPrefix("ideas. Right under another reading:") { return false }
      return stated < required
    }
    return !note.hasPrefix("Right under another reading:") && marks.contains { !$0.present }
  }

  /// The server's result. An older one may send none, or "almost", which leaves it to the
  /// grade and whether a required idea is missing.
  var verdict: String? {
    guard let final else { return nil }
    switch result {
    case "correct": return "Correct"
    case "incorrect": return "Incorrect"
    default: break
    }
    return final == "again" || isIncomplete ? "Incorrect" : "Correct"
  }

  /// The grader's reason, without what the idea marks beside it already say.
  var reason: String? {
    let text = (note ?? "").components(separatedBy: "Your follow-up didn't show")[0]
      .trimmingCharacters(in: .whitespaces)
    func plain(_ s: String) -> String {
      s.replacingOccurrences(of: "^(Correction|Missing): ", with: "", options: .regularExpression)
        .trimmingCharacters(in: CharacterSet(charactersIn: ". ")).lowercased()
    }
    let repeated = marks.contains { !$0.present && plain($0.unit) == plain(text) }
    return text.isEmpty || repeated ? nil : text
  }

  /// The tap felt as the verdict on screen changes.
  static func haptic(from old: String?, to new: String?) -> SensoryFeedback? {
    guard let new else { return nil }
    if old != nil { return .selection }
    return new == "Incorrect" ? .error : .success
  }
}

/// Everything on screen in a session, saved after every change so a relaunch lands
/// back on the same card with the same draft or feedback.
struct Snapshot: Codable, Equatable {
  var sessionId: Int
  var step: Step?
  /// The typed answer (or multiple-choice pick) on screen.
  var draft = ""
  /// Unsent drafts by card id: a card served again gets its draft back.
  var drafts: [Int: String] = [:]
  /// The question each draft answers: on another server, or after a reset database, the
  /// same id is another card.
  var prompts: [Int: String]?
  /// Rejected drafts stay with their cards. Also tell the user on the first screen
  /// after a rejection, even if the server sends a different card or no card at all.
  var rejectedCards: Set<Int>?
  var lastRejectedCard: Int?
  /// Cards whose answer was sent without word that it arrived, by the step it answered.
  /// Sending the same step again is safe; a later review of the card would count it twice.
  var maybeSent: [Int: Int]?
  /// Earlier grading failures, shown before the next card.
  var ungraded: [Ungraded] = []
  /// Attempts he moved on from before their grade arrived: an Again queues a retry.
  var gradesPending: [Int] = []
  /// What Whisper heard into each card's draft, kept with the draft, so a carried draft
  /// is still a spoken answer.
  var spoken: [Int: String]?
  var answer: String?
  var submitted: Submitted?
  var feedback: Feedback?
  /// His reply to the follow-up question, as typed.
  var reply: String?
  /// He skipped the follow-up, so its result shows. The server closes it once he moves on.
  var skipped: Bool?
  /// The last step served, which stays the one he is leaving on the done screen.
  var lastStep: Int?
  /// After "I don't get this": the card on screen told other ways, and his own questions
  /// about it with their answers.
  var retellings: [Retelling]?
  var asked: [Retelling]?
  /// "The question is unclear": the question reworded, shown in its place on this card,
  /// answered or not.
  var reworded: Retelling?
  /// The reasons he gave for this card: "I don't get this" offers the others.
  var tried: [String]?
  /// The last lesson bar seen, kept for a lesson's closing screen.
  var lessonBar: LessonBar?
  var reviewStartMinutes: Int?
  /// A book section's break: its chapters, for the top bar ("Vol. I, ch. 1–7").
  var book: String?
  /// That break only asks guesses: its section isn't read yet.
  var guessesOnly: Bool?
  /// That break's book, for looking up the words he marked.
  var bookId: Int?
  /// A session of one card, and whether it had one to ask.
  var single: Bool?
  var served: Bool?
  /// The card a tapped ping named, until the first card comes.
  var tapped: Int?
  /// Why the card on screen isn't the one he tapped.
  var tapNotice: String?

  static let tapStillOpen =
    "This card was still open, so it comes before the one you tapped."
  static let tapNotDue =
    "The card you tapped can't be reviewed right now. Here's the next one due."

  enum Asking { case open, checking }
  /// The follow-up question that stands before the result, if any: waiting for his reply, or
  /// for the server to check it.
  var followUp: Asking? {
    switch feedback?.probe?.status {
    case "open": return skipped == true ? nil : .open
    case "checking": return .checking
    default: return nil
    }
  }

  /// The verdict to show, once no follow-up stands before it.
  var verdict: String? {
    guard followUp == nil else { return nil }
    // Skipped, but the server has no result until he moves on: a skip is a fail.
    if feedback?.probe?.status == "open", feedback?.result == nil { return "Incorrect" }
    return feedback?.verdict
  }

  /// A free answer's reference waits for its grade and any follow-up, which may ask about an
  /// idea it states.
  var hidesReference: Bool {
    guard submitted != nil, step?.type == "free", step?.isGuess != true else { return false }
    return verdict == nil && feedback?.needsGrade != true
  }

  /// A tapped ping came back to the card already open.
  mutating func stillOpen(_ card: Int?) {
    if let card, card != step?.cardId { tapNotice = Self.tapStillOpen }
  }

  /// What he typed and never sent, for the next session: ending one deletes no answer.
  var unsent: Snapshot {
    var s = Snapshot(sessionId: 0)
    s.drafts = drafts
    // A tap among options, or a guess, isn't an answer he wrote.
    if step?.isGuess == true || step?.type == "mc", let card = step?.cardId { s.drafts[card] = nil }
    s.prompts = prompts?.filter { s.drafts[$0.key] != nil }
    s.spoken = spoken?.filter { s.drafts[$0.key] != nil }
    s.rejectedCards = rejectedCards?.filter { s.drafts[$0] != nil }
    s.maybeSent = maybeSent?.filter { s.drafts[$0.key] != nil }
    return s
  }

  /// A card is on screen, with whatever he typed or was told about it, or the answer the
  /// server just refused is waiting for its card to come back.
  var onCard: Bool {
    (step.map { $0.done != true } ?? (lastRejectedCard != nil)) || !ungraded.isEmpty
  }

  var draftNotice: String? {
    guard submitted == nil, ungraded.isEmpty else { return nil }
    if let card = step?.cardId, !draft.isEmpty, let sent = maybeSent?[card], sent != step?.stepId {
      return
        "This is your answer from last time, and it may already be saved. Clear it to answer again."
    }
    if let card = step?.cardId, rejectedCards?.contains(card) == true, step?.isGuess != true {
      return
        "This question was from an earlier session, so your answer wasn't checked. It's still here. Tap Check answer."
    }
    guard lastRejectedCard != nil else { return nil }
    if step?.done == true {
      return
        "That question was from an earlier session, so your answer wasn't checked. It's kept for when its card comes back."
    }
    if step == nil {
      return
        "That question was from an earlier session, so your answer wasn't checked. It's kept."
    }
    return
      "The last question was from an earlier session, so your answer wasn't checked. It's kept for when that card comes back."
  }

  /// Refresh from the same session, even after a relaunch. Never retry the refused step.
  mutating func rejectAnswer(_ answer: String) {
    guard let card = step?.cardId, step?.isGuess != true else { return }
    keep(draft.isEmpty ? answer : draft, for: card)
    rejectedCards = (rejectedCards ?? []).union([card])
    maybeSent?[card] = nil
    lastRejectedCard = card
    step = nil
    draft = ""
  }

  mutating func keep(_ text: String, for card: Int) {
    drafts[card] = text
    prompts = (prompts ?? [:]).merging([card: step?.prompt ?? ""]) { $1 }
  }

  /// The kept draft for the card just served, back in the box.
  mutating func takeDraft() {
    draft = ""
    guard let card = step?.cardId, let kept = drafts[card] else { return }
    if let asked = prompts?[card], asked != step?.prompt {
      rejectedCards?.remove(card)
    } else {
      draft = kept
    }
  }

  mutating func clearDraft(for card: Int) {
    drafts[card] = nil
    prompts?[card] = nil
    spoken?[card] = nil
    maybeSent?[card] = nil
    rejectedCards?.remove(card)
    if lastRejectedCard == card { lastRejectedCard = nil }
  }
}

/// The book section whose break a session runs.
struct BookBreak {
  var id: Int
  /// Its chapters, "Vol. I, ch. 1–7".
  var label: String
  /// Not read yet: the break only asks its guesses.
  var guessesOnly: Bool
  var bookId: Int?

  init(id: Int, label: String, guessesOnly: Bool, bookId: Int? = nil) {
    self.id = id
    self.label = label
    self.guessesOnly = guessesOnly
    self.bookId = bookId
  }

  init(_ book: Book, _ s: BookSection) {
    self.init(id: s.sectionId, label: book.span(s), guessesOnly: !s.passed, bookId: book.bookId)
  }
}
@MainActor
final class SessionModel: ObservableObject {
  nonisolated static let key = "session.snapshot"
  nonisolated static let unsentKey = "session.unsent"
  /// The answer the server records for "I don't know the answer" (session.DONT_KNOW).
  static let dontKnow = "I don't know"

  @Published var snap: Snapshot?
  @Published var error: String?
  @Published var busy = false {
    didSet { if !busy, movingOn { movingOn = false } }
  }
  /// Continue was tapped, and the next card is on its way.
  @Published private(set) var movingOn = false
  /// A screen just took the place of the one whose Continue he tapped. Its foot takes no taps
  /// for this moment, so that a quick second one doesn't start a recording or skip a card.
  @Published private(set) var arriving = false
  private var arrival: Task<Void, Never>?
  /// The server lost the session: the screen closes back to Today.
  @Published var gone = false
  /// The answer box's mic: recording, then waiting on the server's Whisper.
  enum Mic { case idle, starting, recording, transcribing }
  @Published var mic = Mic.idle
  /// Goes up when a recording is dropped, so its words, if still on their way, are too.
  private var droppedRecordings = 0
  /// What became of the last recording; the next mic tap or keystroke clears it.
  @Published var micNote: String?
  static let nothingHeard = "Didn't catch anything. Try again."
  static let canceled = "Recording canceled. Nothing was sent."
  static let notWritten = "Couldn't write that out. Try again, or type it."
  static let cutShort = "Your recording was cut short, so it wasn't sent."
  static let cutShortUnheard =
    "Your recording was cut short before any words were heard. Try again."
  /// The last recording, kept until it's written out, he cancels it or the card changes.
  private struct Recording {
    /// For the follow-up, not the question.
    var reply: Bool
    var endedAt: Double
    /// He didn't stop it himself: its words go in the box, and sending them is up to him.
    var cut = false
  }
  private var recording: Recording?
  /// Goes up as a recording starts.
  private var recordings = 0
  /// The server takes about five and a half minutes of audio: one that long is cut short, so
  /// that it can still be written out.
  var recordingLimit = Duration.seconds(300)
  private var backgroundTime = UIBackgroundTaskIdentifier.invalid
  /// The recorder is starting, for this recording or one dropped meanwhile.
  private var opening = false
  /// It couldn't be written out.
  @Published private var unwritten = false
  /// Try again can write it out.
  var canRetryRecording: Bool { unwritten && mic == .idle && !busy && replying == nil }
  let recorder: AudioRecorder
  /// What "I don't get this" is waiting on for the card on screen: "first" (an explanation
  /// card), a question's reason, "deeper <n>" or "ask". Next still works; a wait begun on
  /// another card doesn't show here.
  var explaining: String? { pending?.step == step?.stepId ? pending?.key : nil }
  @Published private var pending: (step: Int, key: String)?
  /// A reason whose help failed on the card on screen, for "Try again".
  var retryReason: String? { failed?.step == step?.stepId ? failed?.reason : nil }
  @Published private var failed: (step: Int, reason: String)?
  var client: any SessionAPI
  private var timing: [String: Any] = [:]
  private var interrupted = false
  private var recordingEndedAt: Double?
  private var events: [[String: Any]] = []
  private var polling: Int?
  private var reading = Set<Int>()
  private var saving: Int?
  /// The attempt whose follow-up reply is on its way, until the app knows whether it landed.
  @Published private(set) var replying: Int?
  /// The reply's request is out: moving on waits for it, or the server would refuse the reply.
  private var posting = false
  private var afterPost: (() async -> Void)?
  /// Counts reply requests begun and ended: a read that overlaps one may be out of date.
  private var replies = 0
  private var afterRead: [Int: () async -> Void] = [:]
  @Published private(set) var feedbackUnavailable = false
  /// How long Continue waits for a grade, or for the check of a reply. `-gradeLimit <seconds>`
  /// at launch shortens it for the UI tests.
  var gradeLimit = Duration.seconds(
    UserDefaults.standard.object(forKey: "gradeLimit") == nil
      ? 20 : UserDefaults.standard.double(forKey: "gradeLimit"))
  /// That took too long: he can move on without it.
  @Published var late = false
  private var awaited: String?
  private var limit: Task<Void, Never>?

  /// Moving on waits for the grade of the answer on screen, or of his reply: it is on its way.
  var grading: Bool { grading(snap) }

  /// The same for the card as a view last drew it.
  func grading(_ drawn: Snapshot?) -> Bool {
    guard !late, !feedbackUnavailable, let s = drawn, let aid = s.submitted?.attemptId,
      s.step?.isGuess != true
    else { return false }
    return replying == aid
      || (s.followUp != .open && s.verdict == nil && s.feedback?.needsGrade != true)
  }

  /// Start the limit for this attempt's grade or its reply's check, once for each: asking for
  /// it again doesn't make him wait again. A reply sent again (`anew`) gets a limit of its own.
  private func startLimit(_ aid: Int, reply: Bool, anew: Bool = false) {
    let what = "\(aid) \(reply)"
    guard anew || awaited != what else { return }
    awaited = what
    late = false
    limit?.cancel()
    limit = Task { [weak self, gradeLimit] in
      try? await Task.sleep(for: gradeLimit)
      if !Task.isCancelled { self?.late = true }
    }
  }

  /// The book section whose break to start; nil for a normal session.
  private var section: BookBreak?
  /// One card to ask, in a session of its own: this one, or with nil the next due.
  struct One { var card: Int? }
  private var one: One?
  /// The finished session that one replaces, until it starts: its unsent drafts carry over.
  private var last: Snapshot?
  /// He ended the session, or the server lost it: the screen is about to close.
  var closing: Bool { ending || gone }
  private var ending = false
  private var startingOver = false

  init(
    client: any SessionAPI, recorder: AudioRecorder = Recorder(), section: BookBreak? = nil,
    one: One? = nil
  ) {
    self.one = one
    self.client = client
    self.recorder = recorder
    self.section = section
    snap = Self.saved()
    recorder.discard()  // left by an app that was closed
    recorder.onCut = { [weak self] in Task { @MainActor in await self?.cutRecordingShort() } }
  }

  static func saved(_ key: String = key) -> Snapshot? {
    UserDefaults.standard.data(forKey: key).flatMap {
      try? JSONDecoder().decode(Snapshot.self, from: $0)
    }
  }

  /// Leave the session, open or never started, and keep what he typed.
  private func drop() {
    cancelMic()
    if let s = snap ?? last {
      UserDefaults.standard.set(try? JSONEncoder().encode(s.unsent), forKey: Self.unsentKey)
    }
    snap = nil
    last = nil
    save()
  }

  private func save() {
    UserDefaults.standard.set(snap.flatMap { try? JSONEncoder().encode($0) }, forKey: Self.key)
  }

  /// `animated`: a result that lands on the card on screen (a grade, other ways to explain
  /// it), which then moves into place; a value animation inside the card's ScrollView never
  /// sees these changes, so the animation is set here. It must be the last published change
  /// in its turn: a change right after an animated one (or one wrapped in withAnimation(nil))
  /// never reached the screen, which left Continue drawn disabled after `busy` went false.
  private func update(animated: Bool = false, _ change: (inout Snapshot) -> Void) {
    guard var s = snap else { return }
    change(&s)
    if animated {
      withAnimation(Motion.change(Motion.reduced)) { snap = s }
      // One more pass next turn, for a view's own state its caller sets right after.
      DispatchQueue.main.async { self.objectWillChange.send() }
    } else {
      snap = s
    }
    save()
  }

  var step: Step? { snap?.step }
  var done: Bool { snap?.step?.done == true }

  /// Above the card. Not while the next one loads: a refused answer may be about to go to it.
  var notice: String? {
    step == nil && busy ? nil : snap?.draftNotice ?? snap?.tapNotice
  }

  /// The verdict once a grade exists: "again" is wrong, anything else passed.
  var final: String? { snap?.feedback?.final }

  // MARK: - Flow

  private func arrive() {
    arriving = true
    arrival?.cancel()
    arrival = Task { [weak self] in
      try? await Task.sleep(for: .milliseconds(450))
      if !Task.isCancelled { self?.arriving = false }
    }
  }

  /// Ask one card, from a tapped ping or "One more". A session with a card on screen stays.
  func one(_ card: Int?) async {
    // Still opening: whether it has a card to show decides.
    while busy, snap?.onCard != true { try? await Task.sleep(for: .milliseconds(50)) }
    guard !closing else { return }
    if snap?.onCard == true { return update { $0.stillOpen(card) } }
    one = One(card: card)
    section = nil
    await begin()
  }

  private func start(replacing old: Int?) async throws -> Int {
    if let one { return try await client.startOneCard(replacing: old, card: one.card) }
    return try await client.startSession(replacing: old, section: section?.id)
  }

  /// Resume the saved session, or start one and serve its first card.
  func begin() async {
    guard !busy else { return }
    if snap?.onCard == true {
      if let one { update { $0.stillOpen(one.card) } }
      one = nil
    } else if one != nil, let old = snap {
      last = old  // stays saved until the new session starts
      polling = nil
      snap = nil
    }
    if let s = snap, s.step != nil {
      if let aid = s.submitted?.attemptId { poll(aid, reply: s.followUp == .checking) }
      markRendered()
      interrupted = true  // restored card, original reading time unknown
    } else if snap != nil {
      // Still waiting for a card, either at the start or after a rejected answer.
      await run { try await self.advance() }
    } else {
      await run { try await self.startNew() }
    }
    await loadUngraded()
  }

  private func startNew() async throws {
    let old = UserDefaults.standard.object(forKey: "session.last") as? Int
    let sid: Int
    do {
      sid = try await start(replacing: old)
    } catch APIError.status(404, _) where old != nil {
      // The session to end is gone (a reset database): nothing to reclaim.
      sid = try await start(replacing: nil)
    }
    UserDefaults.standard.set(sid, forKey: "session.last")
    snap = Snapshot(
      sessionId: sid, book: section?.label, guessesOnly: section?.guessesOnly,
      bookId: section?.bookId)
    let before = last ?? Self.saved(Self.unsentKey)
    snap?.drafts = before?.drafts ?? [:]
    snap?.prompts = before?.prompts
    snap?.spoken = before?.spoken
    snap?.rejectedCards = before?.rejectedCards
    snap?.maybeSent = before?.maybeSent
    snap?.lastRejectedCard = before?.lastRejectedCard
    if let one {
      snap?.single = true
      snap?.tapped = one.card
    }
    one = nil
    last = nil
    save()  // before the first card: a failure or relaunch keeps the break
    try await advance()
  }

  /// Earlier failed attempts. The current card already handles its own failure. A session of
  /// one card leaves them to a later one.
  func loadUngraded() async {
    guard snap?.single != true, let list = try? await client.needsGrade(),
      snap?.single != true,  // a tap began one meanwhile
      // They would cover the question he is speaking an answer to. They're asked for again as
      // he moves on.
      mic == .idle
    else { return }
    let here = snap?.submitted?.attemptId
    update { $0.ungraded = list.filter { $0.attemptId != here } }
  }

  func gradeLater(_ attempt: Int, _ grade: String? = nil) async {
    guard !busy else { return }
    movingOn = true
    if deferUntilRead(attempt, { await self.gradeLater(attempt, grade) }) { return }
    await run {
      _ = try await self.saveGrade(attempt, grade)
      self.arrive()
      self.update { $0.ungraded.removeAll { $0.attemptId == attempt } }
      await Reminder.check(self.client)
      if self.done { try await self.advance() }  // an Again queued a retry
    }
  }

  /// A read section's break the server says isn't done: its words step is still to come.
  var checking: Bool { snap?.book != nil && done && step?.breakWaiting == true }

  /// The done screen's poll. A break asks again while the server says it is waiting; a
  /// normal session once a grade he moved on from arrives (an Again queued a retry).
  func poll() async {
    await loadUngraded()
    if snap?.book == nil { await settle() } else if checking { await next() }
  }

  /// Once a grade he moved on from arrives while the session is done, ask again: an
  /// Again queued a retry.
  func settle() async {
    guard let waiting = snap?.gradesPending, !waiting.isEmpty else { return }
    var settled: [Int] = []
    for aid in waiting {
      if let fb = await refresh(aid), !fb.settling {
        settled.append(aid)
      }
    }
    guard !settled.isEmpty else { return }
    update { $0.gradesPending.removeAll { settled.contains($0) } }
    await Reminder.check(client)
    if done { await next() }
  }

  /// Move on, once the grade is in or he has waited long enough for it: a late one applies
  /// on the server when it lands. Not while he speaks a reply or it is written out.
  func next() async {
    guard !busy, !grading, mic == .idle else { return }  // busy: a second tap while one is in flight
    guard explaining != "ask" || snap?.submitted == nil else { return }
    movingOn = true
    if posting {
      busy = true
      afterPost = { await self.next() }
      return
    }
    if let fb = snap?.feedback, fb.needsGrade,
      deferUntilRead(fb.attemptId, { await self.next() })
    {
      return
    }
    let answered = snap?.submitted != nil && step?.isGuess != true
    await run { try await self.advance() }
    guard afterRead.isEmpty else { return }
    // The server counts a review once he moves on from a graded answer.
    if answered { await Reminder.check(client) }
    await loadUngraded()  // a re-grade begun at session start may have failed since
  }

  private func advance(retryFailure: Bool = true) async throws {
    guard let sid = snap?.sessionId else { return }
    if let fb = snap?.feedback, fb.needsGrade, fb.final == nil,
      snap?.submitted?.attemptId == fb.attemptId
    {
      let saved = try await saveGrade(fb.attemptId, nil)
      update { $0.feedback = saved }
    }
    do {
      let step = try await client.next(sid, leaving: step?.stepId ?? snap?.lastStep)
      polling = nil
      feedbackUnavailable = false
      cancelMic()  // the recording belongs to the last card
      micNote = nil
      arrive()
      // A guess has no grade to wait for.
      let left =
        (snap?.feedback?.final == nil || snap?.followUp != nil) && snap?.step?.isGuess != true
        ? snap?.submitted?.attemptId : nil
      update {
        if let left { $0.gradesPending.append(left) }
        if $0.step != nil { $0.lastRejectedCard = nil }
        $0.step = step
        $0.lastStep = step.stepId ?? $0.lastStep
        if $0.single == true, step.done != true { $0.served = true }
        let other = $0.tapped != nil && step.done != true && step.cardId != $0.tapped
        $0.tapNotice = other ? Snapshot.tapNotDue : nil
        $0.tapped = nil
        $0.takeDraft()
        $0.answer = nil
        $0.submitted = nil
        $0.feedback = nil
        $0.reply = nil
        $0.skipped = nil
        $0.retellings = nil
        $0.asked = nil
        $0.reworded = nil
        $0.tried = nil
        if let bar = step.lessonBar { $0.lessonBar = bar }
        if step.lessonBar == nil, step.isQuestion, $0.reviewStartMinutes == nil {
          $0.reviewStartMinutes = max(step.reviewMinutes, 1)
        }
      }
      markRendered()
    } catch APIError.needsGrade(let aid) {
      try await recoverAdvance(aid, retry: retryFailure)
    } catch APIError.status(404, let text) {
      try await lost(sid, APIError.status(404, text))
    }
  }

  /// A pending grade failed as Continue was pressed. Resolve it once.
  private func recoverAdvance(_ aid: Int, retry: Bool) async throws {
    guard retry, snap?.submitted?.attemptId == aid else {
      throw APIError.status(409, "Couldn't save this answer. Try Continue again.")
    }
    if deferUntilRead(aid, { await self.next() }) { return }
    let fb: Feedback
    do {
      fb = try await saveGrade(aid, nil)
    } catch {
      // Saving stopped the poll. Leave a way to reload if its replacement failed.
      if snap?.submitted?.attemptId == aid, snap?.feedback?.final == nil {
        feedbackUnavailable = true
      }
      throw error
    }
    feedbackUnavailable = false
    update { $0.feedback = fb }
    try await advance(retryFailure: false)
  }

  /// A session call answered 404. When the server no longer has the session (a reset
  /// database), drop it and go back to Today rather than retry forever; a break is offered
  /// there again. Any other 404, say for a card, is an error to show. A session of one card
  /// with an unsent `answer`, or one refused just before, starts over on that card.
  private func lost(_ sid: Int, _ error: Error, answer: String? = nil) async throws {
    guard try await !client.sessionExists(sid) else { throw error }
    polling = nil
    if let answer { update { $0.rejectAnswer(answer) } }
    if snap?.single == true, !startingOver {
      if snap?.step == nil, let card = snap?.lastRejectedCard {
        startingOver = true
        defer { startingOver = false }
        one = One(card: card)
        last = snap  // stays saved until the new session starts
        snap = nil
        return try await startNew()
      }
    }
    drop()
    gone = true
  }

  func setDraft(_ text: String) {
    micNote = nil
    if mic != .idle || recordingEndedAt != nil { interrupted = true }
    if timing["first_input_at"] == nil, !text.isEmpty { timing["first_input_at"] = monotonic() }
    if let old = snap?.draft, !text.hasPrefix(old) {
      interrupted = true
      timing["edits", default: 0] = (timing["edits"] as? Int ?? 0) + 1
    }
    update {
      $0.draft = text
      if let card = $0.step?.cardId {
        if text.isEmpty {
          $0.clearDraft(for: card)
        } else {
          $0.keep(text, for: card)
        }
      }
    }
  }

  private func answerTiming(_ s: Snapshot, text: String) -> [String: Any] {
    var client = timing
    let submittedAt = monotonic()
    client["submitted_at"] = submittedAt
    client["device"] = deviceModel
    let heard = s.step?.cardId.flatMap { s.spoken?[$0] }
    client["recall_end_at"] = recordingEndedAt ?? submittedAt
    if interrupted || !events.isEmpty || s.tried != nil || s.reworded != nil || s.retellings != nil
    {
      client["first_input_at"] = nil
      client["recall_end_at"] = submittedAt
    }
    client["input_mode"] =
      s.step?.type == "mc"
      ? "tap" : heard.map { Self.stillSpoken(text, $0) } == true ? "whisper" : "keyboard"
    client["events"] = events
    return client
  }

  func submit(_ answer: String) async {
    guard !busy, mic == .idle, let s = snap, s.submitted == nil, s.step?.stepId != nil else {
      return
    }
    let text = answer.trimmingCharacters(in: .whitespacesAndNewlines)
    guard !text.isEmpty else { return }
    let client = answerTiming(s, text: text)
    await run { try await self.send(answer, client) }
  }

  /// Send `answer` to the step on screen. When the server refuses it because it took the
  /// question back, and serves the same question again, send it there, once.
  private func send(_ answer: String, _ client: [String: Any], again: Bool = false) async throws {
    guard let s = snap, let stepId = s.step?.stepId else { return }
    let text = answer.trimmingCharacters(in: .whitespacesAndNewlines)
    // A retry may be accepted even if the reply is lost. Keep the draft, but
    // don't claim this new submission wasn't graded.
    if let card = s.step?.cardId, s.rejectedCards?.contains(card) == true {
      update {
        $0.rejectedCards?.remove(card)
        $0.lastRejectedCard = nil
      }
    }
    if let card = s.step?.cardId, s.step?.isGuess != true {
      update { $0.maybeSent = ($0.maybeSent ?? [:]).merging([card: stepId]) { $1 } }
    }
    do {
      let out = try await self.client.submit(
        s.sessionId, step: stepId, answer: text, client: client)
      if s.step?.isGuess != true { OneCard.answered(s.step?.cardId, attempt: out.attemptId) }
      dropRecording()
      update {
        $0.answer = text
        $0.submitted = out
        $0.tapNotice = nil
        $0.retellings = nil  // after the grade, it explains the answer instead
        $0.asked = nil
        if let card = $0.step?.cardId { $0.clearDraft(for: card) }
      }
      if s.step?.isGuess != true { poll(out.attemptId) }
    } catch APIError.answered(let aid) {
      // Saved already; the first response was lost (timeout, relaunch). Show it.
      if s.step?.isGuess != true { OneCard.answered(s.step?.cardId, attempt: aid) }
      let fb = try await self.client.feedback(aid)
      dropRecording()
      update {
        $0.answer = fb.answer ?? text  // what was recorded, not what was resent
        $0.tapNotice = nil
        $0.submitted = Submitted(
          attemptId: aid, reference: fb.reference, explanation: fb.explanation)
        $0.feedback = fb
        if let card = $0.step?.cardId { $0.clearDraft(for: card) }
      }
      if fb.settling { poll(aid, reply: snap?.followUp == .checking) }
    } catch APIError.status(409, _) {
      update { $0.rejectAnswer(answer) }
      try await advance()
      // His tap decides when he edited it on its way, or when it may be saved from an earlier step.
      if !again, !closing, let old = s.step, step?.asksAgain(old) == true, snap?.draft == answer,
        let card = old.cardId, [nil, stepId].contains(s.maybeSent?[card])
      {
        try await send(answer, client, again: true)
      }
    } catch APIError.status(404, let text) {
      try await lost(s.sessionId, APIError.status(404, text), answer: answer)
    }
  }

  // MARK: - The follow-up question

  func setReply(_ text: String) {
    micNote = nil
    update { $0.reply = text }
  }

  /// Send his reply. Whether it was taken, refused (answered or closed elsewhere) or the
  /// response was lost, the attempt on the server says where the follow-up stands.
  func sendReply() async {
    guard !busy, mic == .idle, snap?.followUp == .open, let aid = snap?.submitted?.attemptId,
      replying != aid
    else { return }
    let text = (snap?.reply ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
    guard !text.isEmpty else { return }
    error = nil
    replying = aid
    startLimit(aid, reply: true, anew: true)
    posting = true
    replies += 1
    var fb = try? await client.answerFollowUp(aid, text)
    replies += 1
    posting = false
    if let action = afterPost {  // he moved on meanwhile
      afterPost = nil
      replying = nil
      busy = false
      if snap != nil { await action() }
      return
    }
    if fb == nil { fb = try? await client.feedback(aid) }
    if replying == aid { replying = nil }
    guard snap?.submitted?.attemptId == aid else { return }
    if fb == nil || fb?.probe?.status == "open" {
      error = "Couldn't send your reply. Try again."
    }
    if let fb { show(fb, for: aid) }
  }

  /// Show the result without a reply.
  func skipFollowUp() async {
    guard snap?.followUp == .open, let aid = snap?.submitted?.attemptId, replying != aid else {
      return
    }
    cancelMic()
    micNote = nil
    error = nil
    feedbackUnavailable = false
    update(animated: true) { $0.skipped = true }
    await refresh(aid)  // unless a reply did reach the server
  }

  /// The attempt on screen as the server has it, followed until it settles.
  private func show(_ fb: Feedback, for aid: Int) {
    if fb.probe?.status == "checking" { poll(aid, reply: true) }
    if fb.probe?.status != "open" { cancelMic() }  // answered or closed elsewhere
    update(animated: true) { $0.feedback = fb }
  }

  /// Count a long poll toward the interval. Back off fully after a bad reply.
  static func pollDelay(_ reply: Feedback?, for aid: Int, elapsed: Duration) -> Duration {
    guard let reply, reply.attemptId == aid, reply.settling, !reply.needsGrade,
      reply.probe?.status == "checking" || (reply.final == nil && !reply.applied)
    else { return .seconds(1) }
    return max(.zero, .seconds(1) - elapsed)
  }

  /// Fetch the grade, or with `reply` its check, at most once a second while this attempt is
  /// on screen.
  private func poll(_ aid: Int, reply: Bool = false) {
    startLimit(aid, reply: reply)
    guard polling != aid else { return }
    polling = aid
    feedbackUnavailable = false
    Task {
      var failures = 0
      while polling == aid {
        let started = ContinuousClock.now
        let feedback = await refresh(aid)
        guard polling == aid else { return }
        if let feedback, !feedback.settling { break }
        failures = feedback == nil ? failures + 1 : 0
        if failures >= 3 {
          feedbackUnavailable = true
          break
        }
        let delay = Self.pollDelay(feedback, for: aid, elapsed: started.duration(to: .now))
        try? await Task.sleep(for: delay)
      }
      if polling == aid { polling = nil }
    }
  }

  func retryFeedback() {
    if let aid = snap?.submitted?.attemptId { poll(aid, reply: snap?.followUp == .checking) }
  }

  /// Let a poll finish before changing the same attempt. A successful Continue on
  /// a pending answer can still move straight to the next card.
  private func deferUntilRead(_ aid: Int, _ action: @escaping () async -> Void) -> Bool {
    guard reading.contains(aid) else { return false }
    busy = true
    afterRead[aid] = action
    return true
  }

  @discardableResult
  func refresh(_ aid: Int) async -> Feedback? {
    guard saving != aid, reading.insert(aid).inserted else { return nil }
    let before = replies
    var fb = try? await client.feedback(aid)
    if before != replies { fb = nil }
    reading.remove(aid)
    if let fb, snap?.submitted?.attemptId == aid { show(fb, for: aid) }
    let landed = fb?.final != nil && snap?.submitted?.attemptId == aid
    if let action = afterRead.removeValue(forKey: aid) {
      busy = false
      if snap != nil { await action() }
    }
    if landed, OneCard.on { await Reminder.check(client) }
    return fb
  }

  func override(_ grade: String) async {
    guard !busy, let aid = snap?.submitted?.attemptId else { return }
    if deferUntilRead(aid, { await self.override(grade) }) { return }
    await run {
      let fb = try await self.saveGrade(aid, grade)
      // The help already on the card (why, a card offered, slower takes) stays: it is
      // about the question, not the grade.
      self.update { $0.feedback = fb }  // not animated: run() sets busy right after
    }
  }

  /// Without an explicit correction, queue another review only if the server
  /// still needs a grade. Another device may have resolved the failure.
  private func saveGrade(_ aid: Int, _ correction: String?) async throws -> Feedback {
    let current = snap?.submitted?.attemptId == aid
    saving = aid
    defer { saving = nil }
    if current { polling = nil }
    if correction == nil {
      let latest = try await client.feedback(aid)
      guard latest.needsGrade, latest.final == nil else { return latest }
    }
    let grade = correction ?? "again"
    do {
      return try await client.grade(aid, grade, client: current ? ["graded_at": monotonic()] : [:])
    } catch {
      // The server may have applied the correction before the reply was lost.
      guard let saved = try? await client.feedback(aid) else { throw error }
      if saved.final != grade {
        if snap?.submitted?.attemptId == aid {
          update { $0.feedback = saved }
          if saved.gradeStatus == "pending" { poll(aid) }
        }
        throw error
      }
      return saved
    }
  }

  // MARK: - Speaking an answer

  /// Tap to start recording, tap again to stop, have Whisper write it out, and send it.
  func toggleMic() async {
    guard !busy, snap?.submitted == nil || (snap?.followUp == .open && replying == nil) else {
      return
    }
    micNote = nil
    switch mic {
    case .idle:
      error = nil
      failed = nil  // its error is gone, so its Try again goes too
      mic = .starting
      let dropped = droppedRecordings
      // A dropped start still on its way stops the recorder when it's done: after that.
      while opening { try? await Task.sleep(for: .milliseconds(20)) }
      guard dropped == droppedRecordings else { return }
      opening = true
      defer { opening = false }
      do {
        try await recorder.start()
        // Ended (or moved on) while the permission prompt was up: stop at once.
        guard dropped == droppedRecordings else {
          _ = recorder.stop()
          recorder.discard()
          return
        }
        unwritten = false  // the new recording took its place
        if timing["first_input_at"] == nil {
          timing["first_input_at"] = monotonic()
        } else {
          interrupted = true
        }
        mic = .recording
        recordings += 1
        Task { [weak self, recordings, recordingLimit] in
          try? await Task.sleep(for: recordingLimit)
          if let self, self.recordings == recordings { await self.cutRecordingShort() }
        }
      } catch {
        guard dropped == droppedRecordings else { return }
        mic = .idle
        self.error = error.localizedDescription
      }
    case .recording:
      let r = Recording(reply: snap?.submitted != nil, endedAt: monotonic())
      await writeOut(r, recorder.stop())
    case .starting, .transcribing:
      break
    }
  }

  /// A call, a lock, another app or leaving this one stopped the recording: what there is of it
  /// is written out into the box, and nothing is sent.
  func cutRecordingShort() async {
    if mic == .starting { return cancelMic() }
    guard mic == .recording else { return }
    let r = Recording(reply: snap?.submitted != nil, endedAt: monotonic(), cut: true)
    await writeOut(r, recorder.stop())
  }

  /// Time to finish writing a recording out after he leaves the app.
  private func askForBackgroundTime() {
    endBackgroundTime()
    backgroundTime = UIApplication.shared.beginBackgroundTask { [weak self] in
      self?.endBackgroundTime()
    }
  }

  private func endBackgroundTime() {
    guard backgroundTime != .invalid else { return }
    UIApplication.shared.endBackgroundTask(backgroundTime)
    backgroundTime = .invalid
  }

  /// Write the recording out, and send it if he stopped it himself.
  private func writeOut(_ r: Recording, _ wav: Data?) async {
    recording = r
    let recordedStep = step?.stepId
    let dropped = droppedRecordings
    askForBackgroundTime()
    defer { endBackgroundTime() }
    let written = await transcribe(wav)
    if r.cut, dropped == droppedRecordings {
      micNote = written || unwritten ? Self.cutShort : Self.cutShortUnheard
    }
    guard written, !r.cut else {
      if recordedStep == step?.stepId { interrupted = true }
      return
    }
    if r.reply { return await sendReply() }
    recordingEndedAt = r.endedAt
    await submit(snap?.draft ?? "")
  }

  /// Try again after the recording couldn't be written out: the same one, sent once it is.
  func retryRecording() async {
    guard canRetryRecording, let recording else { return }
    micNote = nil
    await writeOut(recording, recorder.kept())
  }

  private func dropRecording() {
    recording = nil
    if unwritten { unwritten = false }
    recorder.discard()
  }

  /// Throw the recording away, or the words being written out from it. Nothing is sent.
  func cancelMic() {
    defer { dropRecording() }
    guard mic != .idle else { return }
    if mic != .transcribing { _ = recorder.stop() }
    mic = .idle
    droppedRecordings += 1
    interrupted = true
  }

  /// Cancel was tapped, while he spoke or while the words were written out.
  func cancelRecording() {
    guard mic != .idle else { return }
    cancelMic()
    micNote = Self.canceled
  }

  /// What Whisper heard goes after the text already in the box; true when it got there.
  /// On a failure the box keeps what it had, and the recording is kept for Try again. Once the
  /// answer is in, the box is the follow-up's.
  @discardableResult
  func transcribe(_ wav: Data?) async -> Bool {
    guard let stepId = step?.stepId else {
      mic = .idle
      return false
    }
    guard let wav else {
      dropRecording()
      mic = .idle
      micNote = Self.nothingHeard
      return false
    }
    let reply = snap?.submitted != nil
    let dropped = droppedRecordings
    mic = .transcribing
    error = nil
    failed = nil
    do {
      let text = try await client.transcribe(stepId, wav: wav)
      guard dropped == droppedRecordings else { return false }  // moved on meanwhile
      dropRecording()
      mic = .idle
      guard !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
        micNote = Self.nothingHeard
        return false
      }
      let draft = (reply ? snap?.reply : snap?.draft) ?? ""
      let all =
        draft.isEmpty || draft.hasSuffix(" ") || draft.hasSuffix("\n")
        ? draft + text : draft + " " + text
      if reply {
        setReply(all)
        return true
      }
      setDraft(all)
      update {
        guard let card = $0.step?.cardId else { return }
        $0.spoken = ($0.spoken ?? [:]).merging([card: text]) { "\($0) \($1)" }
      }
      return true
    } catch {
      guard dropped == droppedRecordings else { return false }
      unwritten = recording != nil
      mic = .idle
      Logger(subsystem: "dev.kennedymindeman.learn", category: "mic")
        .error("transcription failed: \(error.localizedDescription, privacy: .public)")
      // Help that failed meanwhile has its error beside its own Try again.
      if retryReason == nil { self.error = Self.notWritten }
      return false
    }
  }

  /// An answer is spoken when at least half its words, counted with repeats, are words
  /// Whisper heard.
  static func stillSpoken(_ answer: String, _ heard: String) -> Bool {
    func words(_ s: String) -> [Substring] { s.lowercased().split { !$0.isLetter && !$0.isNumber } }
    var left = Dictionary(words(heard).map { ($0, 1) }, uniquingKeysWith: +)
    let given = words(answer)
    let matched = given.filter { w in
      guard let n = left[w], n > 0 else { return false }
      left[w] = n - 1
      return true
    }
    return !given.isEmpty && matched.count * 2 >= given.count
  }

  // MARK: - I don't get this

  /// The card's flag goes on the rewrite list on the server; grades and schedules stay.
  /// A question says why (`reason`, one of the server's REASONS); "unknown" before he
  /// answers comes back as a miss, shown like a graded answer.
  func dontGetIt(_ reason: String? = nil) async {
    let stepId = step?.stepId
    failed = nil
    await confusing(reason ?? "first", reason.map { ["reason": $0] } ?? [:]) { s, got in
      if let missed = got.submitted {
        s.answer = got.feedback?.answer ?? Self.dontKnow
        s.submitted = missed
        s.tapNotice = nil
        s.feedback = got.feedback
        s.asked = nil
        if let card = s.step?.cardId { s.clearDraft(for: card) }
        s.draft = ""
      }
      s.reworded = got.sections.first { $0.kind == "rewrite" } ?? s.reworded
      s.retellings = (s.retellings ?? []) + got.sections.filter { $0.kind != "rewrite" }
      if let reason { s.tried = (s.tried ?? []) + [reason] }
    }
    // Failed, or (I don't know the answer) the miss recorded but its explanation failed.
    if let reason, let stepId, step?.stepId == stepId, error != nil { failed = (stepId, reason) }
  }

  /// One tap: the card offered after "I don't get this" joins his reviews.
  func addCard(_ r: Retelling) async {
    guard r.added != true, let cid = r.confusionId, let idx = r.index else { return }
    do {
      try await client.addCard(cid, index: idx)
    } catch {
      self.error = error.localizedDescription
      return
    }
    update(animated: true) {
      $0.retellings = $0.retellings?.map {
        var x = $0
        if x.confusionId == cid, x.index == idx { x.added = true }
        return x
      }
    }
  }

  /// "Closer, but still lost": a slower take built on version `i`, or on the last one built on it.
  func deeper(_ i: Int) async {
    guard let r = snap?.retellings?[safe: i] else { return }
    await confusing("deeper \(i)", ["deeper": r.deeper?.last?.text ?? r.text]) { s, got in
      let had = s.retellings?[i].deeper ?? []
      s.retellings?[i].deeper = had + got.sections
    }
  }

  /// "What's still unclear?": true once answered.
  func ask(_ question: String) async -> Bool {
    let q = question.trimmingCharacters(in: .whitespacesAndNewlines)
    guard !busy, !q.isEmpty else { return false }
    return await confusing("ask", ["question": q]) { $0.asked = ($0.asked ?? []) + $1.sections }
  }

  /// A reply that arrives after he moved on is dropped.
  @discardableResult
  private func confusing(
    _ key: String, _ body: [String: String],
    apply:
      @escaping (
        inout Snapshot, (sections: [Retelling], submitted: Submitted?, feedback: Feedback?)
      ) -> Void
  ) async -> Bool {
    guard explaining == nil, let stepId = step?.stepId else { return false }
    interrupted = true
    pending = (stepId, key)
    error = nil
    defer { if pending?.step == stepId { pending = nil } }
    do {
      let got = try await client.confusing(stepId, body)
      if let s = got.submitted {
        OneCard.answered(step?.cardId, attempt: s.attemptId)
        if step?.stepId == stepId { cancelMic() }  // the answer is in: nothing left to say
      }
      // A recorded miss comes with its grade already given: fetched before it shows, so
      // the card never reads "Checking your answer" first.
      let fb =
        if let s = got.submitted { try? await client.feedback(s.attemptId) } else { Feedback?.none }
      guard step?.stepId == stepId else { return false }
      pending = nil  // before the animated update, which must be the last change this turn
      if let e = got.error { error = e }
      update(animated: true) { apply(&$0, (got.sections, got.submitted, fb)) }
      if let s = got.submitted, fb == nil { poll(s.attemptId) }
      return true
    } catch {
      if step?.stepId == stepId { self.error = error.localizedDescription }
      return false
    }
  }

  /// "This helped": the version is kept for a rewrite of the card to start from.
  func helped(_ r: Retelling) async {
    guard r.helped != true, let cid = r.confusionId, let idx = r.index else { return }
    do {
      try await client.helped(cid, index: idx)
    } catch {
      self.error = error.localizedDescription
      return
    }
    func mark(_ list: [Retelling]?) -> [Retelling]? {
      list?.map {
        var x = $0
        if x.confusionId == cid, x.index == idx { x.helped = true }
        x.deeper = mark(x.deeper)
        return x
      }
    }
    update(animated: true) {
      $0.retellings = mark($0.retellings)
      $0.asked = mark($0.asked)
      $0.reworded = mark($0.reworded.map { [$0] })?.first
    }
  }

  func editCard(_ fields: [String: String]) async -> Bool {
    guard let cid = snap?.step?.cardId else { return false }
    var ok = false
    await run {
      try await self.client.editCard(cid, fields)
      ok = true
    }
    return ok
  }

  /// Stop here. The server keeps any answered card; a shown card goes back in the queue.
  func end() async {
    ending = true
    cancelMic()
    if let sid = snap?.sessionId { try? await client.endSession(sid) }
    polling = nil
    drop()
  }

  func scene(_ phase: ScenePhase) {
    events.append(["at": monotonic(), "phase": phase == .active ? "foreground" : "background"])
    // Nothing records in the background. A glance at Control Center or a banner isn't leaving.
    if phase == .background { Task { await cutRecordingShort() } }
    // It may have been answered on another device meanwhile.
    if phase == .active, snap?.followUp == .open, let aid = snap?.submitted?.attemptId {
      Task { await refresh(aid) }
    }
  }

  private func markRendered() {
    timing = ["rendered_at": monotonic()]
    recordingEndedAt = nil
    interrupted = snap?.draft.isEmpty == false || snap?.step?.retry == true
    events = []
  }

  private func run(_ work: @escaping () async throws -> Void) async {
    busy = true
    error = nil
    do { try await work() } catch { self.error = error.localizedDescription }
    busy = !afterRead.isEmpty
  }
}
