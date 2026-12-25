import json
import re
import subprocess
import threading
import time
import tomllib
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fsrs import Rating

from learn import api, grading, lessons, llm, session, speech, store, streak


@pytest.fixture
def call(conn, fake):
    server = api.make_server(port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"

    def call(method, path, body=None, headers=None):
        data = (
            None
            if body is None
            else body
            if isinstance(body, bytes)
            else json.dumps(body).encode()
        )
        headers = ({"Content-Type": "application/json"} if method == "POST" else {}) | (
            headers or {}
        )
        req = urllib.request.Request(
            base + path, method=method, headers=headers, data=data
        )
        try:
            with urllib.request.urlopen(req) as r:
                out = r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            out = e.code, json.loads(e.read())
        no_counts(out[1])
        return out

    call.port = server.server_port
    yield call
    server.shutdown()
    server.server_close()


def no_counts(out):
    """No response may carry a number of cards due, remaining, done or reviewed."""
    keys = re.findall(r'"([a-z_]+)": \d', json.dumps(out))
    assert not [
        k
        for k in keys
        if not k.endswith("_id")
        and re.search(
            "count|due|remaining|overdue|card|done|total|progress|reviewed|reviews", k
        )
    ], keys


def test_no_counts_catches_a_review_count():
    with pytest.raises(AssertionError):
        no_counts({"reviewed_today": 1})
    with pytest.raises(AssertionError):
        no_counts({"reviews": 0})
    no_counts({"reviewed_today": True})


def graded(call, aid):
    """Poll until the background grade arrives."""
    for _ in range(100):
        status, fb = call("GET", f"/attempts/{aid}")
        if fb["grade_status"] != "pending":
            return fb
        time.sleep(0.02)
    raise AssertionError("grade never arrived")


def wait_ready(call, lesson_id):
    for _ in range(200):
        status, out = call("GET", f"/lessons/{lesson_id}")
        if out["status"] != "generating":
            return out
        time.sleep(0.02)
    raise AssertionError("lesson never finished generating")


def test_lesson_flow_over_http(call, conn):
    status, out = call("POST", "/lessons", {"target": "monkey patching"})
    assert status == 202 and out["status"] == "generating"
    assert wait_ready(call, out["lesson_id"]) == {
        "lesson_id": out["lesson_id"],
        "status": "ready",
        "error": None,
        "leftover_pieces": [],
        "follow_up": None,
        "opens": "now",
    }
    assert call("GET", "/progress")[1]["lesson_minutes"] > 0
    status, out = call("POST", "/sessions")
    sid = out["session_id"]
    aids = []
    while True:
        status, step = call("POST", f"/sessions/{sid}/next")
        if step.get("done"):
            break
        if step["kind"] != "question":
            assert step["body"]
            continue
        assert "answer" not in step
        card = store.get_card(conn, step["card_id"])
        answer = card["answer"] if card["kind"] != "free" else "the right idea"
        status, out = call(
            "POST",
            f"/sessions/{sid}/attempts",
            {
                "step_id": step["step_id"],
                "answer": answer,
                "client": {
                    "rendered_at": 1.0,
                    "submitted_at": 5.0,
                    "device": "iPhone14,7",
                },
            },
        )
        assert status == 201 and out["reference"] == card["answer"]
        assert graded(call, out["attempt_id"])["final"] in ("good", "hard")
        aids.append(out["attempt_id"])
    assert all(call("GET", f"/attempts/{a}")[1]["graduated"] for a in aids)
    assert (
        conn.execute("SELECT count(*) FROM cards WHERE fsrs_card IS NULL").fetchone()[0]
        == 0
    )
    assert step == {"done": True, "review_minutes": 0, "lesson_minutes": 0}


def test_a_lesson_continues_with_the_pieces_it_left_over(call, conn, fake):
    from conftest import follow_up_json, oversized_lesson_json

    fake.lesson = oversized_lesson_json()
    first = call("POST", "/lessons", {"target": "everything about Python"})[1][
        "lesson_id"
    ]
    assert wait_ready(call, first)["leftover_pieces"] == ["piece 6", "piece 7"]
    fake.lesson = follow_up_json(["piece 6", "piece 7"])
    status, out = call("POST", "/lessons", {"continue_from": first})
    assert status == 202
    assert wait_ready(call, out["lesson_id"]) | {"lesson_id": 0} == {
        "lesson_id": 0,
        "status": "ready",
        "error": None,
        "leftover_pieces": [],
        "follow_up": None,
        "opens": "later",
    }  # the first lesson, unserved, comes first
    assert call("POST", "/lessons", {"continue_from": 999})[0] == 404
    assert call("POST", "/lessons", {"continue_from": "1"})[0] == 400
    assert (
        call("POST", "/lessons", {"continue_from": out["lesson_id"]})[0] == 400
    )  # none left


def test_a_piece_that_fails_its_checks_is_left_over(call, conn, fake):
    from conftest import lesson_json

    bad = lambda: dict(
        lesson_json()["items"][2],
        computed=[{"where": 0, "result": "nowhere", "question": "q?"}],
    )
    fake.lesson = lesson_json()
    fake.lesson["items"][2] = bad()
    fake.replacements = [[bad()] for _ in range(lessons.REPLACE_TRIES)]
    first = call("POST", "/lessons", {"target": "monkey patching"})[1]["lesson_id"]
    assert wait_ready(call, first)["leftover_pieces"] == ["wrapping the saved original"]


def test_blank_answer_and_double_answer_rejected(call, conn):
    cid = store.add_card(conn, "Q", "A", "s", idea_units=["u"])
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )
    sid = call("POST", "/sessions")[1]["session_id"]
    step = call("POST", f"/sessions/{sid}/next")[1]
    assert (
        call(
            "POST",
            f"/sessions/{sid}/attempts",
            {"step_id": step["step_id"], "answer": " "},
        )[0]
        == 400
    )
    body = {"step_id": step["step_id"], "answer": "nope"}
    assert call("POST", f"/sessions/{sid}/attempts", body)[0] == 201
    assert call("POST", f"/sessions/{sid}/attempts", body)[0] == 409


def test_override_over_http(call, conn):
    cid = store.add_card(conn, "Q", "A", "s", idea_units=["u"])
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )
    sid = call("POST", "/sessions")[1]["session_id"]
    step = call("POST", f"/sessions/{sid}/next")[1]
    att = call(
        "POST",
        f"/sessions/{sid}/attempts",
        {"step_id": step["step_id"], "answer": "nope"},
    )[1]
    fb = graded(call, att["attempt_id"])
    assert fb["proposed"] == fb["final"] == "again" and not fb["applied"]
    status, fb = call(
        "POST",
        f"/attempts/{att['attempt_id']}/grade",
        {"grade": "good", "client": {"graded_at": 9.0}},
    )
    assert status == 200 and fb["final"] == "good" and fb["proposed"] == "again"
    assert (
        call("POST", f"/attempts/{att['attempt_id']}/grade", {"grade": "meh"})[0] == 400
    )
    assert call("POST", f"/sessions/{sid}/next")[1]["done"]
    assert call("GET", f"/attempts/{att['attempt_id']}")[1]["applied"]


def test_progress_and_pauses(call, monkeypatch):
    monkeypatch.setattr(store, "now", lambda: datetime(2026, 12, 18, tzinfo=UTC))
    status, out = call("POST", "/pauses", {"start": "2026-12-20", "end": "2026-12-31"})
    assert status == 201
    status, prog = call("GET", "/progress")
    assert status == 200 and prog["pauses"][0]["end"] == "2026-12-31"
    assert "streak" not in prog
    assert {"review_minutes", "lesson_minutes", "learned"} <= set(prog)
    assert call("DELETE", f"/pauses/{out['id']}") == (200, {"cleared": True})
    assert call("DELETE", f"/pauses/{out['id']}")[0] == 404
    assert (
        call("POST", "/pauses", {"start": "2026-12-31", "end": "2026-12-01"})[0] == 400
    )


def test_today(call, conn):
    status, out = call("GET", "/today")
    assert (status, out) == (200, {"reviewed_today": False, "streak": 0, "freezes": 2})
    cid = store.add_card(conn, "Q", "A", "s")
    store.record_review(conn, cid, Rating.Good, "", at=store.now(), origin="lesson")
    assert call("GET", "/today")[1] == {
        "reviewed_today": True,
        "streak": 1,
        "freezes": 2,
    }


def test_errors(call):
    assert call("POST", "/lessons", {})[0] == 400
    assert call("GET", "/nope")[0] == 404
    assert call("GET", "/attempts/999")[0] == 404
    sid = call("POST", "/sessions")[1]["session_id"]
    assert (
        call("POST", f"/sessions/{sid}/attempts", {"step_id": 99, "answer": "x"})[0]
        == 409
    )


def test_progress_shows_the_budget_with_no_lesson_ahead(call, conn):
    out = call("GET", "/progress")[1]
    assert out["lesson_bar"] is None
    assert out["budget"] == {"minutes": 15, "reason": "Starting budget: no change yet."}


def stored_timezone(conn):
    row = conn.execute("SELECT value FROM settings WHERE key = 'timezone'").fetchone()
    return row and row[0]


def test_timezone_header_and_started_pauses(call, conn):
    assert call("POST", "/timezone", headers={"X-Timezone": "Nope/Zone"})[0] == 400
    assert call("POST", "/timezone", headers={"X-Timezone": "Pacific/Kiritimati"}) == (
        200,
        {"timezone": "Pacific/Kiritimati"},
    )
    assert stored_timezone(conn) == "Pacific/Kiritimati"
    today = store.today(conn).isoformat()
    status, out = call("POST", "/pauses", {"start": today, "end": today})
    assert status == 201
    assert call("DELETE", f"/pauses/{out['id']}")[0] == 409
    assert (
        call("POST", "/pauses", {"start": "2020-01-01", "end": "2020-01-02"})[0] == 400
    )


def test_a_get_never_changes_the_stored_timezone(call, conn):
    """Any page can make the browser send a GET, say with an <img>."""
    store.set_timezone(conn, "Europe/London")
    assert call("GET", "/version?timezone=Pacific/Kiritimati")[0] == 200
    assert (
        call("GET", "/progress", headers={"X-Timezone": "Pacific/Kiritimati"})[0] == 200
    )
    # An installed app's parameter is still taken, and only read.
    assert (
        call("GET", "/today?timezone=Nope/Zone", headers={"X-Timezone": "Nope/Zone"})[0]
        == 200
    )
    assert stored_timezone(conn) == "Europe/London"


def test_only_a_json_request_other_than_a_get_sets_the_timezone(call, conn):
    assert call("POST", "/sessions", {"timezone": "Asia/Tokyo"})[0] == 201
    assert stored_timezone(conn) == "Asia/Tokyo"
    assert call("POST", "/timezone", {"timezone": "Europe/Paris"}) == (
        200,
        {"timezone": "Europe/Paris"},
    )
    # Not a JSON request: a DELETE without a body.
    call("DELETE", "/pauses/999", headers={"X-Timezone": "Pacific/Kiritimati"})
    assert stored_timezone(conn) == "Europe/Paris"


def raw_target(port, target):
    """The status of a GET whose request line names `target` exactly as given, to a
    local Host."""
    import http.client

    c = http.client.HTTPConnection("127.0.0.1", port)
    c.putrequest("GET", target, skip_host=True)
    c.putheader("Host", f"127.0.0.1:{port}")
    c.endheaders()
    return c.getresponse().status


def test_absolute_form_and_double_slash_targets_are_404(call):
    assert raw_target(call.port, "/version") == 200
    assert raw_target(call.port, "http://evil.example/version") == 404
    assert raw_target(call.port, "//evil.example/version") == 404


