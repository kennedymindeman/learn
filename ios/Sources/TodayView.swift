import SwiftUI

/// A lesson he asked for that is still being written (POST /lessons answers 202).
struct PendingLesson: Codable, Equatable, Identifiable {
    var id: Int
    var target: String
    var failed: String?
    /// The lesson whose leftover pieces this one teaches.
    var continues: Int?
}

/// Lessons being written, kept in UserDefaults so polling survives a relaunch. Today and
/// a session's done screen both poll them.
enum Pending {
    static let key = "lessons.pending"

    static func decode(_ json: String) -> [PendingLesson] {
        (try? JSONDecoder().decode([PendingLesson].self, from: Data(json.utf8))) ?? []
    }

    static func encode(_ list: [PendingLesson]) -> String {
        String(decoding: (try? JSONEncoder().encode(list)) ?? Data("[]".utf8), as: UTF8.self)
    }

    /// Check each lesson still generating once; the list without the ready ones and with
    /// failures marked, or nil when nothing changed.
    static func check(_ client: any SessionAPI, _ list: [PendingLesson]) async -> [PendingLesson]? {
        var list = list
        var changed = false
        for (i, p) in list.enumerated() where p.failed == nil {
            do {
                let s = try await client.lesson(p.id)
                guard s.status != "generating" else { continue }
                if s.status == "failed" { list[i].failed = s.error ?? "unknown error" } else { list[i].id = -1 }
            } catch APIError.status(404, _) {
                list[i].id = -1  // gone from the server
            } catch is DecodingError {
                list[i].failed = "can't read its status"  // he can dismiss it
            } catch {
                continue  // offline: try again later
            }
            changed = true
        }
        return changed ? list.filter { $0.id != -1 } : nil
    }
}

struct TodayView: View {
    var client: APIClient
    var openSession: () -> Void
    var openBreak: (BookBreak) -> Void = { _ in }
    var closed = 0
    @AppStorage("showStreak") private var showStreak = true
    @AppStorage(Pending.key) private var pendingJSON = "[]"
    @State private var progress: Progress?
    @State private var today: TodayStatus?
    @AppStorage("reminder.on") private var reminderOn = true
    @State private var reminderDenied = false
    @State private var books: [Book] = []
    @State private var moving = false
    /// The book whose lookup sheet is open.
    @State private var lookingUp: Book?
    @State private var error: String?
    @State private var target = ""
    @State private var starting = false
    @State private var ungraded = false
    /// "id\ttarget" of the lesson request last sent: a resend of the same target, even after
    /// a relaunch, reuses the id, so a lost response doesn't make two lessons.
    @AppStorage("lesson.request") private var request = ""
    @FocusState private var targetFocused: Bool
    @ReduceMotion private var reduce

    var pending: [PendingLesson] { Pending.decode(pendingJSON) }

    func setPending(_ list: [PendingLesson]) { withAnimation(Motion.change(reduce)) { pendingJSON = Pending.encode(list) } }

