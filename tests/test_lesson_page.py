import json
import threading
import urllib.error
import urllib.request

import pytest
from conftest import lesson_json
from playwright.sync_api import sync_playwright

from learn import api, lessons

CALLERS_GUESS = {"options": ["Callers that go through the math module",
                             "Earlier from-imports of sqrt", "Callers running in another thread"],
                 "answer": "Earlier from-imports of sqrt"}
HOSTILE = '<img src=x onerror="document.title=\'pwned\'">'
DIAGRAM = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 60">'
           '<rect x="4" y="4" width="80" height="40" rx="6" fill="#1c1c1f" stroke="#6cc795"/>'
           '<text x="44" y="30" fill="#ebebe8" font-size="14" text-anchor="middle">f</text></svg>')
# The shape GET /lessons/{id} gives each item once items carry a running example and a
# glossary; the page must also render items with neither, and with or without a diagram.
EXTRAS = [
    {"example": {"setup": "Two names, `f` and `g`, start out bound to the same function.",
                 "code": "def f(): return 1\ng = f", "values": [{"expr": "g()", "value": "1"}]},
     "glossary": [{"key": "binding", "term": "Binding", "aliases": ["bound"],
                   "definition": "A name's link to an object. A [[rebind|rebinding]] replaces it.",
                   "example": ""},
                  {"key": "rebind", "term": "Rebinding", "aliases": ["rebind"],
                   "definition": "Pointing an existing name at a new object.",
                   "example": "`f = g` rebinds `f`."},
                  # A term that is also an HTML entity name must not match inside "&amp;".
                  {"key": "amp", "term": "amp", "aliases": [],
                   "definition": "An amplifier.", "example": ""}],
     "diagram": DIAGRAM},
    {"example": {"setup": "A test patches math.sqrt.", "code": "import math\nmath.sqrt = lambda x: 0",
                 "values": []},
     "glossary": []},
    {"example": None,
     "glossary": [{"key": "wrapper", "term": "Wrapper", "aliases": [],
                   "definition": "A function that adds behavior around another.", "example": ""}]},
]


