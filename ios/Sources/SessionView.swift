import SwiftUI

/// One open-ended session: reviews first, then lesson cards, until he stops or nothing is left.
struct SessionView: View {
  @ObservedObject var model: SessionModel
  /// For a break's "Any words you marked?".
  var lookups: any LookupAPI
  var close: () -> Void
  @Environment(\.scenePhase) private var scenePhase
  @State private var editing = false
  @ReduceMotion private var reduce

  /// One per card: a new one slides in from the trailing edge and the last leaves to the
  /// leading edge. Its answer's feedback replaces the question in place, with a fade.
  var cardKey: String {
    if let u = model.snap?.ungraded.first { return "ungraded \(u.attemptId)" }
    guard let step = model.step else { return "loading" }
    return step.done == true ? "done" : "step \(step.stepId.map(String.init) ?? "")"
  }

  var screenKey: String { cardKey + (model.snap?.submitted != nil ? " answered" : "") }

  var body: some View {
    NavigationStack {
      VStack(spacing: 0) {
        TopBar(
          model: model,
          close: {
            Task {
              await model.end()
              close()
            }
          }, edit: { editing = true })
        if let notice = model.notice {
          Label(notice, systemImage: "exclamationmark.circle")
            .font(.subheadline)
            .foregroundStyle(Color.text1)
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(12)
            .card(fill: .s2, radius: 12)
            .padding(.horizontal, 16).padding(.top, 12)
            .accessibilityIdentifier("draftNotice")
            .onChange(of: notice, initial: true) {
              Voice.say(notice)
            }
        }
        ZStack {
          content
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .id(cardKey)
            .transition(
              reduce
                ? .opacity
                : .asymmetric(
                  insertion: .move(edge: .trailing).combined(with: .opacity),
                  removal: .move(edge: .leading).combined(with: .opacity)))
        }
        .clipped()
        .animation(Motion.card(reduce), value: screenKey)
        .overlay(alignment: .bottom) {
          Color.clear.frame(height: 80)  // over the mic, or another Continue
            .contentShape(Rectangle())
            .onTapGesture {}
            .allowsHitTesting(model.arriving)
            .accessibilityHidden(true)
        }
      }
      .background(Color.bg.ignoresSafeArea())
      .toolbar(.hidden, for: .navigationBar)
    }
    .task { await model.begin() }
    .onChange(of: scenePhase) { _, phase in model.scene(phase) }
    .onChange(of: model.gone) { _, gone in if gone { close() } }
    .sheet(isPresented: $editing) { EditCardSheet(model: model) }
  }

  @ViewBuilder private var content: some View {
    if let first = model.snap?.ungraded.first {
      UngradedView(model: model, item: first)
    } else if let step = model.step {
      if step.done == true {
        DoneView(
          model: model, snap: model.snap, step: step,
          close: {
            Task {
              await model.end()
              close()
            }
          })
      } else if step.isReading {
        ReadingView(model: model, snap: model.snap, step: step)
      } else if step.kind == "words" {
        WordsView(model: model, lookups: lookups, book: model.snap?.bookId)
      } else if step.kind == "guesses" {
        GuessesView(model: model, guesses: step.guesses ?? [])
      } else if step.isGuess, step.type == "mc" {
        GuessView(model: model, snap: model.snap, step: step)
      } else if step.held == true, model.snap?.submitted != nil {
        HeldGuessView(model: model, snap: model.snap, step: step)
      } else if step.isQuestion, model.snap?.submitted != nil {
        FeedbackView(model: model, snap: model.snap, step: step)
      } else if step.isQuestion, ["free", "exact", "mc"].contains(step.type ?? "") {
        QuestionView(model: model, step: step)
      } else {
        WebOnlyView(close: {
          Task {
            await model.end()
            close()
          }
        })
      }
    } else {
      VStack {
        Spacer()
        if let error = model.error {
          ErrorNote(text: error)
          Button("Try again") { Task { await model.begin() } }.buttonStyle(
            QuietButtonStyle(color: .sage))
        } else {
          ProgressView().tint(.text2)
        }
        Spacer()
      }
      .padding(16)
    }
  }
}

// MARK: - Chrome

private struct TopBar: View {
  @ObservedObject var model: SessionModel
  var close: () -> Void
  var edit: () -> Void

  var body: some View {
    let step = model.step
    let bar = step?.lessonBar
    VStack(spacing: 0) {
      HStack(spacing: 4) {
        Button(action: close) {
          Image(systemName: "xmark").font(.system(size: 17, weight: .medium))
            .foregroundStyle(Color.text2).frame(width: 44, height: 44)
        }
        .accessibilityLabel("End session")
        .accessibilityIdentifier("endSession")
        if let bar {
          HStack(spacing: 4) {
            ForEach(Array(bar.segments.enumerated()), id: \.offset) { _, seg in
              Bar(share: seg.share)
            }
          }
        } else if step?.done != true, let step {
          Spacer()
          Text(model.snap?.book.map { "\($0) · \(Self.part(step))" } ?? "Review")
            .font(.system(size: 17, weight: .semibold)).foregroundStyle(Color.text1)
            .accessibilityIdentifier("sessionTitle")
          Spacer()
        } else {
          Spacer()
        }
        Menu {
          Button("Edit card", systemImage: "wrench.adjustable", action: edit)
            // A held guess: its answer isn't shown, so an edit would overwrite it unseen.
            .disabled(
              model.snap?.submitted == nil || step?.held == true
                || model.snap?.hidesReference == true)
          Button("End session", systemImage: "xmark", role: .destructive, action: close)
        } label: {
          Image(systemName: "ellipsis").font(.system(size: 17, weight: .medium))
            .foregroundStyle(Color.text2).frame(width: 44, height: 44)
        }
        .accessibilityIdentifier("more")
      }
      .padding(.horizontal, 8)
      if let bar {
        HStack {
          Text(bar.title).lineLimit(1)
          Spacer()
          Text(
            bar.segments[safe: bar.current]?.title == "Closing questions"
              ? "Closing questions"
              : "Item \(bar.current + 1) of \(bar.segments.count - (bar.segments.last?.title == "Closing questions" ? 1 : 0))"
          )
        }
        .font(.system(size: 13)).foregroundStyle(Color.text3)
        .padding(.horizontal, 20).padding(.top, 6)
      } else if let step, step.done != true, model.snap?.book == nil, model.snap?.single != true,
        let start = model.snap?.reviewStartMinutes
      {
        Bar(share: 1 - Double(step.reviewMinutes) / Double(max(start, step.reviewMinutes, 1)))
          .padding(.horizontal, 20)
      }
    }
  }

  /// Which part of a section break the step is.
  static func part(_ step: Step) -> String {
    switch step.role {
    case "recall": return "recall"
    case "line_finish", "line_who", "line_why": return "key lines"
    case "concept": return "concepts"
    case "preview": return "guessing ahead"
    default:
      return step.kind == "guesses" ? "guesses checked" : step.kind == "words" ? "words" : "break"
    }
  }
}
extension Array {
  subscript(safe i: Int) -> Element? { indices.contains(i) ? self[i] : nil }
}
struct ErrorNote: View {
  var text: String

  var body: some View {
    Label(text, systemImage: "exclamationmark.circle")
      .font(.system(size: 13)).foregroundStyle(Color.text2)
      .padding(.horizontal, 12).padding(.vertical, 8)
      .card(fill: .s2, radius: 12)
  }
}
private struct BottomButton: View {
  var title: String
  var id: String
  var disabled = false
  var asking = false
  var quiet = false
  /// Tapped, and what it does is on its way.
  var working = false
  var action: () -> Void

  var body: some View {
    Button(title, action: action)
      .keyboardShortcut(asking ? nil : KeyboardShortcut(.rightArrow, modifiers: .command))
      .buttonStyle(PrimaryButtonStyle(quiet: quiet, working: working))
      .disabled(disabled || working)
      .accessibilityValue(working ? "Loading" : "")
      .accessibilityIdentifier(id)
      .padding(.horizontal, 16).padding(.top, 12).padding(.bottom, 8)
  }
}

// MARK: - Reading

private struct ReadingView: View {
  @ObservedObject var model: SessionModel
  @FocusState private var asking: Bool
  /// The card's state as last drawn: it stays put while the card leaves, instead of
  /// showing the next card's state as it slides away.
  let snap: Snapshot?
  var step: Step

  var kicker: (String, String) {
    switch step.kind {
    case "example": return ("Worked example", "hammer")
    case "synthesis": return ("Putting it together", "square.stack.3d.up")
    default: return ("Explanation", "lightbulb")
    }
  }

  var body: some View {
    VStack(spacing: 0) {
      ScrollView {
        VStack(spacing: 12) {
          VStack(alignment: .leading, spacing: 12) {
            Kicker(text: kicker.0, symbol: kicker.1)
            let parts = ReadingView.lead(step.body ?? "")
            if !parts.lead.isEmpty {
              Text(RichText.inline(parts.lead))
                .font(.system(size: 24, weight: .semibold))
                .foregroundStyle(Color.text1)
                .fixedSize(horizontal: false, vertical: true)
            }
            if !parts.rest.isEmpty { RichText(text: parts.rest).padding(.top, 2) }
          }
          .frame(maxWidth: .infinity, alignment: .leading)
          .padding(EdgeInsets(top: 22, leading: 20, bottom: 20, trailing: 20))
          .background(
            LinearGradient(
              colors: [Color(hex: 0x1e1c19), Color(hex: 0x1a1816)], startPoint: .top,
              endPoint: .bottom),
            in: RoundedRectangle(cornerRadius: 22, style: .continuous)
          )
          .overlay(RoundedRectangle(cornerRadius: 22, style: .continuous).strokeBorder(Color.line))
          OtherWays(model: model, snap: snap, focused: $asking, opened: .constant(false))
        }
        .padding(.horizontal, 16).padding(.top, 22).padding(.bottom, 32)
      }
      .scrollDismissesKeyboard(.interactively)
      .fadesAtBottom()
      if let error = model.error { ErrorNote(text: error) }
      if step.kind == "explain" { DontGetIt(model: model, snap: snap).padding(.top, 8) }
      BottomButton(
        title: "Next", id: "next", disabled: model.busy, asking: asking, working: model.movingOn
      ) {
        Task { await model.next() }
      }
    }
  }

