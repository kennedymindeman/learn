"""Short courses taken one at a time. courses.json lists them in order; each course's own page
saves its progress to the results store (dotfiles bin/results-api), which this only reads."""

import json
import os
from datetime import date, datetime, timedelta
from importlib import resources
from pathlib import Path

COURSES = json.loads(
    resources.files("learn").joinpath("courses.json").read_text(encoding="utf-8")
)
PAGE = "/course/page"
DAYS_OFF = 2  # missed days a week the streak survives


def results_dir() -> Path:
    return Path(
        os.environ.get("LEARN_RESULTS_DIR", "~/.local/state/results")
    ).expanduser()


def _progress(course) -> dict:
    """A missing or unreadable file means the course hasn't been started."""
    try:
        file = results_dir() / f"{course['slug']}.json"
        saved = json.loads(file.read_text(encoding="utf-8"))["values"][
            "course-progress"
        ]
        lessons = range(1, len(course["lessons"]) + 1)
        return {
            "lessons_done": len(set(saved["lessonsDone"]) & set(lessons)),
            "finished": saved["finishedAt"] is not None
            and bool(datetime.fromisoformat(saved["finishedAt"])),
            "days": {date.fromisoformat(d) for d in saved["days"]},
        }
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        return {"lessons_done": 0, "finished": False, "days": set()}


def streak(days: set[date], today: date) -> int:
    """How many days had a course step done, since the last week (from Monday) with more than
    DAYS_OFF missed days. Today is not over, so it can't be missed yet."""
    run = missed = 0
    day = min(days, default=today)
    while day <= today:
        if day.weekday() == 0:
            missed = 0
        if day in days:
            run += 1
        elif run and day < today:
            missed += 1
            if missed > DAYS_OFF:
                run = missed = 0
        day += timedelta(days=1)
    return run


def overview(today: date) -> dict:
    """The course page's data: the first ready course not finished yet, or None, the titles
    of the finished ones and the streak. A course that isn't ready is skipped."""
    ready = [(c, _progress(c)) for c in COURSES if c["ready"]]
    active = next(
        (
            {
                "title": c["title"],
                "lessons_done": p["lessons_done"],
                "lessons_total": len(c["lessons"]),
                "url": c["url"],
            }
            for c, p in ready
            if not p["finished"]
        ),
        None,
    )
    return {
        "active": active,
        "finished": [c["title"] for c, p in ready if p["finished"]],
        "streak": streak(set().union(*(p["days"] for _, p in ready)), today),
    }


def button(today: date) -> dict:
    """GET /course, for the Now page's button: {"course": {title, lessons_done,
    lessons_total, path}}, or {"course": null} with none active. `path` is the course page's
    on this server."""
    if active := overview(today)["active"]:
        del active["url"]
        active["path"] = PAGE
    return {"course": active}
