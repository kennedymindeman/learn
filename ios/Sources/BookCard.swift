import SwiftUI

/// A book as GET /books shows it: the bookmark (the last chapter he finished, in the source
/// text's numbering) and its sections.
struct Book: Codable, Equatable, Identifiable {
    var bookId: Int
    var title: String
    var numbering: String        // straight | volumes: how his copy numbers chapters
    var volumes: [Int]           // chapters per volume
    var chapters: Int
    var bookmark: Int
    var bookmarkLabel: String?
    var sections: [BookSection]
    /// After a bookmark move: the sections it passed.
    var passed: [Int]?
    /// A bookmark was ever set. A server without the flag: one is set past chapter 0.
    var started: Bool?
    var id: Int { bookId }

    var needsSetup: Bool { !(started ?? (bookmark > 0)) }

    static let roman = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]

    /// Source chapter `ch` as his copy numbers it, as the server's books.chapter does:
    /// its volume (nil for straight numbering) and its chapter there.
    func place(_ ch: Int) -> (vol: Int?, ch: Int) {
        guard numbering == "volumes" else { return (nil, ch) }
        var ch = ch
        for (v, n) in volumes.enumerated() {
            if ch <= n { return (v, ch) }
            ch -= n
        }
        return (nil, ch)
    }

    /// "Vol. I, ch. 6" or "Chapter 6"; "Not started" for 0.
    func label(_ ch: Int) -> String {
        if ch == 0 { return "Not started" }
        let p = place(ch)
        guard let v = p.vol else { return "Chapter \(p.ch)" }
        return "Vol. \(Self.roman[safe: v] ?? String(v + 1)), ch. \(p.ch)"
    }

    /// A section's chapters: "Vol. I, ch. 1–7", "Chapters 1–7", or across two volumes
    /// "Vol. I, ch. 20 to Vol. II, ch. 3".
    func span(_ s: BookSection) -> String {
        let a = place(s.firstCh), b = place(s.lastCh)
        guard a.vol == b.vol else { return "\(label(s.firstCh)) to \(label(s.lastCh))" }
        return a.vol.map { "Vol. \(Self.roman[safe: $0] ?? String($0 + 1)), ch. \(a.ch)–\(b.ch)" }
            ?? "Chapters \(a.ch)–\(b.ch)"
    }

    /// The next section whose end opens a break: the first one ahead of the bookmark not
    /// passed yet (moved back, those ahead may be).
    var nextBreak: BookSection? { sections.first { $0.lastCh > bookmark && !$0.passed } }

    static let lastChapter = "That's the last chapter Learn has for this book."

    /// Under the rail: where the next break opens. Moved back behind sections already
    /// passed, what became of their breaks.
    var note: String {
        if bookmark >= chapters { return Self.lastChapter }
        guard let s = nextBreak else {
            let ahead = sections.filter { $0.lastCh > bookmark }  // all passed
            if let w = ahead.first(where: \.break) {
                return "You've read past here already. The break for \(span(w)) is still waiting."
            }
            if ahead.allSatisfy(\.joined) {
                return "You've read past here already: you joined the book after these chapters, so they have no break."
            }
            if !ahead.contains(where: \.joined) { return "You've read past here already; those breaks have run." }
            return "You've read past here already; those sections are done."
        }
        let end = place(s.lastCh).vol == nil ? "chapter \(place(s.lastCh).ch)" : label(s.lastCh)
        return "The break for \(span(s)) opens when you finish \(end)."
    }

    /// VoiceOver's name for +: it says when the tap finishes a section and opens its break.
    var plusLabel: String {
        let next = bookmark + 1
        if bookmark >= chapters { return Self.lastChapter }
        if let s = nextBreak, s.lastCh == next {
            return "Finished \(label(next)). Opens the break for \(span(s))"
        }
        return "Finished \(label(next))"
    }

    /// The break to offer: a read section's, still unfinished, or guesses for one ahead.
    var offered: BookSection? { sections.first { $0.break } }

    /// The break offer's line: when a waiting break opens and why, else what it has left.
    func offerText(_ s: BookSection) -> String {
        if let b = s.budget, let f = b.forecast, s.opens == "later" || s.opens == "tomorrow" {
            return s.opens == "later"
                ? "The break for \(span(s)) opens later today, after today's lesson. With it, reviews would take about \(f.minutes) min a day, within your \(b.minutes)-min budget."
                : "The break for \(span(s)) opens tomorrow. With it, reviews would take about \(f.minutes) min a day, over your \(b.minutes)-min budget."
        }
        return s.passed ? "The break for \(span(s)) is waiting: \(Self.waiting(s.parts))."
            : "Guesses for \(span(s)) before you read it. Not scored."
    }

    /// What a read section's break has left, from the server's `parts`: "recall, key lines
    /// and concepts", or with only its words step left "words to look up".
    static func waiting(_ parts: [String]?) -> String {
        let names: [(String, [String])] = [
            ("recall", ["recall"]), ("key lines", ["line_finish", "line_who", "line_why"]),
            ("concepts", ["concept"]), ("your guesses beside their answers", ["guesses"]),
            ("words to look up", ["words"]), ("guesses for the next section", ["preview"]),
        ]
        let left = names.filter { !Set($0.1).isDisjoint(with: parts ?? []) }.map(\.0)
        guard let last = left.last else { return "recall, key lines and concepts" }
        return left.count == 1 ? last : left.dropLast().joined(separator: ", ") + " and " + last
    }

    /// The chapters on the rail: the bookmark's volume, or with straight numbering the
    /// section he is reading.
    var rail: ClosedRange<Int> {
        let ch = max(bookmark, 1)
        if numbering == "volumes", let v = place(ch).vol {
            let start = volumes.prefix(v).reduce(0, +) + 1
            return start...max(start, min(start + volumes[v] - 1, chapters))
        }
        let s = sections.first { $0.lastCh >= ch } ?? sections.last
        return (s?.firstCh ?? 1)...max(s?.lastCh ?? chapters, s?.firstCh ?? 1)
    }
}