  /// The first sentence is the card's headline; the rest is body text.
  static func lead(_ text: String) -> (lead: String, rest: String) {
    let t = text.trimmingCharacters(in: .whitespacesAndNewlines)
    if t.contains("```") || t.count < 140 { return t.contains("```") ? ("", t) : (t, "") }
    if let r = t.range(of: ". ") {
      return (String(t[..<r.lowerBound]) + ".", String(t[r.upperBound...]))
    }
    return (t, "")
  }
}

// MARK: - I don't get this

/// Until the first tap; then what it brought has its own buttons. On a question it first asks
/// why, and each reason gets its own help (docs/research/confused-why-cards.md).
private struct DontGetIt: View {
  @ObservedObject var model: SessionModel
  /// The card's state as last drawn: it stays put while the card leaves, instead of
  /// showing the next card's state as it slides away.
  let snap: Snapshot?
  @State private var asking = false
  @State private var picked: String?

  var answered: Bool { snap?.submitted != nil }
  var isQuestion: Bool { snap?.step?.isQuestion == true }

  /// The reasons still on offer: not one already tried on this card; "I don't know the
  /// answer" only before answering (once answered, its answer is on screen), "This is obvious
  /// to me" only after (a case built before would restate the unseen answer), neither on a guess.
  var reasons: [(label: String, reason: String)] {
    let all = [
      ("I don't know the answer", "unknown"), ("The question is unclear", "unclear"),
      ("This is obvious to me", "obvious"),
    ]
    return all.filter { _, r in
      // A guess (role preview): no answer to not know yet, and a case built on it could
      // hand him its held answer.
      !(snap?.tried ?? []).contains(r) && !(r == "unknown" && answered)
        && !(r == "obvious" && !answered)
        && !(r != "unclear" && snap?.step?.role == "preview")
    }
  }

  var body: some View {
    // After a reason's help failed: why, beside Try again, and still the other reasons.
    VStack(spacing: 4) {
      if let error = model.error, model.retryReason != nil, model.explaining == nil {
        ErrorNote(text: error).accessibilityIdentifier("retryError")
      }
      buttons
    }
  }

  var buttons: some View {
    HStack(spacing: 8) {
      if let reason = model.retryReason, model.explaining == nil {
        Button {
          pick(reason)
        } label: {
          Label("Try again", systemImage: "arrow.clockwise").padding(.horizontal, 12)
            .frame(minHeight: 44).contentShape(Rectangle())
        }
        .font(.system(size: 15, weight: .semibold)).foregroundStyle(Color.sage)
        .accessibilityIdentifier("tryAgain")
      }
      ask
    }
  }

  @ViewBuilder var ask: some View {
    if model.explaining == nil, isQuestion ? !reasons.isEmpty : snap?.retellings == nil {
      Button {
        if isQuestion { asking = true } else { Task { await model.dontGetIt() } }
      } label: {
        Text("I don't get this").padding(.horizontal, 12).frame(minHeight: 44).contentShape(
          Rectangle())
      }
      .font(.system(size: 15, weight: .semibold)).foregroundStyle(Color.text2)
      .accessibilityIdentifier("dontGetIt")
      .confirmationDialog(
        "What's getting in the way?", isPresented: $asking, titleVisibility: .visible
      ) {
        ForEach(reasons, id: \.reason) { r in Button(r.label) { pick(r.reason) } }
      } message: {
        Text(
          reasons.contains { $0.reason == "unknown" }
            ? "If you don't know, we'll show the answer and count it as incorrect."
            : "Each gets its own help.")
      }
      .sensoryFeedback(.selection, trigger: picked)
    }
  }

  func pick(_ reason: String) {
    picked = reason
    Task { await model.dontGetIt(reason) }
  }
}

/// The card told other ways, each with "Closer, but still lost" for a slower take, then his
/// own questions and a box to ask one. Every version can be marked "This helped".
private struct OtherWays: View {
  @ObservedObject var model: SessionModel
  /// The card's state as last drawn: it stays put while the card leaves, instead of
  /// showing the next card's state as it slides away.
  let snap: Snapshot?
  @State private var question = ""
  @FocusState.Binding var focused: Bool
  var tutor = false
  @Binding var opened: Bool
  @ReduceMotion private var reduce

  var body: some View {
    if tutor || snap?.retellings != nil || snap?.asked != nil {
      let ways = snap?.retellings ?? []
      VStack(alignment: .leading, spacing: 10) {
        ForEach(Array(ways.enumerated()), id: \.offset) { i, way in
          let takes = [way] + (way.deeper ?? [])
          VStack(alignment: .leading, spacing: 8) {
            if way.isCard {
              Offered(model: model, card: way)
            } else {
              // The last take carries "Closer, but still lost": it builds on that one.
              ForEach(Array(takes.enumerated()), id: \.offset) { j, take in
                Told(
                  model: model, way: take, symbol: j == 0 ? "arrow.triangle.branch" : "stairs",
                  deeper: j == takes.count - 1 ? i : nil)
              }
            }
          }
          .padding(14).frame(maxWidth: .infinity, alignment: .leading).card()
        }
        ForEach(Array((snap?.asked ?? []).enumerated()), id: \.offset) { _, a in
          Told(model: model, way: a, symbol: "questionmark.bubble")
            .padding(14).frame(maxWidth: .infinity, alignment: .leading).card()
        }
        if model.explaining == "ask" { Waiting(text: "Answering your question") }
        // A second reason on the same card: its wait shows under what the first brought.
        if let wait = model.explaining.flatMap({ Self.waiting[$0] }) { Waiting(text: wait) }
        if tutor && !focused {
          Button(opened ? "Edit question" : "Ask tutor") {
            if opened { focused = true } else { opened = true }
          }
          .buttonStyle(QuietButtonStyle(color: .sage))
          .keyboardShortcut("t", modifiers: [.command, .shift])
          .disabled(snap?.feedback?.final == nil || model.busy || model.explaining != nil)
          .accessibilityIdentifier("askTutor")
        }
        if !tutor || opened {
          questionField
        }
        if tutor && opened {
          Button("Back to card") {
            focused = false
            opened = false
          }
          .buttonStyle(QuietButtonStyle(color: .sage))
          .keyboardShortcut(.cancelAction)
          .disabled(model.explaining == "ask")
          .accessibilityIdentifier("closeTutor")
        }
      }
      .transition(.opacity)
    } else if let wait = model.explaining.flatMap({ Self.waiting[$0] }) {
      Waiting(text: wait).transition(.opacity)
    }
  }

  private var questionField: some View {
    HStack(alignment: .bottom, spacing: 8) {
      TextField(
        "", text: $question, prompt: Text("What's still unclear?").foregroundStyle(Color.text3),
        axis: .vertical
      )
      .font(.system(size: 15)).foregroundStyle(Color.text1).tint(.sage)
      .lineLimit(1...4)
      .focused($focused)
      .onAppear { if tutor { focused = true } }
      .disabled(model.explaining == "ask")
      .padding(.horizontal, 14).padding(.vertical, 12)
      .card(fill: .s1, stroke: focused ? .sage : .line, radius: 16)
      .animation(Motion.change(reduce), value: focused)
      .accessibilityIdentifier("unclearField")
      Button("Ask") {
        Task {
          if await model.ask(question) {
            question = ""
            focused = false
            opened = false
          }
        }
      }
      .buttonStyle(QuietButtonStyle(color: .sage))
      .keyboardShortcut(tutor && focused ? KeyboardShortcut(.return, modifiers: .command) : nil)
      .disabled(
        question.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
          || model.explaining != nil || model.busy
      )
      .accessibilityIdentifier("askUnclear")
    }
  }

  /// What the first tap is waiting on, by its reason ("first": an explanation card).
  static let waiting = [
    "first": "Finding other ways to explain it", "unknown": "Explaining the answer",
    "unclear": "Rewording the question", "obvious": "Writing a case you could get wrong",
  ]
}

/// A card offered after "I don't get this": its question, its answer on a tap, and one tap
/// to add it to his reviews. The card on screen stays as it is.
private struct Offered: View {
  @ObservedObject var model: SessionModel
  var card: Retelling
  @State private var showAnswer = false
  @ReduceMotion private var reduce

