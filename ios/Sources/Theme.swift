import SwiftUI

/// Mockup A, "warm and friendly": warm near-blacks, soft 20–22 pt corners, sage green for
/// progress and correct, coral only for wrong, amber on the streak flame, guesses and Almost.
extension Color {
    init(hex: UInt32, opacity: Double = 1) {
        self.init(.sRGB, red: Double(hex >> 16 & 0xff) / 255, green: Double(hex >> 8 & 0xff) / 255,
                  blue: Double(hex & 0xff) / 255, opacity: opacity)
    }

    static let bg = Color(hex: 0x0f0e0d)
    static let s1 = Color(hex: 0x1b1917)
    static let s2 = Color(hex: 0x252220)
    static let s3 = Color(hex: 0x302c29)
    static let codeBg = Color(hex: 0x141311)
    static let line = Color(hex: 0xffeedc, opacity: 0.07)
    static let line2 = Color(hex: 0xffeedc, opacity: 0.12)
    static let text1 = Color(hex: 0xf3eee7)
    static let text2 = Color(hex: 0xb4aba0)
    static let text3 = Color(hex: 0x7f776e)
    static let sage = Color(hex: 0x8bcf94)
    static let sageStrong = Color(hex: 0x6dbb79)
    static let sageBg = Color(hex: 0x8bcf94, opacity: 0.12)
    static let sageLine = Color(hex: 0x8bcf94, opacity: 0.28)
    static let coral = Color(hex: 0xee8f80)
    static let coralBg = Color(hex: 0xee8f80, opacity: 0.11)
    static let coralLine = Color(hex: 0xee8f80, opacity: 0.30)
    static let amber = Color(hex: 0xe9bb72)
    static let amberBg = Color(hex: 0xe9bb72, opacity: 0.12)
    static let amberLine = Color(hex: 0xe9bb72, opacity: 0.30)
    static let onSage = Color(hex: 0x10200f)
}

struct CardStyle: ViewModifier {
    var fill: Color = .s1
    var stroke: Color = .line
    var radius: CGFloat = 22

    func body(content: Content) -> some View {
        content
            .background(fill, in: RoundedRectangle(cornerRadius: radius, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: radius, style: .continuous).strokeBorder(stroke))
    }
}

extension View {
    func card(fill: Color = .s1, stroke: Color = .line, radius: CGFloat = 22) -> some View {
        modifier(CardStyle(fill: fill, stroke: stroke, radius: radius))
    }
}

/// Motion that explains a change: quick springs, and under Reduce Motion a short fade or nothing.
enum Motion {
    static let spring = Animation.spring(duration: 0.3, bounce: 0.15)
    static let fade = Animation.easeInOut(duration: 0.2)
    static let press = Animation.spring(duration: 0.18, bounce: 0.3)

    /// A change that moves or resizes things: the spring, or no animation under Reduce Motion,
    /// so the layout snaps instead of passing through in-between positions.
    static func change(_ reduce: Bool) -> Animation? { reduce ? nil : spring }

    /// One card replacing another in the same place: the spring, or a cross-fade under Reduce Motion.
    static func card(_ reduce: Bool) -> Animation { reduce ? fade : spring }

    /// Reduce Motion for code outside a view, as `ReduceMotion` reads it inside one.
    static var reduced: Bool { UIAccessibility.isReduceMotionEnabled || UserDefaults.standard.bool(forKey: "reduceMotion") }
}

/// The system's Reduce Motion, or `-reduceMotion YES` at launch, which the UI tests use.
@propertyWrapper
struct ReduceMotion: DynamicProperty {
    @Environment(\.accessibilityReduceMotion) private var system
    @AppStorage("reduceMotion") private var forced = false

    var wrappedValue: Bool { system || forced }
}

extension View {
    /// No scroll edge effect under the navigation bar. From iOS 26 its overlay takes touches
    /// near the top edge, so a word field scrolled up beneath it couldn't be tapped.
    @ViewBuilder func noTopEdgeEffect() -> some View {
        if #available(iOS 26, *) { scrollEdgeEffectHidden(true, for: .top) } else { self }
    }

    /// A scroll area above bottom buttons fades out over its last 28 pt, so text that goes on
    /// below reads as more to scroll to, not as cut off by the buttons.
    func fadesAtBottom() -> some View {
        mask {
            VStack(spacing: 0) {
                Color.black
                LinearGradient(colors: [.black, .black.opacity(0)], startPoint: .top, endPoint: .bottom).frame(height: 28)
            }
        }
    }
}

/// A tap anywhere outside a text field hides the keyboard, on every screen and sheet: one
/// recognizer on each window that passes every touch on, so buttons still act on the first
/// tap, and never sees touches on a text field. A SwiftUI tap gesture on the screen raced the
/// field's own tap and sometimes undid the focus it had just given.
final class KeyboardDismisser: NSObject, UIGestureRecognizerDelegate {
    static let shared = KeyboardDismisser()