def test_a_target_starting_with_two_slashes_that_names_a_route_is_404(call):
    """Python's http.server turns a leading // into / before the handler sees the path."""
    for target in (
        "//version",
        "///version",
        "//today",
        "//progress",
        "//version?timezone=Asia/Tokyo",
    ):
        assert raw_target(call.port, target) == 404, target


def test_a_timezone_that_is_not_a_string_is_400_and_not_stored(call, conn):
    store.set_timezone(conn, "Europe/London")
    for zone in (123, True, ["UTC"], 0, {"a": 1}):
        status, out = call("POST", "/timezone", {"timezone": zone})
        assert status == 400 and "timezone" in out["error"], zone
    assert call("POST", "/timezone", {"timezone": None}) == (
        200,
        {"timezone": "Europe/London"},
    )
    assert stored_timezone(conn) == "Europe/London"


def test_a_posted_card_must_ask_for_one_thing(call, conn, fake):
    base = {"prompt": "Why does X happen?", "answer": "Because Y.", "source": "s"}
    status, out = call(
        "POST", "/cards", base | {"prompt": "What is X, and why does it matter?"}
    )
    assert status == 400 and "two-part question" in out["error"]
    status, out = call(
        "POST", "/cards", base | {"idea_units": ["Y", "This is called Z."]}
    )
    assert status == 400 and "not asked for" in out["error"]
    assert conn.execute("SELECT count(*) FROM cards").fetchone()[0] == 0
    # Without idea units, they are derived from what the question asks.
    status, out = call("POST", "/cards", base)
    assert status == 201
    assert json.loads(store.get_card(conn, out["card_id"])["idea_units"]) == [
        "the core idea"
    ]


def test_agent_posts_an_approved_card(call, conn):
    body = {
        "prompt": "Why does patching math.sqrt reach other modules?",
        "answer": "They look the attribute up on the module at call time.",
        "source": "Claude Code session 2026-10-17",
        "idea_units": ["lookup at call time"],
        "notes": "1. Names point at objects.",
    }
    status, out = call("POST", "/cards", body)
    assert status == 201
    card = store.get_card(conn, out["card_id"])
    assert (card["source"], card["explanation"], card["fsrs_card"] is not None) == (
        "Claude Code session 2026-10-17",
        "1. Names point at objects.",
        True,
    )
    assert json.loads(card["idea_units"]) == ["lookup at call time"]
    assert conn.execute("SELECT origin FROM review_logs").fetchone()[0] == "import"
    assert call("POST", "/cards", body)[0] == 409
    assert call("POST", "/cards", {"prompt": "x"})[0] == 400


def test_reviews_keep_flowing_while_a_lesson_generates(call, conn, fake, monkeypatch):
    cid = store.add_card(conn, "Q", "A", "s", idea_units=["u"])
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )
    gate = threading.Event()
    real = fake.reply
    monkeypatch.setattr(
        fake, "reply", lambda p, search: gate.wait(5) and real(p, search)
    )
    lesson_id = call("POST", "/lessons", {"target": "t"})[1]["lesson_id"]
    started = time.monotonic()
    sid = call("POST", "/sessions")[1]["session_id"]
    assert call("POST", f"/sessions/{sid}/next")[1]["card_id"] == cid
    assert time.monotonic() - started < 2
    gate.set()
    assert wait_ready(call, lesson_id)["status"] == "ready"


def test_failed_generation_is_reported(call, monkeypatch):
    def broken(p, search=False):
        raise RuntimeError("model down")

    monkeypatch.setattr(llm, "ask", broken)
    lesson_id = call("POST", "/lessons", {"target": "t"})[1]["lesson_id"]
    out = wait_ready(call, lesson_id)
    assert out["status"] == "failed" and "model down" in out["error"]


def test_unexpected_errors_are_json_500(call, monkeypatch, capsys):
    def boom(conn, today=None):
        raise RuntimeError("bug in /srv/learn/streak.py")

    monkeypatch.setattr(streak, "progress", boom)
    # The detail goes to the server's log, not to whoever asked.
    assert call("GET", "/progress") == (500, {"error": "internal error"})
    assert "bug in /srv/learn/streak.py" in capsys.readouterr().err


def test_post_bodies_must_be_json_and_host_must_be_local(call):
    assert (
        call(
            "POST",
            "/sessions",
            b"x=1",
            {"Content-Type": "application/x-www-form-urlencoded"},
        )[0]
        == 415
    )
    assert call("GET", "/progress", headers={"Host": "evil.example"})[0] == 403
    assert call("GET", "/progress", headers={"Host": "localhost:8765"})[0] == 200


def test_every_post_needs_a_json_content_type(call):
    assert call("POST", "/sessions", headers={"Content-Type": "text/plain"})[0] == 415
    assert call("POST", "/sessions", b"", {"Content-Type": ""})[0] == 415


def test_needs_grade_over_http(call, conn, monkeypatch):
    from learn import grading

    cid = store.add_card(conn, "Q", "A", "s", idea_units=["u"])
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )
    monkeypatch.setattr(
        grading, "grade", lambda c, a: (_ for _ in ()).throw(RuntimeError("x"))
    )
    sid = call("POST", "/sessions")[1]["session_id"]
    step = call("POST", f"/sessions/{sid}/next")[1]
    aid = call(
        "POST", f"/sessions/{sid}/attempts", {"step_id": step["step_id"], "answer": "a"}
    )[1]["attempt_id"]
    assert graded(call, aid)["needs_grade"]
    status, out = call("POST", f"/sessions/{sid}/next")
    assert status == 409 and out["attempt_id"] == aid
    status, out = call("GET", "/attempts?needs_grade=1")
    assert status == 200 and [a["attempt_id"] for a in out["attempts"]] == [aid]
    assert (
        out["attempts"][0]["prompt"] == "Q" and out["attempts"][0]["reference"] == "A"
    )
    call("POST", f"/attempts/{aid}/grade", {"grade": "good"})
    assert call("POST", f"/sessions/{sid}/next")[1]["done"]
    assert call("GET", "/attempts?needs_grade=1")[1] == {"attempts": []}
    assert call("POST", f"/sessions/{sid}/end")[0] == 200


def test_restart_fails_lessons_left_generating(conn):
    lesson_id = lessons.begin(conn, "t")
    server = api.make_server(port=0)
    server.server_close()
    row = conn.execute(
        "SELECT status, error FROM lessons WHERE id = ?", (lesson_id,)
    ).fetchone()
    assert row["status"] == "failed" and "restart" in row["error"]


def raw(port, length, body=b"{}"):
    import http.client

    c = http.client.HTTPConnection("127.0.0.1", port)
    c.putrequest("POST", "/sessions")
    c.putheader("Content-Type", "application/json")
    c.putheader("Content-Length", length)
    c.endheaders()
    c.send(body)
    r = c.getresponse()
    return r.status, json.loads(r.read())


def test_bad_lengths_and_shapes_are_400_not_500(call, conn):
    assert raw(call.port, "abc")[0] == 400
    assert raw(call.port, "-5")[0] == 400
    assert raw(call.port, str(api.MAX_BODY + 1), b"")[0] == 413
    cid = store.add_card(conn, "Q", "A", "s", idea_units=["u"])
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )
    sid = call("POST", "/sessions")[1]["session_id"]
    step = call("POST", f"/sessions/{sid}/next")[1]
    url = f"/sessions/{sid}/attempts"
    assert (
        call("POST", url, {"step_id": step["step_id"], "answer": "a", "client": "x"})[0]
        == 400
    )
    assert (
        call(
            "POST",
            url,
            {"step_id": step["step_id"], "answer": "a", "client": {"device": ["x"]}},
        )[0]
        == 400
    )
    assert (
        call(
            "POST",
            url,
            {"step_id": step["step_id"], "answer": "a", "client": {"events": "x"}},
        )[0]
        == 400
    )
    aid = call("POST", url, {"step_id": step["step_id"], "answer": "a"})[1][
        "attempt_id"
    ]
    assert call("POST", f"/attempts/{aid}/grade", {"grade": ["good"]})[0] == 400
    assert (
        call("POST", f"/attempts/{aid}/grade", {"client": {"graded_at": {}}})[0] == 400
    )
    assert call("POST", "/pauses", {"start": 20261220})[0] == 400
    assert call("POST", "/pauses", {"end": ["2026-12-20"]})[0] == 400
    assert call("POST", "/lessons", {"target": ["t"]})[0] == 400
    assert call("POST", "/lessons", {"target": "t", "context": 5})[0] == 400
    assert call("POST", "/sessions/999/next")[0] == 404
    assert (
        call("POST", "/sessions/999/attempts", {"step_id": 1, "answer": "a"})[0] == 404
    )
    assert call("POST", "/sessions", {"replaces": 999})[0] == 404


def test_oversized_ids_are_400(call):
    big = 10**20
    assert call("POST", f"/sessions/{big}/next")[0] == 400
    assert call("GET", f"/attempts/{big}")[0] == 400
    sid = call("POST", "/sessions")[1]["session_id"]
    assert (
        call("POST", f"/sessions/{sid}/attempts", {"step_id": big, "answer": "a"})[0]
        == 400
    )
    assert call("POST", "/sessions", {"replaces": big})[0] == 400


def test_edit_a_card(call, conn):
    cid = store.add_card(conn, "Q", "A", "s", idea_units=["u"])
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )
    due = store.get_card(conn, cid)["due"]
    # A cosmetic edit keeps the schedule; a new answer resets it.
    assert call("POST", f"/cards/{cid}", {"explanation": "Because."}) == (
        200,
        {"card_id": cid, "version": 2, "reset": False},
    )
    assert store.get_card(conn, cid)["due"] == due
    assert call("POST", f"/cards/{cid}", {"answer": "B", "idea_units": ["v"]}) == (
        200,
        {"card_id": cid, "version": 3, "reset": True},
    )
    card = store.get_card(conn, cid)
    assert (card["answer"], card["idea_units"], card["explanation"]) == (
        "B",
        '["v"]',
        "Because.",
    )
    for bad in (
        {},
        {"prompt": ""},
        {"answer": 3},
        {"idea_units": "v"},
        {"options": [1]},
        {"kind": "essay"},
        {"kind": "mc"},
        {"fsrs_card": "{}"},
    ):
        assert call("POST", f"/cards/{cid}", bad)[0] == 400, bad
    assert store.get_card(conn, cid)["version"] == 3
    assert call("POST", "/cards/999", {"answer": "x"})[0] == 404


def test_a_card_posted_back_unchanged_stays_as_it_was(call, conn):
    cid = store.add_card(
        conn, "Pick one", "b", "s", kind="mc", options=["a", "b", "c"], idea_units=["u"]
    )
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )
    before = list(conn.iterdump())
    read = call("GET", f"/cards/{cid}")[1]
    sent = {f: read[f] for f in ("prompt", "answer", "kind", "options", "explanation")}
    for body in (sent, sent | {"idea_units": ["u"]}):
        assert call("POST", f"/cards/{cid}", body) == (
            200,
            {"card_id": cid, "version": 1, "reset": False},
        )
    assert list(conn.iterdump()) == before
    # A changed field among unchanged ones still versions, and only that field is recorded.
    assert call("POST", f"/cards/{cid}", sent | {"explanation": "Because."}) == (
        200,
        {"card_id": cid, "version": 2, "reset": False},
    )
    assert [
        json.loads(c)
        for (c,) in conn.execute(
            "SELECT content FROM card_versions WHERE card_id = ?", (cid,)
        )
    ] == [{"explanation": "Because."}]


