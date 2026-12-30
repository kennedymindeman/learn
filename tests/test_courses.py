"""The course page and GET /course, over files as the results store writes them."""

import json
import threading
import urllib.request
from datetime import date, timedelta

import pytest
from playwright.sync_api import expect, sync_playwright

from learn import api, courses, store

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
        '{"values": {"other": ' + "[" * 100_000 + "]" * 100_000 + "}}",
        '{"values": {"course-progress": ' + '{"a": ' * 100_000 + "1" + "}" * 100_002,
    ],
    ids=["empty", "cut off", "a list", "no progress", "wrong types", "deep", "deeper"],
)
def test_an_unreadable_file_means_not_started(base, text):
    write("charts", text)
    out = course(base)
    assert (out["title"], out["lessons_done"]) == ("Chart design", 0)


MONDAY = date(2027, 1, 4)


def streak(marks):
    """The streak on the day after `marks`, one character a day from a Monday: x is done."""
    done = {MONDAY + timedelta(days=n) for n, c in enumerate(marks) if c == "x"}
    return courses.streak(done, MONDAY + timedelta(days=len(marks)))


@pytest.mark.parametrize(
    "marks, days",
    [
        ("", 0),
        ("xxx", 3),
        ("xx.x", 3),  # one missed day
        ("x..x", 2),  # two in a row
        ("x.x.x", 3),  # two apart
        ("x...", 0),  # a third in one week
        ("x...x", 1),  # and it starts over
        ("x...x.x", 2),  # with a fresh allowance
        ("x.xx.xx" * 3, 15),  # two off every week, for three weeks
        ("...x..", 1),  # days before the first don't count
    ],
)
def test_streak_survives_one_or_two_missed_days_a_week(marks, days):
    assert streak(marks) == days


def test_a_missed_today_is_not_over_yet():
    done = {MONDAY}
    assert courses.streak(done, MONDAY + timedelta(days=3)) == 1  # two missed so far
    assert courses.streak(done, MONDAY + timedelta(days=4)) == 0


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
    expect(page.get_by_text("streak")).to_be_hidden()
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


def test_page_counts_the_streak_across_courses(base, page, conn):
    today = store.today(conn)
    # Two missed days at most since the first, whichever weekday the test runs on.
    first, second = ((today - timedelta(days=n)).isoformat() for n in (3, 1))
    save("charts", [1, 2, 3], "2026-12-31T18:00:00.000Z", days=[first, second])
    save("maps", days=[second, today.isoformat()])
    page.goto(base + "/course/page")
    expect(page.get_by_text("3-day streak.")).to_be_visible()
