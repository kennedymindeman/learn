"""Browser contract for card repairs. Use real grading routes with synthetic data."""

import pytest
from playwright.sync_api import expect
from test_lesson_page import command, end_review, in_browser, one_review  # noqa: F401
from test_repairs import REWRITE

from learn import llm, store


def miss(page, repair):
    page.route("**/attempts/*/repair", repair)
    page.fill("#answer", "The wrong rule.")
    page.press("#answer", "Enter")
    expect(page.locator(".grade strong")).to_have_text("Incorrect")


def test_approved_rewrite_survives_a_lost_save_reply(conn, one_review, monkeypatch):
    ask = llm.ask
    monkeypatch.setattr(
        llm,
        "ask",
        lambda prompt: (
            (REWRITE, "model")
            if prompt.startswith("Review one missed card")
            else ask(prompt)
        ),
    )
    cid = conn.execute("SELECT id FROM cards").fetchone()[0]
    original = store.get_card(conn, cid)

    def lose_reply(route):
        saved = route.fetch()
        assert saved.json()["state"] == "saved"
        route.abort()

    def drive(page):
        page.fill("#answer", "The oldest item.")
        page.press("#answer", "Enter")
        page.get_by_role("button", name="Try rewrite").click()
        page.fill("#tryAnswer", "The item right at the top.")
        page.press("#tryAnswer", "Enter")
        expect(page.locator("#practice")).to_contain_text("The most recent addition.")
        assert store.get_card(conn, cid)["version"] == original["version"]
        page.route("**/attempts/*/repair", lose_reply, times=1)
        page.get_by_role("button", name="Save rewrite").click()
        expect(page.locator("#repair")).to_contain_text("Saved")
        edited = store.get_card(conn, cid)
        assert edited["version"] == original["version"] + 1
        assert edited["prompt"] == REWRITE["cards"][0]["prompt"]
        end_review(page)
        expect(page.locator("#card")).to_contain_text("Session ended.")

    in_browser(
        monkeypatch,
        ["review"],
        (390, 844),
        drive,
        expected={"Failed to load resource: net::ERR_FAILED"},
    )


def split_responder(actions):
    cards = [{"prompt": "First <img>?"}, {"prompt": "Second?", "options": ["<A>", "B"]}]
    state = dict(
        state="question",
        kind="split",
        reason="Two ideas",
        cards=cards,
        index=0,
        revision=1,
    )

    def repair(route):
        body = route.request.post_data_json
        action = body["action"]
        actions.append(action)
        if action != "check":
            assert body["revision"] == state["revision"]
            state["revision"] += 1
        if action == "try":
            index = state["index"]
            assert body["index"] == index
            cards[index].update(
                given=body["given"],
                answer=f"Reference {index}",
                feedback="A <b>note</b>",
            )
            state["index"] += 1
            if state["index"] == len(cards):
                state.update(state="feedback", can_save=True)
        if action == "save":
            state.update(state="saved")
            return route.abort()
        route.fulfill(json=state)

    return repair


def test_split_practice_and_recover_approval(one_review, monkeypatch):
    actions = []

    def drive(page):
        miss(page, split_responder(actions))
        expect(page.locator("#repair")).to_contain_text("First <img>?")
        page.get_by_role("button", name="Try both cards").click()
        box = page.get_by_role("dialog")
        expect(box.locator("img")).to_have_count(0)
        expect(box.get_by_role("button", name="Check answer")).to_be_disabled()
        page.keyboard.type("My first answer")
        page.keyboard.press("Enter")
        expect(box).to_contain_text("Practice 2 of 2")
        expect(box).not_to_contain_text("Reference 0")
        expect(box.locator("#approveFix")).to_have_count(0)
        box.get_by_role("button", name="<A>").click()
        expect(box).to_contain_text("My first answer")
        expect(box).to_contain_text("Reference 1")
        expect(box.locator("b")).to_have_count(0)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        box.get_by_role("button", name="Save both cards").click()
        expect(page.locator("#repair")).to_contain_text("three other cards")
        expect(box).to_have_count(0)
        assert actions == ["check", "try", "try", "save", "check"]
        end_review(page)
        expect(page.locator("#card")).to_contain_text("Session ended.")

    in_browser(
        monkeypatch,
        ["review"],
        (320, 600),
        drive,
        expected={"Failed to load resource: net::ERR_FAILED"},
    )


@pytest.mark.parametrize("slip", [True, False])
def test_pending_check_does_not_block_or_overwrite(one_review, monkeypatch, slip):
    pending = []

    def repair(route):
        if route.request.post_data_json["action"] == "slip":
            route.fulfill(json={"state": "slip", "revision": 2})
        else:
            pending.append(route)

    def drive(page):
        miss(page, repair)
        expect(page.locator("#slip")).to_be_visible()
        expect(page.locator("#primary")).to_be_enabled()
        if slip:
            page.click("#slip")
            expect(page.locator("#repair")).to_contain_text("Marked as a slip")
        else:
            page.keyboard.press("Enter")
            page.wait_for_selector("#answer:focus")
        pending.pop().fulfill(
            json={"state": "ready", "revision": 1, "reason": "Likely a gap"}
        )
        expect(page.locator("#repair")).not_to_contain_text("Likely a gap")
        if slip:
            expect(page.locator(".grade strong")).to_have_text("Incorrect")
            page.keyboard.press("Enter")
            page.wait_for_selector("#answer:focus")
        command(page, "Back")
        expect(page.locator("#repair")).to_be_empty()
        end_review(page)
        expect(page.locator("#card")).to_contain_text("Session ended.")

    in_browser(monkeypatch, ["review"], (390, 844), drive)


def test_check_again_after_tutor_and_skip_ambiguous_fix(one_review, monkeypatch):
    actions = []

    def repair(route):
        body = route.request.post_data_json
        actions.append(body["action"])
        if len(actions) == 1:
            return route.fulfill(
                json=dict(
                    state="ready", kind="gap", reason="Keep practicing.", revision=1
                )
            )
        if body["action"] == "skip":
            return route.fulfill(json=dict(state="skipped", revision=4))
        card = dict(prompt="Which goes first?")
        result = dict(kind="rewrite", reason="Specify the structure.", cards=[card])
        if body["action"] == "try":
            card.update(
                given=body["given"],
                feedback="Also valid.",
                answer="B",
                other_reading="A fits a queue.",
            )
            result.update(state="feedback", revision=3, index=1, can_save=False)
        else:
            result.update(state="question", revision=2, index=0)
        route.fulfill(json=result)

    def drive(page):
        miss(page, repair)
        expect(page.locator("#repair")).to_contain_text("Keep practicing.")
        command(page, "Ask tutor")
        page.fill("#askq", "A stack or queue?")
        page.press("#askq", "Enter")
        expect(page.locator("#help")).to_contain_text("Here is why.")
        page.keyboard.press("Escape")
        page.get_by_role("button", name="Try rewrite").click()
        page.fill("#tryAnswer", "A")
        page.press("#tryAnswer", "Enter")
        expect(page.locator("#practice")).to_contain_text("A fits a queue.")
        expect(page.locator("#approveFix")).to_have_count(0)
        page.keyboard.press("Escape")
        page.click("#skipFix")
        expect(page.locator("#repair")).to_contain_text("Kept the original")
        assert actions == ["check", "check", "try", "skip"]
        end_review(page)
        expect(page.locator("#card")).to_contain_text("Session ended.")

    in_browser(monkeypatch, ["review"], (1100, 790), drive)