def test_card_edit_takes_a_timezone_and_keeps_mc_answerable(call, conn):
    cid = store.add_card(conn, "Pick one", "b", "s", kind="mc", options=["a", "b", "c"])
    assert (
        call("POST", f"/cards/{cid}", {"explanation": "x", "timezone": "Europe/Paris"})[
            0
        ]
        == 200
    )
    for bad in (
        {"options": ["a", "c", "d"]},
        {"answer": "z"},
        {"kind": "mc", "answer": "q", "options": ["a", "b", "c"]},
    ):
        assert call("POST", f"/cards/{cid}", bad)[0] == 400, bad
    assert call("POST", f"/cards/{cid}", {"answer": "a"})[0] == 200
    assert store.get_card(conn, cid)["version"] == 3


def test_lesson_bar_shows_shares_per_item_never_counts(call, conn):
    out = call("POST", "/lessons", {"target": "monkey patching"})[1]
    wait_ready(call, out["lesson_id"])
    bar = call("GET", "/progress")[1]["lesson_bar"]
    # Minutes and the reason for the budget: call() has already checked it holds no counts.
    assert set(bar.pop("budget")) == {"minutes", "reason", "forecast"}
    titles = [
        "Names point at functions",
        "Patching module attributes",
        "Wrapping the original",
        "Closing questions",
    ]
    assert bar == {
        "lesson_id": out["lesson_id"],
        "title": "monkey patching",
        "opens": "now",
        "segments": [{"title": t, "share": 0} for t in titles],
    }
    sid = call("POST", "/sessions")[1]["session_id"]
    step = call("POST", f"/sessions/{sid}/next")[1]
    shares = [s["share"] for s in step["lesson_bar"]["segments"]]
    retried = False
    assert 0 < shares[0] < 1 and shares[1:] == [0, 0, 0]
    while not (step := call("POST", f"/sessions/{sid}/next")[1]).get("done"):
        if step["kind"] == "question":
            card = store.get_card(conn, step["card_id"])
            answer = (
                "wrong"
                if step["lesson_bar"]["segments"][1]["share"] == 0
                else (card["answer"] if card["kind"] != "free" else "the right idea")
            )
            aid = call(
                "POST",
                f"/sessions/{sid}/attempts",
                {"step_id": step["step_id"], "answer": answer},
            )[1]["attempt_id"]
            graded(call, aid)
        if step["kind"] == "question" and step["retry"]:
            retried = True  # a retry of a lesson question keeps its lesson's bar
            assert step["lesson_bar"]["lesson_id"] == out["lesson_id"]
            assert [s["title"] for s in step["lesson_bar"]["segments"]] == titles
        last = step
    assert retried and call("GET", "/progress")[1]["lesson_bar"] is None
    # Every scripted step was served, the closing block included.
    assert [s["share"] for s in last["lesson_bar"]["segments"]] == [1, 1, 1, 1]


def test_reviews_have_no_lesson_bar(call, conn):
    cid = store.add_card(conn, "Q", "A", "s", idea_units=["u"])
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )
    sid = call("POST", "/sessions")[1]["session_id"]
    step = call("POST", f"/sessions/{sid}/next")[1]
    assert step["card_id"] == cid and step["lesson_bar"] is None


def test_a_second_answer_names_the_attempt_already_recorded(call, conn):
    """A client whose submit response was lost can find its attempt and show feedback."""
    cid = store.add_card(conn, "Q", "A", "s", idea_units=["u"])
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )
    sid = call("POST", "/sessions")[1]["session_id"]
    step = call("POST", f"/sessions/{sid}/next")[1]
    aid = call(
        "POST",
        f"/sessions/{sid}/attempts",
        {"step_id": step["step_id"], "answer": "the right idea"},
    )[1]["attempt_id"]
    status, out = call(
        "POST",
        f"/sessions/{sid}/attempts",
        {"step_id": step["step_id"], "answer": "the right idea"},
    )
    assert status == 409 and out["attempt_id"] == aid and out["answered"] is True


def test_a_lesson_has_one_follow_up(call, conn, fake):
    from conftest import follow_up_json, oversized_lesson_json

    fake.lesson = oversized_lesson_json()
    first = call("POST", "/lessons", {"target": "everything about Python"})[1][
        "lesson_id"
    ]
    wait_ready(call, first)
    assert call("GET", f"/lessons/{first}")[1]["follow_up"] is None
    fake.lesson = follow_up_json(["piece 6", "piece 7"])
    status, out = call("POST", "/lessons", {"continue_from": first})
    assert status == 202
    wait_ready(call, out["lesson_id"])
    # A retry after a lost response, or a second device, gets the same lesson back.
    again = call("POST", "/lessons", {"continue_from": first})
    assert again == (200, {"lesson_id": out["lesson_id"], "status": "ready"})
    assert lessons.begin(conn, continue_from=first) == out["lesson_id"]
    assert conn.execute("SELECT count(*) FROM lessons").fetchone()[0] == 2
    assert call("GET", f"/lessons/{first}")[1]["follow_up"] == out["lesson_id"]


def test_a_ready_lesson_says_when_it_opens(call, conn, fake, monkeypatch):
    from conftest import follow_up_json, oversized_lesson_json

    fake.lesson = oversized_lesson_json()
    first = call("POST", "/lessons", {"target": "everything about Python"})[1][
        "lesson_id"
    ]
    assert wait_ready(call, first)["opens"] == "now"
    sid = call("POST", "/sessions")[1]["session_id"]
    while not (step := call("POST", f"/sessions/{sid}/next")[1]).get("done"):
        if step["kind"] == "question":
            card = store.get_card(conn, step["card_id"])
            aid = call(
                "POST",
                f"/sessions/{sid}/attempts",
                {
                    "step_id": step["step_id"],
                    "answer": card["answer"]
                    if card["kind"] != "free"
                    else "the right idea",
                },
            )[1]
            graded(call, aid["attempt_id"])
    assert call("GET", f"/lessons/{first}")[1]["opens"] is None  # nothing left to serve
    monkeypatch.setattr(session, "BUDGET_START", 0)  # no room in the review-time budget
    fake.lesson = follow_up_json(["piece 6", "piece 7"])
    follow = call("POST", "/lessons", {"continue_from": first})[1]["lesson_id"]
    assert wait_ready(call, follow)["opens"] == "tomorrow"
    after = call("POST", f"/sessions/{sid}/next")[1]
    assert after["done"] and after["lesson_minutes"] > 0
    monkeypatch.setattr(session, "BUDGET_START", 15)
    assert call("GET", f"/lessons/{follow}")[1]["opens"] == "now"
    step = call("POST", f"/sessions/{sid}/next")[1]
    # A follow-up lesson's own bar: its target, one item, and the closing block.
    assert step["lesson_bar"]["lesson_id"] == follow
    assert step["lesson_bar"]["title"] == "everything about Python"
    assert [s["title"] for s in step["lesson_bar"]["segments"]] == [
        "Attribute access hooks",
        "Closing questions",
    ]


def test_the_progress_bar_shows_the_lesson_a_session_serves(conn, fake):
    """A lesson already started is served before an earlier one that finished generating
    later, so Today shows the started one too."""
    from conftest import follow_up_json

    early = lessons.begin(conn, "early")
    late = lessons.begin(conn, "late")
    lessons.build(conn, late)
    sid = session.start(conn)
    assert session.next_step(conn, sid)["step_id"]
    assert (
        session.step_lesson_bar(conn, session.next_step(conn, sid)["step_id"])[
            "lesson_id"
        ]
        == late
    )
    fake.lesson = follow_up_json(["x", "y"])
    lessons.build(conn, early)
    assert session.lesson_bar(conn)["lesson_id"] == late


def test_a_failed_follow_up_can_be_tried_again(call, conn, fake, monkeypatch):
    from conftest import follow_up_json, oversized_lesson_json

    fake.lesson = oversized_lesson_json()
    first = call("POST", "/lessons", {"target": "everything about Python"})[1][
        "lesson_id"
    ]
    wait_ready(call, first)

    def broken(p, search=False):
        raise RuntimeError("model down")

    monkeypatch.setattr(llm, "ask", broken)
    failed = call("POST", "/lessons", {"continue_from": first})[1]["lesson_id"]
    assert wait_ready(call, failed)["status"] == "failed"
    assert call("GET", f"/lessons/{first}")[1]["follow_up"] is None
    monkeypatch.setattr(llm, "ask", fake)
    fake.lesson = follow_up_json(["piece 6", "piece 7"])
    status, out = call("POST", "/lessons", {"continue_from": first})
    assert status == 202 and out["lesson_id"] != failed
    assert wait_ready(call, out["lesson_id"])["status"] == "ready"


def test_a_resend_after_recovery_closed_the_step_still_names_the_attempt(call, conn):
    cid = store.add_card(conn, "Q", "A", "s", idea_units=["u"])
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )
    sid = call("POST", "/sessions")[1]["session_id"]
    step = call("POST", f"/sessions/{sid}/next")[1]
    body = {"step_id": step["step_id"], "answer": "the right idea"}
    aid = call("POST", f"/sessions/{sid}/attempts", body)[1]["attempt_id"]
    call(
        "POST", "/sessions"
    )  # another device starts: recover() closes the answered step
    call("POST", f"/sessions/{sid}/end")
    call("POST", "/sessions")
    status, out = call("POST", f"/sessions/{sid}/attempts", body)
    assert status == 409 and out["attempt_id"] == aid and out["answered"] is True
    assert call("GET", f"/attempts/{aid}")[1]["answer"] == "the right idea"


def test_a_grade_that_fails_after_moving_on_waits_for_him(call, conn, monkeypatch):
    """The card leaves the queue until he grades it; the app finds it in needs_grade."""
    from learn import grading

    cid = store.add_card(conn, "Q", "A", "s", idea_units=["u"])
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )
    gate = threading.Event()

    def slow_failure(card, answer):
        gate.wait(5)
        raise RuntimeError("grader down")

    monkeypatch.setattr(grading, "grade", slow_failure)
    sid = call("POST", "/sessions")[1]["session_id"]
    step = call("POST", f"/sessions/{sid}/next")[1]
    aid = call(
        "POST", f"/sessions/{sid}/attempts", {"step_id": step["step_id"], "answer": "a"}
    )[1]["attempt_id"]
    assert call("POST", f"/sessions/{sid}/next")[1]["done"]  # moved on while pending
    gate.set()
    graded(call, aid)
    assert [
        a["attempt_id"] for a in call("GET", "/attempts?needs_grade=1")[1]["attempts"]
    ] == [aid]
    assert call("POST", f"/sessions/{sid}/next")[1]["done"]  # not served while ungraded
    assert call("POST", f"/attempts/{aid}/grade", {"grade": "again"})[1]["applied"]
    assert call("GET", "/attempts?needs_grade=1")[1] == {"attempts": []}
    assert call("POST", f"/sessions/{sid}/next")[1]["card_id"] == cid  # its retry


def test_inactive_poll_does_not_wait_for_an_unrelated_session_write(call):
    with ThreadPoolExecutor(1) as pool:
        with session._lock:
            assert pool.submit(call, "GET", "/attempts/999").result(2)[0] == 404


def pause_grader(monkeypatch, name):
    started, release = threading.Event(), threading.Event()
    real = getattr(grading, name)

    def slow(*args):
        started.set()
        assert release.wait(5)
        return real(*args)

    monkeypatch.setattr(grading, name, slow)
    return started, release