    @MainActor static func install() {
        for case let scene as UIWindowScene in UIApplication.shared.connectedScenes {
            for window in scene.windows where !(window.gestureRecognizers ?? []).contains(where: { $0.delegate === shared }) {
                let tap = UITapGestureRecognizer(target: shared, action: #selector(tapped(_:)))
                tap.cancelsTouchesInView = false
                tap.delegate = shared
                window.addGestureRecognizer(tap)
            }
        }
    }

    @objc private func tapped(_ tap: UITapGestureRecognizer) { tap.view?.endEditing(true) }

    /// Not on a text field. Checked by position within the touched screen, not by the touched
    /// view: near a scroll view's top edge the touch lands on the system's edge-effect overlay,
    /// which passes it through to the field underneath.
    func gestureRecognizer(_ g: UIGestureRecognizer, shouldReceive touch: UITouch) -> Bool {
        guard let window = g.view, var screen = touch.view else { return true }
        while !(screen.next is UIViewController), let up = screen.superview { screen = up }
        return !Self.textInput(in: screen, at: touch.location(in: window), within: .infinite)
    }

    /// An editable text field or text view under `point`, in window coordinates. `visible` is
    /// what the clipping ancestors (a scroll view, a card) leave on screen, so a field scrolled
    /// out of sight under the point doesn't count; nor does a hidden or disabled one.
    static func textInput(in view: UIView, at point: CGPoint, within visible: CGRect) -> Bool {
        guard !view.isHidden, view.alpha > 0, view.isUserInteractionEnabled else { return false }
        let frame = view.convert(view.bounds, to: nil)
        let visible = view.clipsToBounds ? visible.intersection(frame) : visible
        if let field = view as? UITextField { return field.isEnabled && visible.intersection(frame).contains(point) }
        if let text = view as? UITextView, text.isEditable, visible.intersection(frame).contains(point) { return true }
        return view.subviews.contains { textInput(in: $0, at: point, within: visible) }
    }

    func gestureRecognizer(_ g: UIGestureRecognizer, shouldRecognizeSimultaneouslyWith other: UIGestureRecognizer) -> Bool {
        true
    }
}

/// Pressed: a little smaller (only dimmer under Reduce Motion), with a light tap.
private struct Pressed: ViewModifier {
    var pressed: Bool
    var haptic = true
    @ReduceMotion private var reduce

    func body(content: Content) -> some View {
        content
            .scaleEffect(pressed && !reduce ? 0.97 : 1)
            .opacity(pressed ? 0.8 : 1)
            .animation(reduce ? nil : Motion.press, value: pressed)
            .sensoryFeedback(.impact(weight: .light), trigger: pressed) { _, now in haptic && now }
    }
}

/// The 50 pt full-width button: sage when it can act, dim when it can't. `quiet`: plain, beside
/// another that is the main thing to do.
struct PrimaryButtonStyle: ButtonStyle {
    var quiet = false
    @Environment(\.isEnabled) private var enabled

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.system(size: 17, weight: .semibold))
            .frame(maxWidth: .infinity, minHeight: 50)
            .foregroundStyle(!enabled ? Color.text3 : quiet ? .text1 : .onSage)
            .background(enabled && !quiet ? Color.sage : .s2, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
            .modifier(Pressed(pressed: configuration.isPressed))
            .animation(Motion.change(Motion.reduced), value: enabled)
    }
}

struct QuietButtonStyle: ButtonStyle {
    var color: Color = .text1

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.system(size: 15, weight: .semibold))
            .padding(.horizontal, 16)
            .frame(minHeight: 44)
            .foregroundStyle(color)
            .background(Color.s2, in: RoundedRectangle(cornerRadius: 14, style: .continuous))
            .modifier(Pressed(pressed: configuration.isPressed, haptic: false))
    }
}

/// A whole card that acts as a button (an option, a Today row): it gives under the finger.
struct CardButtonStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label.modifier(Pressed(pressed: configuration.isPressed, haptic: false))
    }
}

/// A 6 pt rounded track filled with sage to `share` (0...1). The fill grows to a new share.
struct Bar: View {
    var share: Double
    @ReduceMotion private var reduce

    var body: some View {
        GeometryReader { geo in
            ZStack(alignment: .leading) {
                Capsule().fill(Color.s3)
                Capsule().fill(Color.sage).frame(width: geo.size.width * min(max(share, 0), 1))
            }
        }
        .frame(height: 6)
        .animation(reduce ? nil : Motion.spring, value: share)
    }
}

/// Long text held to `limit` points tall, faded at the cut, with Show more / Show less under
/// it. Short text shows whole, with no control.
struct Collapsible<Content: View>: View {
    var limit: CGFloat = 132
    var id: String
    @ViewBuilder var content: Content
    @State private var open = false
    @State private var height: CGFloat = 0
    @ReduceMotion private var reduce