  var body: some View {
    VStack(alignment: .leading, spacing: 6) {
      Kicker(
        text: card.title,
        symbol: card.kind == "contrast" ? "arrow.left.arrow.right" : "books.vertical")
      Text(RichText.inline(card.text))
        .font(.system(size: 15, weight: .semibold)).foregroundStyle(Color.text1)
        .fixedSize(horizontal: false, vertical: true)
        .accessibilityIdentifier("offeredCard")
      if showAnswer, let answer = card.answer {
        RichText(text: answer, font: .system(size: 15), color: .text2)
          .transition(.opacity)
          .accessibilityIdentifier("offeredAnswerText")
      }
      HStack(spacing: 12) {
        Button {
          withAnimation(Motion.change(reduce)) { showAnswer.toggle() }  // under Reduce Motion: snaps
        } label: {
          Tall(text: showAnswer ? "Hide answer" : "Show answer")
        }
        .foregroundStyle(Color.text2)
        .accessibilityIdentifier("offeredAnswer")
        Spacer()
        if card.added == true {
          Label("In your reviews", systemImage: "checkmark")
            .foregroundStyle(Color.sage)
            .accessibilityIdentifier("cardAdded")
        } else {
          Button {
            Task { await model.addCard(card) }
          } label: {
            Tall(text: "Add to reviews")
          }
          .foregroundStyle(Color.sage)
          .accessibilityIdentifier("addCard")
        }
      }
      .font(.system(size: 13, weight: .semibold))
      .frame(minHeight: 44)
      .padding(.bottom, -8)  // 44 pt targets without a tall gap at the card's foot
      .sensoryFeedback(.success, trigger: card.added) { _, now in now == true }
    }
  }
}

/// A question's text, or after "The question is unclear" its rewording in its place, with
/// the original a tap away and "This helped" to keep the rewording for the card's rewrite.
private struct Prompt: View {
  @ObservedObject var model: SessionModel
  var original: String
  var reworded: Retelling?
  var font: Font
  var color: Color
  @State private var showOriginal = false
  @ReduceMotion private var reduce

  var body: some View {
    VStack(alignment: .leading, spacing: 4) {
      if reworded != nil, !showOriginal {
        Text("Reworded").font(.system(size: 13)).foregroundStyle(Color.text3)
          .accessibilityIdentifier("rewordedLabel")
      }
      Text(RichText.inline(reworded.map { showOriginal ? original : $0.text } ?? original))
        .font(font)
        .lineSpacing(3)
        .foregroundStyle(color)
        .fixedSize(horizontal: false, vertical: true)
        .accessibilityIdentifier("prompt")
      if let note = reworded?.note {  // the card asks two things: flagged to be split
        Label(note, systemImage: "scissors").font(.system(size: 13)).foregroundStyle(Color.text2)
          .fixedSize(horizontal: false, vertical: true)
          .padding(.top, 4)
          .accessibilityIdentifier("splitNote")
      }
      if let r = reworded {
        HStack(spacing: 12) {
          Button {
            withAnimation(Motion.change(reduce)) { showOriginal.toggle() }  // under Reduce Motion: snaps
          } label: {
            Tall(text: showOriginal ? "Show it reworded" : "Show the original")
          }
          .foregroundStyle(Color.text2)
          .accessibilityIdentifier("originalWording")
          Spacer()
          if r.helped == true {
            Label("Saved for the rewrite", systemImage: "checkmark")
              .foregroundStyle(Color.sage)
              .accessibilityIdentifier("helpedDone")
          } else {
            Button {
              Task { await model.helped(r) }
            } label: {
              Tall(text: "This helped")
            }
            .foregroundStyle(Color.text2)
            .accessibilityIdentifier("helped")
          }
        }
        .font(.system(size: 13, weight: .semibold))
        .frame(minHeight: 44)
        .transition(.opacity)
      }
    }
  }
}

/// One version: its title, its text, and one row with "This helped" and, given the
/// version's index, "Closer, but still lost".
private struct Told: View {
  @ObservedObject var model: SessionModel
  var way: Retelling
  var symbol: String
  var deeper: Int?

  var body: some View {
    VStack(alignment: .leading, spacing: 6) {
      Kicker(text: way.title, symbol: symbol)
      Collapsible(id: "told") { RichText(text: way.text, font: .system(size: 15), color: .text2) }
      HStack(spacing: 12) {
        if way.helped == true {
          Label("Saved for the rewrite", systemImage: "checkmark")
            .foregroundStyle(Color.sage)
            .accessibilityIdentifier("helpedDone")
        } else {
          Button {
            Task { await model.helped(way) }
          } label: {
            Tall(text: "This helped")
          }
          .foregroundStyle(Color.text2)
          .accessibilityIdentifier("helped")
        }
        Spacer()
        if let i = deeper {
          if model.explaining == "deeper \(i)" {
            ProgressView().tint(.sage)
            Text("Taking it slower").foregroundStyle(Color.text2)
              .accessibilityIdentifier("waiting")
          } else {
            Button {
              Task { await model.deeper(i) }
            } label: {
              Tall(text: "Closer, but still lost")
            }
            .foregroundStyle(Color.sage)
            .disabled(model.explaining != nil)
            .accessibilityIdentifier("deeper")
          }
        }
      }
      .font(.system(size: 13, weight: .semibold))
      .frame(minHeight: 44)
      .padding(.bottom, -8)  // 44 pt targets without a tall gap at the card's foot
    }
  }
}

/// A small text button's label, tapped anywhere in its 44 pt row height.
private struct Tall: View {
  var text: String

  var body: some View { Text(text).frame(minHeight: 44).contentShape(Rectangle()) }
}
private struct Waiting: View {
  var text: String

  var body: some View {
    HStack(spacing: 10) {
      ProgressView().tint(.sage)
      Text(text).font(.system(size: 13)).foregroundStyle(Color.text2)
    }
    .frame(minHeight: 44)
    .accessibilityIdentifier("waiting")
  }
}

// MARK: - Question

private struct QuestionView: View {
  @ObservedObject var model: SessionModel
  var step: Step
  @FocusState private var focused: Bool
  @FocusState private var asking: Bool
  @ReduceMotion private var reduce

  @State private var fieldHeight: CGFloat = 0
  @State private var checkHeight: CGFloat = 0
  /// Where SwiftUI ends the scroll area for the keyboard, and where the keyboard, with its Done
  /// bar, really starts.
  @State private var areaEnd: CGFloat = 0
  @State private var keyboardTop = CGFloat.infinity
  /// The strip kept clear at the area's foot while he types.
  @State private var strip: CGFloat = 56
  var inWords: Bool { step.type != "mc" }
  var typing: Bool { focused || asking }
  var micShown: Bool { inWords && MicDock<EmptyView>.shows(typing: typing, mic: model.mic) }
  var isReview: Bool { step.lessonBar == nil }
  var picked: String? {
    step.type == "mc" && !(model.snap?.draft ?? "").isEmpty ? model.snap?.draft : nil
  }

  var body: some View {
    VStack(spacing: 0) {
      ScrollViewReader { proxy in
        ScrollView {
          VStack(alignment: .leading, spacing: 0) {
            if isReview {
              VStack(alignment: .leading, spacing: 0) {
                HStack {
                  Kicker(
                    text: kicker.text, symbol: kicker.symbol,
                    color: step.role == "preview" ? .amber : .sage
                  )
                  .accessibilityIdentifier("questionKind")
                  Spacer()
                  // A book card out of its break names its book beside the answer
                  // type, on the same line; the title gives way when space is short.
                  HStack(spacing: 0) {
                    if let book = step.book, model.snap?.book == nil {
                      Text(book).lineLimit(1)
                      Text(" · ").fixedSize()
                    }
                    Text(typeLabel).fixedSize()
                  }
                  .font(.system(size: 13)).foregroundStyle(Color.text3)
                  .accessibilityElement(children: .ignore)
                  .accessibilityLabel(
                    [model.snap?.book == nil ? step.book : nil, typeLabel]
                      .compactMap { $0 }.joined(separator: " · ")
                  )
                  .accessibilityIdentifier(
                    step.book != nil && model.snap?.book == nil ? "bookTitle" : "answerType")
                }
                prompt.padding(.top, 10)
                answerArea.padding(.top, 16)
              }
              .padding(EdgeInsets(top: 20, leading: 18, bottom: 20, trailing: 18))
              .card()
            } else {
              Kicker(
                text: step.retry == true ? "Once more" : "Your turn", symbol: "questionmark.circle")
              prompt.padding(.top, 8)
              answerArea.padding(.top, 16)
            }
            if !micShown { AnswerNotes(model: model).padding(.top, 10) }
            VStack(spacing: 0) {
              if !inWords || !answer.isEmpty { check.padding(.top, 12) }
            }
            .frame(maxWidth: .infinity)
            .onGeometryChange(for: CGFloat.self) {
              $0.size.height
            } action: {
              checkHeight = $0
            }
            .id("checkAnswer")
            // Below Check answer, which stays right under the field above the keyboard.
            DontGetIt(model: model, snap: model.snap).frame(maxWidth: .infinity).padding(.top, 4)
            OtherWays(model: model, snap: model.snap, focused: $asking, opened: .constant(false))
              .padding(.top, 8)
          }
          .padding(.horizontal, 16).padding(.top, 18).padding(.bottom, inWords ? 32 : 16)
        }
        .fadesAtBottom()
        .scrollDismissesKeyboard(.interactively)
        // The keyboard's Done bar floats over the visible area's foot and takes taps there:
        // while typing, that strip is kept clear, so Check answer can scroll above it.
        .safeAreaPadding(.bottom, focused ? strip : 0)
        .onGeometryChange(for: CGFloat.self) {
          $0.frame(in: .global).maxY
        } action: {
          areaEnd = $0
        }
        .onChange(of: fieldHeight) {
          // A growing answer pushes Check answer down: keep it above the keyboard.
          guard focused else { return }
          withAnimation(Motion.change(reduce)) { proxy.scrollTo("checkAnswer", anchor: .bottom) }
        }
        // A long question pushes Check answer under the keyboard: bring it up with the field once
        // the keyboard is in, as Today does for Start lesson.
        .onReceive(
          NotificationCenter.default.publisher(for: UIResponder.keyboardWillChangeFrameNotification)
        ) {
          keyboardTop =
            ($0.userInfo?[UIResponder.keyboardFrameEndUserInfoKey] as? CGRect)?.minY ?? .infinity
        }
        .task(id: [focused ? 1 : 0, areaEnd, keyboardTop, checkHeight]) {
          // A long question pushes Check answer under the keyboard: bring it up with the field
          // once the keyboard is in and has stopped changing size, and as it first shows.
          guard focused else { return }
          try? await Task.sleep(for: .milliseconds(200))
          guard !Task.isCancelled else { return }
          // iOS 27 leaves the Done bar, and some of the time the word suggestions too, out of the
          // safe area.
          strip = max(0, areaEnd - keyboardTop) + 12
          await Task.yield()
          withAnimation(Motion.change(reduce)) { proxy.scrollTo("checkAnswer", anchor: .bottom) }
        }
      }
      if inWords { MicDock(model: model, typing: typing, asking: asking) { EmptyView() } }
    }
    .onChange(of: AnswerNotes(model: model).spoken) { _, said in
      if let said { Voice.say(said) }
    }
    .toolbar {
      ToolbarItemGroup(placement: .keyboard) {
        Spacer()
        Button("Done") { focused = false }.foregroundStyle(Color.sage)
      }
    }
  }

