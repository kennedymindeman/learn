import OSLog
import SwiftUI

/// POST /books/{id}/lookups: what a word means as the book uses it, and the book's sentence
/// using it from the chapter he is reading or the nearest before it (nil when none has it).
struct Lookup: Codable, Equatable {
    var lookupId: Int
    /// As the book writes it mid-sentence: "Caprice" comes back "caprice".
    var word: String
    var meaning: String
    var sentence: String?
    /// The sentence's chapter in his copy's numbering, "Vol. I, ch. 1".
    var chapter: String?
}

/// The vocab card a lookup became: the word on the front, the definition and the book's
/// sentence on the back.
struct VocabCard: Codable, Equatable {
    var cardId: Int
    var prompt: String
    var answer: String
}

/// What the lookup sheet needs from the server; the seam LookupModel's tests fake.
protocol LookupAPI {
    func lookup(_ book: Int, word: String, session: Int?) async throws -> Lookup
    func accept(_ lookup: Int, definition: String?) async throws -> VocabCard
    func transcribe(wav: Data) async throws -> String
}

extension APIClient: LookupAPI {}

/// One word at a time: typed or said, looked up, its definition edited if he likes, then
/// made a card. In a batch (a section break's "Any words you marked?") the sheet clears for
/// the next word after each card.
@MainActor
final class LookupModel: ObservableObject {
    /// Editing the word drops the result for the one before.
    @Published var word = "" {
        didSet {
            guard word != oldValue else { return }
            result = nil
            duplicate = false
            error = nil
            micNote = nil
        }
    }
    @Published private(set) var result: Lookup?
    /// The card's back as he edited it; it starts as the meaning.
    @Published var definition = ""
    @Published private(set) var looking = false
    @Published private(set) var saving = false
    @Published private(set) var error: String?
    /// The book already has a card for the word on screen.
    @Published private(set) var duplicate = false
    /// Words made cards in this sheet, in order.
    @Published private(set) var made: [String] = []
    @Published private(set) var mic = SessionModel.Mic.idle
    /// Under the box when Whisper heard nothing; the next mic tap or keystroke clears it.
    @Published private(set) var micNote: String?

    let book: Int
    /// The section break it was opened from: a batch, searched only up to that section's
    /// last chapter. nil from the book card.
    let session: Int?
    var batch: Bool { session != nil }
    private let api: any LookupAPI
    private let recorder: AudioRecorder

    init(api: any LookupAPI, book: Int, session: Int? = nil, recorder: AudioRecorder = Recorder()) {
        self.api = api
        self.book = book
        self.session = session
        self.recorder = recorder
    }

    var typed: String { word.trimmingCharacters(in: .whitespacesAndNewlines) }

    func lookUp() async {
        let w = typed
        guard !w.isEmpty, !looking, mic == .idle else { return }
        looking = true
        error = nil
        defer { looking = false }
        do {
            let r = try await api.lookup(book, word: w, session: session)
            guard typed == w else { return }  // he typed another word meanwhile
            withAnimation(Motion.change(Motion.reduced)) { result = r }  // the meaning opens under the word
            definition = r.meaning
        } catch {
            guard typed == w else { return }
            Logger(subsystem: "dev.kennedymindeman.learn", category: "lookup")
                .error("lookup failed: \(error.localizedDescription, privacy: .public)")
            self.error = "Couldn't look up “\(w)”. Try again."
        }
    }

    /// True once the card is made. The definition goes along only when he edited it.
    func makeCard() async -> Bool {
        guard let r = result, !saving, !duplicate else { return false }
        let d = definition.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !d.isEmpty else { return false }
        saving = true
        error = nil
        defer { saving = false }
        do {
            _ = try await api.accept(r.lookupId, definition: d == r.meaning ? nil : d)
            withAnimation(Motion.change(Motion.reduced)) { made.append(r.word) }
            if batch { word = "" }  // ready for the next one
            return true
        } catch APIError.exists {
            duplicate = true
        } catch {
            self.error = "Couldn't make the card: \(error.localizedDescription)"
        }
        return false
    }

