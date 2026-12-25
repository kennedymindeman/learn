import json
import queue
import threading
import urllib.error
import urllib.request
import webbrowser
from datetime import timedelta

import pytest
from conftest import lesson_json
from fsrs import Rating
from playwright.sync_api import expect, sync_playwright

from learn import api, cli, lessons, llm, session, speech, store

CALLERS_GUESS = {
    "options": [
        "Callers that go through the math module",
        "Earlier from-imports of sqrt",
        "Callers running in another thread",
    ],
    "answer": "Earlier from-imports of sqrt",
}
HOSTILE = "<img src=x onerror=\"document.title='pwned'\">"
DIAGRAM = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 60">'
    '<rect x="4" y="4" width="80" height="40" rx="6" fill="#1c1c1f" stroke="#6cc795"/>'
    '<text x="44" y="30" fill="#ebebe8" font-size="14" text-anchor="middle">f</text></svg>'
)
# The shape GET /lessons/{id} gives each item once items carry a running example and a
# glossary; the page must also render items with neither, and with or without a diagram.
EXTRAS = [
    {
        "example": {
            "setup": "Two names, `f` and `g`, start out bound to the same function.",
            "code": "def f(): return 1\ng = f",
            "values": [{"expr": "g()", "value": "1"}],
        },
        "glossary": [
            {
                "key": "binding",
                "term": "Binding",
                "aliases": ["bound"],
                "definition": "A name's link to an object. A [[rebind|rebinding]] replaces it.",
                "example": "",
            },
            {
                "key": "rebind",
                "term": "Rebinding",
                "aliases": ["rebind"],
                "definition": "Pointing an existing name at a new object.",
                "example": "`f = g` rebinds `f`.",
            },
            # A term that is also an HTML entity name must not match inside "&amp;".
            {
                "key": "amp",
                "term": "amp",
                "aliases": [],
                "definition": "An amplifier.",
                "example": "",
            },
        ],
        "diagram": DIAGRAM,
    },
    {
        "example": {
            "setup": "A test patches math.sqrt.",
            "code": "import math\nmath.sqrt = lambda x: 0",
            "values": [],
        },
        "glossary": [],
    },
    {
        "example": None,
        "glossary": [
            {
                "key": "wrapper",
                "term": "Wrapper",
                "aliases": [],
                "definition": "A function that adds behavior around another.",
                "example": "",
            }
        ],
    },
]


@pytest.fixture
def lesson(conn, fake, monkeypatch):
    """A generated lesson with a guess, a fenced code block and model text that tries to
    inject markup, served over HTTP. Returns the page URL and its data."""
    data = lesson_json()
    data["items"][1]["questions"][1] |= {"pre": True, "guess": CALLERS_GUESS}
    data["items"][0]["cards"][1] += (
        f" Even {HOSTILE} stays text. Bass & treble. See"
        f" https://example.com/{'a' * 120} for more."
        "\n\n```\ng = f\nf = h\n```"
    )
    fake.lesson = data
    lesson_id = lessons.create(conn, "monkey patching")
    plain = api.get_lesson

    def with_extras(conn, body, lesson_id):
        status, out = plain(conn, body, lesson_id)
        items = conn.execute(
            "SELECT id, title FROM items WHERE lesson_id = ? ORDER BY idx",
            (int(lesson_id),),
        ).fetchall()
        out["items"] = [
            {"item_id": r["id"], "title": r["title"]} | x for r, x in zip(items, EXTRAS)
        ]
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


def test_learn_serve_has_no_page_that_runs_a_session(lesson):
    """Only a session's own server, behind its token, serves pages that drive a session."""
    base, lesson_id, _ = lesson
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(f"{base}/review/page?session=1")
    assert e.value.code == 404
    with urllib.request.urlopen(f"{base}/lessons/{lesson_id}/page") as r:
        plain = r.read()
    with urllib.request.urlopen(f"{base}/lessons/{lesson_id}/page?session=1") as r:
        assert r.read() == plain  # the read-through page; ?session= changes nothing


def test_home_waits_for_start_before_reviewing(lesson, one_review, conn):
    base = lesson[0]
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        response = page.goto(f"{base}/?session=42&token=x#step=3")
        assert response.status == 200
        assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
        page.reload()
        expect(page.get_by_role("heading")).to_have_text("1 review due")
        expect(page.locator(".detail")).to_have_text(
            "About 1 min. Your lesson follows."
        )
        expect(page.locator("#commands")).to_be_hidden()
        assert not conn.execute("SELECT * FROM sessions").fetchall()
        page.get_by_role("button", name="Start review").click()
        page.fill("#answer", "the right answer")
        page.press("#answer", "Enter")
        expect(page.locator(".grade strong")).to_have_text("Correct")
        end_review(page)
        expect(page.locator("#card")).to_contain_text("Session ended.")
        expect(page.locator("#meta")).to_be_empty()
        expect(page.locator("#commands")).to_be_hidden()
        assert [
            r[0] for r in conn.execute("SELECT ended_at IS NOT NULL FROM sessions")
        ] == [1]
        page.get_by_role("link", name="Return to Learn").click()
        expect(page.get_by_role("heading")).to_have_text("No reviews due")
        expect(page.locator(".detail")).to_have_text("Your lesson is ready.")
        page.get_by_role("button", name="Start review").click()
        expect(page.locator("#q")).to_be_visible()  # unfinished lesson
        browser.close()


@pytest.mark.parametrize("size", [(1280, 800), (320, 600)])
def test_review_actions_on_a_long_card(lesson, conn, size):
    code = "if True:\n    print(1)\n    print(2)"
    prompt = (
        "Read this line before answering. " * 70
        + f"\n\n```py\n{code}\n```\nWhat happens next?"
    )
    cid = store.add_card(conn, prompt, "Reference answer", "src", idea_units=["X", "Y"])
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(
            viewport={"width": size[0], "height": size[1]}, has_touch=True
        )
        page.goto(lesson[0])
        page.get_by_role("button", name="Start review").tap()
        check = page.get_by_role("button", name="Check answer")
        expect(check).to_be_disabled()
        # A lesson item can have a long title in the sticky header.
        page.locator("#meta").evaluate(
            "(el) => el.textContent = 'How Python binds a name imported from a module · About 1 min left'"
        )
        assert page.locator(".prompt pre code").inner_text() == code
        assert page.locator(".prompt").bounding_box()["y"] < size[1] / 2
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.fill("#answer", "close")
        check.tap()
        expect(page.locator("#probeans")).to_be_focused()
        expect(page.locator(".after")).to_have_count(0)
        page.fill("#probeans", "right")
        page.get_by_role("button", name="Answer follow-up").tap()
        verdict = page.locator(".grade strong")
        expect(verdict).to_have_text("Correct")
        expect(verdict).to_be_in_viewport()
        assert (
            verdict.bounding_box()["y"]
            >= page.locator("header").bounding_box()["height"]
        )
        expect(page.get_by_role("button", name="Next card")).to_be_in_viewport()
        page.get_by_role("button", name="Ask tutor").tap()
        expect(page.locator("#askq")).to_be_focused()
        box = page.locator("#askq").bounding_box()
        assert box["y"] + box["height"] <= page.locator("#actions").bounding_box()["y"]
        page.get_by_role("button", name="Back to card").tap()
        expect(verdict).to_be_in_viewport()
        page.get_by_role("button", name="Next card").tap()
        expect(page.locator(".grade")).to_have_count(0)
        end_review(page)
        browser.close()


def test_check_answer_double_click_submits_once(lesson, one_review):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        submitted = []
        page.on(
            "request",
            lambda r: submitted.append(r) if r.url.endswith("/attempts") else None,
        )
        page.goto(lesson[0])
        page.get_by_role("button", name="Start review").click()
        page.fill("#answer", "right")
        page.get_by_role("button", name="Check answer").dblclick()
        expect(page.locator(".grade strong")).to_have_text("Correct")
        assert len(submitted) == 1
        next_card = page.get_by_role("button", name="Next card")
        expect(next_card).to_be_enabled()
        advances = []
        page.on(
            "request", lambda r: advances.append(r.url) if r.method == "POST" else None
        )
        # Reproduce click two after the grade arrives, independent of server speed.
        next_card.dispatch_event("click", {"detail": 2})
        assert not page.locator("#next").is_disabled()
        expect(page.locator(".grade strong")).to_have_text("Correct")
        expect(next_card).to_be_enabled()
        assert not advances
        next_card.press("Enter")
        expect(page.locator(".grade")).to_have_count(0)
        end_review(page)
        browser.close()


@pytest.mark.parametrize("missed", [False, True])
def test_home_counts_the_review_left_at_finish(
    lesson, one_review, conn, monkeypatch, missed
):
    monkeypatch.setattr(session, "DAILY_REVIEW_CAP", 1)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(lesson[0])
        start = page.get_by_role("button", name="Start review")
        start.click()
        page.wait_for_selector("#answer")
        # A card still open in another tab must not count twice.
        with urllib.request.urlopen(lesson[0]) as r:
            assert b'"reviews_due": 0' in r.read()
        if missed:
            page.fill("#answer", "wrong")
            page.press("#answer", "Enter")
            expect(page.locator(".grade strong")).to_have_text("Incorrect")
        end_review(page)
        expect(page.locator("#card")).to_contain_text("Session ended.")
        page.reload()
        assert page.get_by_role("heading").inner_text() == "1 review due"
        assert (
            conn.execute("SELECT count(*) FROM steps WHERE retry = 1").fetchone()[0]
            == 0
        )
        start.click()
        expect(page.locator("#q")).to_contain_text("Question?")
        browser.close()