  var answer: String { model.snap?.draft ?? "" }

  var check: some View {
    Button("Check answer") {
      Task {
        guard model.step?.stepId == step.stepId else { return }
        await model.submit(answer)
      }
    }
    .keyboardShortcut(asking ? nil : KeyboardShortcut(.return, modifiers: .command))
    .buttonStyle(PrimaryButtonStyle(quiet: micShown))
    .disabled(
      answer.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || model.busy
        || model.mic != .idle
    )
    .accessibilityIdentifier("checkAnswer")
  }

  /// A review's label, or which part of a section break the question is.
  var kicker: (text: String, symbol: String) {
    if step.retry == true { return ("Once more", "arrow.triangle.2.circlepath") }
    switch step.role {
    case "line_finish": return ("Finish the line", "pencil")
    case "recall": return ("What happened", "text.book.closed")
    case "line_who": return ("Who says it", "person.wave.2")
    case "line_why": return ("Why it matters", "lightbulb")
    case "concept": return ("Concept", "square.stack.3d.up")
    case "preview": return ("Guess first, not scored", "dice")
    default: return ("Review", "arrow.triangle.2.circlepath")
    }
  }

  var typeLabel: String {
    switch step.type {
    case "exact": return "Short answer"
    case "mc": return "Pick one"
    default: return step.role == "line_finish" ? "Close is fine" : "In your own words"
    }
  }

  var prompt: some View {
    Prompt(
      model: model, original: step.prompt ?? "", reworded: model.snap?.reworded,
      font: .system(size: 20, weight: .semibold), color: .text1)
  }

  @ViewBuilder var answerArea: some View {
    if step.type == "mc" {
      VStack(spacing: 8) {
        ForEach(step.options ?? [], id: \.self) { option in
          Button {
            model.setDraft(option)
          } label: {
            Text(RichText.inline(option)).font(.system(size: 17))
              .foregroundStyle(Color.text1)
              .frame(maxWidth: .infinity, alignment: .leading)
              .padding(.horizontal, 16).padding(.vertical, 14)
              .card(
                fill: picked == option ? .sageBg : .s1,
                stroke: picked == option ? .sageLine : .line, radius: 18)
          }
          .buttonStyle(CardButtonStyle())
          .accessibilityIdentifier("option")
          .accessibilityAddTraits(picked == option ? .isSelected : [])
        }
      }
      .animation(Motion.change(reduce), value: picked)
      .sensoryFeedback(.selection, trigger: picked)
    } else {
      TypedAnswer(
        model: model,
        text: Binding(get: { model.snap?.draft ?? "" }, set: { model.setDraft($0) }),
        placeholder: step.type == "exact" ? "Short answer" : "Answer in your own words",
        lines: step.type == "exact" ? 1...3 : 3...12, minHeight: step.type == "exact" ? 60 : 112,
        focused: $focused, height: $fieldHeight)
    }
  }
}

/// The box for an answer in words, typed or spoken. It can't be edited while he speaks or the
/// words are written out: they are sent as soon as they land in it.
private struct TypedAnswer: View {
  @ObservedObject var model: SessionModel
  @Binding var text: String
  var placeholder: String
  var lines: ClosedRange<Int>
  var minHeight: CGFloat
  var id = "answerField"
  @FocusState.Binding var focused: Bool
  @Binding var height: CGFloat
  @ReduceMotion private var reduce

  var body: some View {
    VStack(alignment: .leading, spacing: 0) {
      TextField(
        "", text: $text, prompt: Text(placeholder).foregroundStyle(Color.text3), axis: .vertical
      )
      .font(.system(size: 17))
      .lineSpacing(3)
      .foregroundStyle(Color.text1)
      .tint(.sage)
      .lineLimit(lines)
      .focused($focused)
      .onGeometryChange(for: CGFloat.self) {
        $0.size.height
      } action: {
        height = $0
      }
      .accessibilityIdentifier(id)
      Spacer(minLength: 10)
      HStack {
        Spacer()
        if !text.isEmpty {
          Button("Clear") { text = "" }
            .font(.system(size: 13, weight: .semibold)).foregroundStyle(Color.text2)
            .frame(minWidth: 44, minHeight: 44)
            .accessibilityIdentifier("clearAnswer")
        }
      }
      .frame(minHeight: 44)
    }
    .padding(EdgeInsets(top: 14, leading: 16, bottom: 4, trailing: 12))
    .frame(minHeight: minHeight, alignment: .topLeading)
    .background(Color.s1, in: RoundedRectangle(cornerRadius: 20, style: .continuous))
    .overlay(
      RoundedRectangle(cornerRadius: 20, style: .continuous)
        .strokeBorder(focused ? Color.sage : Color.sageLine, lineWidth: 1.5)
    )
    .animation(Motion.change(reduce), value: focused)
    .contentShape(Rectangle())
    .onTapGesture { DispatchQueue.main.async { focused = true } }  // after the field's own tap, as in LookupSheet
    .disabled(model.mic != .idle)
    .onChange(of: model.mic) { _, mic in if mic != .idle { focused = false } }
  }
}

/// The mic at the foot of a question answered in words, the screen's main button: a tap starts
/// recording, the next stops and sends, in the same place. What went wrong with a recording or
/// its sending shows right above it. `above` keeps its place there, under Cancel, which shows
/// until the words are written out. While he types it steps aside, leaving only its shortcut.
private struct MicDock<Above: View>: View {
  @ObservedObject var model: SessionModel
  /// The keyboard is up, for this box or another.
  var typing: Bool
  /// Another box has it: no shortcut.
  var asking = false
  @ViewBuilder var above: Above

  /// A recording begun by the shortcut shows its button even while he types.
  static func shows(typing: Bool, mic: SessionModel.Mic) -> Bool { !typing || mic != .idle }
  var shown: Bool { Self.shows(typing: typing, mic: model.mic) }

  var body: some View {
    VStack(spacing: 0) {
      if shown {
        AnswerNotes(model: model, canceled: false).frame(maxWidth: .infinity, alignment: .leading)
          .padding(.horizontal, 16).padding(.top, 8)
      }
      if model.mic != .idle || (shown && model.micNote == SessionModel.canceled) {
        Group {
          if model.mic != .idle {
            Button("Cancel") { model.cancelRecording() }
              .buttonStyle(QuietButtonStyle())
              .accessibilityLabel("Cancel recording")
              .accessibilityHint("Throws it away and sends nothing")
              .accessibilityIdentifier("micCancel")
          } else {
            // Right where Cancel was, so that a second tap there lands on nothing.
            CanceledNote()
          }
        }
        .frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
        .padding(.horizontal, 16).padding(.top, 12).padding(.bottom, 14)
      }
      above
      if shown {
        MicButton(model: model, asking: asking)
          .padding(.horizontal, 16).padding(.top, 10).padding(.bottom, 8)
      } else if !asking {
        Button("") { Task { await model.toggleMic() } }
          .keyboardShortcut(MicButton.shortcut)
          .frame(width: 0, height: 0).opacity(0).accessibilityHidden(true)
      }
    }
  }
}

private struct CanceledNote: View {
  var body: some View {
    Text(SessionModel.canceled).font(.system(size: 15)).foregroundStyle(Color.text1)
      .accessibilityIdentifier("micCanceled")
  }
}

/// Why the last recording or answer wasn't sent. `spoken` is for the screen it's on to read out:
/// these notes come and go, and one that is there as they appear would go unsaid.
private struct AnswerNotes: View {
  @ObservedObject var model: SessionModel
  /// Say here that he canceled it: the mic's own place for that isn't on screen.
  var canceled = true

  /// Not one that help's own Try again shows, nor what the recording's says below.
  var error: String? {
    model.retryReason != nil || (model.canRetryRecording && model.error == SessionModel.notWritten)
      ? nil : model.error
  }

  var spoken: String? {
    let notes = [model.micNote, error, model.canRetryRecording ? SessionModel.notWritten : nil]
      .compactMap { $0 }
    return notes.isEmpty ? nil : notes.joined(separator: " ")
  }

