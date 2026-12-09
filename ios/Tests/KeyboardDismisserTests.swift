import UIKit
import XCTest
@testable import Learn

/// Which touches the tap-outside recognizer leaves to a text field: only those on an enabled,
/// visible field, inside what its clipping ancestors show.
@MainActor
final class KeyboardDismisserTests: XCTestCase {
    /// Kept alive for the test: frames convert to window coordinates only inside a window.
    var window: UIWindow?

    /// A window-mounted screen, 300×300, starting 50 pt down so window and view coordinates
    /// differ, with a 300×100 clipping "scroll view" at its top and a field inside it.
    func mounted(_ root: UIView) -> UIView {
        let w = UIWindow(frame: CGRect(x: 0, y: 0, width: 300, height: 400))
        root.frame.origin.y = 50
        w.addSubview(root)
        window = w
        return root
    }

    /// `point` in the screen's coordinates, as the recognizer passes window coordinates.
    func onField(_ root: UIView, _ point: CGPoint) -> Bool {
        KeyboardDismisser.textInput(in: root, at: root.convert(point, to: nil), within: .infinite)
    }

    func screen(fieldAt frame: CGRect, configure: (UITextField) -> Void = { _ in }) -> (UIView, UITextField) {
        let root = mounted(UIView(frame: CGRect(x: 0, y: 0, width: 300, height: 300)))
        let clip = UIView(frame: CGRect(x: 0, y: 0, width: 300, height: 100))
        clip.clipsToBounds = true
        let field = UITextField(frame: frame)
        configure(field)
        clip.addSubview(field)
        root.addSubview(clip)
        return (root, field)
    }

    func testAVisibleEnabledFieldTakesTheTouch() {
        let (root, _) = screen(fieldAt: CGRect(x: 10, y: 10, width: 200, height: 40))
        XCTAssertTrue(onField(root, CGPoint(x: 50, y: 30)))
        XCTAssertFalse(onField(root, CGPoint(x: 250, y: 30)))  // beside it
    }

    func testAFieldScrolledOutOfItsClipDoesNot() {
        // The field sits at y 120–160, below the clip's 100 pt: not on screen there.
        let (root, _) = screen(fieldAt: CGRect(x: 10, y: 120, width: 200, height: 40))
        XCTAssertFalse(onField(root, CGPoint(x: 50, y: 140)))
    }

    func testAFieldHalfClippedTakesOnlyItsVisiblePart() {
        let (root, _) = screen(fieldAt: CGRect(x: 10, y: 80, width: 200, height: 40))
        XCTAssertTrue(onField(root, CGPoint(x: 50, y: 90)))
        XCTAssertFalse(onField(root, CGPoint(x: 50, y: 110)))
    }

    func testDisabledHiddenOrNonInteractiveFieldsDoNot() {
        let frame = CGRect(x: 10, y: 10, width: 200, height: 40)
        let point = CGPoint(x: 50, y: 30)
        XCTAssertFalse(onField(screen(fieldAt: frame) { $0.isEnabled = false }.0, point))
        XCTAssertFalse(onField(screen(fieldAt: frame) { $0.isHidden = true }.0, point))
        XCTAssertFalse(onField(screen(fieldAt: frame) { $0.alpha = 0 }.0, point))
        XCTAssertFalse(onField(screen(fieldAt: frame) { $0.isUserInteractionEnabled = false }.0, point))
    }

    func testAReadOnlyTextViewDoesNot() {
        let root = mounted(UIView(frame: CGRect(x: 0, y: 0, width: 300, height: 300)))
        let text = UITextView(frame: CGRect(x: 10, y: 10, width: 200, height: 80))
        root.addSubview(text)
        XCTAssertTrue(onField(root, CGPoint(x: 50, y: 30)))
        text.isEditable = false
        XCTAssertFalse(onField(root, CGPoint(x: 50, y: 30)))
    }
}