def test_home_includes_pending_review_retries_beyond_the_cap(
    lesson, one_review, conn, monkeypatch
):
    monkeypatch.setattr(session, "DAILY_REVIEW_CAP", 1)
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    session.submit(conn, sid, step["step_id"], "wrong")
    session.drain()
    session.end(conn, sid)
    session.recover(conn)  # applies the missed answer and queues the retry
    assert conn.execute("SELECT count(*) FROM steps WHERE retry = 1").fetchone()[0] == 1
    with urllib.request.urlopen(lesson[0]) as r:
        assert b'"reviews_due": 1' in r.read()


def test_home_recovers_from_lost_start_without_resending(lesson, conn):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(lesson[0])

        def lose_reply(route):
            route.fetch()
            route.abort()

        page.route("**/sessions", lose_reply)
        page.get_by_role("button", name="Start review").dblclick()
        page.get_by_role("link", name="Reload").click()
        expect(page.get_by_role("button", name="Start review")).to_be_enabled()
        assert conn.execute("SELECT count(*) FROM sessions").fetchone()[0] == 1
        assert not conn.execute(
            "SELECT * FROM steps WHERE served_at IS NOT NULL"
        ).fetchall()
        browser.close()


def test_old_guesses_are_skipped_as_sessions_skip_them(lesson, conn):
    _, lesson_id, data = lesson
    first = conn.execute(
        "SELECT pos, item_id FROM steps WHERE lesson_id = ? AND kind = 'explain'"
        " ORDER BY pos LIMIT 1",
        (lesson_id,),
    ).fetchone()
    later = conn.execute(
        "SELECT card_id FROM steps WHERE lesson_id = ? AND item_id = ?"
        " AND card_id IS NOT NULL ORDER BY pos DESC LIMIT 1",
        (lesson_id, first["item_id"]),
    ).fetchone()[0]
    with (
        conn
    ):  # a free-recall ask right before its item's first card, asked again later
        conn.execute(
            "INSERT INTO steps (lesson_id, pos, kind, card_id, item_id)"
            " VALUES (?, ?, 'question', ?, ?)",
            (lesson_id, first["pos"] - 0.5, later, first["item_id"]),
        )
    assert api.lesson_page(conn, lesson_id)["steps"] == data["steps"]


def test_the_page_shows_a_lesson_from_before_examples(conn, fake):
    lesson_id = lessons.create(conn, "monkey patching")
    out = api.lesson_page(conn, lesson_id)
    assert [it["title"] for it in out["items"]] == [
        it["title"] for it in lesson_json()["items"]
    ]
    assert out["title"] == "monkey patching" and out["status"] == "ready"
    guess_free = [s for s in out["steps"] if s["kind"] == "question"]
    assert all(s["prompt"] and s["answer"] for s in guess_free)


@pytest.mark.parametrize("size", [(1280, 900), (390, 844)])
def test_every_card_renders_without_errors(lesson, size):
    base, lesson_id, data = lesson
    cards = len(data["steps"]) + sum(
        bool(x["example"]) for x in EXTRAS
    )  # plus setup cards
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
                # Only the lesson's first guess says why it asks before teaching (#49).
                why = page.locator("#card .hint", has_text="Guessing before")
                assert why.count() == (0 if "guess" in did else 1)
                page.click(".opts button >> nth=0")
                did.add("guess")
                assert page.locator("#card .after").is_visible()
                assert page.locator(".opts button.right").count() == 1
            if page.locator(
                "#card .term"
            ).count():  # hover opens a tip; a term in it nests one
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
    assert any("Bass & treble" in t for t in seen) and not any(
        "&amp;" in t for t in seen
    )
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


STEP_DIAGRAM = DIAGRAM.replace(">f<", ">step-only<")


def test_a_card_shows_its_own_diagram_over_its_items(lesson, conn, tmp_path):
    """Item 0 has a diagram on every card; one card of item 1, which has none, gets its own."""
    base, lesson_id, data = lesson
    items = [it["item_id"] for it in data["items"]]
    first0, first1 = (
        next(
            s["step_id"]
            for s in data["steps"]
            if s["item_id"] == i and s["kind"] == "explain"
        )
        for i in items[:2]
    )
    svg = tmp_path / "own.svg"
    svg.write_text(STEP_DIAGRAM)
    with pytest.raises(SystemExit) as done:
        cli.main(["attach-diagram", str(svg), "--step", str(first0)])
    assert done.value.code == 0
    assert cli.attach_diagram(svg, first1, None, conn) == 0
    figs = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(f"{base}/lessons/{lesson_id}/page")
        while True:
            img = page.locator("#fig img")
            src = img.get_attribute("src") if img.count() else ""
            figs.setdefault(page.locator("#meta").inner_text(), []).append(
                "step-only" if "step-only" in src else "item" if src else None
            )
            if page.locator(".reveal").count():
                page.click(".reveal")
            if page.locator(".opts button").count():
                page.click(".opts button >> nth=0")
            if page.locator("#next").is_disabled():
                break
            page.click("#next")
        browser.close()
    by_item = list(figs.values())
    # Item 0: its own diagram on one card, the item's on the rest. Item 1: its own diagram
    # on one card, none on the rest.
    assert (
        by_item[0].count("step-only") == 1
        and by_item[0].count("item") == len(by_item[0]) - 1
    )
    assert by_item[1].count("step-only") == 1 and "item" not in by_item[1]


def test_attach_diagram_stores_svg_on_a_step_or_an_item(conn, fake, tmp_path, capsys):
    lesson_id = lessons.create(conn, "monkey patching")
    item = conn.execute(
        "SELECT id FROM items WHERE lesson_id = ? ORDER BY idx", (lesson_id,)
    ).fetchone()[0]
    step = conn.execute(
        "SELECT id FROM steps WHERE lesson_id = ? ORDER BY pos DESC", (lesson_id,)
    ).fetchone()[0]
    svg = tmp_path / "d.svg"
    svg.write_text(DIAGRAM)
    assert cli.attach_diagram(svg, None, item, conn) == 0
    assert cli.attach_diagram(svg, step, None, conn) == 0
    out = api.lesson_page(conn, lesson_id)
    assert [it.get("diagram") for it in out["items"]][:2] == [DIAGRAM, None]
    assert [s["step_id"] for s in out["steps"] if "diagram" in s] == [step]
    assert next(s for s in out["steps"] if s["step_id"] == step)["diagram"] == DIAGRAM

    bad = tmp_path / "bad.svg"
    for text, error in [
        ("<html><body/></html>", "root is <html>"),
        ("not xml", "not an SVG"),
        ("<svg><rect/></svg>", "root is <svg>"),  # no xmlns: never renders
        (DIAGRAM, "no step 9999"),
    ]:
        bad.write_text(text)
        capsys.readouterr()
        assert cli.attach_diagram(bad, 9999, None, conn) == 1
        assert error in capsys.readouterr().err
    assert cli.attach_diagram(tmp_path / "missing.svg", None, item, conn) == 1


def test_an_old_database_gains_the_diagram_columns(tmp_path):
    import sqlite3

    path = tmp_path / "old.db"
    old = sqlite3.connect(path)
    old.execute(
        "CREATE TABLE items (id INTEGER PRIMARY KEY, lesson_id INTEGER NOT NULL,"
        " idx INTEGER NOT NULL, title TEXT NOT NULL, kind TEXT NOT NULL,"
        " completed_at TEXT)"
    )
    old.execute(
        "CREATE TABLE steps (id INTEGER PRIMARY KEY, lesson_id INTEGER,"
        " session_id INTEGER, pos INTEGER NOT NULL DEFAULT 0, kind TEXT NOT NULL)"
    )
    old.execute("INSERT INTO items VALUES (1, 1, 0, 'x', 'code', NULL)")
    old.commit()
    old.close()
    conn = store.connect(path)
    assert tuple(conn.execute("SELECT * FROM items").fetchone()) == (
        1,
        1,
        0,
        "x",
        "code",
        None,
        None,
    )
    assert "diagram" in {r[1] for r in conn.execute("PRAGMA table_info(steps)")}


# ---------- `learn lesson` and `learn review` run their session on the page ----------

STATE = """() => {
  if (/Nothing more to do|Session ended/.test(document.getElementById("card").innerText)) return "done";
  if (document.querySelector("#help .waiting, #q .waiting")) return null;
  if (document.querySelector("#answer:not([readonly])")) return "free";
  if (document.querySelector(".opts button:not([disabled])")) return "pick";
  if (!document.getElementById("next").disabled) return "next";
  return null;
}"""


def open_card(conn):
    """The card on screen, as the database has it."""
    return conn.execute(
        "SELECT s.id, s.retry, s.kind AS step_kind, c.kind, c.answer"
        " FROM steps s LEFT JOIN cards c ON c.id = s.card_id WHERE s.served_at"
        " IS NOT NULL ORDER BY s.served_at DESC, s.id DESC"
    ).fetchone()


def in_browser(monkeypatch, argv, size, drive, expected=()):
    """Run `learn <argv>` as the terminal would, and drive the page it opens in Chromium.
    Returns the URL, once the command has returned. `expected`: console errors the test
    causes on purpose, say a request it drops."""
    opened, done, errors = queue.Queue(), [], []
    monkeypatch.setattr(webbrowser, "open", opened.put)
    command = threading.Thread(target=lambda: done.append(cli.main(argv)), daemon=True)
    command.start()
    url = opened.get(timeout=60)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": size[0], "height": size[1]})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: m.type == "error" and errors.append(m.text))
        page.goto(url)
        url = page.url  # the page the opened URL handed over to
        drive(page)
        browser.close()
    command.join(30)
    assert done == [None] and [e for e in errors if e not in expected] == []
    return url