  var body: some View {
    VStack(alignment: .leading, spacing: 6) {
      if model.micNote == SessionModel.canceled {
        if canceled { CanceledNote() }
      } else if let note = model.micNote {
        Text(note).font(.system(size: 15)).foregroundStyle(Color.text1)
          .accessibilityIdentifier("micNote")
      }
      if let error { ErrorNote(text: error) }
      if model.canRetryRecording {
        HStack(spacing: 8) {
          ErrorNote(text: SessionModel.notWritten)
          Button("Try again") { Task { await model.retryRecording() } }
            .buttonStyle(QuietButtonStyle(color: .sage))
            .accessibilityHint("Writes out the same recording and sends it")
            .accessibilityIdentifier("micRetry")
        }
      }
    }
  }
}

private struct MicButton: View {
  @ObservedObject var model: SessionModel
  var asking: Bool
  static let shortcut = KeyboardShortcut("m", modifiers: [.command, .shift])

  /// The answer is on its way, spoken or typed.
  var sending: Bool { model.mic == .idle && model.busy && model.snap?.submitted == nil }

  var body: some View {
    Button {
      Task { await model.toggleMic() }
    } label: {
      HStack(spacing: 12) {
        switch model.mic {
        case .idle where sending:
          ProgressView().tint(.text2)
          Text("Sending").foregroundStyle(Color.text1)
        case .idle, .starting:  // starting: the permission prompt may be up
          Image(systemName: "mic.fill").accessibilityHidden(true)
          Text("Speak your answer")
        case .recording:
          Image(systemName: "stop.fill").accessibilityHidden(true)
          Text("Stop and send")
          LevelBars(recorder: model.recorder)
        case .transcribing:
          ProgressView().tint(.text2)
          Text("Writing it out").foregroundStyle(Color.text1)
        }
      }
      .font(.title3.weight(.semibold))
      .lineLimit(1).minimumScaleFactor(0.6)
      .padding(.horizontal, 16)
      // One height in every state, so the button never moves under the finger.
      .dynamicTypeSize(...DynamicTypeSize.accessibility1)
    }
    .buttonStyle(PrimaryButtonStyle(height: 72))
    .keyboardShortcut(asking ? nil : Self.shortcut)
    .disabled(model.mic == .starting || model.mic == .transcribing || model.busy)
    .accessibilityLabel(
      sending
        ? "Sending"
        : model.mic == .recording
          ? "Stop and send" : model.mic == .transcribing ? "Writing it out" : "Speak your answer"
    )
    .accessibilityValue(model.mic == .recording ? "Recording" : "")
    .accessibilityIdentifier(
      model.mic == .idle
        ? "mic"
        : model.mic == .starting
          ? "micStarting"
          : model.mic == .recording ? "micStop" : "transcribing"
    )
    .sensoryFeedback(.success, trigger: model.mic) { $0 == .recording && $1 == .transcribing }
    .onChange(of: model.mic) { _, mic in
      // Not as recording starts: it would be in the recording.
      if mic == .transcribing { Voice.say("Writing it out") }
    }
  }
}

/// How loud the mic is, so it's plain that sound is coming in.
private struct LevelBars: View {
  let recorder: AudioRecorder

  var body: some View {
    TimelineView(.periodic(from: .now, by: 0.1)) { _ in
      let level = recorder.level
      HStack(spacing: 4) {
        ForEach([0.5, 0.8, 1, 0.7, 0.4], id: \.self) { share in
          Capsule().frame(width: 4, height: 5 + 27 * level * share)
        }
      }
      .frame(height: 32)
    }
    .accessibilityHidden(true)
  }
}

// MARK: - Guess

/// A guess before the card that teaches it: one tap, not scored, no grade. Once picked it
/// shows the right option, and the next card teaches it.
private struct GuessView: View {
  @ObservedObject var model: SessionModel
  /// The card's state as last drawn: it stays put while the card leaves, instead of
  /// showing the next card's state as it slides away.
  let snap: Snapshot?
  var step: Step

  var picked: String? { snap?.submitted != nil ? snap?.answer : nil }
  var right: String? { snap?.submitted?.reference }

  var body: some View {
    VStack(spacing: 0) {
      ScrollView {
        VStack(alignment: .leading, spacing: 0) {
          Kicker(text: "Guess first, not scored", symbol: "dice", color: .amber)
            .accessibilityIdentifier("guessLabel")
          Text(RichText.inline(step.prompt ?? ""))
            .font(.system(size: 20, weight: .semibold))
            .lineSpacing(3)
            .foregroundStyle(Color.text1)
            .fixedSize(horizontal: false, vertical: true)
            .padding(.top, 8)
          VStack(spacing: 8) {
            ForEach(step.options ?? [], id: \.self) { option($0) }
          }
          .padding(.top, 16)
          Text(
            step.held == true
              ? HeldGuessView.note
              : picked == nil
                ? "Tap your best guess. The next card teaches it."
                : "Not scored. The next card teaches it."
          )
          .font(.system(size: 13)).foregroundStyle(Color.text3)
          .padding(.top, 12).padding(.horizontal, 4)
          .accessibilityIdentifier("guessNote")
          if let error = model.error { ErrorNote(text: error).padding(.top, 10) }
        }
        .padding(.horizontal, 16).padding(.top, 18).padding(.bottom, 32)
      }
      .fadesAtBottom()
      if picked != nil {
        BottomButton(
          title: "Continue", id: "continue", disabled: model.busy, working: model.movingOn
        ) {
          Task { await model.next() }
        }
      }
    }
  }

  /// Before the tap, a button; after it, the right option in sage and his pick marked.
  @ViewBuilder func option(_ option: String) -> some View {
    if let picked {
      let isRight = option == right
      let isMine = option == picked
      HStack {
        Text(RichText.inline(option)).font(.system(size: 17))
        Spacer()
        if isRight || isMine {
          Text(isMine ? "Your guess" : "Right answer").font(.system(size: 13, weight: .semibold))
        }
      }
      .foregroundStyle(isRight ? Color.sage : isMine ? .text2 : .text3)
      .padding(.horizontal, 16).padding(.vertical, 14)
      .card(
        fill: isRight ? .sageBg : isMine ? .s2 : .s1,
        stroke: isRight ? .sageLine : isMine ? .line2 : .line, radius: 18
      )
      .opacity(isRight || isMine ? 1 : 0.55)
      .accessibilityIdentifier(isRight ? "guessRight" : "guessOther")
    } else {
      Button {
        Task { await model.submit(option) }
      } label: {
        Text(RichText.inline(option)).font(.system(size: 17))
          .foregroundStyle(Color.text1)
          .frame(maxWidth: .infinity, alignment: .leading)
          .padding(.horizontal, 16).padding(.vertical, 14)
          .card(fill: .s1, stroke: .line, radius: 18)
      }
      .buttonStyle(CardButtonStyle())
      .disabled(model.busy)
      .accessibilityIdentifier("guessOption")
    }
  }
}

/// A typed guess at a section not read yet: kept, with its answer held until the
/// section's break.
private struct HeldGuessView: View {
  @ObservedObject var model: SessionModel
  /// The card's state as last drawn: it stays put while the card leaves, instead of
  /// showing the next card's state as it slides away.
  let snap: Snapshot?
  var step: Step
  static let note =
    "Not scored. Answers after reading: the section's break shows this guess beside its answer."

  var body: some View {
    VStack(spacing: 0) {
      ScrollView {
        VStack(alignment: .leading, spacing: 10) {
          Kicker(text: "Guess saved", symbol: "checkmark", color: .amber)
          Text(RichText.inline(step.prompt ?? ""))
            .font(.system(size: 15)).foregroundStyle(Color.text2)
            .fixedSize(horizontal: false, vertical: true)
            .padding(.top, 2)
          AnswerBox(
            label: "Your guess", text: snap?.answer ?? "", fill: .s1, stroke: .line,
            labelColor: .text2)
          Text(Self.note).font(.system(size: 13)).foregroundStyle(Color.text3).padding(
            .horizontal, 4
          )
          .accessibilityIdentifier("guessNote")
          if let error = model.error { ErrorNote(text: error) }
        }
        .padding(.horizontal, 16).padding(.top, 10).padding(.bottom, 32)
      }
      .fadesAtBottom()
      BottomButton(
        title: "Continue", id: "continue", disabled: model.busy, working: model.movingOn
      ) {
        Task { await model.next() }
      }
    }
  }
}

/// A section break's look back: each guess he made before reading, beside its answer.
private struct GuessesView: View {
  @ObservedObject var model: SessionModel
  var guesses: [CheckedGuess]

  var body: some View {
    VStack(spacing: 0) {
      ScrollView {
        VStack(alignment: .leading, spacing: 10) {
          Kicker(text: "Your guesses, checked", symbol: "dice", color: .amber)
            .accessibilityIdentifier("guessesChecked")
          Text("What you guessed before reading, beside what happened. Not scored.")
            .font(.system(size: 13)).foregroundStyle(Color.text3)
          ForEach(Array(guesses.enumerated()), id: \.offset) { _, g in checked(g) }
          if let error = model.error { ErrorNote(text: error) }
        }
        .padding(.horizontal, 16).padding(.top, 18).padding(.bottom, 32)
      }
      .fadesAtBottom()
      BottomButton(title: "Next", id: "next", disabled: model.busy, working: model.movingOn) {
        Task { await model.next() }
      }
    }
  }