    var body: some View {
        NavigationStack {
            ScrollViewReader { proxy in
            ScrollView {
                VStack(alignment: .leading, spacing: 10) {
                    header
                    if let error { ErrorNote(text: error) }
                    if ungraded { ungradedRow }
                    ForEach(books) { b in
                        BookCard(book: b, busy: moving, move: { ch, join in Task { await move(b, to: ch, join: join) } },
                                 startBreak: { openBreak(BookBreak(b, $0)) }, lookUp: { lookingUp = b })
                    }
                    if let p = progress {
                        if let bar = p.lessonBar { lessonCard(bar, minutes: p.lessonMinutes, reviewsFirst: p.reviewMinutes > 0) }
                        if p.reviewMinutes > 0 { reviewRow(p.reviewMinutes) }
                        if p.lessonBar == nil, let b = p.budget {  // the lesson card shows it when there is one
                            Text(b.summary("this lesson"))
                                .font(.system(size: 12)).foregroundStyle(Color.text3).padding(.horizontal, 4)
                                .fixedSize(horizontal: false, vertical: true)
                                .accessibilityIdentifier("reviewBudget")
                        }
                        if p.lessonBar == nil, p.reviewMinutes == 0, pending.isEmpty, !ungraded,
                           books.allSatisfy({ $0.offered == nil }) { caughtUp }
                    }
                    ForEach(pending) { pendingCard($0) }
                    reminderRow
                    sectionLabel
                    newLesson.id("newLesson")
                }
                .padding(.horizontal, 16).padding(.top, 6).padding(.bottom, 24)
            }
            .scrollDismissesKeyboard(.interactively)
            .onChange(of: targetFocused) { _, on in
                guard on else { return }
                // Start lesson sits under the field: bring the whole box above the keyboard once it's up.
                Task {
                    try? await Task.sleep(for: .milliseconds(350))
                    withAnimation(Motion.change(reduce)) { proxy.scrollTo("newLesson", anchor: .bottom) }
                }
            }
            }
            .background(Color.bg.ignoresSafeArea())
            .refreshable { await load() }
            .toolbar(.hidden, for: .navigationBar)
            .navigationDestination(for: String.self) { _ in StreakView(client: client) }
        }
        .task(id: closed) { await load() }  // again after every session
        .onChange(of: reminderOn) { _, _ in Task { reminderDenied = !(await Reminder.refresh()) } }
        .task { await pollPending() }
        .sheet(item: $lookingUp) { b in LookupSheet(model: LookupModel(api: client, book: b.bookId)) }
    }

    // MARK: Pieces

    var header: some View {
        HStack(alignment: .bottom) {
            VStack(alignment: .leading, spacing: 2) {
                Text(Date.now.formatted(.dateTime.weekday(.wide).month(.wide).day()))
                    .font(.system(size: 15)).foregroundStyle(Color.text2)
                Text("Today").font(.system(size: 34, weight: .bold)).foregroundStyle(Color.text1)
            }
            Spacer()
            if progress != nil {
                NavigationLink(value: "streak") {
                    HStack(spacing: 6) {
                        Image(systemName: "flame.fill").font(.system(size: 14)).foregroundStyle(Color.amber)
                        if showStreak, let t = today, t.streak > 0 {
                            // A broken run is never announced: with none running, just "Streak".
                            VStack(alignment: .leading, spacing: 0) {
                                Text(t.streak == 1 ? "1 day" : "\(t.streak) days")
                                    .font(.system(size: 15, weight: .semibold)).foregroundStyle(Color.text1)
                                    .accessibilityIdentifier("dailyStreak")
                                Text(t.freezes == 0 ? "No freezes" : t.freezes == 1 ? "1 freeze" : "\(t.freezes) freezes")
                                    .font(.system(size: 12, weight: .medium)).foregroundStyle(Color.text2)
                                    .accessibilityIdentifier("freezes")
                            }
                        } else {
                            Text("Streak").font(.system(size: 15, weight: .semibold)).foregroundStyle(Color.text1)
                        }
                    }
                    .padding(.leading, 12).padding(.trailing, 14).frame(minHeight: 48)
                    .card(radius: 16)
                }
                .accessibilityIdentifier("streakPill")
                .padding(.bottom, 2)
            }
        }
        .padding(.bottom, 6)
    }