def step_through(page, conn, on_card):
    """Answer every card until the session is done: `on_card(page, card)` may act on a
    card first and return True to say it answered it; otherwise the right answer is given."""
    while (
        state := page.wait_for_function(STATE, timeout=30_000).json_value()
    ) != "done":
        card = open_card(conn)
        if state in ("free", "pick", "next") and on_card(page, card, state):
            continue
        if state == "free":
            page.fill(
                "#answer",
                card["answer"] if card["kind"] == "exact" else "the right idea",
            )
            command(page, "Check answer")
        elif state == "pick":
            options = page.locator(".opts button")
            right = (
                options.filter(has_text=card["answer"])
                if card["kind"] == "mc"
                else options
            )
            right.first.click()
        else:
            assert not page.evaluate(
                "document.documentElement.scrollWidth > innerWidth"
            )
            command(page, "Next card")


def stopped(url):
    """Nothing listens there any more: the connection fails, not just the request."""
    with pytest.raises(urllib.error.URLError) as e:
        urllib.request.urlopen(
            f"{url.split('/lessons')[0].split('/review')[0]}/version", timeout=2
        )
    return not isinstance(e.value, urllib.error.HTTPError)


def command(page, name):
    page.click("#commands")
    page.get_by_role("option", name=name).click()


def end_review(page):
    command(page, "End review")
    page.get_by_role("button", name="End review").click()


def expect_end_locked(page):
    page.keyboard.press("Control+k")
    expect(page.get_by_role("combobox")).to_be_focused()
    expect(page.get_by_role("option", name="End review")).to_have_count(0)
    assert page.is_disabled("#finish")
    page.keyboard.press("Escape")


def told_other_ways(page):
    """ "I don't get this" on an explanation card: three other ways, one marked as helping,
    a slower take on it, then his own question answered."""
    command(page, "I don't get this")
    page.wait_for_selector("#help .told >> nth=2")
    page.click("#help .told >> nth=0 >> text=This helped")
    page.wait_for_selector("text=Saved for the rewrite")
    page.click("#help .told >> nth=0 >> text=Closer, but still lost")
    page.wait_for_selector("#help .told >> nth=3")
    page.fill("#askq", "Why does the lookup happen late?")
    command(page, "Send question")
    page.wait_for_selector("#help .told >> nth=4")


def test_a_whole_lesson_runs_in_the_browser(conn, fake, monkeypatch):
    fake.lesson["items"][1]["questions"][1] |= {"pre": True, "guess": CALLERS_GUESS}
    seen = set()

    def on_card(page, card, state):
        if (
            not seen
        ):  # every free question gets its own diagram, shown again on its retry
            for (step_id,) in conn.execute(
                "SELECT s.id FROM steps s JOIN cards c ON c.id ="
                " s.card_id WHERE s.lesson_id = 1 AND c.kind = 'free'"
                " AND s.diagram IS NULL"
            ).fetchall():
                store.set_diagram(conn, "steps", step_id, DIAGRAM)
            seen.add("diagrams")
        if card["retry"] and card["kind"] == "free":
            assert page.locator("#fig img").count() == 1
            seen.add("retry diagram")
        if state == "pick" and page.locator("#q .kicker").inner_text().startswith(
            "Guess"
        ):
            seen.add("guess")  # not graded: the right option, then on
            # `learn lesson` shows the first guess's why line too, not only the read-through (#49)
            assert page.locator("#q .hint", has_text="Guessing before").count() == 1
            page.click(f".opts button >> text={CALLERS_GUESS['options'][0]}")
            assert (
                page.locator(".opts button.right").inner_text()
                == CALLERS_GUESS["answer"]
            )
            page.wait_for_selector("text=The next cards say why.")
            assert page.locator(".grade").count() == 0
            return True
        if card["step_kind"] == "explain" and "explain" not in seen:
            seen.add("explain")
            told_other_ways(page)
            return False
        if state != "free" or card["kind"] != "free" or card["retry"]:
            return False
        if "wrong" not in seen:  # reworded first, then a wrong answer graded Again
            seen.add("wrong")
            command(page, "I don't get this")
            page.click("text=The question is unclear")
            page.wait_for_selector("#help .told >> text=Asked another way")
            page.fill("#answer", "no idea, something about imports")
            command(page, "Check answer")
            page.wait_for_selector(".grade strong:text('Incorrect')")
            command(page, "Grading notes")
            assert page.locator(".units li.miss").count() >= 1
            page.keyboard.press("Escape")
            command(page, "Next card")
            return True
        if (
            "unknown" not in seen
        ):  # "I don't know": the answer, why, then a contrast case
            seen.add("unknown")
            command(page, "I don't get this")
            page.click("text=I don't know the answer")
            page.wait_for_selector("#help .told >> text=Why that's the answer")
            page.wait_for_selector(".grade strong:text('Incorrect')")
            command(page, "Ask tutor")
            command(page, "Other help")
            page.click("text=This is obvious to me")
            page.click("#help .told >> text=Add to reviews")
            page.wait_for_selector("text=In your reviews")
            command(page, "Next card")
            return True
        return False

    url = in_browser(
        monkeypatch,
        ["lesson", "monkey patching"],
        (1280, 900),
        lambda page: step_through(page, conn, on_card),
    )
    assert "/lessons/1/page?session=" in url and stopped(url)
    assert seen == {"diagrams", "retry diagram", "guess", "explain", "wrong", "unknown"}
    modes = [r[0] for r in conn.execute("SELECT mode FROM confusions ORDER BY id")]
    assert modes == ["explain", "deeper", "ask", "unclear", "unknown", "obvious"]
    assert conn.execute("SELECT count(*) FROM helped").fetchone()[0] == 1
    # Every lesson card graduated, the two misses after their retries, and the contrast
    # card he added was reviewed in the same session.
    assert (
        conn.execute(
            "SELECT count(*) FROM cards WHERE item_id IS NOT NULL AND fsrs_card IS NULL"
        ).fetchone()[0]
        == 0
    )
    assert (
        conn.execute(
            "SELECT count(*) FROM review_logs WHERE origin = 'review'"
        ).fetchone()[0]
        == 1
    )
    assert (
        conn.execute("SELECT count(*) FROM sessions WHERE ended_at IS NULL").fetchone()[
            0
        ]
        == 0
    )


@pytest.mark.parametrize("size", [(1280, 900), (390, 844)])
def test_back_rereads_earlier_cards_without_changing_them(
    conn, fake, monkeypatch, size
):
    """Back in a session shows the cards already done, read-only; Next walks forward and
    returns to the open card as it was. End review works from history too."""
    seen = []

    def on_card(page, card, state):
        seen.append(card["id"])
        answered = conn.execute("SELECT count(*) FROM attempts").fetchone()[0]
        if state != "free" or answered < 2 or "looked" in seen:
            if "looked" in seen and answered >= 4:
                command(page, "Back")
                end_review(page)
                return True
            return False
        seen.append("looked")
        page.fill("#answer", "half typed")
        here, note = (
            page.locator("#card").inner_text(),
            page.locator("#note").inner_text(),
        )
        logs = conn.execute("SELECT * FROM review_logs").fetchall()
        assert (
            page.locator("#back").is_enabled()
            and page.locator("#commands").is_visible()
        )
        texts = []
        while page.locator("#back").is_enabled():
            command(page, "Back")
            texts.append(page.locator("#card").inner_text())
            assert "Looking back" in page.locator("#note").inner_text()
            assert (
                page.locator("#card button:enabled, #card textarea:enabled").count()
                == 0
            )
            assert page.locator("#help").inner_text() == ""
        assert len(texts) >= 3 and len(set(texts)) == len(texts) and here not in texts
        assert any(
            "Your answer" in t for t in texts
        )  # an answered question, as answered
        for t in reversed(texts[:-1]):  # Next walks forward through them again
            command(page, "Next card")
            assert page.locator("#card").inner_text() == t
        command(page, "Next card")
        assert page.locator("#card").inner_text() == here
        assert page.locator("#answer").input_value() == "half typed"
        page.fill("#answer", "")  # step_through answers it as usual
        assert page.locator("#note").inner_text() == note
        assert conn.execute("SELECT * FROM review_logs").fetchall() == logs
        return False

    url = in_browser(
        monkeypatch,
        ["lesson", "monkey patching"],
        size,
        lambda page: step_through(page, conn, on_card),
    )
    assert "looked" in seen and stopped(url)
    assert (
        conn.execute("SELECT count(*) FROM sessions WHERE ended_at IS NULL").fetchone()[
            0
        ]
        == 0
    )