  /// A right pick sage, a wrong one coral, a typed guess neutral beside the answer.
  func checked(_ g: CheckedGuess) -> some View {
    VStack(alignment: .leading, spacing: 8) {
      Text(RichText.inline(g.prompt)).font(.system(size: 15, weight: .semibold)).foregroundStyle(
        Color.text1
      )
      .fixedSize(horizontal: false, vertical: true)
      AnswerBox(
        label: g.right == true
          ? "Your guess was right" : g.right == false ? "Your guess was wrong" : "Your guess",
        text: g.guess,
        fill: g.right == true ? .sageBg : g.right == false ? .coralBg : .s2,
        stroke: g.right == true ? .sageLine : g.right == false ? .coralLine : .line,
        labelColor: g.right == true ? .sage : g.right == false ? .coral : .text2)
      if g.right != true {
        AnswerBox(
          label: "What happened", text: g.answer, fill: .s1, stroke: .line, labelColor: .text2)
      }
    }
    .padding(14).frame(maxWidth: .infinity, alignment: .leading).card()
  }
}

/// A read section's break, once all of its own cards are asked (the server's words step):
/// "Any words you marked?" opens the lookup sheet for several words in a row, one card
/// each; closing it, or skipping, goes on with the break. `book`: nil in a break saved by
/// an older build, which can only skip.
private struct WordsView: View {
  @ObservedObject var model: SessionModel
  var lookups: any LookupAPI
  var book: Int?
  @State private var looking = false

  var body: some View {
    VStack(spacing: 0) {
      ScrollView {
        VStack(alignment: .leading, spacing: 10) {
          Kicker(text: "Words you marked", symbol: "character.book.closed")
          Text("Any words you marked?")
            .font(.system(size: 24, weight: .semibold)).foregroundStyle(Color.text1)
            .accessibilityIdentifier("wordsStep")
          Text(
            "Look them up now, one after another. Each becomes a card: the word on the front, its meaning and the book's sentence on the back."
          )
          .font(.system(size: 15)).foregroundStyle(Color.text2)
          .fixedSize(horizontal: false, vertical: true)
        }
        .padding(.horizontal, 16).padding(.top, 22)
        .frame(maxWidth: .infinity, alignment: .leading)
      }
      if let error = model.error { ErrorNote(text: error) }
      VStack(spacing: 8) {
        if book != nil {
          Button {
            looking = true
          } label: {
            Label("Look up words", systemImage: "magnifyingglass")
          }
          .buttonStyle(PrimaryButtonStyle())
          .disabled(model.busy)
          .accessibilityIdentifier("lookUpWords")
        }
        Button("No words. Continue") { Task { await model.next() } }
          .font(.system(size: 15, weight: .semibold)).foregroundStyle(Color.text2)
          .frame(maxWidth: .infinity, minHeight: 44)
          .disabled(model.busy)
          .accessibilityIdentifier("skipWords")
      }
      .padding(.horizontal, 16).padding(.top, 12).padding(.bottom, 8)
    }
    .sheet(isPresented: $looking, onDismiss: { Task { await model.next() } }) {
      if let book {
        LookupSheet(model: LookupModel(api: lookups, book: book, session: model.snap?.sessionId))
      }
    }
  }
}

// MARK: - Feedback

private struct FeedbackView: View {
  @ObservedObject var model: SessionModel
  @FocusState private var asking: Bool
  @FocusState private var replyFocused: Bool
  @State private var replyHeight: CGFloat = 0
  @State private var sendHeight: CGFloat = 0
  @State private var tutorOpen = false
  @ReduceMotion private var reduce
  /// The card's state as last drawn: it stays put while the card leaves, instead of
  /// showing the next card's state as it slides away.
  let snap: Snapshot?
  var step: Step

  var feedback: Feedback? { snap?.feedback }
  var final: String? { feedback?.final }
  /// The verdict on screen, once any follow-up is settled.
  var shown: String? { snap?.verdict }
  var wrong: Bool { shown == "Incorrect" }
  var failed: Bool { feedback?.needsGrade == true && final == nil }
  var pending: Bool { shown == nil && !failed }
  /// The follow-up waits for his reply, and none is on its way.
  var asked: Bool { snap?.followUp == .open && model.replying != snap?.submitted?.attemptId }
  var checking: Bool { snap?.followUp != nil && !asked }
  var unavailable: Bool { model.feedbackUnavailable && !asked }
  var grading: Bool { model.grading(snap) }
  /// The grade took too long to keep waiting for.
  var slow: Bool { model.late && pending && !asked }
  var color: Color { shown == nil ? .text2 : wrong ? .coral : .sage }
  var fill: Color { shown == nil ? .s1 : wrong ? .coralBg : .sageBg }
  var stroke: Color { shown == nil ? .line : wrong ? .coralLine : .sageLine }

  var body: some View {
    VStack(spacing: 0) {
      ScrollViewReader { proxy in
        scroll
          .onChange(of: replyFocused) { _, on in
            guard on else { return }
            // The keyboard covers the reply's button: bring it up, clear of the fade.
            Task {
              try? await Task.sleep(for: .milliseconds(350))
              withAnimation(Motion.change(reduce)) {
                proxy.scrollTo("skipFollowUp", anchor: .bottom)
              }
            }
          }
          .onChange(of: replyHeight + sendHeight) {
            guard replyFocused else { return }
            withAnimation(Motion.change(reduce)) { proxy.scrollTo("skipFollowUp", anchor: .bottom) }
          }
      }
      if snap?.followUp == nil {
        // Its slot is kept while the grade is on its way, so the grade arriving doesn't
        // shrink the scroll area and move what's in it.
        DontGetIt(model: model, snap: snap).padding(.top, 8)
          .opacity(pending ? 0 : 1).disabled(pending).accessibilityHidden(pending)
      }
      if asked {
        MicDock(model: model, typing: replyFocused) { next }
      } else {
        next
      }
    }
    .onChange(of: note) { _, said in
      if let said { Voice.say(said) }
    }
  }

  var note: String? { AnswerNotes(model: model).spoken }

  var micShown: Bool { asked && MicDock<EmptyView>.shows(typing: replyFocused, mic: model.mic) }

  var next: some View {
    BottomButton(
      title: grading ? "Grading" : "Continue", id: "continue",
      disabled: model.busy || grading || model.mic != .idle || tutorOpen
        || model.explaining == "ask",
      asking: asking || tutorOpen, quiet: asked, working: model.movingOn
    ) {
      Task { await model.next() }
    }
  }

  var scroll: some View {
    ScrollView {
      VStack(alignment: .leading, spacing: 10) {
        verdict
        if unavailable {
          Button("Try loading the grade again") { model.retryFeedback() }
            .buttonStyle(QuietButtonStyle(color: .sage))
            .disabled(model.busy)
        }
        Prompt(
          model: model, original: step.prompt ?? "", reworded: snap?.reworded,
          font: .system(size: 15), color: .text2
        )
        .padding(.top, 2)
        if step.type == "mc" {
          options  // the right option is marked there: no Reference box repeating it
        } else {
          mine
          if asked { question } else { followUp }
          if snap?.hidesReference != true {
            AnswerBox(
              label: "Reference", text: snap?.submitted?.reference ?? "", fill: .s1,
              stroke: .line, labelColor: .text2
            )
            .accessibilityIdentifier("reference")
          }
        }
        if wrong, step.type != "mc", let reason = feedback?.reason {
          Text(reason).font(.system(size: 15)).foregroundStyle(Color.text2)
            .accessibilityIdentifier("reason")
        }
        if shown == "Correct", let details = feedback?.details, !details.isEmpty {
          Text("Also worth knowing: \(details.joined(separator: "; "))")
            .font(.system(size: 15)).foregroundStyle(Color.text2)
            .fixedSize(horizontal: false, vertical: true)
            .accessibilityIdentifier("details")
        }
        if snap?.hidesReference != true, let why = snap?.submitted?.explanation, !why.isEmpty {
          VStack(alignment: .leading, spacing: 6) {
            Kicker(text: "Why", symbol: "lightbulb")
            Collapsible(id: "explanation") {
              RichText(text: why, font: .system(size: 15), color: .text2)
            }
          }
          .padding(14).frame(maxWidth: .infinity, alignment: .leading).card()
          .accessibilityElement(children: .contain)
          .accessibilityIdentifier("explanation")
        }
        if snap?.followUp == nil {
          OtherWays(
            model: model, snap: snap, focused: $asking, tutor: !failed, opened: $tutorOpen)
        }
        if let line = footnote {
          Text(line).font(.system(size: 13)).foregroundStyle(Color.text3).padding(.horizontal, 4)
            .contentTransition(.identity)  // swaps at once, like the verdict
            .accessibilityIdentifier("footnote")
        }
        if !micShown { AnswerNotes(model: model) }
      }
      .padding(.horizontal, 16).padding(.top, 10).padding(.bottom, 32)
    }
    .fadesAtBottom()
    .scrollDismissesKeyboard(.interactively)
    .scrollIndicatorsFlash(onAppear: true)
    .sensoryFeedback(trigger: shown) { Feedback.haptic(from: $0, to: $1) }
    .task(id: spoken) {
      // What it settles on: one change can draw twice. Nothing as the card leaves.
      try? await Task.sleep(for: .milliseconds(100))
      // Nor when the question is back because his reply didn't get through: the note says so,
      // and would be cut off.
      if !Task.isCancelled, model.snap?.submitted != nil, !asked || note == nil {
        Voice.say(spoken)
      }
    }
  }