@pytest.mark.parametrize("finish", ["grade", "probe", "override", "timeout"])
def test_first_feedback_poll(call, conn, monkeypatch, finish):
    """The result arrives on the open GET even when the job finishes after its first read."""
    _, sid, step = served_review(conn, "Why?", "Because.")
    read = threading.Event()
    started, release = pause_grader(
        monkeypatch, "check_probe" if finish == "probe" else "grade"
    )
    text = "close" if finish == "probe" else "right"
    aid = call("POST", f"/sessions/{sid}/attempts", {"step_id": step, "answer": text})[
        1
    ]["attempt_id"]
    url = f"/attempts/{aid}"
    if finish == "probe":
        assert graded(call, aid)["probe"]["status"] == "open"
        assert call("POST", f"{url}/probe", {"answer": "right"})[0] == 202
    assert started.wait(2)
    original = session._attempt

    def observe(conn, aid):
        row = original(conn, aid)
        read.set()
        return row

    monkeypatch.setattr(session, "_attempt", observe)
    with ThreadPoolExecutor(1) as pool:
        try:
            if finish == "timeout":
                monkeypatch.setattr(session, "FEEDBACK_WAIT_SECONDS", 0.02)
            result = pool.submit(call, "GET", url)
            assert read.wait(2)
            if finish == "timeout":
                assert result.result(2)[1]["grade_status"] == "pending"
            elif finish == "override":
                assert (
                    call("POST", f"{url}/grade", {"grade": "easy"})[1]["final"]
                    == "easy"
                )
                assert result.result(2)[1]["final"] == "easy"
            else:
                release.set()
                fb = result.result(2)[1]
                assert fb["final"] == "good"
                if finish == "probe":
                    assert fb["probe"]["status"] == "right"
        finally:
            release.set()


def test_a_follow_up_over_http(call, conn, fake):
    """#61: a close answer's follow-up is in GET /attempts/{id}; POST .../probe answers it
    once (202), and anything after is refused with 409 while GET says where it stands."""
    cid = store.add_card(conn, "Why?", "X and Y.", "s", idea_units=["X", "Y"])
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )
    sid = call("POST", "/sessions")[1]["session_id"]
    step = call("POST", f"/sessions/{sid}/next")[1]
    aid = call(
        "POST",
        f"/sessions/{sid}/attempts",
        {"step_id": step["step_id"], "answer": "close, Y only"},
    )[1]["attempt_id"]
    fb = graded(call, aid)
    assert fb["final"] == "hard" and fb["probe"]["status"] == "open"
    assert call("POST", f"/attempts/{aid}/probe", {"answer": ""})[0] == 400
    assert call("POST", f"/attempts/{aid}/probe", {})[0] == 400
    assert call("POST", "/attempts/999/probe", {"answer": "x"})[0] == 404
    status, out = call("POST", f"/attempts/{aid}/probe", {"answer": "right, X"})
    assert status == 202 and out["probe"]["answer"] == "right, X"
    status, out = call(
        "POST", f"/attempts/{aid}/probe", {"answer": "right, X"}
    )  # a resend
    assert status == 409 and "already has an answer" in out["error"]
    session.drain()
    fb = call("GET", f"/attempts/{aid}")[1]
    assert fb["probe"]["status"] == "right" and fb["final"] == "good"


def test_a_lesson_request_token_dedupes_a_retry(call, conn):
    body = {"target": "monkey patching", "request_id": "6f1c"}
    status, out = call("POST", "/lessons", body)
    assert status == 202
    again = call("POST", "/lessons", body)
    assert again[0] == 200 and again[1]["lesson_id"] == out["lesson_id"]
    assert conn.execute("SELECT count(*) FROM lessons").fetchone()[0] == 1
    assert call("POST", "/lessons", {"target": "t", "request_id": 5})[0] == 400


def test_caps_decide_when_a_lesson_opens(call, conn, fake, monkeypatch):
    """Today's bar and the done screen use the rule _pick serves by."""
    lesson = call("POST", "/lessons", {"target": "monkey patching"})[1]["lesson_id"]
    wait_ready(call, lesson)
    assert call("GET", "/progress")[1]["lesson_bar"]["opens"] == "now"
    monkeypatch.setattr(session, "BUDGET_START", 0)  # no room in the review-time budget
    assert call("GET", "/progress")[1]["lesson_bar"]["opens"] == "tomorrow"
    assert call("GET", f"/lessons/{lesson}")[1]["opens"] == "tomorrow"
    monkeypatch.setattr(session, "BUDGET_START", 15)
    for i in range(2):  # two due reviews, a review cap of one
        cid = store.add_card(conn, f"Q{i}", "A", "s", idea_units=["u"])
        store.record_review(
            conn,
            cid,
            Rating.Good,
            "",
            at=store.now() - timedelta(days=10),
            origin="lesson",
        )
    monkeypatch.setattr(session, "DAILY_REVIEW_CAP", 1)
    sid = call("POST", "/sessions")[1]["session_id"]
    step = call("POST", f"/sessions/{sid}/next")[1]
    graded(
        call,
        call(
            "POST",
            f"/sessions/{sid}/attempts",
            {"step_id": step["step_id"], "answer": "the right idea"},
        )[1]["attempt_id"],
    )
    # A review is still due but today's cap is reached: no lesson until tomorrow.
    assert call("POST", f"/sessions/{sid}/next")[1]["done"]
    assert call("GET", f"/lessons/{lesson}")[1]["opens"] == "tomorrow"
    assert call("GET", "/progress")[1]["lesson_bar"]["opens"] == "tomorrow"


def test_a_lesson_behind_another_opens_later(call, conn, fake):
    from conftest import follow_up_json

    first = call("POST", "/lessons", {"target": "monkey patching"})[1]["lesson_id"]
    wait_ready(call, first)
    sid = call("POST", "/sessions")[1]["session_id"]
    call("POST", f"/sessions/{sid}/next")  # the first lesson is under way
    fake.lesson = follow_up_json(["x", "y"])
    second = call("POST", "/lessons", {"target": "descriptors"})[1]["lesson_id"]
    assert wait_ready(call, second)["opens"] == "later"
    assert call("GET", f"/lessons/{first}")[1]["opens"] == "now"


def lesson_session(call):
    lesson = call("POST", "/lessons", {"target": "monkey patching"})[1]["lesson_id"]
    wait_ready(call, lesson)
    return call("POST", "/sessions")[1]["session_id"]


def test_i_dont_get_this_on_an_explanation_card(call, conn, fake):
    sid = lesson_session(call)
    step = call("POST", f"/sessions/{sid}/next")[1]
    assert step["kind"] == "explain"
    path = f"/steps/{step['step_id']}/confusing"
    status, out = call("POST", path)
    assert status == 200 and out["sections"] == [
        {"title": "A concrete scenario", "text": "Picture it.", "kind": "scenario"},
        {"title": "An analogy", "text": "Like a label.", "kind": "analogy"},
        {"title": "What it builds on", "text": "First, names.", "kind": "prerequisite"},
    ]
    prompt = fake.prompts[-1]
    assert step["body"] in prompt and "concrete scenario or example" in prompt
    assert "Rebinding the name" in prompt  # the item's other cards, for context
    # Closer, but still lost: a slower take built on one version, as often as he likes.
    for _ in range(2):
        assert call("POST", path, {"deeper": "Picture it."})[1]["sections"] == [
            {"title": "Step by step", "text": "Step one, step two.", "kind": "deeper"}
        ]
        assert "The explanation: Picture it." in fake.prompts[-1]
    # What's still unclear: an answer, with the versions shown so far as context.
    asked = call("POST", path, {"question": " Why a label? "})[1]
    assert asked["sections"] == [
        {"title": "Why a label?", "text": "Here is why.", "kind": "answer"}
    ]
    assert "still asks: Why a label?" in fake.prompts[-1]
    assert (
        "- Like a label." in fake.prompts[-1]
        and "- Step one, step two." in fake.prompts[-1]
    )
    # Five taps, one flag for the card in this session.
    flags = conn.execute("SELECT id, session_id, step_id, card_id FROM rewrite_flags")
    assert [tuple(f) for f in flags] == [(1, sid, step["step_id"], None)]
    assert [
        tuple(r) for r in conn.execute("SELECT flag_id, mode, asked FROM confusions")
    ] == [
        (1, "explain", None),
        (1, "deeper", "Picture it."),
        (1, "deeper", "Picture it."),
        (1, "ask", "Why a label?"),
    ]
    # Still on the same card: Next moves on as before.
    assert call("POST", f"/sessions/{sid}/next")[1]["step_id"] != step["step_id"]


def schedule(conn, card_id):
    return tuple(
        conn.execute(
            "SELECT fsrs_card, due, version, prompt FROM cards WHERE id = ?", (card_id,)
        ).fetchone()
    )


def test_the_question_is_unclear_rewords_it_once_and_flags_it(call, conn, fake):
    step = first_question(call)
    sid = step["session_id"]
    path = f"/steps/{step['step_id']}/confusing"
    card = store.get_card(conn, step["card_id"])
    before = schedule(conn, card["id"])
    # Before answering: one rewording that gives nothing away, and the card marked unclear.
    out = call("POST", path, {"reason": "unclear"})[1]
    assert out["sections"] == [
        {
            "title": "Asked another way",
            "kind": "rewrite",
            "text": "Say you rebind it: which function do later calls run?",
        }
    ]
    assert fake.prompts[-2].startswith("Reword this practice question once")
    assert lessons.NO_GIVEAWAY in fake.prompts[-2]
    assert f"which he hasn't seen: {card['answer']}" in fake.prompts[-2]
    assert fake.prompts[-1].startswith(
        "Check one review card"
    )  # the rewording asks one thing
    assert [
        tuple(f)
        for f in conn.execute(
            "SELECT session_id, step_id, card_id, reason FROM rewrite_flags"
        )
    ] == [(sid, None, card["id"], "unclear")]
    call("POST", path, {"deeper": "Say you rebind it."})
    assert (
        lessons.NO_GIVEAWAY in fake.prompts[-1]
    )  # going deeper gives nothing away either
    assert schedule(conn, card["id"]) == before  # its text and schedule as they were
    # He still answers it, and after the grade can say it's unclear again: the rewording
    # still gives nothing away, since it may be asked in the question's place.
    aid = call(
        "POST",
        f"/sessions/{sid}/attempts",
        {"step_id": step["step_id"], "answer": "the right idea", "client": {}},
    )[1]["attempt_id"]
    graded(call, aid)
    call("POST", path, {"reason": "unclear"})
    assert lessons.NO_GIVEAWAY in fake.prompts[-2]
    assert [
        tuple(r) for r in conn.execute("SELECT mode, attempt_id FROM confusions")
    ] == [("unclear", None), ("deeper", None), ("unclear", aid)]


def test_a_rewording_that_fails_its_checks_is_written_again_once(call, conn, fake):
    step = first_question(call)
    path = f"/steps/{step['step_id']}/confusing"
    card = store.get_card(conn, step["card_id"])
    reworded = lambda: [p for p in fake.prompts if p.startswith("Reword")]
    # Two questions in one, then a plain one: the second is shown.
    fake.rewrites = [
        "Which function runs, and why does it run?",
        "Which function do later calls run?",
    ]
    assert call("POST", path, {"reason": "unclear"})[1]["sections"][0]["text"] == (
        "Which function do later calls run?"
    )
    assert len(reworded()) == 2
    # Too long, then giving the answer away: both refused, so he hears why.
    fake.rewrites = [
        " ".join(["word"] * (lessons.REWORD_WORDS + 1)) + "?",
        card["answer"],
    ]
    assert call("POST", path, {"reason": "unclear"}) == (
        409,
        {"error": lessons.GAVE_AWAY},
    )
    assert len(reworded()) == 4
    fake.rewrites = [" ".join(["word"] * (lessons.REWORD_WORDS + 1)) + "?"] * 2
    assert call("POST", path, {"reason": "unclear"}) == (
        409,
        {"error": lessons.NO_REWORD},
    )
    assert len(reworded()) == 6
    # Once answered, the answer still may not appear in it.
    aid = call(
        "POST",
        f"/sessions/{step['session_id']}/attempts",
        {"step_id": step["step_id"], "answer": "the right idea", "client": {}},
    )[1]["attempt_id"]
    graded(call, aid)
    fake.rewrites = [card["answer"]] * 2
    assert call("POST", path, {"reason": "unclear"}) == (
        409,
        {"error": lessons.GAVE_AWAY},
    )