def test_keyboard_review(conn, fake, monkeypatch):
    t0 = store.now() - timedelta(days=10)
    for prompt in ("First?", "Second?"):
        cid = store.add_card(conn, prompt, "A", "src", idea_units=["idea"])
        store.record_review(conn, cid, Rating.Good, "", at=t0, origin="lesson")
    fake.stage2 = "hard"  # a correct answer even with this internal rating

    def drive(page):
        page.wait_for_selector("#answer:focus")
        page.keyboard.type("right")
        page.keyboard.press("Shift+Enter")
        assert page.input_value("#answer") == "right\n"
        page.keyboard.press("Enter")
        page.wait_for_selector(".grade strong", timeout=2500)
        assert page.inner_text(".grade strong") == "Correct"
        assert "Hard" not in page.inner_text(".grade")
        assert "Good" not in page.inner_text(".grade")
        assert "idea" not in page.inner_text(".grade")
        assert "ok" not in page.inner_text(".grade")
        assert not page.locator(
            ".grade button:visible, .grade details, #next:visible"
        ).count()
        page.keyboard.press("Control+k")
        expect(page.get_by_role("option", name="Ask tutor", exact=True)).to_be_visible()
        page.keyboard.press("Escape")
        assert page.locator("#correct, [data-grade]").count() == 0
        page.keyboard.press("Enter")
        page.wait_for_selector("#answer:focus")
        page.keyboard.type("wrong")
        page.keyboard.press("Control+Enter")
        page.wait_for_selector(".grade strong")
        assert page.inner_text(".grade strong") == "Incorrect"
        assert "missing the mechanism" in page.inner_text(".grade")
        page.keyboard.press("Alt+c")
        assert page.inner_text(".grade strong") == "Incorrect"
        assert page.locator("#correct, [data-grade], #dgt").count() == 0
        page.keyboard.press("Alt+t")
        assert not page.locator("#askq").count()
        page.keyboard.press("Control+k")
        page.keyboard.type("tutor")
        page.keyboard.press("Enter")
        page.wait_for_selector("#askq:focus", timeout=3000)
        assert "Enter for next card" not in page.inner_text(".grade")
        page.keyboard.type("Why?")
        assert page.is_disabled("#next")
        expect_end_locked(page)
        page.keyboard.press("Control+k")
        page.keyboard.type("end")
        assert page.get_by_role("option").count() == 0
        page.keyboard.press("Enter")
        expect(page.get_by_role("combobox")).to_be_focused()
        page.keyboard.press("Escape")
        expect(page.locator("#askq")).to_be_focused()
        expect(page.locator("#askq")).to_have_value("Why?")
        page.keyboard.press("Escape")
        page.wait_for_selector("#card:focus")
        assert not page.locator("#help .told").count()
        command(page, "Ask tutor")
        assert page.is_disabled("#next")
        page.keyboard.press("Shift+Enter")
        assert page.input_value("#askq") == "Why?\n"
        page.keyboard.press("Enter")
        page.wait_for_selector("#help .told >> text=Here is why.")
        assert page.inner_text(".grade strong") == "Incorrect"
        page.keyboard.press("Escape")
        page.wait_for_selector("#card:focus")
        page.keyboard.press("Enter")
        page.wait_for_selector("#answer:focus")
        assert open_card(conn)["retry"]
        page.keyboard.type("right")
        page.keyboard.press("Enter")
        page.wait_for_selector(".grade strong:text-is('Correct')")
        page.keyboard.press("Enter")
        page.wait_for_selector("text=Nothing more to do")

    in_browser(monkeypatch, ["review"], (390, 844), drive)
    assert [
        tuple(r)
        for r in conn.execute("SELECT proposed,final FROM attempts ORDER BY id")
    ] == [
        (Rating.Hard, Rating.Hard),
        (Rating.Again, Rating.Again),
        (Rating.Hard, Rating.Hard),
    ]
    assert conn.execute("SELECT asked FROM confusions").fetchone()[0] == "Why?"
    second = json.loads(
        conn.execute(
            "SELECT client FROM attempts ORDER BY id LIMIT 1 OFFSET 1"
        ).fetchone()[0]
    )[0]
    assert (
        second["rendered_at"]
        <= second["first_input_at"]
        <= second["recall_end_at"]
        == second["submitted_at"]
    )
    assert second["input_mode"] == "typed"


def test_keyboard_choice(conn, fake, monkeypatch):
    cid = store.add_card(
        conn, "Which is second?", "B", "src", kind="mc", options=["A", "B", "C"]
    )
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )

    def drive(page):
        page.wait_for_selector(".opts button")
        page.keyboard.press("Meta+k")
        page.keyboard.press("1")
        page.keyboard.press("Enter")
        expect(page.get_by_role("combobox")).to_have_value("1")
        page.keyboard.press("Escape")
        page.keyboard.press("2")
        page.wait_for_selector(".grade strong:text-is('Correct')")
        page.keyboard.press("Enter")
        page.wait_for_selector("text=Nothing more to do")

    in_browser(monkeypatch, ["review"], (390, 844), drive)
    assert tuple(conn.execute("SELECT answer,final FROM attempts").fetchone()) == (
        "B",
        Rating.Hard,
    )


@pytest.fixture
def one_review(conn, fake):
    cid = store.add_card(conn, "Question?", "A", "src", idea_units=["X", "Y"])
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )


def test_review_clarity_stays_with_the_answer(one_review, conn, fake, monkeypatch):
    cid = store.add_card(conn, "Another question?", "B", "src", idea_units=["X"])
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=9), origin="lesson"
    )
    given = "I think it's right because X comes before Y."
    clarity = {"rewrite": "X comes before Y.", "tip": "Lead with <b>the order</b>."}

    def feedback(prompt):
        result, model = fake(prompt)
        return dict(result, clarity=clarity), model

    monkeypatch.setattr(llm, "ask", feedback)

    def drive(page):
        page.fill("#answer", given)
        page.keyboard.press("Enter")
        page.wait_for_selector(".grade strong:text-is('Correct')")
        expect(page.get_by_text("A clearer way to say it")).to_be_visible()
        expect(page.locator("#q")).to_contain_text(clarity["rewrite"])
        expect(page.get_by_text(clarity["tip"], exact=True)).to_be_visible()
        page.keyboard.press("Enter")
        page.wait_for_selector("#answer")
        expect(page.get_by_text("A clearer way to say it")).not_to_be_visible()
        command(page, "Back")
        expect(page.locator(".yours")).to_contain_text(given)
        expect(page.locator("#q")).to_contain_text(clarity["rewrite"])
        end_review(page)
        page.wait_for_selector("text=Session ended.")

    in_browser(monkeypatch, ["review"], (390, 844), drive)


@pytest.mark.parametrize("reading", [None, "A refers to the first item."])
def test_omitted_unit_or_other_reading(one_review, fake, monkeypatch, reading):
    def omitted(prompt):
        out, model = fake(prompt)
        if reading:
            out.update(verdict="close", has_other_reading=True, other_reading=reading)
            out["idea_units"][1]["present"] = False
        else:
            out["idea_units"][1]["unit"] = "Z"
        return out, model

    monkeypatch.setattr(llm, "ask", omitted)

    def drive(page):
        page.fill("#answer", "right")
        page.keyboard.press("Enter")
        page.wait_for_selector(".grade strong")
        assert page.inner_text(".grade strong") == ("Correct" if reading else "Almost")
        if not reading:
            assert page.inner_text(".grade").count("Missing: Y") == 1
            assert "not marked as stated" not in page.inner_text(".grade")
            command(page, "Grading notes")
            expect(page.locator("#notesBody")).to_contain_text(
                "not marked as stated: Y"
            )
            page.keyboard.press("Escape")
        else:
            assert reading in page.inner_text(".grade")
        page.keyboard.press("Control+k")
        expect(page.get_by_role("option", name="Ask tutor")).to_be_visible()
        page.keyboard.press("Escape")
        assert page.locator("#correct, [data-grade], .grade details").count() == 0
        page.keyboard.press("Enter")
        page.wait_for_selector("text=Nothing more to do")

    in_browser(monkeypatch, ["review"], (390, 844), drive)


@pytest.mark.parametrize(
    "note, visible",
    [
        ("Right: X. Missing: Y", "Missing: Y"),
        ("Correction: A.", "Missing: Y"),
        ("A.", "Missing: Y"),
        ("An explanation with details. " * 6, "Missing: Y"),
    ],
)
def test_review_note_keeps_one_short_correction(
    one_review, fake, monkeypatch, note, visible
):
    def grade(prompt):
        reply, model = fake(prompt)
        reply.update(note=note, verdict="close", answers_some=True, probe=None)
        reply["idea_units"][0]["present"] = True
        return reply, model

    monkeypatch.setattr(llm, "ask", grade)

    def drive(page):
        page.fill("#answer", "wrong")
        page.keyboard.press("Enter")
        page.wait_for_selector(".grade strong:text-is('Almost')")
        assert page.inner_text(".grade > p").strip() == f"Almost {visible}"
        command(page, "Grading notes")
        assert note.strip() in page.inner_text("#notesBody")
        page.click("#closeNotes")
        command(page, "Next card")
        page.wait_for_selector("text=Nothing more to do")

    in_browser(monkeypatch, ["review"], (390, 844), drive)


MARKS = {
    "wires": [True, True],
    "wire": [True, False],
    "metal": [False, True],
    "rubber": [False, False],
    "shiny": [False, False],
}


@pytest.mark.parametrize(
    "given, verdict, note, line, listed",
    [
        ("wires", "pass", "", "Correct", None),
        ("wire", "pass", "", "Correct Also worth knowing: e.g. copper", None),
        (
            "metal",
            "close",
            "Say that it carries current.",
            "Almost Say that it carries current.",
            ["carries current"],
        ),
        (
            "wire",
            "close",
            "It carries charge, not water.",
            "Almost It carries charge, not water.",
            None,
        ),
        (
            "shiny",
            "close",
            "Say that it carries current.",
            "Incorrect Say that it carries current.",
            ["carries current"],
        ),
        (
            "rubber",
            "fail",
            "Rubber blocks current.",
            "Incorrect Rubber blocks current.",
            ["carries current"],
        ),
    ],
)
def test_each_result_and_a_detail_as_an_addition(
    conn, monkeypatch, given, verdict, note, line, listed
):
    """#148: a detail left out is never shown as missing."""
    units = ["carries current", "e.g. copper"]
    cid = store.add_card(
        conn, "What does a conductor do?", "Carries current.", "s", idea_units=units
    )
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )
    marks = [
        {"unit": u, "asked": u == units[0], "present": p}
        for u, p in zip(units, MARKS[given])
    ]
    reply = {"idea_units": marks, "verdict": verdict, "note": note}
    reply["answers_some"] = given in ("wires", "wire", "metal")
    monkeypatch.setattr(llm, "ask", lambda prompt: (dict(reply), "fake"))

    def drive(page):
        page.fill("#answer", given)
        page.keyboard.press("Enter")
        page.wait_for_selector(".grade strong")
        assert page.inner_text(".grade > p").strip() == line
        if listed:
            command(page, "Grading notes")
            assert page.locator(".units .miss").all_inner_texts() == listed
            also = page.locator(
                "#notesBody", has_text="Also worth knowing: e.g. copper"
            )
            assert also.count() == (given in ("rubber", "shiny"))
            page.keyboard.press("Escape")
        end_review(page)
        page.wait_for_selector("text=Session ended.")

    in_browser(monkeypatch, ["review"], (390, 844), drive)