    func lessonCard(_ bar: LessonBar, minutes: Int, reviewsFirst: Bool) -> some View {
        let started = bar.share > 0
        let seg = bar.segments[safe: bar.current]
        return VStack(alignment: .leading, spacing: 0) {
            HStack {
                Kicker(text: started ? "Continue your lesson" : "Your next lesson", symbol: "leaf")
                Spacer()
                Text("\(minutesText(minutes)) left").font(.system(size: 13)).foregroundStyle(Color.text3)
            }
            Text(bar.title).font(.system(size: 20, weight: .semibold)).foregroundStyle(Color.text1).padding(.top, 8)
            if let seg {
                Text(seg.title == "Closing questions" ? "Closing questions"
                     : "Item \(bar.current + 1) of \(bar.segments.count - (bar.segments.last?.title == "Closing questions" ? 1 : 0)) · \(seg.title)")
                    .font(.system(size: 13)).foregroundStyle(Color.text2).padding(.top, 2)
            }
            Bar(share: bar.share).padding(.top, 12)
            if bar.opens == "tomorrow" {
                // The review cap or the budget holds it back today: no button that would serve nothing.
                Text(bar.budget.flatMap { b in b.forecast.map { f in f.minutes > b.minutes
                         ? "Opens tomorrow. With it, reviews would take about \(f.minutes) min a day, over your \(b.minutes)-min budget."
                         : "Opens tomorrow. Today's reviews come first." } }
                     ?? "Opens tomorrow.")
                    .font(.system(size: 13)).foregroundStyle(Color.text2).padding(.top, 12)
                    .fixedSize(horizontal: false, vertical: true)
                    .accessibilityIdentifier("lessonTomorrow")
            } else {
                Button(action: openSession) {
                    Label(started ? "Continue" : "Start", systemImage: "play.fill")
                }
                .buttonStyle(PrimaryButtonStyle())
                .accessibilityIdentifier("continueLesson")
                .padding(.top, 14)
            }
            if reviewsFirst, bar.opens != "tomorrow" {
                Text("A few reviews come first.").font(.system(size: 13)).foregroundStyle(Color.text3).padding(.top, 8)
            }
            if let b = bar.budget {
                // Plain text until learn#66's tappable numbers exist: the working, then why the budget is what it is.
                Text(b.summary("this lesson"))
                    .font(.system(size: 12)).foregroundStyle(Color.text3).padding(.top, 8)
                    .fixedSize(horizontal: false, vertical: true)
                    .accessibilityIdentifier("reviewBudget")
            }
        }
        .padding(16)
        .background(LinearGradient(stops: [.init(color: Color(hex: 0x22281f), location: 0), .init(color: Color(hex: 0x1b1d18), location: 0.55),
                                           .init(color: Color(hex: 0x1a1917), location: 1)],
                                   startPoint: .topLeading, endPoint: .bottomTrailing),
                    in: RoundedRectangle(cornerRadius: 22, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 22, style: .continuous).strokeBorder(Color.sageLine))
        .padding(.top, 10)
    }

    func reviewRow(_ minutes: Int) -> some View {
        Button(action: openSession) {
            HStack(spacing: 12) {
                IconTile(symbol: "arrow.triangle.2.circlepath", fg: .sage, fill: .sageBg)
                VStack(alignment: .leading, spacing: 1) {
                    Text("Review").font(.system(size: 17, weight: .semibold)).foregroundStyle(Color.text1)
                    Text("A short mix of what you've learned · \(minutesText(minutes))")
                        .font(.system(size: 13)).foregroundStyle(Color.text2)
                        .multilineTextAlignment(.leading)
                }
                Spacer()
                Image(systemName: "chevron.right").foregroundStyle(Color.text3)
            }
            .padding(.horizontal, 14).padding(.vertical, 12).card()
        }
        .buttonStyle(CardButtonStyle())
        .accessibilityIdentifier("review")
    }

    /// Answers the grader gave up on; a session opens with them.
    var ungradedRow: some View {
        Button(action: openSession) {
            HStack(spacing: 12) {
                IconTile(symbol: "hand.raised", fg: .text1)
                VStack(alignment: .leading, spacing: 1) {
                    Text("Answers to grade").font(.system(size: 17, weight: .semibold)).foregroundStyle(Color.text1)
                    Text("The grader couldn't finish some answers. Grade them to bring their cards back.")
                        .font(.system(size: 13)).foregroundStyle(Color.text2).multilineTextAlignment(.leading)
                }
                Spacer()
                Image(systemName: "chevron.right").foregroundStyle(Color.text3)
            }
            .padding(.horizontal, 14).padding(.vertical, 12).card()
        }
        .buttonStyle(CardButtonStyle())
        .accessibilityIdentifier("gradeAnswers")
    }