def test_a_contrast_card_loses_units_it_doesnt_ask_for_or_is_written_again(
    call, conn, fake
):
    step = first_question(call)
    path = f"/steps/{step['step_id']}/confusing"
    contrasts = lambda: [p for p in fake.prompts if p.startswith("Write a contrast")]
    # "I don't know the answer" reaches the model only once his miss is recorded.
    with pytest.raises(LookupError):
        lessons.confused(conn, step["step_id"], reason="unknown")
    aid = call(
        "POST",
        f"/sessions/{step['session_id']}/attempts",
        {"step_id": step["step_id"], "answer": "the right idea", "client": {}},
    )[1]["attempt_id"]
    graded(call, aid)  # a case is offered once answered
    # A unit the question doesn't ask for is dropped, and the rest checked again: offered.
    fake.contrast = {
        "prompt": "Why does `from math import sqrt` keep the real sqrt?",
        "answer": "It bound its own name at import; the units are its own name.",
        "idea_units": ["its own name bound at import", "garbage collector timing"],
    }
    fake.unasked = ["garbage collector timing"]
    out = call("POST", path, {"reason": "obvious"})[1]
    assert out["sections"][0]["idea_units"] == ["its own name bound at import"]
    assert len(contrasts()) == 1
    # A two-part case can't be fixed that way: written again, and the second one offered.
    fake.unasked = []
    fake.contrasts = [
        {"prompt": "Why A, and why B?", "answer": "x", "idea_units": ["x"]},
        {
            "prompt": "Why does a from-import miss the patch?",
            "answer": "Own name.",
            "idea_units": ["own name"],
        },
    ]
    out = call("POST", path, {"reason": "obvious"})[1]
    assert out["sections"][0]["text"] == "Why does a from-import miss the patch?"
    assert len(contrasts()) == 3
    # Units that still fail once the unasked ones are gone: refused, twice, so he hears why.
    fake.contrasts = []
    fake.contrast = {
        "prompt": "Why does a from-import miss the patch?",
        "answer": "Own name.",
        "idea_units": ["garbage collector timing"],
    }
    fake.unasked = [
        "garbage collector timing",
        "the core idea",
    ]  # and the units derived after
    assert call("POST", path, {"reason": "obvious"}) == (
        409,
        {"error": lessons.NO_CONTRAST},
    )
    assert len(contrasts()) == 5


def test_i_dont_know_the_answer_before_answering_counts_as_a_miss(call, conn, fake):
    cid, sid, step = served_review(
        conn,
        "Why does a rook move along files?",
        "Nothing blocks it along an open file.",
    )
    with conn:
        conn.execute(
            "UPDATE cards SET explanation = 'Open lines.' WHERE id = ?", (cid,)
        )
    status, out = call("POST", f"/steps/{step}/confusing", {"reason": "unknown"})
    assert status == 200
    aid = out["submitted"]["attempt_id"]
    assert out["submitted"] == {
        "attempt_id": aid,
        "explanation": "Open lines.",
        "reference": "Nothing blocks it along an open file.",
    }
    assert out["sections"] == [
        {"title": "Why that's the answer", "text": "Because lookup.", "kind": "why"}
    ]
    assert "His answer: I don't know\nGrade: failed" in fake.prompts[-1]
    fb = call("GET", f"/attempts/{aid}")[1]
    assert (fb["final"], fb["proposed"], fb["answer"]) == (
        "again",
        "again",
        "I don't know",
    )
    assert conn.execute("SELECT attempt_id, mode FROM confusions").fetchone()[:] == (
        aid,
        "unknown",
    )
    assert conn.execute("SELECT reason FROM rewrite_flags").fetchone()[0] is None
    # Asked again it changes nothing more; Check answer is refused like any second answer.
    assert (
        "submitted"
        not in call("POST", f"/steps/{step}/confusing", {"reason": "unknown"})[1]
    )
    assert (
        call("POST", f"/sessions/{sid}/attempts", {"step_id": step, "answer": "x"})[1][
            "attempt_id"
        ]
        == aid
    )
    # Moving on applies the miss: an Again review, and a retry later in the session. The
    # card stays scheduled.
    call("POST", f"/sessions/{sid}/next")
    log = conn.execute(
        "SELECT rating, origin FROM review_logs WHERE attempt_id = ?", (aid,)
    ).fetchone()
    assert tuple(log) == (int(Rating.Again), "review")
    assert store.get_card(conn, cid)["due"] is not None
    assert conn.execute(
        "SELECT retry_step_id FROM attempts WHERE id = ?", (aid,)
    ).fetchone()[0]
    # The grade can still be changed, which undoes the miss.
    assert (
        call("POST", f"/attempts/{aid}/grade", {"grade": "good"})[1]["rescheduled"]
        is True
    )


def test_i_dont_know_the_answer_offers_a_background_card_he_can_add(call, conn, fake):
    step = first_question(call)
    sid = step["session_id"]
    path = f"/steps/{step['step_id']}/confusing"
    card = store.get_card(conn, step["card_id"])
    aid = call(
        "POST",
        f"/sessions/{sid}/attempts",
        {"step_id": step["step_id"], "answer": "the right idea", "client": {}},
    )[1]["attempt_id"]
    before = graded(call, aid)
    fake.background = {
        "prompt": "What is a Python name bound to?",
        "answer": "An object.",
        "idea_units": ["an object"],
    }
    out = call("POST", path, {"reason": "unknown"})[1]
    assert "submitted" not in out  # already answered: nothing recorded
    assert "His answer: the right idea\nGrade: passed" in fake.prompts[-2]
    assert fake.prompts[-1].startswith(
        "Check one review card"
    )  # the model atomicity check
    assert out["sections"][-1] == {
        "title": "Background it builds on",
        "kind": "background",
        "text": "What is a Python name bound to?",
        "answer": "An object.",
        "idea_units": ["an object"],
    }
    assert call("GET", f"/attempts/{aid}")[1] == before  # the grade as it was
    added = call("POST", f"/confusions/{out['confusion_id']}/card", {"index": 1})
    assert added[0] == 201
    new = store.get_card(conn, added[1]["card_id"])
    assert (new["prompt"], new["answer"]) == (
        "What is a Python name bound to?",
        "An object.",
    )
    # A new card, never reviewed, due now: asked in this session or the next.
    assert new["due"] <= store.now().isoformat()
    assert not conn.execute(
        "SELECT 1 FROM review_logs WHERE card_id = ?", (new["id"],)
    ).fetchone()
    assert new["id"] in [c["id"] for c in store.due_cards(conn)]
    assert (
        call("POST", f"/confusions/{out['confusion_id']}/card", {"index": 1})[1]
        == added[1]
    )
    assert store.get_card(conn, card["id"])["prompt"] == card["prompt"]
    assert (
        call("POST", f"/confusions/{out['confusion_id']}/card", {"index": 0})[0] == 404
    )
    # A background card the check refuses (it asks two things) isn't offered.
    fake.background = {
        "prompt": "What is a name, and what is an object?",
        "answer": "x",
        "idea_units": ["x"],
    }
    out = call("POST", path, {"reason": "unknown"})[1]
    assert [s["kind"] for s in out["sections"]] == ["why"]


def test_this_is_obvious_offers_a_contrast_card_and_keeps_the_original(
    call, conn, fake, monkeypatch
):
    step = first_question(call)
    sid = step["session_id"]
    path = f"/steps/{step['step_id']}/confusing"
    card = store.get_card(conn, step["card_id"])
    aid = call(
        "POST",
        f"/sessions/{sid}/attempts",
        {"step_id": step["step_id"], "answer": "the right idea", "client": {}},
    )[1]["attempt_id"]
    grade = graded(call, aid)
    before = schedule(conn, card["id"])
    out = call("POST", path, {"reason": "obvious"})[1]
    assert out["sections"] == [
        {
            "title": "A case you could get wrong",
            "kind": "contrast",
            "text": fake.contrast["prompt"],
            "answer": fake.contrast["answer"],
            "idea_units": fake.contrast["idea_units"],
        }
    ]
    assert fake.prompts[-2].startswith("Write a contrast case")
    assert lessons.NO_GIVEAWAY not in fake.prompts[-2]
    assert fake.prompts[-1].startswith("Check one review card")
    assert conn.execute("SELECT reason FROM rewrite_flags").fetchone()[0] is None
    cid = call("POST", f"/confusions/{out['confusion_id']}/card", {"index": 0})[1][
        "card_id"
    ]
    assert store.get_card(conn, cid)["source"] == f"confusion {out['confusion_id']}"
    assert schedule(conn, card["id"]) == before  # the original stays as it was
    assert call("GET", f"/attempts/{aid}")[1] == grade  # and so does its grade
    # A contrast card the check refuses: nothing to offer, so he hears why.
    fake.contrast = {"prompt": "Why A, and why B?", "answer": "x", "idea_units": ["x"]}
    assert call("POST", path, {"reason": "obvious"}) == (
        409,
        {"error": lessons.NO_CONTRAST},
    )
    monkeypatch.setattr(
        llm, "ask", lambda prompt, search=False: ({"prompt": ""}, "fake")
    )
    assert call("POST", path, {"reason": "obvious"})[0] == 409


def test_reasons_are_checked_and_an_old_app_gets_a_rewording(
    call, conn, fake, monkeypatch
):
    sid = lesson_session(call)
    explain = call("POST", f"/sessions/{sid}/next")[1]["step_id"]
    assert call("POST", f"/steps/{explain}/confusing", {"reason": "unclear"})[0] == 400
    while (step := call("POST", f"/sessions/{sid}/next")[1])["kind"] != "question":
        pass
    path = f"/steps/{step['step_id']}/confusing"
    # The installed app from before the reasons sends no reason: it gets the rewording, as
    # titled sections it already shows, and the card is flagged unclear.
    status, out = call("POST", path)
    assert status == 200 and isinstance(out["confusion_id"], int)
    assert [(s["title"], s["kind"]) for s in out["sections"]] == [
        ("Asked another way", "rewrite")
    ]
    assert conn.execute("SELECT mode FROM confusions").fetchone()[0] == "unclear"
    assert conn.execute("SELECT reason FROM rewrite_flags").fetchone()[0] == "unclear"
    sent = len(fake.prompts)
    assert call("POST", path, {"reason": "bored"})[0] == 400
    assert call("POST", path, {"reason": "unclear", "deeper": "x"})[0] == 400
    assert len(fake.prompts) == sent
    with conn:  # a guess isn't scored: "I don't know" can't count as a miss
        guess = conn.execute(
            "INSERT INTO steps (session_id, kind, body, card_id, served_at)"
            " VALUES (?, 'question', '{}', ?, ?)",
            (sid, step["card_id"], store.now().isoformat()),
        ).lastrowid
    assert call("POST", f"/steps/{guess}/confusing", {"reason": "unknown"})[0] == 400
    assert call("POST", "/confusions/999/card", {"index": 0})[0] == 404
    assert call("POST", "/confusions/1/card", {"index": True})[0] == 400
    # The model failing after the miss is recorded: the miss and the answer still come.
    monkeypatch.setattr(llm, "ask", lambda prompt, search=False: ({}, "fake-model"))
    status, out = call("POST", path, {"reason": "unknown"})
    assert status == 200 and out["submitted"]["reference"] and out["sections"] == []
    assert out["error"].startswith("Couldn't explain it further")
    # Try again: the same reason, now on the recorded miss, explains it and records nothing.
    monkeypatch.setattr(llm, "ask", fake)
    status, out = call("POST", path, {"reason": "unknown"})
    assert (
        status == 200 and "submitted" not in out and out["sections"][0]["kind"] == "why"
    )
    assert (
        conn.execute(
            "SELECT count(*) FROM attempts WHERE step_id = ?", (step["step_id"],)
        ).fetchone()[0]
        == 1
    )
    assert not hasattr(
        lessons, "CONFUSED_QUESTION"
    )  # the rephrase-three-ways prompt is gone