def test_review_commands_preserve_the_answer(one_review, conn, monkeypatch):
    def drive(page):
        page.set_default_timeout(3000)
        page.wait_for_selector("#answer:focus")
        assert not page.is_visible("#back") and not page.is_visible("#next")
        assert not page.is_visible("#finish")
        assert not page.locator("#main button:visible").count()
        page.keyboard.type("right")
        page.keyboard.press("Control+k")
        expect(page.get_by_role("combobox")).to_be_focused()
        page.keyboard.type("xyz")
        page.keyboard.press("Tab")
        page.keyboard.press("Tab")
        page.keyboard.press("Enter")
        assert page.locator("#query:focus").count() == 1
        assert not conn.execute("SELECT * FROM attempts").fetchall()
        page.locator("#query").fill("")
        page.keyboard.press("ArrowUp")
        expect(page.get_by_role("option", selected=True)).to_contain_text("End review")
        page.keyboard.press("ArrowDown")
        expect(page.get_by_role("option", selected=True)).to_contain_text(
            "Check answer"
        )
        page.keyboard.type("END")
        page.keyboard.press("Enter")
        expect(page.get_by_role("button", name="Cancel")).to_be_focused()
        warning = page.get_by_role("dialog").inner_text()
        assert "Submitted answers count" in warning
        assert "Unanswered cards stay available" in warning
        assert "Unsent text may be lost" in warning
        page.keyboard.press("Enter")
        expect(page.locator("#answer")).to_be_focused()
        expect(page.locator("#answer")).to_have_value("right")
        assert not conn.execute("SELECT * FROM attempts").fetchall()
        page.keyboard.press("Control+k")
        page.keyboard.type("check")
        page.keyboard.press("Enter")
        expect(page.locator(".grade strong")).to_have_text("Correct")
        page.click("#commands")
        page.get_by_role("option", name="Ask tutor").click()
        expect(page.locator("#askq")).to_be_focused()
        page.keyboard.type("Why?")
        page.keyboard.press("Control+k")
        page.keyboard.type("send")
        page.keyboard.press("Enter")
        page.wait_for_selector("#help .told >> text=Here is why.")
        page.keyboard.press("Escape")
        end_review(page)
        page.wait_for_selector("text=Session ended.")

    in_browser(monkeypatch, ["review"], (320, 640), drive)
    assert [r[0] for r in conn.execute("SELECT answer FROM attempts")] == ["right"]


def test_sentence_case_does_not_repeat_the_reference(conn, fake, monkeypatch):
    cid = store.add_card(
        conn,
        "Linger",
        "Stay longer than expected.",
        "src",
        idea_units=["stay longer than expected"],
    )
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )

    def grade(prompt):
        reply, model = fake(prompt)
        reply["note"] = "Correction: stay longer than expected"
        return reply, model

    monkeypatch.setattr(llm, "ask", grade)

    def drive(page):
        page.fill("#answer", "wrong")
        page.keyboard.press("Enter")
        page.wait_for_selector(".grade strong:text-is('Incorrect')")
        assert page.inner_text("#q").lower().count("stay longer than expected") == 1
        command(page, "Grading notes")
        assert "Correction: stay longer" in page.inner_text("#notesBody")
        page.keyboard.press("Escape")
        end_review(page)
        page.wait_for_selector("text=Session ended.")

    in_browser(monkeypatch, ["review"], (390, 844), drive)


def test_right_follow_up_still_shows_the_other_gap(one_review, fake, monkeypatch):
    fake.probe = "Which comes first?"

    def grade(prompt):
        reply, model = fake(prompt)
        if "idea_units" in reply:
            reply["idea_units"][1]["present"] = False
        return reply, model

    monkeypatch.setattr(llm, "ask", grade)

    def drive(page):
        page.fill("#answer", "close")
        page.keyboard.press("Enter")
        page.fill("#probeans", "right")
        page.keyboard.press("Enter")
        page.wait_for_selector(".grade strong:text-is('Almost')")
        assert "Missing: Y" in page.inner_text(".grade")
        assert fake.probe not in page.inner_text(".grade")
        assert page.inner_text("#q").count(fake.probe) == 1
        assert "right" in page.inner_text("#q")
        page.keyboard.press("Enter")
        page.wait_for_selector("text=Nothing more to do")

    in_browser(monkeypatch, ["review"], (390, 844), drive)


@pytest.mark.parametrize("button", ["next", "finish"])
def test_lost_timing_reply_never_changes_a_grade(one_review, conn, monkeypatch, button):
    def leave(page):
        if button == "finish":
            end_review(page)
        else:
            command(page, "Next card")

    def lose_reply(route):
        body = route.request.post_data_json
        assert body.get("grade") is None
        assert body["client"]["graded_at"] >= body["client"]["revealed_at"]
        route.fetch()
        route.abort()

    def drive(page):
        page.route("**/grade", lose_reply, times=1)
        page.fill("#answer", "right")
        page.keyboard.press("Enter")
        page.wait_for_selector(".grade strong:text-is('Correct')")
        page.keyboard.press("Alt+c")
        with page.expect_response("**/attempts/*"):
            leave(page)
        expect(page.locator("#" + button)).to_be_enabled()
        assert conn.execute("SELECT final FROM attempts").fetchone()[0] == Rating.Good
        page.keyboard.press("Alt+c")
        assert page.inner_text(".grade strong") == "Correct"
        leave(page)
        page.wait_for_selector("text=You can close this tab.")

    in_browser(
        monkeypatch,
        ["review"],
        (390, 844),
        drive,
        expected={"Failed to load resource: net::ERR_FAILED"},
    )
    assert conn.execute("SELECT final FROM attempts").fetchone()[0] == Rating.Good


def test_lost_next_replies_skip_no_card(conn, fake, monkeypatch):
    """Next again after a lost reply shows the card that was missed, and Back what was seen."""
    for n in range(4):  # only imported: each is shown before it is asked
        cid = store.add_card(conn, f"new {n}?", "A", "src", idea_units=["X"])
        at = store.now() - timedelta(days=60 - n)
        store.record_review(conn, cid, Rating.Good, "", at=at, origin="import")
    monkeypatch.setattr(session, "SHOWN_AGAIN", timedelta(0))  # as after a long stall
    sent = []

    def lose_every_other(route):
        sent.append(route.request.post_data_json["leaving"])
        if len(sent) % 2:
            route.fetch()
            route.abort()
        else:
            route.continue_()

    def drive(page):
        card = page.locator("#card")
        page.route("**/next", lose_every_other)
        page.reload()  # the first call's reply is lost too
        for n in range(4):
            expect(page.locator("#note.error")).to_be_visible()
            page.locator("#next").dispatch_event("click")
            expect(card).to_contain_text(f"new {n}?")
            if n == 1:  # looking back sends nothing, and Next returns to this card
                command(page, "Back")
                expect(card).to_contain_text("new 0?")
                command(page, "Next card")
                expect(card).to_contain_text("new 1?")
                assert len(sent) == 4
            if n < 3:
                command(page, "Next card")
        assert sent[:2] == [None, None] and sent[2::2] == sent[3::2]
        assert len(set(sent)) == 4
        end_review(page)
        page.wait_for_selector("text=Session ended.")

    in_browser(
        monkeypatch,
        ["review"],
        (390, 844),
        drive,
        expected={"Failed to load resource: net::ERR_FAILED"},
    )
    assert conn.execute("SELECT count(*) FROM steps").fetchone()[0] == 4


def test_lost_submission_recovers_saved_answer(one_review, monkeypatch):
    submitted = []

    def record(route):
        submitted.append(route.request.post_data_json)
        if len(submitted) == 1:
            # An earlier answer landed on this step and the reply was lost.
            route.fetch(post_data=submitted[0] | {"answer": "wrong"})
            route.abort()
        else:
            route.continue_()

    def drive(page):
        page.route("**/attempts", record)
        page.fill("#answer", "right")
        page.keyboard.press("Enter")
        page.wait_for_selector(".grade strong", timeout=5000)
        assert "wrong" in page.inner_text(".yours")
        assert page.inner_text(".grade strong") == "Incorrect"
        end_review(page)
        page.wait_for_selector("text=Session ended.")

    in_browser(
        monkeypatch,
        ["review"],
        (390, 844),
        drive,
        expected={
            "Failed to load resource: net::ERR_FAILED",
            "Failed to load resource: the server responded with a status of 409 (Conflict)",
        },
    )
    assert submitted == [submitted[0]] * 2


