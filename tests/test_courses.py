"""The course page and GET /course, over files as the results store writes them."""

import json
import threading
import urllib.request

import pytest
from playwright.sync_api import expect, sync_playwright

from learn import api, courses

LIST = [
    {
        "id": slug,
        "title": title,
        "ready": ready,
        "url": f"https://courses.test/{slug}/",
        "slug": slug,
        "lessons": ["One", "Two", "Three"],
    }
    for slug, title, ready in (
        ("charts", "Chart design", True),
        ("sigma", "Six Sigma", False),
        ("maps", "City maps", True),
    )
]


@pytest.fixture
def base(conn, monkeypatch):
    monkeypatch.setattr(courses, "COURSES", LIST)
    server = api.make_server(port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


def save(slug, done=(), finished=None, days=()):
    progress = {
        "lesson": 1,
        "step": 4,
        "lessonsDone": list(done),
        "finishedAt": finished,
        "days": list(days),
    }
    write(
        slug,
        json.dumps(
            {
                "values": {"course-progress": progress},
                "versions": {"course-progress": 3},
            }
        ),
    )


def write(slug, text):
    courses.results_dir().mkdir(exist_ok=True)
    (courses.results_dir() / f"{slug}.json").write_text(text)


def course(base):
    with urllib.request.urlopen(base + "/course") as r:
        return json.load(r)["course"]


def test_no_progress_shows_the_first_course(base):
    assert course(base) == {
        "title": "Chart design",
        "lessons_done": 0,
        "lessons_total": 3,
        "path": "/course/page",
    }


def test_partway_counts_finished_lessons(base):
    save("charts", done=[1, 2, 2])
    assert course(base)["lessons_done"] == 2


def test_finishing_moves_to_the_next_ready_course_and_then_to_none(base):
    save("charts", done=[1, 2, 3], finished="2026-12-31T18:00:00.000Z")
    assert course(base)["title"] == "City maps"
    save("maps", done=[1, 2, 3], finished="2027-01-05T18:00:00.000Z")
    assert course(base) is None


@pytest.mark.parametrize(
    "text",
    [
        "",
        '{"values": {"course-pro',
        "[]",
        '{"values": {}, "versions": {}}',
        '{"values": {"course-progress": {"lessonsDone": 7, "finishedAt": "soon"}}}',
    ],
)
def test_an_unreadable_file_means_not_started(base, text):
    write("charts", text)
    out = course(base)
    assert (out["title"], out["lessons_done"]) == ("Chart design", 0)


def test_the_checked_in_list():
    ids = [c["id"] for c in courses.COURSES]
    slugs = [c["slug"] for c in courses.COURSES if c["slug"]]
    assert len(set(ids)) == len(ids) and len(set(slugs)) == len(slugs)
    assert [c["title"] for c in courses.COURSES if c["ready"]] == ["Chart design"]
    for c in courses.COURSES:
        if c["ready"]:
            assert c["url"].startswith("https://") and c["slug"] and c["lessons"]


@pytest.fixture
def page():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 320, "height": 740})
        page.route(
            "https://courses.test/**",
            lambda r: r.fulfill(body="<p>The course</p>", content_type="text/html"),
        )
        yield page
        browser.close()


def test_page_continues_the_course_and_counts_again_on_return(base, page):
    save("charts", done=[1])
    page.goto(base + "/course/page")
    expect(page.get_by_role("heading", name="Chart design")).to_be_visible()
    expect(page.get_by_text("1 of 3 lessons finished")).to_be_visible()
    expect(page.get_by_text("Finished", exact=True)).to_be_hidden()
    for waiting in ("Six Sigma", "City maps"):
        expect(page.get_by_text(waiting)).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.get_by_role("link", name="Continue").click()
    expect(page.get_by_text("The course")).to_be_visible()
    assert page.url == "https://courses.test/charts/"
    save("charts", done=[1, 2])
    page.go_back()
    expect(page.get_by_text("2 of 3 lessons finished")).to_be_visible()


def test_page_lists_finished_courses_below(base, page):
    save("charts", done=[1, 2, 3], finished="2026-12-31T18:00:00.000Z")
    page.goto(base + "/course/page")
    expect(page.get_by_role("heading", name="City maps")).to_be_visible()
    expect(page.get_by_role("listitem")).to_have_text(["Chart design"])
    save("maps", done=[1, 2, 3], finished="2027-01-05T18:00:00.000Z")
    page.reload()
    expect(page.get_by_role("heading", name="No course right now")).to_be_visible()
    expect(page.get_by_role("link")).to_have_count(0)
    expect(page.get_by_role("listitem")).to_have_text(["Chart design", "City maps"])