def test_a_card_that_asks_two_things_gets_its_rewording_and_a_split_flag(
    call, conn, fake
):
    """Card 25 on the live server: every rewording of a two-part card asks two things too."""
    prompt = "What does a def statement create, and when does its body run?"
    cid, sid, step = served_review(
        conn,
        prompt,
        "A function object bound to the name; when the function is called.",
    )
    path = f"/steps/{step}/confusing"
    fake.rewrites = [
        "Put plainly: what does def make, and when does its body run?",
        "What object does def create, and when does its body run?",
    ]
    out = call("POST", path, {"reason": "unclear"})[1]
    assert out["sections"] == [
        {
            "title": "Asked another way",
            "kind": "rewrite",
            "text": fake_second(),
            "note": lessons.SPLIT_NOTE,
        }
    ]
    assert conn.execute("SELECT reason FROM rewrite_flags").fetchone()[0] == "two-part"
    # The card's own question went through the same check.
    assert [
        p.split("Question: ")[1].split("\n")[0]
        for p in fake.prompts
        if p.startswith("Check one review card")
    ][-1] == prompt
    # A rewording that also gives the answer away is never shown, split or not.
    fake.rewrites = [
        "What does def create, and when? A function object bound to the name"
    ] * 2
    assert call("POST", path, {"reason": "unclear"})[0] == 409


def test_a_missed_word_is_explained_through_the_word_itself(call, conn, fake):
    """Card 306 on the live server: its "why" was a usage story that never named the word."""
    _, _, step = served_review(
        conn,
        "consort with (verb)",
        "To keep company with someone, usually said disapprovingly",
    )
    path = f"/steps/{step}/confusing"
    call("POST", path, {"reason": "unknown"})
    asked = [p for p in fake.prompts if p.startswith("Explain the answer")][-1]
    assert "Practice question: consort with (verb)" in asked and lessons.ANCHOR in asked
    call("POST", path, {"deeper": "Because lookup."})  # Closer, but still lost
    assert (
        fake.prompts[-1].startswith("Go deeper") and lessons.ANCHOR in fake.prompts[-1]
    )


def test_dont_know_has_no_wrong_section_and_an_outage_reads_plainly(
    call, conn, fake, monkeypatch
):
    cid, sid, step = served_review(
        conn,
        "Why does a rook move along files?",
        "Nothing blocks it along an open file.",
    )
    path = f"/steps/{step}/confusing"
    real, asked = fake.reply, []

    def reply(prompt, search):  # a model that writes "wrong" anyway
        if prompt.startswith("Explain the answer"):
            asked.append(prompt)
            return {
                "why": "Because lines.",
                "wrong": "You said you didn't know.",
                "background": None,
            }
        return real(prompt, search)

    fake.reply = reply
    out = call("POST", path, {"reason": "unknown"})[1]
    assert [s["kind"] for s in out["sections"]] == [
        "why"
    ]  # his answer was "I don't know"
    assert "wrong:" not in asked[0]

    def down(prompt, search=False):
        raise subprocess.TimeoutExpired("claude", 600)

    monkeypatch.setattr(llm, "ask", down)
    assert call("POST", path, {"reason": "obvious"}) == (
        409,
        {"error": lessons.MODEL_DOWN},
    )


def test_obvious_before_answering_is_refused_and_sends_nothing(call, conn, fake):
    cid, sid, step = served_review(
        conn,
        "Which rook move opens a file?",
        "Castling queenside slides it to the d-file.",
    )
    # A case built before he answers would restate the answer he hasn't seen.
    assert call("POST", f"/steps/{step}/confusing", {"reason": "obvious"}) == (
        409,
        {"error": "answer it first, then ask for a case you could get wrong"},
    )
    assert not fake.prompts


def test_the_atomicity_check_gives_its_flaws_as_data(monkeypatch):
    monkeypatch.setattr(
        llm,
        "ask",
        lambda prompt, search=False: (
            {"two_part": True, "unasked": ["b", "not a unit"]},
            "fake",
        ),
    )
    assert lessons.atomicity("Why A?", "A.", ["a", "b"], every=True) == (True, ["b"])
    monkeypatch.setattr(
        llm, "ask", lambda prompt, search=False: (["not", "an object"], "fake")
    )
    assert lessons.atomicity("Why A?", "A.", ["a"], every=True) == (
        False,
        [],
    )  # refuses nothing
    assert lessons.atomicity("Why A?", "A.", ["a"]) == (
        False,
        [],
    )  # nothing flagged: no model


def fake_second():
    return "What object does def create, and when does its body run?"


def test_an_old_database_gains_the_flag_reason_column(tmp_path):
    import sqlite3

    path = tmp_path / "old.db"
    old = sqlite3.connect(path)
    old.execute(
        "CREATE TABLE rewrite_flags (id INTEGER PRIMARY KEY, session_id INTEGER,"
        " step_id INTEGER, card_id INTEGER, created_at TEXT NOT NULL)"
    )
    old.execute("INSERT INTO rewrite_flags VALUES (1, 1, NULL, 2, 'then')")
    old.commit()
    old.close()
    conn = store.connect(path)
    assert tuple(conn.execute("SELECT * FROM rewrite_flags").fetchone()) == (
        1,
        1,
        None,
        2,
        "then",
        None,
    )
    store.connect(path)  # and again: already there


def test_this_helped_keeps_a_version_once(call, conn, fake):
    sid = lesson_session(call)
    while (step := call("POST", f"/sessions/{sid}/next")[1])["kind"] != "question":
        pass
    card = store.get_card(conn, step["card_id"])
    out = call("POST", f"/steps/{step['step_id']}/confusing", {"reason": "unclear"})[1]
    deeper = call("POST", f"/steps/{step['step_id']}/confusing", {"deeper": "x"})[1]
    for _ in range(2):  # a second tap saves nothing more
        assert call(
            "POST", f"/confusions/{out['confusion_id']}/helped", {"index": 0}
        ) == (200, {"helped": True})
    call("POST", f"/confusions/{deeper['confusion_id']}/helped", {"index": 0})
    assert [
        tuple(r)
        for r in conn.execute(
            "SELECT step_id, card_id, kind, text FROM helped ORDER BY confusion_id"
        )
    ] == [
        (
            None,
            card["id"],
            "rewrite",
            "Say you rebind it: which function do later calls run?",
        ),
        (None, card["id"], "deeper", "Step one, step two."),
    ]
    assert tuple(store.get_card(conn, card["id"])) == tuple(
        card
    )  # text and schedule as they were
    assert (
        call("POST", f"/confusions/{out['confusion_id']}/helped", {"index": 1})[0]
        == 404
    )
    assert call("POST", "/confusions/999/helped", {"index": 0})[0] == 404
    assert (
        call("POST", f"/confusions/{out['confusion_id']}/helped", {"index": "1"})[0]
        == 400
    )


def test_i_dont_get_this_errors_and_a_failed_generation_still_flags(
    call, conn, fake, monkeypatch
):
    sid = lesson_session(call)
    explain = call("POST", f"/sessions/{sid}/next")[1]["step_id"]
    assert call("POST", "/steps/9999/confusing")[0] == 404
    assert call("POST", f"/steps/{explain}/confusing", {"deeper": 5})[0] == 400
    assert call("POST", f"/steps/{explain}/confusing", {"question": "  "})[0] == 400
    assert (
        call("POST", f"/steps/{explain}/confusing", {"deeper": "a", "question": "b"})[0]
        == 400
    )
    with conn:  # a guess isn't scored: its next card teaches it
        guess = conn.execute(
            "INSERT INTO steps (session_id, kind, body, card_id) VALUES"
            " (?, 'question', '{}', 1)",
            (sid,),
        ).lastrowid
    assert call("POST", f"/steps/{guess}/confusing")[0] == 400
    monkeypatch.setattr(llm, "ask", lambda prompt, search=False: ({}, "fake-model"))
    assert call("POST", f"/steps/{explain}/confusing")[0] == 500
    assert [
        tuple(r) for r in conn.execute("SELECT step_id, reply FROM confusions")
    ] == [(explain, None)]
    assert conn.execute("SELECT count(*) FROM rewrite_flags").fetchone()[0] == 1


def served_review(conn, prompt, answer):
    """A due review card served in a new session: its step id and the session's."""
    cid = store.add_card(conn, prompt, answer, "test", idea_units=["it"])
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=30), origin="lesson"
    )
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    assert step["card_id"] == cid
    return cid, sid, step["step_id"]


def test_history_from_a_step_recovery_deleted_never_moves_to_the_step_reusing_its_id(
    conn, monkeypatch
):
    def ask(prompt, search=False):
        if "Practice question:" not in prompt:  # the atomicity check: no flaws
            return {}, "fake-model"
        about = (
            "rooks"
            if "rooks" in prompt.split("Practice question:")[1][:80]
            else "bishops"
        )
        return {
            "rewrite": f"About {about}.",
            "explanation": f"More on {about}.",
        }, "fake-model"

    monkeypatch.setattr(llm, "ask", ask)
    a, sid, step = served_review(
        conn, "How do rooks move in chess?", "Along ranks and files."
    )
    old, _ = lessons.confused(conn, step, reason="unclear")
    session.end(conn, sid)
    session.recover(
        conn
    )  # the unanswered review step goes back in the queue: taken back
    b = store.add_card(
        conn, "How do bishops move?", "Diagonally.", "test", idea_units=["it"]
    )
    sid2 = session.start(conn)
    with conn:
        reused = conn.execute(
            "INSERT INTO steps (session_id, kind, card_id, served_at)"
            " VALUES (?, 'question', ?, ?)",
            (sid2, b, store.now().isoformat()),
        ).lastrowid
    assert reused != step  # its id is kept, never handed to another card (#47)
    prompts = []
    monkeypatch.setattr(
        llm,
        "ask",
        lambda prompt, search=False: (prompts.append(prompt), ask(prompt))[1],
    )
    new, _ = lessons.confused(conn, reused, question="Why diagonal?")
    assert "rooks" not in prompts[-1]  # card A's versions stay with card A
    lessons.helped(conn, old, 0)
    lessons.helped(conn, new, 0)
    assert [
        tuple(r)
        for r in conn.execute("SELECT card_id, text FROM helped ORDER BY confusion_id")
    ] == [(a, "About rooks."), (b, "More on bishops.")]
    assert sorted(
        tuple(r)
        for r in conn.execute("SELECT session_id, step_id, card_id FROM rewrite_flags")
    ) == [(sid, None, a), (sid2, None, b)]


def test_one_flag_per_card_or_explanation_step_per_session_is_enforced(conn):
    import sqlite3

    at = store.now().isoformat()
    sid = session.start(conn)
    for row in [(sid, None, 1), (sid, 7, None)]:
        conn.execute(
            "INSERT INTO rewrite_flags (session_id, step_id, card_id, created_at)"
            " VALUES (?,?,?,?)",
            (*row, at),
        )
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO rewrite_flags (session_id, step_id, card_id, created_at)"
                " VALUES (?,?,?,?)",
                (*row, at),
            )