def test_slow_pending_polls_count_toward_the_pause(one_review, monkeypatch):
    def drive(page):
        page.fill("#answer", "right")
        page.evaluate("""() => {
            const request = window.fetch, timer = window.setTimeout;
            const times = [0, 150, 4000, 4000, 4000, 4000];
            let clock = Math.ceil(performance.now()), waiting = false;
            performance.now = () => clock;
            window.pauses = [];
            window.setTimeout = (fn, ms, ...args) => {
                if (!waiting) return timer(fn, ms, ...args);
                waiting = false;
                pauses.push(ms);
                return timer(fn, 0, ...args);
            };
            window.fetch = async (url, init) => {
                if (!times.length || !url.startsWith("/attempts/")) return request(url, init);
                clock += times.shift();
                waiting = true;
                if (!times.length) throw new Error("offline");
                return Response.json({attempt_id: Number(url.split("/").pop()),
                    grade_status: "pending", final: null, applied: times.length === 2,
                    needs_grade: times.length === 1});
            };
        }""")
        page.keyboard.press("Enter")
        page.wait_for_selector(".grade strong:text-is('Correct')")
        assert page.evaluate("pauses") == [400, 250, 0, 400, 400, 400]
        page.keyboard.press("Enter")
        page.wait_for_selector("text=Nothing more to do")

    in_browser(monkeypatch, ["review"], (390, 844), drive)


def test_unverified_grade_cannot_advance(one_review, conn, monkeypatch):
    replies = iter(
        [
            '{"grade_status":',
            "{}",
            '{"attempt_id":1,"grade_status":"done"}',
            '{"attempt_id":-1,"grade_status":"done","final":"again"}',
        ]
    )

    def drive(page):
        page.route(
            "**/attempts/*", lambda route: route.fulfill(body=next(replies)), times=4
        )
        page.fill("#answer", "right")
        page.keyboard.press("Enter")
        page.wait_for_selector(".grade strong", timeout=5000)
        assert page.inner_text(".grade strong") == "Correct"
        page.keyboard.press("Enter")
        page.wait_for_selector("text=Nothing more to do")

    in_browser(monkeypatch, ["review"], (390, 844), drive)
    assert conn.execute("SELECT final FROM attempts").fetchone()[0] == Rating.Good


def test_finish_stays_disabled_when_grade_arrives(one_review, monkeypatch):
    def drive(page):
        grade, end = [], []
        page.route("**/attempts/*", lambda route: grade.append(route))
        page.route("**/end", lambda route: end.append(route))
        page.fill("#answer", "right")
        with page.expect_request("**/attempts/*"):
            page.keyboard.press("Enter")
        with page.expect_request("**/end"):
            end_review(page)
        grade[0].continue_()
        page.wait_for_selector(".grade strong")
        assert page.is_disabled("#next")
        expect_end_locked(page)
        end[0].continue_()
        page.wait_for_selector("text=Session ended.")

    in_browser(monkeypatch, ["review"], (390, 844), drive)


def test_commands_return_to_the_active_draft_on_long_cards(one_review, monkeypatch):
    def drive(page):
        page.fill("#answer", "unfinished")
        page.add_style_tag(content="#q .prompt { min-height: 720px }")
        command(page, "I don't get this")
        reason = page.get_by_text("The question is unclear")
        expect(reason).to_be_in_viewport(timeout=500)
        reason.click()
        page.fill("#askq", "Why")
        page.click("#commands")
        page.click("#dismiss")
        expect(page.locator("#askq")).to_be_focused(timeout=500)
        page.keyboard.type("?")
        assert page.input_value("#answer") == "unfinished"
        assert page.input_value("#askq") == "Why?"
        end_review(page)

    in_browser(monkeypatch, ["review"], (320, 640), drive)


def test_offline_help_preserves_answer_retry(one_review, monkeypatch):
    def drive(page):
        command(page, "I don't get this")
        page.click("text=The question is unclear")
        page.wait_for_selector("#help .told >> text=Asked another way")
        page.route("**/attempts", lambda route: route.abort(), times=2)
        page.route("**/helped", lambda route: route.abort(), times=1)
        page.fill("#answer", "right")
        page.keyboard.press("Enter")
        page.wait_for_selector("#resend")
        page.click("text=This helped")
        page.wait_for_selector("#note:text('Failed to fetch')", timeout=3000)
        assert page.is_visible("#resend")
        page.focus("#resend")
        page.keyboard.press("Enter")
        page.wait_for_selector(".grade strong:text-is('Correct')")
        page.keyboard.press("Enter")
        page.wait_for_selector("text=Nothing more to do")

    in_browser(
        monkeypatch,
        ["review"],
        (390, 844),
        drive,
        expected={"Failed to load resource: net::ERR_FAILED"},
    )


@pytest.mark.parametrize(
    "reply,large_text", [(False, False), (True, False), (True, True)]
)
def test_optional_tutor_question(
    one_review, conn, fake, monkeypatch, reply, large_text
):
    question = "You push <A> then <B> onto a stack. Which comes off first?"

    def feedback(prompt):
        result, model = fake(prompt)
        if prompt.startswith("You grade one"):
            result["tutor_question"] = question
        return result, model

    monkeypatch.setattr(llm, "ask", feedback)

    def drive(page):
        if large_text:
            # The action row moves between the two presses of a double-click.
            page.evaluate("document.documentElement.style.fontSize = '18px'")
        page.fill("#answer", "The first item in comes off first.")
        page.keyboard.press("Enter")
        expect(page.get_by_text(question, exact=True)).to_be_visible()
        expect(page.locator("#primary")).to_contain_text("Next card")
        expect(page.locator("#askq")).to_have_count(0)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if reply:
            page.get_by_role("button", name="Reply to tutor").dblclick()
            expect(page.get_by_role("textbox", name="Your reply")).to_be_focused()
            expect(page.get_by_role("button", name="Next card")).to_be_visible()
            page.keyboard.type("B, since it went on last.")
            expect(page.locator("#primary")).to_contain_text("Send reply")
            page.keyboard.press("Enter")
            expect(page.locator("#help .told")).to_contain_text("Here is why.")
            expect(page.locator("#secondary")).to_have_text("Ask tutor")
            expect(page.locator("#primary")).to_contain_text("Next card")
        expect(page.locator(".grade strong")).to_have_text("Incorrect")
        page.keyboard.press("Enter")
        page.wait_for_selector("#answer:focus")
        expect(page.get_by_text(question, exact=True)).to_have_count(0)
        command(page, "Back")
        expect(page.locator(".grade strong")).to_have_text("Incorrect")
        expect(page.locator("#tutor, #askq, #tutorQuestion")).to_have_count(0)
        end_review(page)
        page.wait_for_selector("text=Session ended.")

    in_browser(monkeypatch, ["review"], (360, 800), drive)
    assert conn.execute("SELECT COUNT(*) FROM confusions").fetchone()[0] == int(reply)


def test_tutor_retry_keeps_question_and_grade(one_review, monkeypatch):
    def drive(page):
        page.fill("#answer", "right")
        page.keyboard.press("Enter")
        command(page, "Ask tutor")
        page.route("**/confusing", lambda route: route.abort(), times=1)
        page.keyboard.type("Why?")
        page.keyboard.press("Enter")
        page.wait_for_selector("#retry")
        expect(page.locator("#askq")).to_have_value("Why?")
        page.fill("#askq", "Why does that work?")
        with page.expect_request("**/confusing") as retry:
            page.click("#retry")
        assert retry.value.post_data_json["question"] == "Why does that work?"
        page.wait_for_selector("#help .told >> text=Here is why.")
        expect(page.locator("#askq")).to_have_value("")
        assert page.inner_text(".grade strong") == "Correct"
        page.keyboard.press("Escape")
        page.keyboard.press("Enter")
        page.wait_for_selector("text=Nothing more to do")

    in_browser(
        monkeypatch,
        ["review"],
        (390, 844),
        drive,
        expected={"Failed to load resource: net::ERR_FAILED"},
    )


def test_help_excludes_a_second_submission(one_review, monkeypatch):
    def drive(page):
        pending, answers = [], []
        page.route("**/confusing", lambda route: pending.append(route))
        page.route("**/attempts", lambda route: answers.append(route))
        page.fill("#answer", "right")
        command(page, "I don't get this")
        with page.expect_request("**/confusing"):
            page.click("text=I don't know the answer")
        page.keyboard.press("Enter")
        assert page.is_disabled("#submit")
        expect_end_locked(page)
        pending[0].continue_()
        page.wait_for_selector(".grade strong:text-is('Incorrect')")
        assert not answers
        page.unroute("**/attempts")
        page.keyboard.press("Alt+c")
        assert page.inner_text(".grade strong") == "Incorrect"
        page.keyboard.press("Enter")
        page.wait_for_selector("#answer:focus")
        page.keyboard.type("right")
        page.keyboard.press("Enter")
        page.wait_for_selector(".grade strong:text-is('Correct')")
        page.keyboard.press("Enter")
        page.wait_for_selector("text=Nothing more to do")

    in_browser(monkeypatch, ["review"], (390, 844), drive)