  /// The follow-up, asked in place of the result.
  @ViewBuilder var question: some View {
    let reply = snap?.reply ?? ""
    VStack(alignment: .leading, spacing: 0) {
      Kicker(text: "Follow-up", symbol: "questionmark.bubble")
      Text(RichText.inline(feedback?.probe?.question ?? ""))
        .font(.system(size: 20, weight: .semibold)).lineSpacing(3).foregroundStyle(Color.text1)
        .fixedSize(horizontal: false, vertical: true)
        .padding(.top, 10)
        .accessibilityIdentifier("followUpQuestion")
      TypedAnswer(
        model: model, text: Binding(get: { reply }, set: { model.setReply($0) }),
        placeholder: "A few words", lines: 1...6, minHeight: 60, id: "followUpField",
        focused: $replyFocused, height: $replyHeight
      )
      .padding(.top, 16)
    }
    .padding(EdgeInsets(top: 20, leading: 18, bottom: 20, trailing: 18))
    .card()
    if !reply.isEmpty {
      Button("Answer follow-up") { Task { await model.sendReply() } }
        .keyboardShortcut(.return, modifiers: .command)
        .buttonStyle(PrimaryButtonStyle(quiet: micShown))
        .disabled(
          reply.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || model.busy
            || model.mic != .idle
        )
        .accessibilityIdentifier("sendReply")
        .onGeometryChange(for: CGFloat.self) {
          $0.size.height
        } action: {
          sendHeight = $0
        }
    }
    Button {
      Task { await model.skipFollowUp() }
    } label: {
      Tall(text: "Skip and see the result").frame(maxWidth: .infinity)
    }
    .font(.system(size: 15, weight: .semibold)).foregroundStyle(Color.text2)
    .accessibilityIdentifier("skipFollowUp")
    .id("skipFollowUp")
  }

  /// The follow-up and his reply, being checked or beside the result.
  @ViewBuilder var followUp: some View {
    if let probe = feedback?.probe {
      AnswerBox(
        label: "Follow-up", text: probe.answer ?? (checking ? snap?.reply : nil) ?? "Skipped",
        fill: .s1, stroke: .line, labelColor: .text2, question: probe.question
      )
      .accessibilityElement(children: .contain)
      .accessibilityIdentifier("followUp")
      if probe.status == "failed" {
        Text("Couldn't check your follow-up.")
          .font(.system(size: 13)).foregroundStyle(Color.text2).padding(.horizontal, 4)
      }
    }
  }

  var footnote: String? {
    if unavailable || slow {
      return "Your answer is saved. The grade will come later, so you can move on."
    }
    if failed { return "The grader didn't finish. Continue to see this card again." }
    if asked { return "One quick check before your result." }
    if final == "again", !checking {  // while it's checked, the reply can still turn it
      return step.lessonBar != nil
        ? "You'll see this one again before the lesson ends."
        : "You'll see this one again in a few cards."
    }
    return nil
  }

  var status: String {
    asked
      ? "One quick follow-up"
      : unavailable
        ? "Couldn't load your grade"
        : failed
          ? "Couldn't check this answer"
          : shown ?? (checking ? "Checking your follow-up" : "Checking your answer")
  }

  /// Read out as it changes: that it's grading, then the result, or that he can move on without.
  var spoken: String {
    grading
      ? "Grading. \(status)"
      : unavailable || slow ? "\(status). \(footnote ?? "")" : status
  }

  @ViewBuilder var verdict: some View {
    HStack(spacing: 10) {
      ZStack {
        if asked {
          Image(systemName: "questionmark").font(.system(size: 14, weight: .bold))
            .frame(width: 32, height: 32).background(Color.s2, in: Circle())
        } else if failed || unavailable {
          Image(systemName: "arrow.clockwise").frame(width: 32, height: 32)
            .background(Color.s2, in: Circle())
        } else if pending || checking {
          ProgressView().tint(.text2).frame(width: 32, height: 32)
            .background(Color.s2, in: Circle())
        } else {
          // The grade arriving: its mark pops in where the spinner was.
          Image(systemName: wrong ? "xmark" : "checkmark")
            .font(.system(size: 14, weight: .bold))
            .frame(width: 32, height: 32)
            .background(fill, in: Circle())
            .transition(.scale(scale: 0.4).combined(with: .opacity))
        }
      }
      .frame(width: 32, height: 32)
      // One label that swaps at once: two words fading over each other read as garble.
      Text(status).contentTransition(.identity)
    }
    .font(.system(size: 20, weight: .bold))
    .foregroundStyle(asked ? Color.text1 : color)
    .accessibilityIdentifier("verdict")
  }

  var mine: some View {
    AnswerBox(
      label: "Your answer", text: snap?.answer ?? "",
      fill: fill, stroke: stroke, labelColor: color,
      units: wrong ? feedback?.marks ?? [] : [])
  }

  /// Wrong pick coral, right answer sage, the rest faded.
  var options: some View {
    VStack(spacing: 8) {
      ForEach(step.options ?? [], id: \.self) { option in
        let isRef = option == snap?.submitted?.reference
        let isMine = option == snap?.answer
        HStack {
          Text(RichText.inline(option)).font(.system(size: 15))
          Spacer()
          if isMine { Text("Your pick").font(.system(size: 13, weight: .semibold)) }
        }
        .foregroundStyle(isRef ? Color.sage : isMine ? .coral : .text3)
        .padding(.horizontal, 14).padding(.vertical, 12)
        .card(
          fill: isRef ? .sageBg : isMine ? .coralBg : .s1,
          stroke: isRef ? .sageLine : isMine ? .coralLine : .line, radius: 18
        )
        .opacity(isRef || isMine ? 1 : 0.55)
      }
    }
  }
}
private struct AnswerBox: View {
  var label: String
  var text: String
  var fill: Color
  var stroke: Color
  var labelColor: Color
  var units: [IdeaUnit] = []
  var question: String?

  var body: some View {
    VStack(alignment: .leading, spacing: 4) {
      Text(label).font(.system(size: 13, weight: .semibold)).foregroundStyle(labelColor)
      if let question {
        Text(RichText.inline(question)).font(.system(size: 15)).foregroundStyle(Color.text2)
          .fixedSize(horizontal: false, vertical: true)
      }
      Text(RichText.inline(text)).font(.system(size: 15)).lineSpacing(2).foregroundStyle(
        Color.text1
      )
      .fixedSize(horizontal: false, vertical: true)
      if !units.isEmpty {
        VStack(alignment: .leading, spacing: 6) {
          ForEach(Array(units.enumerated()), id: \.offset) { _, u in
            HStack(alignment: .top, spacing: 8) {
              Image(systemName: u.present ? "checkmark" : "xmark").font(
                .system(size: 9, weight: .heavy)
              )
              .foregroundStyle(u.present ? Color.sage : .coral)
              .frame(width: 18, height: 18)
              .background(u.present ? Color.sageBg : .coralBg, in: Circle())
              Text(RichText.inline(u.unit)).font(.system(size: 13)).foregroundStyle(Color.text2)
            }
          }
        }
        .padding(.top, 6)
      }
    }
    .padding(.horizontal, 14).padding(.vertical, 12)
    .frame(maxWidth: .infinity, alignment: .leading)
    .card(fill: fill, stroke: stroke, radius: 18)
  }
}

// MARK: - End states

private struct DoneView: View {
  @ObservedObject var model: SessionModel
  /// The card's state as last drawn: it stays put while the card leaves, instead of
  /// showing the next card's state as it slides away.
  let snap: Snapshot?
  var step: Step
  var close: () -> Void
  @AppStorage(Pending.key) private var pendingJSON = "[]"
  @State private var leftover: [String] = []
  @State private var followUp: LessonStatus?
  @State private var error: String?
  @State private var starting = false

  var lesson: LessonBar? { snap?.lessonBar }
  var checking: Bool { model.checking }
  var card: FollowUpCard { FollowUpCard(leftover: leftover, followUp: followUp) }
  var single: Bool { snap?.single == true }
  /// The card whose answer was refused as the question expired, when it didn't come back.
  var refused: Int? { snap?.lastRejectedCard }
  var asked: Bool { snap?.served == true && refused == nil }

  var title: String {
    if single { return asked ? "Done" : "Nothing due right now" }
    return snap?.guessesOnly == true
      ? "Guesses saved" : snap?.book != nil ? "Break done" : "That's all for now"
  }

  var message: String {
    if single {
      return asked ? "That was your one card." : "There's no card to ask at the moment."
    }
    return snap?.guessesOnly == true
      ? "Read on. Once you finish the section, its break shows your guesses beside the answers."
      : snap?.book != nil
        ? "Its cards join your reviews. Read on, and move your bookmark on Today as you finish each chapter."
        : step.lessonMinutes > 0 || card == .tomorrow
          ? "Nothing else is waiting today. Your next lesson opens tomorrow."
          : "Nothing else is waiting. Start a new lesson from Today whenever you like."
  }