    /// Clear the box for another word.
    func another() { word = "" }

    // MARK: Saying the word

    /// Tap to start recording, tap again to stop and send it to Whisper.
    func toggleMic() async {
        micNote = nil
        switch mic {
        case .idle:
            error = nil
            mic = .starting
            do {
                try await recorder.start()
                guard mic == .starting else {  // closed while the permission prompt was up
                    _ = recorder.stop()
                    return
                }
                mic = .recording
            } catch {
                if mic == .starting { mic = .idle }
                self.error = error.localizedDescription
            }
        case .recording:
            await transcribe(recorder.stop())
        case .starting, .transcribing:
            break
        }
    }

    /// What Whisper heard replaces the word, without the full stop it writes after one.
    func transcribe(_ wav: Data?) async {
        guard let wav else {
            mic = .idle
            return
        }
        mic = .transcribing
        error = nil
        do {
            let text = try await api.transcribe(wav: wav)
            mic = .idle
            let heard = text.trimmingCharacters(in: .whitespacesAndNewlines.union(.punctuationCharacters))
            guard !heard.isEmpty else {
                micNote = "Didn't catch anything. Try again."
                return
            }
            word = heard
        } catch {
            mic = .idle
            Logger(subsystem: "dev.kennedymindeman.learn", category: "mic")
                .error("transcription failed: \(error.localizedDescription, privacy: .public)")
            self.error = "Couldn't write that out. Try again, or type it."
        }
    }

    /// The sheet closed: stop recording, which frees the microphone.
    func stop() {
        if mic == .starting || mic == .recording { _ = recorder.stop() }
        mic = .idle
    }
}

/// The lookup sheet, from the book card or a section break's "Any words you marked?".
struct LookupSheet: View {
    @StateObject private var model: LookupModel
    @Environment(\.dismiss) private var dismiss
    @FocusState private var focused: Bool
    @FocusState private var editing: Bool
    @ReduceMotion private var reduce

    init(model: @autoclosure @escaping () -> LookupModel) {
        _model = StateObject(wrappedValue: model())
    }