    var caughtUp: some View {
        HStack(spacing: 12) {
            IconTile(symbol: "checkmark", fg: .sage, fill: .sageBg)
            VStack(alignment: .leading, spacing: 1) {
                Text("Nothing waiting").font(.system(size: 17, weight: .semibold)).foregroundStyle(Color.text1)
                Text("Start something new below, or come back later.").font(.system(size: 13)).foregroundStyle(Color.text2)
            }
            Spacer()
        }
        .padding(.horizontal, 14).padding(.vertical, 12).card()
        .padding(.top, 10)
    }

    func pendingCard(_ p: PendingLesson) -> some View {
        HStack(alignment: .top, spacing: 12) {
            if p.failed == nil {
                ProgressView().tint(.sage).frame(width: 40, height: 40).background(Color.sageBg, in: RoundedRectangle(cornerRadius: 13))
            } else {
                IconTile(symbol: "exclamationmark", fg: .text2)
            }
            VStack(alignment: .leading, spacing: 2) {
                Text(p.target).font(.system(size: 17, weight: .semibold)).foregroundStyle(Color.text1)
                Text(p.failed.map { "Couldn't write this lesson: \($0)" } ?? "Writing your lesson. This takes a few minutes; you can leave the app.")
                    .font(.system(size: 13)).foregroundStyle(Color.text2)
                if p.failed != nil {
                    HStack(spacing: 8) {
                        Button("Try again") { Task { await start(p.target, replacing: p.id, continuing: p.continues) } }.buttonStyle(QuietButtonStyle(color: .sage))
                        Button("Dismiss") { setPending(pending.filter { $0.id != p.id }) }.buttonStyle(QuietButtonStyle(color: .text2))
                    }
                    .padding(.top, 8)
                }
            }
            Spacer(minLength: 0)
        }
        .padding(.horizontal, 14).padding(.vertical, 12).card()
        .accessibilityIdentifier("pendingLesson")
    }

    /// The evening reminder's switch; its time and cue are in Streak › Reminder.
    var reminderRow: some View {
        HStack(spacing: 12) {
            IconTile(symbol: "bell", fg: .sage, fill: .sageBg)
            VStack(alignment: .leading, spacing: 1) {
                Text("Evening reminder").font(.system(size: 17, weight: .semibold)).foregroundStyle(Color.text1)
                Text(reminderDenied && reminderOn ? "Notifications are off for learn in iOS Settings."
                     : "\(Reminder.time), skipped once you've reviewed")
                    .font(.system(size: 13)).foregroundStyle(Color.text2)
            }
            Spacer()
            Toggle("Evening reminder", isOn: $reminderOn).labelsHidden().tint(.sageStrong)
                .accessibilityIdentifier("reminderToggle")
        }
        .padding(.horizontal, 14).padding(.vertical, 12).card()
        .padding(.top, 10)
    }

    var sectionLabel: some View {
        HStack(alignment: .firstTextBaseline) {
            Text("Something new").font(.system(size: 15, weight: .semibold)).foregroundStyle(Color.text2)
            Spacer()
            Text("type a topic").font(.system(size: 13)).foregroundStyle(Color.text3)
        }
        .padding(.horizontal, 4).padding(.top, 14)
    }

    var newLesson: some View {
        VStack(alignment: .leading, spacing: 10) {
            TextField("", text: $target, prompt: Text("What do you want to learn?").foregroundStyle(Color.text3), axis: .vertical)
                .font(.system(size: 17)).foregroundStyle(Color.text1).tint(.sage)
                .lineLimit(1...3)
                .focused($targetFocused)
                .submitLabel(.go)
                .onSubmit { if !starting { Task { await start(target) } } }
                .padding(.horizontal, 14).padding(.vertical, 12)
                .background(Color.s2, in: RoundedRectangle(cornerRadius: 14, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: 14, style: .continuous).strokeBorder(targetFocused ? Color.sageLine : .clear, lineWidth: 1.5))
                .animation(Motion.change(reduce), value: targetFocused)
                .accessibilityIdentifier("targetField")
            Text("A lesson takes a few minutes to write. It's grounded in the official docs for the topic.")
                .font(.system(size: 13)).foregroundStyle(Color.text3)
            Button("Start lesson") { Task { await start(target) } }
                .buttonStyle(QuietButtonStyle(color: .sage))
                .disabled(target.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || starting)
                .opacity(target.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty ? 0.5 : 1)
                .accessibilityIdentifier("startLesson")
        }
        .padding(14).card()
    }