struct BookSection: Codable, Equatable {
    var sectionId: Int
    var firstCh: Int
    var lastCh: Int
    var passed: Bool
    var joined: Bool
    /// It has a break with something left: his guesses before reading it, or once read,
    /// its recall, key lines and concepts.
    var `break`: Bool
    /// What that break has left (reading._parts): card roles, "guesses", "words", "preview".
    var parts: [String]?
    /// A read section's break that waits (reading.waits): "later" once today's lesson is
    /// done, "tomorrow" when its cards don't fit today's review budget; else "now".
    var opens: String?
    /// For a waiting break: the budget and the forecast with its cards (and today's lesson's).
    var budget: Budget?
}

/// The book on Today: the bookmark with − and +, a rail of chapters, and the break when
/// one is waiting. Until a bookmark is first set, "Where are you?" sets it in one move that
/// joins the book there: the sections behind it pass without their breaks.
struct BookCard: View {
    var book: Book
    var busy: Bool
    /// To a chapter; `join` for the first-time setup.
    var move: (_ chapter: Int, _ join: Bool) -> Void
    var startBreak: (BookSection) -> Void
    /// Opens the lookup sheet for a word he marked.
    var lookUp: () -> Void = {}
    @State private var picked = 0

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack {
                Kicker(text: "Reading", symbol: "bookmark")
                Spacer()
                Text(book.title).font(.system(size: 13)).foregroundStyle(Color.text3).lineLimit(1)
            }
            if book.needsSetup { setup } else { bookmark }
            // Not before setup: a join could pass the section and strand his guesses.
            if !book.needsSetup, let s = book.offered { offer(s).padding(.top, 14) }
        }
        .padding(16)
        .background(LinearGradient(stops: [.init(color: Color(hex: 0x22281f), location: 0), .init(color: Color(hex: 0x1b1d18), location: 0.55),
                                           .init(color: Color(hex: 0x1a1917), location: 1)],
                                   startPoint: .topLeading, endPoint: .bottomTrailing),
                    in: RoundedRectangle(cornerRadius: 22, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 22, style: .continuous).strokeBorder(Color.sageLine))
        .padding(.top, 10)
    }

    var bookmark: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack(alignment: .bottom) {
                VStack(alignment: .leading, spacing: 2) {
                    Text("Your bookmark").font(.system(size: 13)).foregroundStyle(Color.text2)
                    Text(book.label(book.bookmark))
                        .font(.system(size: 26, weight: .semibold)).foregroundStyle(Color.text1)
                        .accessibilityIdentifier("bookmarkLabel")
                }
                Spacer()
                stepper("minus", to: book.bookmark - 1, id: "bookmarkMinus", label: "Back a chapter")
                stepper("plus", to: book.bookmark + 1, id: "bookmarkPlus", label: book.plusLabel)
            }
            .padding(.top, 10)
            rail.padding(.top, 14)
            Text(book.note).font(.system(size: 13)).foregroundStyle(Color.text2).padding(.top, 10)
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityIdentifier("bookNote")
            Button(action: lookUp) { Label("Look up a word", systemImage: "magnifyingglass") }
                .buttonStyle(QuietButtonStyle(color: .sage))
                .padding(.top, 12)
                .accessibilityIdentifier("lookUpWord")
        }
    }

    func stepper(_ symbol: String, to ch: Int, id: String, label: String) -> some View {
        let ok = (0...book.chapters).contains(ch) && !busy
        return Button { move(ch, false) } label: {
            Image(systemName: symbol).font(.system(size: 17, weight: .semibold))
                .foregroundStyle(ok ? Color.text1 : .text3)
                .frame(width: 44, height: 44)
                .background(Color.s2, in: RoundedRectangle(cornerRadius: 14, style: .continuous))
        }
        .disabled(!ok)
        .accessibilityLabel(label)
        .accessibilityIdentifier(id)
    }

    /// Finished chapters sage, the bookmark's raised, the rest dim.
    var rail: some View {
        let r = book.rail
        return VStack(spacing: 6) {
            HStack(alignment: .bottom, spacing: 2) {
                ForEach(Array(r), id: \.self) { ch in
                    RoundedRectangle(cornerRadius: 2, style: .continuous)
                        .fill(ch <= book.bookmark ? Color.sage : .s3)
                        .frame(height: ch == book.bookmark ? 16 : 10)
                }
            }
            HStack {
                Text(book.place(r.lowerBound).vol.map { "Vol. \(Book.roman[safe: $0] ?? "")" } ?? "ch. \(r.lowerBound)")
                Spacer()
                Text("ch. \(book.place(r.upperBound).ch)")
            }
            .font(.system(size: 12)).foregroundStyle(Color.text3)
        }
    }

    /// Never set: the last chapter he finished, picked in his copy's numbering. It joins
    /// the book there: every section up to it counts as read, with no break.
    var setup: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("Where are you?").font(.system(size: 22, weight: .semibold)).foregroundStyle(Color.text1)
                .padding(.top, 8)
            Text("Pick the last chapter you finished, or Not started. Sections you've finished count as read: no break for them, and their cards join your reviews.")
                .font(.system(size: 13)).foregroundStyle(Color.text2)
                .fixedSize(horizontal: false, vertical: true)
            HStack(spacing: 8) {
                Menu {
                    Picker("Last chapter finished", selection: $picked) {
                        Text("Not started").tag(0)
                        ForEach(1...max(book.chapters, 1), id: \.self) { Text(book.label($0)).tag($0) }
                    }
                } label: {
                    HStack {
                        Text(picked == 0 ? "Not started" : book.label(picked)).foregroundStyle(Color.text1)
                        Spacer()
                        Image(systemName: "chevron.up.chevron.down").foregroundStyle(Color.text3)
                    }
                    .font(.system(size: 17))
                    .padding(.horizontal, 14).frame(minHeight: 44)
                    .background(Color.s2, in: RoundedRectangle(cornerRadius: 14, style: .continuous))
                }
                .accessibilityLabel("Last chapter finished")
                .accessibilityValue(book.label(picked))
                .accessibilityIdentifier("chapterPicker")
                Button("Set") { move(picked, true) }
                    .buttonStyle(QuietButtonStyle(color: .sage))
                    .disabled(busy)
                    .accessibilityLabel("Set bookmark")
                    .accessibilityIdentifier("setBookmark")
            }
        }
    }

    func offer(_ s: BookSection) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(book.offerText(s))
                .font(.system(size: 15)).foregroundStyle(Color.text1)
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityIdentifier("breakOffer")
            if let b = s.budget {
                Text(b.summary("this break"))
                    .font(.system(size: 12)).foregroundStyle(Color.text3)
                    .fixedSize(horizontal: false, vertical: true)
                    .accessibilityIdentifier("breakBudget")
            }
            if (s.opens ?? "now") == "now" {  // no button that would serve nothing
                Button { startBreak(s) } label: {
                    Label(s.passed ? "Start the break" : "Guess first", systemImage: "play.fill")
                }
                .buttonStyle(PrimaryButtonStyle())
                .disabled(busy)
                .accessibilityIdentifier("startBreak")
            }
        }
    }
}