    var body: some View {
        NavigationStack {
            VStack(spacing: 0) {
                ScrollView {
                    VStack(alignment: .leading, spacing: 12) {
                        input
                        if let r = model.result {
                            result(r)
                            card(r)
                        } else if model.looking {
                            HStack(spacing: 10) {
                                ProgressView().tint(.sage)
                                Text("Looking up “\(model.typed)”").font(.system(size: 15)).foregroundStyle(Color.text2)
                            }
                            .frame(minHeight: 44)
                            .accessibilityIdentifier("lookingUp")
                        }
                        if let error = model.error { ErrorNote(text: error) }
                        if !model.made.isEmpty { made }
                    }
                    .padding(.horizontal, 16).padding(.top, 12).padding(.bottom, 32)
                }
                .fadesAtBottom()
                .noTopEdgeEffect()
                .scrollDismissesKeyboard(.interactively)
                if model.result != nil { bottom.transition(.opacity) }
            }
            .animation(Motion.change(reduce), value: model.result == nil)
            .sensoryFeedback(.success, trigger: model.made.count)
            .sensoryFeedback(.error, trigger: model.error) { _, now in now != nil }
            .background(Color.bg.ignoresSafeArea())
            .navigationTitle(model.batch ? "Words you marked" : "Look up a word")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                if model.batch {
                    ToolbarItem(placement: .confirmationAction) {
                        Button("Done") { dismiss() }.accessibilityIdentifier("lookupDone")
                    }
                } else {
                    ToolbarItem(placement: .cancellationAction) {
                        Button("Cancel") { dismiss() }.accessibilityIdentifier("lookupCancel")
                    }
                }
            }
        }
        .tint(.sage)
        .onAppear { focused = true }
        .onDisappear { model.stop() }
    }

    /// The word box, with Say it and Clear attached; Look up under it until there's a result.
    @ViewBuilder var input: some View {
        VStack(alignment: .leading, spacing: 0) {
            TextField("", text: $model.word, prompt: Text("Type a word").foregroundStyle(Color.text3))
                .font(.system(size: 22, weight: .semibold))
                .foregroundStyle(Color.text1)
                .tint(.sage)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
                .submitLabel(.search)
                .onSubmit { Task { await model.lookUp() } }
                .focused($focused)
                .accessibilityIdentifier("lookupField")
            Spacer(minLength: 10)
            HStack {
                mic
                Spacer()
                if !model.word.isEmpty {
                    Button("Clear") {
                        model.another()
                        focused = true
                    }
                    .font(.system(size: 13, weight: .semibold)).foregroundStyle(Color.text2)
                    .frame(minWidth: 44, minHeight: 44)
                    .accessibilityIdentifier("clearWord")
                }
            }
        }
        .padding(EdgeInsets(top: 14, leading: 16, bottom: 4, trailing: 12))
        .background(Color.s1, in: RoundedRectangle(cornerRadius: 20, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 20, style: .continuous)
            .strokeBorder(focused ? Color.sage : Color.sageLine, lineWidth: 1.5))
        .animation(Motion.change(reduce), value: focused)
        .contentShape(Rectangle())
        // Next turn: a tap on the field itself has focused it by then. Setting focus in the
        // same turn as that tap raced it and could leave no field focused.
        .onTapGesture { DispatchQueue.main.async { focused = true } }
        if let note = model.micNote {
            Text(note).font(.system(size: 13)).foregroundStyle(Color.text2).padding(.horizontal, 4)
                .accessibilityIdentifier("micNote")
        }
        if model.result == nil {
            Text("Explained as this book uses it, with its sentence from the chapters you've read.")
                .font(.system(size: 13)).foregroundStyle(Color.text3).padding(.horizontal, 4)
            Button("Look up") {
                focused = false
                Task { await model.lookUp() }
            }
            .buttonStyle(PrimaryButtonStyle())
            .disabled(model.typed.isEmpty || model.looking || model.mic != .idle)
            .accessibilityIdentifier("lookUp")
        }
    }

    var mic: some View {
        Button { Task { await model.toggleMic() } } label: {
            HStack(spacing: 6) {
                switch model.mic {
                case .idle, .starting:  // starting: the permission prompt may be up
                    Image(systemName: "mic.fill")
                    Text("Say it")
                case .recording:
                    Image(systemName: "stop.circle.fill").foregroundStyle(Color.coral)
                    Text("Recording. Tap to stop").foregroundStyle(Color.text1)
                case .transcribing:
                    ProgressView().controlSize(.small).tint(.text2)
                    Text("Writing it out")
                }
            }
            .font(.system(size: 13, weight: .semibold)).foregroundStyle(Color.sage)
            .frame(minHeight: 44).contentShape(Rectangle())
        }
        .disabled(model.mic == .starting || model.mic == .transcribing || model.looking)
        .accessibilityIdentifier(model.mic == .idle ? "mic" : model.mic == .starting ? "micStarting"
                                 : model.mic == .recording ? "micStop" : "transcribing")
    }

    /// The word, its meaning, and the book's sentence using it.
    func result(_ r: Lookup) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(r.word).font(.system(size: 30, weight: .semibold, design: .serif)).foregroundStyle(Color.text1)
                .accessibilityIdentifier("lookupWord")
            Text(r.meaning).font(.system(size: 17)).lineSpacing(3).foregroundStyle(Color.text1)
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityIdentifier("meaning")
            if let s = r.sentence {
                VStack(alignment: .leading, spacing: 4) {
                    Text(r.chapter.map { "In the book · \($0)" } ?? "In the book")
                        .font(.system(size: 13, weight: .semibold)).foregroundStyle(Color.text2)
                    Text("“\(s)”").font(.system(size: 15, design: .serif)).lineSpacing(2).foregroundStyle(Color.text2)
                        .fixedSize(horizontal: false, vertical: true)
                        .accessibilityIdentifier("sentence")
                }
                .padding(.horizontal, 14).padding(.vertical, 12)
                .frame(maxWidth: .infinity, alignment: .leading)
                .card(fill: .s2, radius: 16)
            } else {
                Text("Not in the chapters you've read yet, so this is the sense the book most likely means.")
                    .font(.system(size: 13)).foregroundStyle(Color.text3)
                    .fixedSize(horizontal: false, vertical: true)
                    .accessibilityIdentifier("noSentence")
            }
        }
        .padding(18).frame(maxWidth: .infinity, alignment: .leading).card()
    }

    /// The card it makes: the word alone on the front, the definition (editable) on the back.
    func card(_ r: Lookup) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            Kicker(text: "The card", symbol: "rectangle.on.rectangle")
            HStack(alignment: .firstTextBaseline, spacing: 12) {
                Text("Front").font(.system(size: 13, weight: .semibold)).foregroundStyle(Color.text3)
                    .frame(width: 40, alignment: .leading)
                Text(r.word).font(.system(size: 17, weight: .semibold)).foregroundStyle(Color.text1)
            }
            HStack(alignment: .firstTextBaseline, spacing: 12) {
                Text("Back").font(.system(size: 13, weight: .semibold)).foregroundStyle(Color.text3)
                    .frame(width: 40, alignment: .leading)
                VStack(alignment: .leading, spacing: 6) {
                    TextField("", text: $model.definition, prompt: Text("Definition").foregroundStyle(Color.text3), axis: .vertical)
                        .font(.system(size: 15)).foregroundStyle(Color.text1).tint(.sage)
                        .lineLimit(1...6)
                        .focused($editing)
                        .disabled(model.duplicate)
                        .padding(.horizontal, 12).padding(.vertical, 10)
                        .card(fill: .s2, stroke: editing ? .sage : .line, radius: 14)
                        .animation(Motion.change(reduce), value: editing)
                        .accessibilityIdentifier("definitionField")
                    if r.sentence != nil {
                        Text("+ the book's sentence\(r.chapter.map { ", \($0)" } ?? "")")
                            .font(.system(size: 13)).foregroundStyle(Color.text3)
                    }
                }
            }
            if model.duplicate {
                Label("You already have a card for “\(r.word)” from this book.", systemImage: "checkmark.circle")
                    .font(.system(size: 13, weight: .semibold)).foregroundStyle(Color.text1)
                    .accessibilityIdentifier("duplicate")
            } else {
                Text(model.definition == r.meaning
                     ? "Only the word goes on the front, so you recall it instead of guessing from the sentence. Edit the back if you like."
                     : "Your edit goes on the back in place of Learn's meaning.")
                    .font(.system(size: 13)).foregroundStyle(Color.text3)
                    .fixedSize(horizontal: false, vertical: true)
                    .accessibilityIdentifier("cardNote")
            }
        }
        .padding(16).frame(maxWidth: .infinity, alignment: .leading).card()
    }

    /// At a break: the words made cards so far.
    var made: some View {
        VStack(alignment: .leading, spacing: 6) {
            Kicker(text: model.made.count == 1 ? "1 card made" : "\(model.made.count) cards made", symbol: "checkmark")
            ForEach(Array(model.made.enumerated()), id: \.offset) { _, w in
                Text(w).font(.system(size: 17)).foregroundStyle(Color.text1)
            }
        }
        .padding(14).frame(maxWidth: .infinity, alignment: .leading)
        .card(fill: .sageBg, stroke: .sageLine, radius: 18)
        .accessibilityElement(children: .combine)
        .accessibilityIdentifier("madeCards")
    }

    var bottom: some View {
        Group {
            if model.duplicate {
                Button("Look up another word") {
                    model.another()
                    focused = true
                }
                .accessibilityIdentifier("anotherWord")
            } else {
                Button(model.saving ? "Making the card" : "Make a card") {
                    editing = false
                    Task {
                        guard await model.makeCard() else { return }
                        if model.batch { focused = true } else { dismiss() }
                    }
                }
                .disabled(model.saving || model.definition.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                .accessibilityIdentifier("makeCard")
            }
        }
        .buttonStyle(PrimaryButtonStyle())
        .padding(.horizontal, 16).padding(.top, 12).padding(.bottom, 8)
    }
}