def test_review_microphone(conn, fake, monkeypatch):
    """A synthetic tone through MediaRecorder, WAV conversion and the real session endpoint."""
    for prompt in ("First?", "Second?", "Third?", "Fourth?", "Fifth?"):
        cid = store.add_card(conn, prompt, "A", "src", idea_units=["idea"])
        store.record_review(
            conn,
            cid,
            Rating.Good,
            "",
            at=store.now() - timedelta(days=10),
            origin="lesson",
        )

    def heard(samples, prompt):
        assert len(samples) >= 3200
        return [
            {
                "text": "right",
                "start": 0,
                "end": 0.25,
                "compression_ratio": 1,
                "no_speech_prob": 0,
                "avg_logprob": 0,
            }
        ]

    monkeypatch.setattr(speech, "whisper", heard)

    def drive(page):
        page.set_default_timeout(5000)
        page.wait_for_selector("#answer:focus")
        page.evaluate("""() => {
            navigator.mediaDevices.getUserMedia = async () => {
                const audio = new AudioContext(), tone = audio.createOscillator();
                const dest = audio.createMediaStreamDestination();
                tone.connect(dest); tone.start();
                window.track = dest.stream.getAudioTracks()[0];
                return dest.stream;
            };
        }""")
        pending = []
        for edit in (False, True):
            page.wait_for_selector("#answer:focus")
            if edit:
                page.keyboard.press("Alt+m")
            else:
                page.add_style_tag(content="#q .prompt { min-height: 900px }")
                command(page, "Dictate")
            page.wait_for_selector("#mic[aria-pressed=true]", state="attached")
            expect(page.locator("#micNote")).to_be_in_viewport()
            page.wait_for_timeout(550)  # record longer than the 200 ms silence gate
            page.keyboard.press("Alt+m")
            expect(page.locator("#answer")).to_have_value("right")
            assert page.evaluate("track.readyState") == "ended"
            if edit:
                page.keyboard.type(" idea")
            page.keyboard.press("Enter")
            page.wait_for_selector(".grade strong:text-is('Correct')")
            if not edit:
                command(page, "Ask tutor")
                page.keyboard.press("Alt+m")
                page.wait_for_selector("#mic[aria-pressed=true]", state="attached")
                page.wait_for_timeout(550)
                page.route(
                    "**/transcribe", lambda route: pending.append(route), times=1
                )
                with page.expect_request("**/transcribe") as request:
                    page.keyboard.press("Alt+m")
                assert "/steps/" not in request.value.url
                page.keyboard.press("Control+k")
                expect(page.get_by_role("option", selected=True)).to_contain_text(
                    "Cancel dictation"
                )
                pending[0].continue_()
                expect(page.locator("#askq")).to_have_value("right")
                assert page.get_by_role("option", selected=True).count() == 0
                page.keyboard.press("Enter")
                expect(page.get_by_role("combobox")).to_be_focused()
                page.keyboard.press("Escape")
                assert page.evaluate("track.readyState") == "ended"
                page.keyboard.press("Enter")
                page.wait_for_selector("#help .told >> text=Here is why.")
                page.wait_for_selector("#askq:focus")
                page.keyboard.press("Alt+m")
                page.wait_for_selector("#mic[aria-pressed=true]", state="attached")
                page.keyboard.press("Escape")
                page.keyboard.type("Could you give an example?")
                page.keyboard.press("Enter")
                expect(page.locator("#help .told")).to_have_count(2)
                page.keyboard.press("Escape")
                page.wait_for_selector("#card:focus")
            page.keyboard.press("Enter")
        for action in ("cancel", "fail", "empty"):
            page.wait_for_selector("#answer:focus")
            page.keyboard.press("Alt+m")
            page.wait_for_selector("#mic[aria-pressed=true]", state="attached")
            if action == "cancel":
                page.keyboard.press("Escape")
            else:
                page.wait_for_timeout(550)
                reply = {"text": ""} if action == "empty" else {"error": "Failed"}
                page.route(
                    "**/transcribe",
                    lambda route, *, body=reply: route.fulfill(json=body),
                    times=1,
                )
                page.keyboard.press("Alt+m")
                page.wait_for_selector("#answer:not([readonly])")
                assert (
                    "Didn't hear" if action == "empty" else "Couldn't transcribe"
                ) in page.inner_text("#micNote")
            page.keyboard.type("right")
            page.keyboard.press("Enter")
            page.wait_for_selector(".grade strong:text-is('Correct')")
            page.keyboard.press("Enter")
        page.wait_for_selector("text=Nothing more to do")

    in_browser(monkeypatch, ["review"], (390, 844), drive)
    one, two, *interrupted = conn.execute(
        "SELECT answer,client FROM attempts ORDER BY id"
    ).fetchall()
    assert (one["answer"], two["answer"]) == ("right", "right idea")
    first, second = [json.loads(a["client"])[0] for a in (one, two)]
    assert first["input_mode"] == second["input_mode"] == "voice"
    assert (
        first["rendered_at"]
        <= first["first_input_at"]
        < first["recall_end_at"]
        < first["submitted_at"]
    )
    assert "first_input_at" not in second
    assert len(interrupted) == 3
    assert [
        row[0] for row in conn.execute("SELECT asked FROM confusions ORDER BY id")
    ] == ["right", "Could you give an example?"]
    for row in interrupted:
        client = json.loads(row["client"])[0]
        assert client["input_mode"] == "typed" and "first_input_at" not in client


def test_cancel_microphone_and_continue_after_failure(conn, fake, monkeypatch):
    cid = store.add_card(conn, "Question?", "A", "src", idea_units=["idea"])
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )

    def failed(prompt):
        raise RuntimeError("upstream failure")

    monkeypatch.setattr(llm, "ask", failed)

    def drive(page):
        page.set_default_timeout(5000)
        page.wait_for_selector("#answer:focus")
        page.evaluate("""() => navigator.mediaDevices.getUserMedia = () =>
            new Promise(resolve => {window.grant = resolve})""")
        page.keyboard.press("Alt+m")
        page.keyboard.press("Escape")
        page.evaluate(
            """() => grant({getTracks: () => [{stop: () => window.stopped = true}]})"""
        )
        assert page.evaluate("window.stopped") is True
        page.evaluate(
            "() => navigator.mediaDevices.getUserMedia = () => Promise.reject(new Error())"
        )
        page.keyboard.press("Alt+m")
        page.wait_for_selector("text=Microphone unavailable")
        page.keyboard.type("no idea")
        page.keyboard.press("Enter")
        page.wait_for_selector("text=Couldn't check this answer")
        assert page.locator("#correct, #tutor").count() == 0
        assert page.locator("#next").is_enabled()
        page.keyboard.press("Enter")
        page.wait_for_selector("#answer:focus")
        assert open_card(conn)["retry"]
        page.keyboard.press("Alt+b")
        page.keyboard.press("Alt+c")
        assert page.inner_text(".grade strong") == "Couldn't check this answer"
        page.keyboard.press("Enter")
        page.wait_for_selector("#answer:focus")
        for _ in range(10):
            if page.locator("#commands:focus").count():
                break
            page.keyboard.press("Tab")
        assert page.locator("#commands:focus").count()
        page.keyboard.press("Enter")
        page.keyboard.type("end")
        page.keyboard.press("Enter")
        expect(page.get_by_role("button", name="Cancel")).to_be_focused()
        page.keyboard.press("Tab")
        expect(page.locator("#finish")).to_be_focused()
        page.keyboard.press("Enter")
        page.wait_for_selector("text=Session ended.")

    in_browser(monkeypatch, ["review"], (390, 844), drive)
    assert tuple(conn.execute("SELECT proposed,final FROM attempts").fetchone()) == (
        None,
        Rating.Again,
    )


def test_a_whole_review_runs_in_the_browser(conn, fake, monkeypatch):
    t0 = store.now() - timedelta(days=3)
    for prompt in (
        "Why does a patched module attribute reach every caller?",
        "What does a def statement bind?",
    ):
        cid = store.add_card(
            conn, prompt, f"Answer to: {prompt}", "src", idea_units=["u"]
        )
        store.record_review(conn, cid, Rating.Good, "", at=t0, origin="lesson")
    first, second = [r[0] for r in conn.execute("SELECT id FROM cards ORDER BY id")]
    asked = []

    def on_card(page, card, state):
        if state != "free":
            return False
        asked.append(card["id"])
        if len(asked) > 2:  # retries: answered right
            return False
        if len(asked) == 1:  # asking the tutor does not change the grade
            page.fill("#answer", "the right answer: callers look it up on the module")
            command(page, "Check answer")
            page.wait_for_selector(".grade strong:text-is('Correct')")
            command(page, "Ask tutor")
            page.fill("#askq", "Could you give an example?")
            command(page, "Send question")
            page.wait_for_selector("#help .told >> text=Here is why.")
            assert page.inner_text(".grade strong") == "Correct"
            assert page.locator("#correct, [data-grade]").count() == 0
        else:  # "I don't know" is a miss, asked again later in the session
            command(page, "I don't get this")
            page.click("text=I don't know the answer")
            page.wait_for_selector(".grade strong:text-is('Incorrect')")
        command(page, "Next card")
        return True

    url = in_browser(
        monkeypatch,
        ["review"],
        (390, 844),
        lambda page: step_through(page, conn, on_card),
    )
    assert "/review/page?session=" in url and stopped(url)
    logs = {
        r["card_id"]: (r["proposed_rating"], r["rating"])
        for r in conn.execute("SELECT * FROM review_logs WHERE origin = 'review'")
    }
    assert logs == {
        first: (Rating.Good, Rating.Good),
        second: (Rating.Again, Rating.Again),
    }
    assert (
        conn.execute(
            "SELECT count(*) FROM steps WHERE retry = 1 AND card_id = ?"
            " AND done_at IS NOT NULL",
            (second,),
        ).fetchone()[0]
        == 1
    )