    // MARK: Data

    func load() async {
        do {
            do {
                try await client.sendTimezone()
            } catch let e as URLError {
                throw e  // no answer: say so now, not after progress() waits out a second timeout
            } catch {}  // an older server: no such route, and no need
            let p = try await client.progress()
            let waiting = !((try? await client.needsGrade()) ?? []).isEmpty
            let shelf = try? await client.books()  // a server without books: no book card
            let day = try? await client.today()  // optional: Today still loads without it
            // Together: one update, not two. Rows that come and go (answers to grade, the
            // lesson card) move into place.
            withAnimation(Motion.change(reduce)) {
                progress = p
                today = day
                ungraded = waiting
                if let shelf { books = shelf }
                error = nil
            }
            if let day { Reminder.setReviewed(day.reviewedToday) }
            reminderDenied = !(await Reminder.refresh())  // today's is skipped once he has reviewed
        } catch is CancellationError {
        } catch let e as URLError where e.code == .cancelled {
        } catch {
            self.error = "Can't reach learn: \(error.localizedDescription)"
        }
    }

    /// Move the bookmark. Passing a section's last chapter opens its break; with `join`
    /// (the first-time setup) the sections it passes count as read, so they have none.
    func move(_ book: Book, to ch: Int, join: Bool) async {
        guard !moving else { return }
        moving = true
        defer { moving = false }
        do {
            let b = try await client.moveBookmark(book.bookId, to: ch, join: join)
            books = books.map { $0.bookId == b.bookId ? b : $0 }
            error = nil
            if let s = b.sections.first(where: { (b.passed ?? []).contains($0.sectionId) && $0.break && ($0.opens ?? "now") == "now" }) {
                openBreak(BookBreak(b, s))
            } else if !(b.passed ?? []).isEmpty {
                await load()  // a join: its sections' cards are due reviews now
            }
        } catch {
            self.error = error.localizedDescription
        }
    }

    func start(_ text: String, replacing old: Int? = nil, continuing: Int? = nil) async {
        let t = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !t.isEmpty, !starting else { return }
        starting = true
        defer { starting = false }
        let sent = request.split(separator: "\t", maxSplits: 1).map(String.init)
        let id = sent.count == 2 && sent[1] == t ? sent[0] : UUID().uuidString
        request = "\(id)\t\(t)"
        do {
            let s = if let from = continuing { try await client.continueLesson(from: from) } else { try await client.startLesson(t, requestId: id) }
            request = ""
            setPending(pending.filter { $0.id != old } + [PendingLesson(id: s.lessonId, target: t, continues: continuing)])
            target = ""
            targetFocused = false
            error = nil
        } catch {
            self.error = error.localizedDescription
        }
    }

    /// Poll every lesson still being written; a ready one leaves the list and shows up
    /// as the lesson card.
    /// Poll every lesson still being written, for as long as Today is on screen; a ready
    /// one leaves the list and shows up as the lesson card. One long-lived task: one keyed
    /// to the list would restart, and cancel its own reload, on every change.
    func pollPending() async {
        var tick = 0
        while !Task.isCancelled {
            tick += 1
            if pending.contains(where: { $0.failed == nil }), let list = await Pending.check(client, pending) {
                setPending(list)
                await load()
            } else if tick % 5 == 0 {
                await load()  // every 20 s: reviews come due, a late grade can fail
            }
            try? await Task.sleep(for: .seconds(4))
        }
    }
}