    var long: Bool { height > limit + 24 }  // not worth a control for a line or so

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            content
                .fixedSize(horizontal: false, vertical: true)
                .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { height = $0 }
                .frame(maxHeight: long && !open ? limit : nil, alignment: .top)
                .clipped()
                .mask {
                    LinearGradient(stops: [.init(color: .black, location: 0), .init(color: .black, location: long && !open ? 0.7 : 1),
                                           .init(color: .black.opacity(long && !open ? 0 : 1), location: 1)],
                                   startPoint: .top, endPoint: .bottom)
                }
            if long {
                Button {
                    withAnimation(Motion.change(reduce)) { open.toggle() }  // under Reduce Motion: snaps
                } label: {
                    Label(open ? "Show less" : "Show more", systemImage: open ? "chevron.up" : "chevron.down")
                        .font(.system(size: 13, weight: .semibold)).foregroundStyle(Color.sage)
                        .frame(minHeight: 44).contentShape(Rectangle())
                }
                .padding(.bottom, -10)  // the 44 pt target, without a tall gap under the label
                .accessibilityIdentifier("\(id).more")
            }
        }
    }
}

/// The small green label above a card's content ("Explanation", "Your turn").
struct Kicker: View {
    var text: String
    var symbol: String
    var color: Color = .sage

    var body: some View {
        Label(text, systemImage: symbol)
            .font(.system(size: 13, weight: .semibold))
            .foregroundStyle(color)
            .labelStyle(.titleAndIcon)
    }
}

struct IconTile: View {
    var symbol: String
    var fg: Color = .text2
    var fill: Color = .s2
    var size: CGFloat = 40

    var body: some View {
        Image(systemName: symbol)
            .font(.system(size: size * 0.45, weight: .medium))
            .foregroundStyle(fg)
            .frame(width: size, height: size)
            .background(fill, in: RoundedRectangle(cornerRadius: size * 0.33, style: .continuous))
    }
}

/// Card text from the API: prose with `inline code`, and ``` fenced blocks drawn as
/// mockup A's code panel.
struct RichText: View {
    var text: String
    var font: Font = .system(size: 17)
    var color: Color = .text2

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            ForEach(Array(RichText.blocks(text).enumerated()), id: \.offset) { _, block in
                if block.code {
                    ScrollView(.horizontal, showsIndicators: false) {
                        Text(block.text)
                            .font(.system(size: 13, design: .monospaced))
                            .lineSpacing(5)
                            .foregroundStyle(Color(hex: 0xd9d2c8))
                            .padding(.horizontal, 14).padding(.vertical, 12)
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .card(fill: .codeBg, radius: 16)
                } else {
                    Text(RichText.inline(block.text))
                        .font(font)
                        .lineSpacing(4)
                        .foregroundStyle(color)
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
        }
    }

    struct Block: Equatable {
        var text: String
        var code: Bool
    }

    /// Split on ``` fences; the line after an opening fence may name a language.
    static func blocks(_ text: String) -> [Block] {
        var out: [Block] = []
        for (i, part) in text.components(separatedBy: "```").enumerated() {
            var body = part
            if i % 2 == 1, let nl = body.firstIndex(of: "\n"),
               !body[..<nl].contains(" ") { body = String(body[body.index(after: nl)...]) }
            let trimmed = body.trimmingCharacters(in: .newlines)
            if !trimmed.trimmingCharacters(in: .whitespaces).isEmpty {
                out.append(Block(text: i % 2 == 1 ? trimmed : steps(trimmed.trimmingCharacters(in: .whitespacesAndNewlines)),
                                 code: i % 2 == 1))
            }
        }
        return out
    }

    /// "Step 1: … Step 2: …" run together in one paragraph, bold or not: each step on a line
    /// of its own. Only labels numbered in order from 1 count, so a "see Step 2." in a
    /// sentence stays where it is.
    static func steps(_ prose: String) -> String {
        let label = try! NSRegularExpression(pattern: #"(?:\*\*)?Step (\d+)(?::\*\*|\*\*:|:)"#)
        let ns = prose as NSString
        var next = 1
        var starts: [Int] = []
        for m in label.matches(in: prose, range: NSRange(location: 0, length: ns.length))
        where Int(ns.substring(with: m.range(at: 1))) == next {
            starts.append(m.range.location)
            next += 1
        }
        guard starts.count >= 2 else { return prose }
        var out = prose
        for start in starts.dropFirst().reversed() {
            let i = out.index(out.startIndex, offsetBy: (ns.substring(to: start) as String).count)
            var j = i
            while j > out.startIndex, out[out.index(before: j)] == " " || out[out.index(before: j)] == "\t" {
                j = out.index(before: j)
            }
            // A step already on a line of its own stays exactly as it is, indent and all.
            if j > out.startIndex, out[out.index(before: j)].isNewline { continue }
            out.replaceSubrange(j..<i, with: "\n")
        }
        return out
    }

    static func inline(_ text: String) -> AttributedString {
        var s = (try? AttributedString(markdown: text, options: .init(
            interpretedSyntax: .inlineOnlyPreservingWhitespace))) ?? AttributedString(text)
        for run in s.runs where run.inlinePresentationIntent?.contains(.code) == true {
            s[run.range].font = .system(size: 15, design: .monospaced)
            s[run.range].backgroundColor = .s3
            s[run.range].foregroundColor = .text1
        }
        return s
    }
}