def test_missed_follow_up_shows_the_missing_idea_and_the_reference(
    conn, fake, monkeypatch
):
    fake.probe = "How long would you stay?"
    unit = "stay longer than expected"
    reference = f"To {unit}."
    cid = store.add_card(conn, "Linger (verb)", reference, "src", idea_units=[unit])
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )

    def drive(page):
        page.fill("#answer", "close: wait")
        page.keyboard.press("Enter")
        page.fill("#probeans", "a minute")
        page.keyboard.press("Enter")
        page.wait_for_selector(".grade strong:text-is('Almost')")
        assert page.inner_text(".grade > p").strip() == f"Almost Missing: {unit}"
        assert (
            page.inner_text("#q").count(unit) == 2
        )  # the result line and the reference
        assert reference in page.inner_text("#q")
        text = page.inner_text("#q")
        assert text.count(fake.probe) == 1
        assert text.index("close: wait") < text.index(fake.probe)
        assert text.index(fake.probe) < text.index("a minute") < text.index(reference)
        assert "Right idea" not in page.inner_text("#q")
        page.keyboard.press("Control+k")
        page.keyboard.type("notes")
        page.keyboard.press("Enter")
        expect(page.locator("#notesBody .said")).to_be_visible()
        assert fake.probe in page.inner_text("#notesBody")
        assert "a minute" in page.inner_text("#notesBody")
        assert "Right idea" in page.inner_text("#notesBody")
        assert page.inner_text(".units .miss") == unit
        page.keyboard.press("Space")
        expect(page.locator("#gradeNotes")).not_to_be_visible()
        page.keyboard.press("Alt+c")
        assert page.inner_text(".grade strong") == "Almost"
        command(page, "Ask tutor")
        page.wait_for_selector("#askq:focus")
        page.keyboard.press("Escape")
        page.keyboard.press("Enter")
        page.wait_for_selector("text=Nothing more to do")

    in_browser(monkeypatch, ["review"], (390, 844), drive)
    assert conn.execute("SELECT final FROM attempts").fetchone()[0] == Rating.Hard


def test_a_close_answer_gets_one_follow_up_in_the_browser(conn, fake, monkeypatch):
    """#61: a close answer that seems to imply a missing idea asks one follow-up before
    its grade shows. Answered right, the idea counts (Good); answered wrong, it stays
    missing (Hard), even when the follow-up's reply is lost and the page reads the
    attempt back."""
    t0 = store.now() - timedelta(days=3)
    for prompt in (
        "Why does a type -> item ID -> setting folder tree fight you?",
        "Why does a patched module attribute reach every caller?",
    ):
        cid = store.add_card(
            conn,
            prompt,
            f"Answer to: {prompt}",
            "src",
            idea_units=["the tree fixes one grouping order", "regrouping"],
        )
        store.record_review(conn, cid, Rating.Good, "", at=t0, origin="lesson")
    first, second = [r[0] for r in conn.execute("SELECT id FROM cards ORDER BY id")]
    # Named in the first card's answer: its tooltip waits for the reference, follow-up included.
    store.save_term(conn, term="Folder tree", definition="Directories nested by key.")
    seen = []
    reply = f"right: easy, it already groups by type {HOSTILE}"

    def lose_the_reply(
        route,
    ):  # the server gets the request; the page never gets its answer
        route.fetch()
        route.abort()

    def on_card(page, card, state):
        if state != "free":
            return False
        seen.append(card["id"])
        if len(seen) == 2:
            page.keyboard.press("Alt+b")
            assert page.inner_text("#q").count(fake.probe) == 1
            assert reply in page.inner_text("#q")
            page.keyboard.press("Enter")
        page.fill("#answer", "close: walk each directory and regroup it")
        command(page, "Check answer")
        page.wait_for_selector("text=One quick follow-up first")
        assert page.locator("#q").inner_text().count(fake.probe) == 1
        assert (
            page.locator("#correct, #tutor").count() == 0
            and page.locator("#next").is_disabled()
        )
        # The reference states the idea asked about: it waits until the follow-up is answered.
        assert (
            page.locator("#q .after").count() == 0
            and "Answer to:" not in page.content()
        )
        if len(seen) == 1:
            assert page.locator("#q .term").count() == 0
            page.fill("#probeans", reply)
            page.keyboard.press("Enter")
            page.wait_for_selector(".grade strong:text-is('Correct')")
            assert page.inner_text("#q").count(fake.probe) == 1
            assert reply in page.inner_text("#q")
            assert page.locator("#q img").count() == 0
            command(page, "Grading notes")
            assert page.locator("#q .term").first.inner_text() == "folder tree"
            assert page.locator(".units li.miss").count() == 0
        else:
            page.route("**/probe", lose_the_reply)
            page.fill("#probeans", "hard")
            command(page, "Answer follow-up")
            page.wait_for_selector(".grade strong:text-is('Almost')")
            assert page.inner_text("#q").count(fake.probe) == 1
            assert page.inner_text("#q").splitlines().count("hard") == 1
            command(page, "Grading notes")
            assert (
                page.locator(".units li.miss").inner_text()
                == "the tree fixes one grouping order"
            )
            assert page.locator("#note").inner_text() == ""  # it landed: no error shown
        assert "Follow-up:" in page.locator("#notesBody .said").inner_text()
        page.keyboard.press("Escape")
        assert page.locator("#probeans").count() == 0  # one follow-up per card
        command(page, "Next card")
        return True

    in_browser(
        monkeypatch,
        ["review"],
        (390, 844),
        lambda page: step_through(page, conn, on_card),
        expected={"Failed to load resource: net::ERR_FAILED"},
    )
    assert seen == [first, second]
    logs = {
        r["card_id"]: r["rating"]
        for r in conn.execute("SELECT * FROM review_logs WHERE origin = 'review'")
    }
    assert logs == {first: Rating.Good, second: Rating.Hard}
    assert [
        r[0] for r in conn.execute("SELECT probe_result FROM attempts ORDER BY id")
    ] == ["right", "wrong"]


def test_a_flash_card_tooltips_shared_terms_but_not_its_answer(conn, fake, monkeypatch):
    cid = store.add_card(
        conn,
        "Why does a closure see the loop's last value, by Conway's law?",
        "It looks the variable up when called",
        "src",
        idea_units=["u"],
    )
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=3), origin="lesson"
    )
    # Shares most of the answer's longer words: it would give the answer away.
    late = store.save_term(
        conn, term="Late binding", definition="Looks a variable up once called."
    )
    store.save_term(
        conn,
        term="Closure",
        definition="A function bundled with what it captured;"
        f" see late binding, and [[g{late}|this]].",
    )
    store.save_term(conn, term="Loop", definition="Code that repeats.")
    store.save_term(
        conn,
        term="Conway's law",
        definition="Systems mirror the teams that build them.",
    )
    seen = []

    def on_card(page, card, state):
        if state != "free" or seen:
            return False

        def look():  # the question's terms, and the terms inside closure's tip
            page.mouse.move(0, 0)
            page.hover("#q .term >> text=closure")
            seen.append(
                (
                    page.locator("#q .term").all_inner_texts(),
                    page.locator(".tip").inner_text(),
                    page.locator(".tip .term").all_inner_texts(),
                )
            )

        look()
        page.fill("#answer", "the right answer: it looks it up late")
        command(page, "Check answer")
        page.wait_for_selector(".after .answer")
        look()
        command(page, "Next card")
        return True

    in_browser(
        monkeypatch,
        ["review"],
        (390, 844),
        lambda page: step_through(page, conn, on_card),
    )
    (q, tip, in_tip), (_, _, in_tip_after) = seen
    assert q == ["closure", "loop", "Conway's law"]
    # The answer's term stays plain until it shows, named or linked.
    assert "late binding" in tip and in_tip == []
    assert in_tip_after == ["late binding", "this"]


def test_a_term_edited_mid_review_never_shows_its_old_spoiling_definition(
    conn, fake, monkeypatch
):
    """The page loaded the term's old definition, which gives both answers away; it is
    edited while the first card is open, so the server no longer hides it on the second."""
    for prompt, answer in [
        ("What does a mutex guard?", "Shared state"),
        ("What does a mutex do while held?", "Blocks other threads"),
    ]:
        cid = store.add_card(conn, prompt, answer, "src", idea_units=["u"])
        store.record_review(
            conn,
            cid,
            Rating.Good,
            "",
            at=store.now() - timedelta(days=3),
            origin="lesson",
        )
    mutex = store.save_term(
        conn,
        term="Mutex",
        definition="A lock that guards shared state:"
        " while held it blocks other threads.",
    )
    seen = []

    def on_card(page, card, state):
        if state != "free" or len(seen) == 2:
            return False
        if not seen:
            store.save_term(
                conn, mutex, definition="A lock one thread holds at a time."
            )
            seen.append(None)
            return False
        page.mouse.move(0, 0)
        page.hover("#q .term >> text=mutex")
        seen.append((card["answer"], page.locator(".tip").inner_text()))
        return False

    in_browser(
        monkeypatch,
        ["review"],
        (390, 844),
        lambda page: step_through(page, conn, on_card),
    )
    answer, tip = seen[1]
    assert answer.lower() not in tip.lower() and "one thread holds at a time" in tip


def test_a_term_ending_in_a_period_at_the_answers_end_stays_plain(
    conn, fake, monkeypatch
):
    cid = store.add_card(
        conn,
        "Is the Fed the central bank of Canada or of the U.S.?",
        "The U.S.",
        "src",
        idea_units=["u"],
    )
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=3), origin="lesson"
    )
    store.save_term(
        conn,
        term="U.S.",
        definition="United States of America, whose central bank is the Fed.",
    )
    store.save_term(conn, term="Fed", definition="A central bank.")
    seen = []

    def on_card(page, card, state):
        if state != "free" or seen:
            return False
        seen.append(page.locator("#q .term").all_inner_texts())
        page.fill("#answer", "the U.S.")
        command(page, "Check answer")
        page.wait_for_selector(".after .answer")
        seen.append(page.locator("#q .term").all_inner_texts())
        command(page, "Next card")
        return True

    in_browser(
        monkeypatch,
        ["review"],
        (390, 844),
        lambda page: step_through(page, conn, on_card),
    )
    # Plain text until the answer shows; then the page tooltips it like any term.
    assert seen == [["Fed"], ["Fed", "U.S."]]