def test_a_version_that_gives_the_answer_away_before_answering_is_dropped(
    call, conn, fake, monkeypatch
):
    cid, sid, step = served_review(
        conn,
        "Why do rooks attack along open files?",
        "Nothing blocks the rook along an open file.",
    )
    leak = "Nothing blocks the rook along an open file, right?"
    monkeypatch.setattr(
        llm,
        "ask",
        lambda prompt, search=False: (
            {"rewrite": leak, "explanation": leak},
            "fake-model",
        ),
    )
    for body in (
        {"reason": "unclear"},
        {"deeper": "Picture a hallway."},
        {"question": "Which files?"},
    ):
        assert call("POST", f"/steps/{step}/confusing", body) == (
            409,
            {"error": "Couldn't rephrase without giving it away."},
        )


FIXTURES = Path(__file__).parent / "fixtures"


def wav(seconds=1.0, amplitude=8000, rate=16000, channels=1):
    """Someone reading aloud, looped and scaled to a peak of `amplitude` (silence at 0), as
    WAV bytes. The clip is 2.5 s of "Christmas Bells" (Longfellow) read by pkolter for LibriVox,
    public domain: archive.org/details/short_poetry_001_librivox, from 20.1 s in."""
    import array
    import io
    import wave

    said = speech.pcm((FIXTURES / "librivox-christmas-bells.wav").read_bytes())
    peak = max(map(abs, said))
    samples = array.array(
        "h",
        (
            int(amplitude * said[i % len(said)] / peak)
            for i in range(int(seconds * rate))
            for _ in range(channels)
        ),
    )
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(samples.tobytes())
    return buf.getvalue()


def segment(text, no_speech=0.01, compression=1.3, start=0.0, end=30.0, logprob=-0.2):
    return {
        "text": text,
        "no_speech_prob": no_speech,
        "compression_ratio": compression,
        "start": start,
        "end": end,
        "avg_logprob": logprob,
    }


def transcribe(call, step_id, audio):
    return call(
        "POST", f"/steps/{step_id}/transcribe", audio, {"Content-Type": "audio/wav"}
    )


def first_question(call):
    sid = lesson_session(call)
    while (step := call("POST", f"/sessions/{sid}/next")[1])[
        "kind"
    ] != "question" or step["guess"]:
        pass
    return step


def test_transcribe_a_spoken_answer_with_a_vocabulary_prompt(call, conn, monkeypatch):
    step = first_question(call)
    heard = []

    def whisper(samples, prompt):
        heard.append((len(samples), prompt))
        return [segment(" Calls look it up"), segment(" when they run.")]

    monkeypatch.setattr(speech, "whisper", whisper)
    assert transcribe(call, step["step_id"], wav(2.0)) == (
        200,
        {"text": "Calls look it up when they run."},
    )
    [(samples, prompt)] = heard
    assert samples == 32000
    # The question, then its item's cards less the answer's "variable" and "name" (its
    # "the", "a" and "object" are the question's own).
    assert (
        store.get_card(conn, step["card_id"])["answer"]
        == "A variable binding from the name to that object."
    )
    assert prompt == (
        "What does a def statement create besides the function object?"
        " In Python a function is just a bound to a function object."
        " Rebinding the makes later lookups find the new object."
    )


def test_silence_is_empty_without_calling_whisper(call):
    step = first_question(call)  # the conftest stub fails the test if Whisper runs
    for quiet in (wav(5.0, amplitude=0), wav(5.0, amplitude=60)):  # silence, room noise
        assert transcribe(call, step["step_id"], quiet) == (200, {"text": ""})


def test_segments_whisper_marks_as_invented_are_dropped(call, monkeypatch):
    step = first_question(call)
    monkeypatch.setattr(
        speech,
        "whisper",
        lambda samples, prompt: [
            segment(" Thank you.", no_speech=0.9, logprob=-1.4),
            segment(" Calls look it up."),
            segment(
                " late.", no_speech=0.65, logprob=-0.3
            ),  # sure of itself: Whisper keeps it
            segment(" up up up up up up up up up up", compression=3.1),
        ],
    )
    assert transcribe(call, step["step_id"], wav())[1] == {
        "text": "Calls look it up. late."
    }
    monkeypatch.setattr(
        speech,
        "whisper",
        lambda samples, prompt: [segment(" You", no_speech=0.8, logprob=-1.2)],
    )
    assert transcribe(call, step["step_id"], wav())[1] == {"text": ""}


def test_vocabulary_prompt_stays_under_whispers_limit():
    from mlx_whisper.tokenizer import get_tokenizer  # the tokenizer only, not the model

    tokens = get_tokenizer(True, num_languages=100).encode
    prose = ["Rebinding a name changes what later lookups find. " * 40]
    prompt = speech.vocabulary(
        "Why does rebinding matter?", prose, "Lookups happen late."
    )
    assert (
        prompt.startswith("Why does rebinding matter?") and "Rebinding a name" in prompt
    )
    assert "lookups" not in prompt.lower()  # in the answer, not the question
    code = ["os.dup2(w_fd, 1); os.execve('/bin/ls', ['ls'], env); FD_CLOEXEC " * 40]
    for cards in (prose, code):
        prompt = speech.vocabulary("Why?", cards, "")
        assert 200 < len(tokens(" " + prompt)) <= 223  # Whisper keeps the last 223


def test_transcribe_errors(call, conn, monkeypatch, capsys):
    step = first_question(call)
    path = step["step_id"]

    def broken(samples, prompt):
        raise RuntimeError("model weights missing")

    monkeypatch.setattr(speech, "whisper", broken)
    status, out = transcribe(call, path, wav())
    # He learns it failed; the cause goes to the server's log, not to the phone.
    assert (status, out) == (502, {"error": "transcription failed; try again"})
    assert "model weights missing" in capsys.readouterr().err
    assert transcribe(call, 9999, wav())[0] == 404
    assert transcribe(call, path, b"not a wav")[0] == 400
    assert transcribe(call, path, wav(rate=44100))[0] == 400
    assert transcribe(call, path, wav(channels=2))[0] == 400
    assert call("POST", f"/steps/{path}/transcribe", {"audio": "x"})[0] == 415
    assert call("POST", "/sessions", wav(), {"Content-Type": "audio/wav"})[0] == 415
    explain = conn.execute("SELECT id FROM steps WHERE kind = 'explain'").fetchone()[0]
    assert transcribe(call, explain, wav())[0] == 400  # only a question takes an answer
    with conn:  # a question whose card is gone
        orphan = conn.execute(
            "INSERT INTO steps (kind, card_id) VALUES ('question', 9999)"
        ).lastrowid
    assert transcribe(call, orphan, wav())[0] == 404
    # A long answer is bigger than a JSON body may be, up to its own limit.
    assert transcribe(call, path, wav(40.0, amplitude=0)) == (200, {"text": ""})
    import http.client

    c = http.client.HTTPConnection("127.0.0.1", call.port)
    c.request(
        "POST",
        f"/steps/{path}/transcribe",
        headers={"Content-Type": "audio/wav", "Content-Length": str(api.MAX_AUDIO + 1)},
    )
    assert c.getresponse().status == 413


def test_a_segment_over_a_pause_is_dropped(call, monkeypatch):
    step = first_question(call)
    talk, pause = wav(1.0), wav(4.0, amplitude=0)
    clip = talk[:44] + talk[44:] + pause[44:] + talk[44:]  # speech, 4 s pause, speech
    clip = (
        clip[:4]
        + (len(clip) - 8).to_bytes(4, "little")
        + clip[8:40]
        + (len(clip) - 44).to_bytes(4, "little")
        + clip[44:]
    )
    monkeypatch.setattr(
        speech,
        "whisper",
        lambda samples, prompt: [
            segment(" Calls look it up", start=0.0, end=1.2),
            segment(" Thank you.", start=1.5, end=4.8),  # Whisper's, over the pause
            segment(" when they run.", start=4.8, end=6.0),
        ],
    )
    assert transcribe(call, step["step_id"], clip)[1] == {
        "text": "Calls look it up when they run."
    }
    # Loud all through, but only 0.16 s of whole frames lie inside 1.01 to 1.19 s.
    monkeypatch.setattr(
        speech,
        "whisper",
        lambda samples, prompt: [
            segment(" Calls", start=0.0, end=1.0),
            segment(" up", start=1.01, end=1.19),
        ],
    )
    assert transcribe(call, step["step_id"], wav(2.0))[1] == {"text": "Calls"}


def wav_chunks(fmt_tag=0xFFFE, subformat=1, extra=b"FLLR\x08\x00\x00\x00" + bytes(8)):
    """A WAV built by hand: WAVE_FORMAT_EXTENSIBLE by default, with a chunk to skip."""
    import struct

    data = wav(1.0)[44:]
    fmt = struct.pack("<HHIIHH", fmt_tag, 1, 16000, 32000, 2, 16)
    if fmt_tag == 0xFFFE:
        guid = struct.pack("<I", subformat) + bytes.fromhex("000010008000 00aa00389b71")
        fmt += struct.pack("<HHI", 22, 16, 4) + guid
    body = (
        b"WAVE"
        + b"fmt "
        + struct.pack("<I", len(fmt))
        + fmt
        + extra
        + b"data"
        + struct.pack("<I", len(data))
        + data
    )
    return b"RIFF" + struct.pack("<I", len(body)) + body


def test_wav_written_by_apple_and_extensible_wav_are_read(call, monkeypatch):
    step = first_question(call)
    heard = []
    monkeypatch.setattr(
        speech,
        "whisper",
        lambda samples, prompt: heard.append(len(samples)) or [segment(" heard")],
    )
    # AVAudioFile with Recorder.swift's settings: JUNK and FLLR chunks around fmt.
    apple = (FIXTURES / "avaudiofile-tone.wav").read_bytes()
    assert len(speech.pcm(apple)) == 16000
    # It is a loud steady tone, which Whisper once heard words in (#9).
    assert transcribe(call, step["step_id"], apple) == (200, {"text": ""})
    # AVAudioRecorder's own header, from a Mac with no input: no samples, so silence.
    empty = (FIXTURES / "avaudiorecorder-empty.wav").read_bytes()
    assert transcribe(call, step["step_id"], empty) == (200, {"text": ""})
    assert transcribe(call, step["step_id"], wav_chunks()) == (200, {"text": "heard"})
    assert heard == [16000]
    assert transcribe(call, step["step_id"], wav_chunks(subformat=3))[0] == 400  # float
    assert transcribe(call, step["step_id"], wav_chunks(fmt_tag=3))[0] == 400
    assert transcribe(call, step["step_id"], wav_chunks()[:30])[0] == 400  # cut short


def test_vocabulary_leaves_out_answer_words_inside_code_and_inflections():
    prompt = speech.vocabulary(
        "How do you send a child process stdout to a pipe?",
        [
            "Call os.dup2(w, 1) before os.execve(...).",
            "The lookup happens at call time.",
            "It is copy-on-write.",
        ],
        "dup2 the write end onto fd 1, then execve; lookups late; copy on write",
    )
    # "1)" stays: an answer word under 3 letters leaves nothing out.
    assert prompt == (
        "How do you send a child process stdout to a pipe? Call 1) before"
        " happens at call time. It is"
    )


@pytest.mark.parametrize(
    "answer, card, kept",
    [
        ("make a copy", "It makes a copy and copies pages.", "It a and pages."),
        (
            "close the file, write, cache",
            "It closes, closed, writing, writes, cached and caches.",
            "It and",
        ),
        ("reference counting", "References are counted.", "are counted."),
        ("use", "It used them.", "It them."),
        ("execute", "It executes it.", "It it."),
    ],
)
def test_vocabulary_leaves_out_other_forms_of_answer_words(answer, card, kept):
    assert speech.vocabulary("Why?", [card], answer) == f"Why? {kept}"