  var body: some View {
    VStack(spacing: 0) {
      Spacer()
      if card != .hidden, let lesson { more(lesson).padding(.horizontal, 16).padding(.bottom, 24) }
      if checking {
        // A read section's break waits for its last grades, a retry or another
        // live break: a miss comes back before "Any words you marked?". poll()
        // asks again until the server serves on.
        VStack(spacing: 14) {
          ProgressView().tint(.sage).frame(width: 64, height: 64)
            .background(Color.sageBg, in: RoundedRectangle(cornerRadius: 21, style: .continuous))
          Text("Checking your last answers").font(.system(size: 24, weight: .bold)).foregroundStyle(
            Color.text1)
          Text("The break goes on once they're graded.")
            .font(.system(size: 15)).foregroundStyle(Color.text2).multilineTextAlignment(.center)
        }
        .padding(.horizontal, 32)
        .accessibilityIdentifier("checkingAnswers")
      } else {
        VStack(spacing: 14) {
          IconTile(symbol: "leaf", fg: .sage, fill: .sageBg, size: 64)
          Text(title).font(.system(size: 24, weight: .bold)).foregroundStyle(Color.text1)
          Text(message).font(.system(size: 15)).foregroundStyle(Color.text2).multilineTextAlignment(
            .center)
        }
        .padding(.horizontal, 32)
        .accessibilityIdentifier("done")
      }
      Spacer()
      BottomButton(title: "Back to Today", id: "backToToday", action: close)
      if single, asked || refused != nil {
        Button(asked ? "One more" : "Try again") { Task { await model.one(refused) } }
          .buttonStyle(QuietButtonStyle(color: .sage))
          .disabled(model.busy)
          .accessibilityIdentifier("oneMore")
          .padding(.bottom, 8)
      }
    }
    .task(id: step) {
      await load()
      // Grades still on their way: a failed one waits for him (the server re-grades
      // failed answers when a session starts), an Again queues a retry. Keep asking.
      while !Task.isCancelled, model.snap?.ungraded.isEmpty == true, model.done {
        try? await Task.sleep(for: .seconds(5))
        await model.poll()
      }
    }
    .task(id: card == .writing) {
      // The same polling as Today, while the follow-up is being written.
      while !Task.isCancelled, card == .writing {
        try? await Task.sleep(for: .seconds(4))
        await load()
        if let list = await Pending.check(model.client, Pending.decode(pendingJSON)) {
          pendingJSON = Pending.encode(list)
        }
      }
    }
  }

  /// The server says whether a follow-up exists and when it opens; a relaunch on this
  /// screen therefore finds it, and the pending list covers a server that hasn't answered yet.
  func load() async {
    guard let id = lesson?.lessonId, let s = try? await model.client.lesson(id) else { return }
    leftover = s.leftoverPieces ?? []
    let known = s.followUp ?? Pending.decode(pendingJSON).first { $0.continues == id }?.id
    followUp = if let known { try? await model.client.lesson(known) } else { nil }
  }

  /// The pieces this lesson left for a follow-up, and what to do about them.
  func more(_ lesson: LessonBar) -> some View {
    VStack(alignment: .leading, spacing: 10) {
      Kicker(text: "There's more to \(lesson.title)", symbol: "leaf")
      VStack(alignment: .leading, spacing: 6) {
        ForEach(leftover, id: \.self) { piece in
          HStack(alignment: .top, spacing: 8) {
            Circle().fill(Color.sage).frame(width: 5, height: 5).padding(.top, 7)
            Text(piece).font(.system(size: 15)).foregroundStyle(Color.text1)
          }
        }
      }
      switch card {
      case .offer, .failed:
        if case .failed(let why) = card {
          Text("Couldn't write it: \(why)").font(.system(size: 13)).foregroundStyle(Color.text2)
        } else {
          Text("One lesson covers only so much. Continue with these next.")
            .font(.system(size: 13)).foregroundStyle(Color.text2)
        }
        Button(card == .offer ? "Continue" : "Try again") { Task { await start(lesson) } }
          .buttonStyle(QuietButtonStyle(color: .sage))
          .disabled(starting)
          .accessibilityIdentifier("continueFollowUp")
      case .writing:
        HStack(spacing: 10) {
          ProgressView().tint(.sage)
          Text("Writing the next lesson. It takes a few minutes; it'll also be on Today.")
            .font(.system(size: 13)).foregroundStyle(Color.text2)
        }
        .accessibilityIdentifier("followUpPending")
      case .start:
        // Its cards come next in this session.
        Button("Start the next lesson") {
          Task {
            await model.next()
            await load()  // still done: the budget filled up meanwhile, so it says tomorrow
          }
        }
        .buttonStyle(PrimaryButtonStyle())
        .accessibilityIdentifier("startFollowUp")
      case .tomorrow:
        Text(
          "The next lesson is ready. It opens tomorrow: today's review budget has no room for it."
        )
        .font(.system(size: 13)).foregroundStyle(Color.text2)
        .accessibilityIdentifier("followUpTomorrow")
      case .later:
        Text("The next lesson is ready. It comes after the lesson already under way.")
          .font(.system(size: 13)).foregroundStyle(Color.text2)
      case .hidden:
        EmptyView()
      }
      if let error { ErrorNote(text: error) }
    }
    .padding(16).frame(maxWidth: .infinity, alignment: .leading).card()
  }

  /// The server returns the follow-up already begun, if any, so a retry never duplicates it.
  func start(_ lesson: LessonBar) async {
    guard !starting else { return }
    starting = true
    defer { starting = false }
    do {
      let s = try await model.client.continueLesson(from: lesson.lessonId)
      let others = Pending.decode(pendingJSON).filter {
        $0.id != s.lessonId && $0.continues != lesson.lessonId
      }
      if s.status == "generating" {
        pendingJSON = Pending.encode(
          others + [PendingLesson(id: s.lessonId, target: lesson.title, continues: lesson.lessonId)]
        )
      }
      followUp = try await model.client.lesson(s.lessonId)
      error = nil
    } catch {
      self.error = error.localizedDescription
    }
  }
}

/// An earlier failed attempt. Continue queues it for another review.
private struct UngradedView: View {
  @ObservedObject var model: SessionModel
  var item: Ungraded

  var body: some View {
    VStack(spacing: 0) {
      ScrollView {
        VStack(alignment: .leading, spacing: 10) {
          HStack(spacing: 10) {
            Image(systemName: "hand.raised").font(.system(size: 14, weight: .bold))
              .frame(width: 32, height: 32).background(Color.s2, in: Circle())
            Text("Couldn't check this answer")
          }
          .font(.system(size: 20, weight: .bold)).foregroundStyle(Color.text2)
          Text("The grader couldn't finish this earlier answer. Continue to see the card again.")
            .font(.system(size: 13)).foregroundStyle(Color.text3)
          Text(RichText.inline(item.prompt)).font(.system(size: 15)).foregroundStyle(Color.text2)
            .fixedSize(horizontal: false, vertical: true)
          AnswerBox(
            label: "Your answer", text: item.answer, fill: .s1, stroke: .line, labelColor: .text2)
          AnswerBox(
            label: "Reference", text: item.reference, fill: .s1, stroke: .line, labelColor: .text2)
          if !item.explanation.isEmpty {
            VStack(alignment: .leading, spacing: 6) {
              Kicker(text: "Why", symbol: "lightbulb")
              RichText(text: item.explanation, font: .system(size: 15), color: .text2)
            }
            .padding(14).frame(maxWidth: .infinity, alignment: .leading).card()
          }
          if let error = model.error { ErrorNote(text: error) }
        }
        .padding(.horizontal, 16).padding(.top, 10)
      }
      BottomButton(
        title: "Continue", id: "continue", disabled: model.busy, working: model.movingOn
      ) {
        Task { await model.gradeLater(item.attemptId) }
      }
    }
  }
}
private struct WebOnlyView: View {
  var close: () -> Void

  var body: some View {
    VStack(spacing: 0) {
      Spacer()
      VStack(alignment: .leading, spacing: 10) {
        IconTile(symbol: "globe", fg: .sage, fill: .sageBg)
        Text("Continue on the web").font(.system(size: 20, weight: .semibold)).foregroundStyle(
          Color.text1)
        Text(
          "This one needs a code editor. Open learn on your laptop to do it there; the rest of your session waits for you."
        )
        .font(.system(size: 15)).foregroundStyle(Color.text2)
      }
      .padding(18).frame(maxWidth: .infinity, alignment: .leading).card()
      .padding(.horizontal, 16)
      Spacer()
      BottomButton(title: "End session", id: "endWeb", action: close)
    }
  }
}
private struct EditCardSheet: View {
  @ObservedObject var model: SessionModel
  @Environment(\.dismiss) private var dismiss
  @State private var prompt = ""
  @State private var answer = ""

  var body: some View {
    NavigationStack {
      Form {
        Section("Question") {
          TextField("Question", text: $prompt, axis: .vertical).accessibilityIdentifier(
            "editPrompt")
        }
        Section {
          TextField("Reference answer", text: $answer, axis: .vertical).accessibilityIdentifier(
            "editAnswer")
        } header: {
          Text("Reference answer")
        } footer: {
          Text("Changing the question or answer starts its schedule over.")
        }
        if let error = model.error { Text(error).foregroundStyle(Color.coral) }
      }
      .scrollContentBackground(.hidden)
      .scrollDismissesKeyboard(.interactively)
      .background(Color.bg)
      .navigationTitle("Edit card")
      .navigationBarTitleDisplayMode(.inline)
      .toolbar {
        ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
        ToolbarItem(placement: .confirmationAction) {
          Button("Save") {
            var fields: [String: String] = [:]
            if prompt != model.step?.prompt { fields["prompt"] = prompt }
            // A held guess's answer is never shown here, so it is never sent.
            if model.step?.held != true, answer != model.snap?.submitted?.reference {
              fields["answer"] = answer
            }
            Task {
              let ok = fields.isEmpty ? true : await model.editCard(fields)
              if ok { dismiss() }
            }
          }
          .disabled(
            prompt.trimmingCharacters(in: .whitespaces).isEmpty
              || answer.trimmingCharacters(in: .whitespaces).isEmpty)
        }
      }
    }
    .tint(.sage)
    .onAppear {
      prompt = model.step?.prompt ?? ""
      answer = model.snap?.submitted?.reference ?? ""
    }
  }
}