@pytest.fixture
def lesson(conn, fake, monkeypatch):
    """A generated lesson with a guess, a fenced code block and model text that tries to
    inject markup, served over HTTP. Returns the page URL and its data."""
    data = lesson_json()
    data["items"][1]["questions"][1] |= {"pre": True, "guess": CALLERS_GUESS}
    data["items"][0]["cards"][1] += (f" Even {HOSTILE} stays text. Bass & treble. See"
                                     f" https://example.com/{'a' * 120} for more."
                                     "\n\n```\ng = f\nf = h\n```")
    fake.lesson = data
    lesson_id = lessons.create(conn, "monkey patching")
    plain = api.get_lesson

    def with_extras(conn, body, lesson_id):
        status, out = plain(conn, body, lesson_id)
        items = conn.execute("SELECT id, title FROM items WHERE lesson_id = ? ORDER BY idx",
                             (int(lesson_id),)).fetchall()
        out["items"] = [{"item_id": r["id"], "title": r["title"]} | x
                        for r, x in zip(items, EXTRAS)]
        return status, out

    monkeypatch.setattr(api, "get_lesson", with_extras)
    server = api.make_server(port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    yield base, lesson_id, api.lesson_page(conn, lesson_id)
    server.shutdown()
    server.server_close()


def test_the_page_is_self_contained_html(lesson):
    base, lesson_id, data = lesson
    with urllib.request.urlopen(f"{base}/lessons/{lesson_id}/page") as r:
        assert r.headers["Content-Type"] == "text/html; charset=utf-8"
        page = r.read().decode()
    assert "default-src 'none'" in page
    assert HOSTILE not in page  # model text sits in the JSON block with "<" escaped
    assert json.dumps(data).replace("<", "\\u003c") in page
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(f"{base}/lessons/999/page")
    assert e.value.code == 404


def test_old_guesses_are_skipped_as_sessions_skip_them(lesson, conn):
    _, lesson_id, data = lesson
    first = conn.execute("SELECT pos, item_id FROM steps WHERE lesson_id = ? AND kind = 'explain'"
                         " ORDER BY pos LIMIT 1", (lesson_id,)).fetchone()
    later = conn.execute("SELECT card_id FROM steps WHERE lesson_id = ? AND item_id = ?"
                         " AND card_id IS NOT NULL ORDER BY pos DESC LIMIT 1",
                         (lesson_id, first["item_id"])).fetchone()[0]
    with conn:  # a free-recall ask right before its item's first card, asked again later
        conn.execute("INSERT INTO steps (lesson_id, pos, kind, card_id, item_id)"
                     " VALUES (?, ?, 'question', ?, ?)",
                     (lesson_id, first["pos"] - 0.5, later, first["item_id"]))
    assert api.lesson_page(conn, lesson_id)["steps"] == data["steps"]


def test_the_page_shows_a_lesson_from_before_examples(conn, fake):
    lesson_id = lessons.create(conn, "monkey patching")
    out = api.lesson_page(conn, lesson_id)
    assert [it["title"] for it in out["items"]] == [it["title"] for it in lesson_json()["items"]]
    assert out["title"] == "monkey patching" and out["status"] == "ready"
    guess_free = [s for s in out["steps"] if s["kind"] == "question"]
    assert all(s["prompt"] and s["answer"] for s in guess_free)


@pytest.mark.parametrize("size", [(1280, 900), (390, 844)])
def test_every_card_renders_without_errors(lesson, size):
    base, lesson_id, data = lesson
    cards = len(data["steps"]) + sum(bool(x["example"]) for x in EXTRAS)  # plus setup cards
    errors, seen, layouts, did, sources = [], [], set(), set(), []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": size[0], "height": size[1]})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: m.type == "error" and errors.append(m.text))
        page.goto(f"{base}/lessons/{lesson_id}/page")
        while True:
            card = page.locator("#card")
            seen.append(card.inner_text())
            layouts.add(page.locator("main.solo").count() == 0)
            assert page.locator("#card img").count() == 0
            # A long URL wraps; the page never scrolls sideways.
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            if page.locator(".reveal").count():
                assert not page.locator("#card .after").is_visible()
                # The source's quote often states the answer: it shows only with it.
                assert not page.locator("#card .src").is_visible()
                page.click(".reveal")
                did.add("answer")
                assert page.locator("#card .after").is_visible()
                sources.append(page.locator("#card .src").inner_text())
            if page.locator(".opts button").count():
                page.click(".opts button >> nth=0")
                did.add("guess")
                assert page.locator("#card .after").is_visible()
                assert page.locator(".opts button.right").count() == 1
            if page.locator("#card .term").count():  # hover opens a tip; a term in it nests one
                page.hover("#card .term >> nth=0")
                assert page.locator(".tip").count() == 1
                did.add("tip")
                if page.locator(".tip .term").count():
                    page.hover(".tip .term")
                    assert page.locator(".tip").count() == 2
                    did.add("nested tip")
                page.mouse.move(1, size[1] - 1)
                page.wait_for_timeout(300)
                assert page.locator(".tip").count() == 0
            if page.locator("#next").is_disabled():
                break
            page.click("#next")
        assert page.title() == "monkey patching"
        browser.close()
    assert errors == []
    assert did == {"answer", "guess", "tip", "nested tip"}
    assert len(seen) == cards and seen[0].startswith("The example")
    assert layouts == {True, False}  # beside a diagram, and full width without one
    assert any(HOSTILE.split()[0] in t for t in seen)  # shown as text, never as markup
    assert any("Bass & treble" in t for t in seen) and not any("&amp;" in t for t in seen)
    assert sources and all("No source recorded" in t or "Source:" in t for t in sources)


def test_a_clicked_term_stays_pinned_until_clicked_away(lesson):
    base, lesson_id, _ = lesson
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(f"{base}/lessons/{lesson_id}/page")
        page.click("#card .term >> nth=0")
        page.mouse.move(1, 899)
        page.wait_for_timeout(300)
        assert page.locator(".tip").count() == 1
        page.mouse.click(1, 899)
        assert page.locator(".tip").count() == 0
        browser.close()