def test_get_session_tells_a_missing_session_from_an_ended_one(call):
    """The app drops a saved session only when the server no longer has it."""
    sid = call("POST", "/sessions", {})[1]["session_id"]
    assert call("GET", f"/sessions/{sid}") == (200, {"session_id": sid, "ended": False})
    call("POST", f"/sessions/{sid}/end")
    assert call("GET", f"/sessions/{sid}") == (200, {"session_id": sid, "ended": True})
    # Its own error, unlike any other 404, say an unknown route.
    assert call("GET", f"/sessions/{sid + 1}") == (404, {"error": "no such session"})
    assert call("GET", "/nowhere") == (404, {"error": "not found"})


def test_glossary_terms_are_added_edited_and_listed(call):
    status, out = call(
        "POST", "/glossary", {"term": "Closure", "definition": "Keeps its scope."}
    )
    assert status == 201
    tid = out["term_id"]
    assert call("POST", "/glossary", {"term": "closure", "definition": "x"})[0] == 409
    assert call("POST", "/glossary", {"term": "Closure"})[0] == 400  # no definition
    assert call("POST", f"/glossary/{tid}", {"aliases": "closures"})[0] == 400
    assert call("POST", f"/glossary/{tid}", {"aliases": [" "]})[0] == 400
    assert call("POST", "/glossary", {"term": " closure ", "definition": "x"})[0] == 409
    assert call("POST", f"/glossary/{tid}", {"color": "red"})[0] == 400
    assert call("POST", f"/glossary/{tid + 1}", {"definition": "x"})[0] == 404
    assert call(
        "POST", f"/glossary/{tid}", {"aliases": ["closures"], "example": "f()"}
    ) == (200, {"term_id": tid})
    assert call("GET", "/glossary") == (
        200,
        {
            "terms": [
                {
                    "key": f"g{tid}",
                    "id": tid,
                    "term": "Closure",
                    "aliases": ["closures"],
                    "definition": "Keeps its scope.",
                    "example": "f()",
                }
            ]
        },
    )


def test_cards_and_concepts_are_readable(call, conn):
    a = store.add_card(
        conn, "What does a closure keep?", "Its scope's variables", "src"
    )
    b = store.add_card(conn, "What is a decorator?", "A function wrapper", "src")
    status, out = call("GET", "/cards?q=closure")
    assert status == 200 and [c["card_id"] for c in out["cards"]] == [a]
    assert [c["card_id"] for c in call("GET", "/cards?limit=1")[1]["cards"]] == [b]
    assert call("GET", "/cards?q=x_y")[1]["cards"] == []  # no LIKE wildcards
    c = store.add_card(conn, "Who founded Über?", "x", "src")
    assert [r["card_id"] for r in call("GET", "/cards?q=%C3%9Cber")[1]["cards"]] == [c]
    assert call("GET", f"/cards/{a}")[1]["answer"] == "Its scope's variables"
    assert call("GET", f"/cards/{c + 1}")[0] == 404
    conn.execute(
        "INSERT INTO concepts VALUES ('Closures', 'known', 'x'), ('Monads', 'learnable', 'x')"
    )
    conn.commit()
    assert call("GET", "/concepts?state=known") == (
        200,
        {"concepts": [{"name": "Closures", "state": "known"}]},
    )
    assert len(call("GET", "/concepts")[1]["concepts"]) == 2


def test_a_served_question_names_its_spoiling_terms(call, conn):
    t0 = store.now() - timedelta(days=3)
    cid = store.add_card(
        conn, "What does a closure keep?", "The variables of its scope", "src"
    )
    store.record_review(conn, cid, Rating.Good, "", at=t0, origin="lesson")
    keep = call(
        "POST",
        "/glossary",
        {"term": "Closure", "definition": "A function bundled with what it captured."},
    )[1]["term_id"]
    spoil = call(
        "POST", "/glossary", {"term": "Scope", "definition": "Where a name is visible."}
    )[1]["term_id"]
    sid = call("POST", "/sessions", {})[1]["session_id"]
    step = call("POST", f"/sessions/{sid}/next")[1]
    assert step["card_id"] == cid and step["spoilers"] == [f"g{spoil}"]
    assert f"g{keep}" not in step["spoilers"]
    # The terms its spoilers were judged on, so a page open since before an edit shows those.
    assert step["glossary"] == call("GET", "/glossary")[1]["terms"]


def test_version_is_pyprojects(call):
    with open(Path(__file__).parents[1] / "pyproject.toml", "rb") as f:
        want = tomllib.load(f)["project"]["version"]
    assert call("GET", "/version") == (200, {"version": want})


def test_an_answer_right_under_a_second_reading_flags_its_card_and_the_rewording_names_it(
    call, conn, fake
):
    """Issue 58: a question that reads two ways grades the other reading's answer Hard and
    flags the card with that reading; "Asked another way" is told to name what was
    ambiguous and to rule that reading out."""
    step = first_question(call)
    sid, path = step["session_id"], f"/steps/{step['step_id']}/confusing"
    reading = (
        '"later calls" can mean calls made through a name bound before the rebinding.'
    )
    fake.other_reading = reading
    aid = call(
        "POST",
        f"/sessions/{sid}/attempts",
        {
            "step_id": step["step_id"],
            "answer": "they still run the old one",
            "client": {},
        },
    )[1]["attempt_id"]
    graded(call, aid)
    proposed, reason = conn.execute(
        "SELECT proposed, reason FROM attempts WHERE id = ?", (aid,)
    ).fetchone()
    assert proposed == Rating.Hard and reason.startswith(
        f"Right under another reading: {reading}"
    )
    flag = (sid, None, step["card_id"], grading.SECOND_READING + reading)
    assert [
        tuple(f)
        for f in conn.execute(
            "SELECT session_id, step_id, card_id, reason FROM rewrite_flags"
        )
    ] == [flag]
    # He says it's unclear: the rewording names the intended referent and rules out the
    # reading his answer took; the flag keeps the reading, which says more than "unclear".
    out = call("POST", path, {"reason": "unclear"})[1]
    assert out["sections"][0]["title"] == "Asked another way"
    reword = next(p for p in reversed(fake.prompts) if p.startswith("Reword"))
    assert f"Read another way, an answer was right: {reading}" in reword
    assert "names the intended one outright" in reword
    assert "(which approach, which code, which version, which step)" in reword
    assert [
        tuple(f)
        for f in conn.execute(
            "SELECT session_id, step_id, card_id, reason FROM rewrite_flags"
        )
    ] == [flag]


def test_a_rewording_with_no_second_reading_still_names_what_was_ambiguous(call, fake):
    step = first_question(call)
    call("POST", f"/steps/{step['step_id']}/confusing", {"reason": "unclear"})
    reword = next(p for p in reversed(fake.prompts) if p.startswith("Reword"))
    assert (
        "names the intended one outright" in reword and "Read another way" not in reword
    )


DEF = "What does a def statement create, and when does its body run?"
DEF_READING = '"when" can mean when def runs; the answer took it that way.'
TWO_PART_REWORDS = [
    "Put plainly: what does def make, and when does its body run?",
    "What object does def create, and when does its body run?",
]


def answer(call, sid, step, text):
    return graded(
        call,
        call(
            "POST",
            f"/sessions/{sid}/attempts",
            {"step_id": step, "answer": text, "client": {}},
        )[1]["attempt_id"],
    )


def flag_marks(conn):
    return [r.split("\n") for (r,) in conn.execute("SELECT reason FROM rewrite_flags")]


def last_reword(fake):
    return next(p for p in reversed(fake.prompts) if p.startswith("Reword"))


def test_a_later_two_part_tap_keeps_a_recorded_reading(call, conn, fake):
    """PR 63 review: an "unclear" tap that finds the card two-part adds that mark; the
    reading stays on the flag, and later rewordings still rule it out."""
    _, sid, step = served_review(
        conn, DEF, "A function object bound to the name; when the function is called."
    )
    fake.other_reading = DEF_READING
    answer(call, sid, step, "an object, at definition time")
    fake.rewrites = list(TWO_PART_REWORDS)
    out = call("POST", f"/steps/{step}/confusing", {"reason": "unclear"})[1]
    assert out["sections"][0]["note"] == lessons.SPLIT_NOTE
    assert flag_marks(conn) == [[grading.SECOND_READING + DEF_READING, "two-part"]]
    call("POST", f"/steps/{step}/confusing", {"reason": "unclear"})
    assert f"Read another way, an answer was right: {DEF_READING}" in last_reword(fake)
    assert flag_marks(conn) == [[grading.SECOND_READING + DEF_READING, "two-part"]]


def test_a_second_reading_keeps_an_earlier_two_part_mark(call, conn, fake):
    _, sid, step = served_review(
        conn, DEF, "A function object bound to the name; when the function is called."
    )
    fake.rewrites = list(TWO_PART_REWORDS)
    call("POST", f"/steps/{step}/confusing", {"reason": "unclear"})
    assert flag_marks(conn) == [["two-part"]]
    fake.other_reading = DEF_READING
    answer(call, sid, step, "an object, at definition time")
    assert flag_marks(conn) == [["two-part", grading.SECOND_READING + DEF_READING]]


def test_a_retrys_second_reading_keeps_the_first(call, conn, fake):
    """He regrades a reading's Hard to Again; the retry's answer is right under another
    reading still. The session's one flag keeps both, and a rewording rules out both."""
    cid, sid, step = served_review(
        conn,
        "Which function do later calls run after rebinding?",
        "The new one, looked up by name.",
    )
    fake.other_reading = "reading A"
    aid = answer(call, sid, step, "the old one")["attempt_id"]
    call("POST", f"/attempts/{aid}/grade", {"grade": "again"})
    fake.other_reading = "reading B"
    while (nxt := call("POST", f"/sessions/{sid}/next")[1]).get("card_id") != cid:
        assert nxt.get("kind") == "question", (
            nxt
        )  # only other cards come before the retry
        answer(call, sid, nxt["step_id"], "x")
    answer(call, sid, nxt["step_id"], "the old one")
    assert flag_marks(conn) == [
        [grading.SECOND_READING + "reading A", grading.SECOND_READING + "reading B"]
    ]
    call("POST", f"/steps/{nxt['step_id']}/confusing", {"reason": "unclear"})
    assert (
        "Read another way, an answer was right: reading A\n"
        "Read another way, an answer was right: reading B"
    ) in last_reword(fake)


def test_a_new_card_right_only_under_another_reading_is_asked_again(call, conn, fake):
    """A lesson card not yet scheduled: Hard, the question's fault, but no graduation on
    it; a retry comes in the same session, as for a miss."""
    step = first_question(call)
    sid, cid = step["session_id"], step["card_id"]
    fake.other_reading = '"later calls" can mean calls through a name bound before.'
    aid = answer(call, sid, step["step_id"], "they still run the old one")["attempt_id"]
    call("POST", f"/sessions/{sid}/next")  # moves on: the grade applies
    session.drain()
    att = conn.execute("SELECT * FROM attempts WHERE id = ?", (aid,)).fetchone()
    assert (att["proposed"], att["final"], att["settled"]) == (
        Rating.Hard,
        Rating.Hard,
        1,
    )
    assert att["review_log_id"] is None and att["retry_step_id"] is not None
    assert (
        conn.execute(
            "SELECT count(*) FROM review_logs WHERE card_id = ?", (cid,)
        ).fetchone()[0]
        == 0
    )
    assert store.get_card(conn, cid)["fsrs_card"] is None
