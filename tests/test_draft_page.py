"""Exercise the browser against a simulated draft service, including lost replies."""

from importlib.resources import files

import pytest
from playwright.sync_api import expect, sync_playwright

BASE = "https://learn.test/drafts/" + "a" * 32
QUESTION = {
    "state": "question",
    "prompt": "Which command reverses a Git commit by creating a new one?",
}
RESULT = dict(
    QUESTION,
    state="feedback",
    answer="git revert",
    given="revert",
    feedback="That describes the right operation.",
    notes="The original commit stays in the history.",
    source="Conversation, December 22",
    other_reading="",
)


@pytest.fixture
def browser_page():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 320, "height": 740})
        page.route(
            BASE + "/page",
            lambda route: route.fulfill(
                body=files("learn").joinpath("draft_page.html").read_text(),
                content_type="text/html",
            ),
        )
        yield page
        browser.close()


def test_keyboard_attempt_and_lost_save_reply(browser_page):
    page = browser_page
    state = QUESTION
    writes = []

    def respond(route):
        nonlocal state
        req = route.request
        if req.method == "POST":
            writes.append((req.url, req.post_data_json))
            if req.url == BASE + "/save":
                state = {"state": "saved", "card_id": 7}
                return route.abort()
            state = RESULT
        route.fulfill(json=state)

    page.route(BASE, respond)
    page.route(BASE + "/attempt", respond)
    page.route(BASE + "/save", respond)
    page.goto(BASE + "/page")
    expect(page.get_by_role("textbox")).to_be_focused()
    expect(page.get_by_text(RESULT["answer"])).not_to_be_visible()
    assert writes == []
    page.keyboard.type("revert")
    for _ in range(3):
        page.keyboard.press("Tab")
    expect(page.get_by_role("button", name="Check")).to_be_focused()
    page.keyboard.press("Enter")
    for key in ("answer", "feedback", "notes", "source"):
        expect(page.get_by_text(RESULT[key])).to_be_visible()
    expect(page.get_by_text("A clearer way to say it")).not_to_be_visible()
    assert writes == [(BASE + "/attempt", {"given": "revert"})]
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    for _ in range(3):
        page.keyboard.press("Tab")
    expect(page.get_by_role("button", name="Save")).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.get_by_role("status")).to_contain_text("added to your deck")
    assert writes[1:] == [(BASE + "/save", {})]


def test_reopen_draft_with_clarity_feedback(browser_page):
    page = browser_page
    clarity = {"rewrite": "Use git revert <commit>.", "tip": "Start with the command."}
    result = dict(RESULT, given="The command I use is git revert.", clarity=clarity)
    page.route(BASE, lambda r: r.fulfill(json=result))
    page.goto(BASE + "/page")
    for text in (result["given"], "A clearer way to say it", *clarity.values()):
        expect(page.get_by_text(text, exact=True)).to_be_visible()
    expect(page.get_by_role("button", name="Save")).to_be_enabled()


def test_revise_ambiguous_draft(browser_page):
    page = browser_page
    page.route(BASE, lambda r: r.fulfill(json=QUESTION))
    page.route(
        BASE + "/attempt",
        lambda r: r.fulfill(
            json=dict(
                RESULT,
                given="",
                other_reading="Another command also fits.",
                notes="<b>Plain text</b>",
            )
        ),
    )
    page.route(BASE + "/edit", lambda r: r.fulfill(json={"state": "edit"}))
    page.goto(BASE + "/page")
    page.get_by_role("button", name="I don't know").click()
    expect(page.get_by_text("<b>Plain text</b>")).to_be_visible()
    expect(page.get_by_text("Another command also fits.")).to_be_visible()
    expect(page.get_by_role("button", name="Save")).to_be_disabled()
    page.get_by_role("button", name="Edit in chat").click()
    expect(page.get_by_role("status")).to_contain_text("Return to chat")


def test_expired_link_and_skip(browser_page):
    page = browser_page
    page.route(BASE, lambda r: r.fulfill(status=404, json={"error": "expired"}))
    page.goto(BASE + "/page")
    expect(page.get_by_role("alert")).to_contain_text("fresh link")
    page.route(BASE, lambda r: r.fulfill(json=QUESTION))
    page.route(BASE + "/skip", lambda r: r.fulfill(json={"state": "skipped"}))
    page.get_by_role("button", name="Reload draft").click()
    page.get_by_role("button", name="Skip").click()
    expect(page.get_by_role("status")).to_contain_text("unchanged")
