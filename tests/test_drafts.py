import os
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from fsrs import Rating
from playwright.sync_api import expect, sync_playwright

from learn import api, grading, lessons, mcp_server, store

CARD = {
    "prompt": "Which Git command creates a new commit that reverses an earlier one?",
    "answer": "git revert",
    "source": "lesson",
    "notes": "Keeps history.",
    "idea_units": ["revert"],
}


@pytest.fixture
def client(conn, monkeypatch):
    server = api.make_server(port=0)
    monkeypatch.setenv("LEARN_URL", f"http://127.0.0.1:{server.server_port}")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(lessons, "approved_units", lambda p, a, u: u)
    monkeypatch.setattr(
        grading,
        "grade",
        lambda card, given: {
            "proposed": Rating.Good,
            "reason": "Equivalent wording.",
            "other_reading": None,
        },
    )
    yield mcp_server.call
    server.shutdown()
    server.server_close()


def new(client):
    return mcp_server.draft_card(**CARD)["path"].removesuffix("/page")


def empty(conn):
    for table in ("cards", "review_logs", "attempts"):
        assert not conn.execute(f"SELECT 1 FROM {table}").fetchone()


def test_browser_round(client, conn, tmp_path):
    url = os.environ["LEARN_URL"] + mcp_server.draft_card(**CARD)["path"]
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 900, "height": 700})
        page.goto(url)
        expect(page.get_by_role("textbox")).to_be_focused()
        expect(page.get_by_text(CARD["answer"], exact=True)).to_have_count(0)
        page.screenshot(path=tmp_path / "question.png")
        page.keyboard.type("revert")
        for _ in range(3):
            page.keyboard.press("Tab")
        expect(page.get_by_role("button", name="Check")).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.get_by_text(CARD["answer"], exact=True)).to_be_visible()
        page.reload()
        expect(page.get_by_text(CARD["notes"])).to_be_visible()
        empty(conn)
        page.screenshot(path=tmp_path / "feedback.png")
        page.get_by_role("button", name="Save").press("Enter")
        expect(page.get_by_role("status")).to_contain_text("added")
        page.screenshot(path=tmp_path / "saved.png")
        assert store.get_card(conn, 1)["answer"] == CARD["answer"]
        browser.close()


def test_one_attempt_before_one_save(client, conn):
    url = new(client)
    assert client("GET", url) == {"state": "question", "prompt": CARD["prompt"]}
    with pytest.raises(ValueError, match="409"):
        client("POST", url + "/save", {})
    with pytest.raises(ValueError, match="400"):
        client("POST", url + "/attempt", {})
    result = client("POST", url + "/attempt", {"given": "revert"})
    assert result["given"] == "revert" and "Equivalent wording." in result["feedback"]
    assert result["answer"] == CARD["answer"] and result["source"] == CARD["source"]
    assert result == client("GET", url)
    with pytest.raises(ValueError, match="409"):
        client("POST", url + "/attempt", {"given": "retry"})
    empty(conn)
    with ThreadPoolExecutor(2) as pool:
        first, second = pool.map(
            lambda _: client("POST", url + "/save", {"answer": "changed"}), range(2)
        )
    assert first == second == client("GET", url) == {"state": "saved", "card_id": 1}
    saved = store.get_card(conn, 1)
    assert saved["answer"] == CARD["answer"] and saved["explanation"] == CARD["notes"]
    assert (
        saved["fsrs_card"]
        and conn.execute("SELECT count(*) FROM review_logs").fetchone()[0] == 1
    )
    with pytest.raises(ValueError, match="409"):
        new(client)


def test_skip_or_edit_never_schedules(client, conn):
    for action, state in [("skip", "skipped"), ("edit", "edit")]:
        url = new(client)
        if action == "edit":
            client("POST", url + "/attempt", {"given": ""})
        assert client("POST", url + "/" + action, {}) == {"state": state}
        with pytest.raises(ValueError, match="409"):
            client("POST", url + "/save", {})
    empty(conn)


def test_draft_keeps_clarity_only_with_feedback(client, conn, monkeypatch):
    clarity = {
        "rewrite": "Git revert undoes a change in a new commit.",
        "tip": "Start with the command so the reader knows what makes the change.",
    }
    monkeypatch.setattr(
        grading,
        "grade",
        lambda card, given: {
            "proposed": Rating.Good,
            "other_reading": None,
            "reason": "",
            "clarity": clarity,
        },
    )
    url = new(client)
    given = "It undoes it with a new commit, git revert does."
    assert "clarity" not in client("GET", url)
    result = client("POST", url + "/attempt", {"given": given})
    assert result == client("GET", url)
    assert result["given"] == given and result["clarity"] == clarity
    empty(conn)
    client("POST", url + "/save", {})
    assert "clarity" not in client("GET", url)
    assert store.get_card(conn, 1)["answer"] == CARD["answer"]


def test_hesitant_pass_keeps_the_graders_feedback(client, conn, monkeypatch):
    monkeypatch.setattr(
        grading,
        "grade",
        lambda card, given: {
            "proposed": Rating.Hard,
            "other_reading": None,
            "reason": "Correct, though you sounded unsure.",
        },
    )
    url = new(client)
    result = client("POST", url + "/attempt", {"given": "I think git revert"})
    assert result["feedback"] == "Correct, though you sounded unsure."
    empty(conn)


def test_ambiguity_requires_revision(client, conn, monkeypatch):
    monkeypatch.setattr(
        grading,
        "grade",
        lambda card, given: {
            "proposed": Rating.Hard,
            "other_reading": "Also asks about reset",
            "reason": "Another reading.",
        },
    )
    url = new(client)
    assert client("POST", url + "/attempt", {"given": "reset"})["other_reading"]
    with pytest.raises(ValueError, match="409"):
        client("POST", url + "/save", {})
    empty(conn)


def test_expiry_and_intake(client, conn, monkeypatch):
    with pytest.raises(ValueError, match="400"):
        client("POST", "/drafts", {"answer": "anything"})
    url = new(client)
    now = store.now()
    monkeypatch.setattr(store, "now", lambda: now + timedelta(days=1))
    for method, path in [("GET", url), ("POST", url + "/attempt")]:
        with pytest.raises(ValueError, match="404"):
            client(method, path, {} if method == "POST" else None)
    empty(conn)


def test_race_and_rollback(client, conn, monkeypatch):
    url = new(client)
    client("POST", url + "/attempt", {"given": ""})

    def failed(*args, **kwargs):
        raise ValueError("schedule failed")

    with monkeypatch.context() as patch:
        patch.setattr(store, "record_review", failed)
        with pytest.raises(ValueError, match="schedule failed"):
            client("POST", url + "/save", {})
    empty(conn)
    assert client("GET", url)["state"] == "feedback"
    client("POST", "/cards", CARD)
    with pytest.raises(ValueError, match="409"):
        client("POST", url + "/save", {})
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == 1
