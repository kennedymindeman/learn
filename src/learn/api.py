"""JSON HTTP API over the session engine, stdlib only. No auth: bind to localhost or the tailnet."""

import hmac
import json
import math
import re
import sqlite3
import threading
import traceback
import urllib.parse
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from importlib.metadata import version

from learn import (
    courses,
    drafts,
    lessons,
    llm,
    lookups,
    reading,
    repairs,
    session,
    speech,
    store,
    streak,
    taps,
)

ROUTES = []
HOME_ROUTES = []
# Pages that drive a session as soon as they load: served only by a session's own server
# (`learn lesson`, `learn review`), behind its token, never by `learn serve`.
SESSION_ROUTES = []
MAX_BODY = 1 << 20  # bytes
MAX_AUDIO = 10 << 20  # bytes of 16 kHz mono WAV: about five minutes
NO_SESSION = "no such session"  # GET /sessions/{id}'s 404, the app's sign it was lost


def route(method, pattern, ctype="application/json", table=ROUTES):
    def wrap(fn):
        table.append((method, re.compile(f"^{pattern}$"), fn, ctype))
        return fn

    return wrap


@route("POST", "/lessons")
def post_lesson(conn, body):
    """Generation takes minutes, so it runs in the background; poll GET /lessons/{id}.
    {"continue_from": id} instead teaches the pieces that lesson left over. A client's
    "request_id" makes a resent request return the lesson it began."""
    lesson = body.get("continue_from")
    if "continue_from" in body and (
        not isinstance(lesson, int) or isinstance(lesson, bool)
    ):
        raise ValueError("continue_from must be a lesson id")
    token = body.get("request_id")
    if token is not None and not isinstance(token, str):
        raise ValueError("request_id must be a string")
    if "continue_from" in body:
        lesson_id, new = lessons.begin_once(
            conn, continue_from=body["continue_from"], token=token
        )
    else:
        if not isinstance(body.get("target"), str) or not body["target"].strip():
            raise ValueError("target is required")
        if not isinstance(body.get("context", ""), str):
            raise ValueError("context must be a string")
        lesson_id, new = lessons.begin_once(
            conn, body["target"], body.get("context", ""), token=token
        )
    if not new:  # a resent request, another device: the lesson already begun
        status = conn.execute(
            "SELECT status FROM lessons WHERE id = ?", (lesson_id,)
        ).fetchone()[0]
        return 200, {"lesson_id": lesson_id, "status": status}
    path = store.db_path_of(conn)
    threading.Thread(target=_generate, args=(path, lesson_id), daemon=True).start()
    return 202, {"lesson_id": lesson_id, "status": "generating"}


def _generate(path, lesson_id):
    conn = store.connect(path)
    try:
        lessons.build(conn, lesson_id)
    except Exception:
        pass  # build() recorded the failure on the lesson
    finally:
        conn.close()


@route("GET", r"/lessons/(\d+)")
def get_lesson(conn, body, lesson_id):
    row = conn.execute(
        "SELECT id, status, error FROM lessons WHERE id = ?", (int(lesson_id),)
    ).fetchone()
    if row is None:
        raise KeyError(lesson_id)
    return 200, {
        "lesson_id": row["id"],
        "status": row["status"],
        "error": row["error"],
        "leftover_pieces": lessons.leftover_pieces(conn, row["id"]),
        "follow_up": lessons.follow_up_of(conn, row["id"]),
        "opens": session.opens(conn, row["id"]),
    }


def lesson_page(conn, lesson_id):
    """What the lesson page shows: GET /lessons/{id}, the title, the items and the steps in
    order. A question step carries its card; a guess's body holds its {options, answer}."""
    out = get_lesson(conn, {}, lesson_id)[1]
    out["title"] = conn.execute(
        "SELECT target FROM lessons WHERE id = ?", (lesson_id,)
    ).fetchone()[0]
    if (
        "items" not in out
    ):  # a lesson from before items had a running example and glossary
        out["items"] = [
            {"item_id": r["id"], "title": r["title"], "kind": r["kind"]}
            | ({"diagram": r["diagram"]} if r["diagram"] else {})
            for r in conn.execute(
                "SELECT id, title, kind, diagram FROM items"
                " WHERE lesson_id = ? ORDER BY idx",
                (lesson_id,),
            )
        ]
    out["steps"] = []
    for r in conn.execute(
        "SELECT s.*, c.prompt, c.kind AS type, c.options, c.answer,"
        " c.explanation, c.source_url, c.source_span FROM steps s"
        " LEFT JOIN cards c ON c.id = s.card_id WHERE s.lesson_id = ?"
        " ORDER BY s.pos",
        (lesson_id,),
    ):
        if session._old_guess(conn, r):  # sessions skip these too
            continue
        step = {
            "step_id": r["id"],
            "item_id": r["item_id"],
            "final_block": bool(r["final_block"]),
            "kind": r["kind"],
            "body": r["body"],
        }
        if r["diagram"]:  # this card's own diagram, shown over its item's
            step["diagram"] = r["diagram"]
        if r["kind"] == "question":
            step |= {
                k: r[k]
                for k in (
                    "prompt",
                    "type",
                    "answer",
                    "explanation",
                    "source_url",
                    "source_span",
                )
            }
            step["options"] = json.loads(r["options"] or "null")
        out["steps"].append(step)
    return out


@route("GET", "/", table=HOME_ROUTES)
def home(conn, body):
    due = session.reviews_due(conn)
    lesson = session.lesson_bar(conn)
    # The running-session estimate excludes questions reclaimed on the next start.
    minutes = math.ceil(due * session.question_seconds(conn) / 60) if due else 0
    return _page(
        {
            "title": "Learn",
            "items": [],
            "steps": [],
            "reviews_due": due,
            "review_minutes": minutes,
            "lesson_opens": lesson["opens"] if lesson else None,
        }
    )


@route("GET", r"/lessons/(\d+)/page")
def get_lesson_page(conn, body, lesson_id):
    """The lesson as one self-contained HTML page, one card at a time."""
    return _page(lesson_page(conn, int(lesson_id)))


@route("GET", r"/lessons/(\d+)/page", table=SESSION_ROUTES)
def run_lesson_page(conn, body, lesson_id):
    """The lesson page running session ?session=id: answers, grades and "I don't get
    this", through the session endpoints below."""
    return _page(
        lesson_page(conn, int(lesson_id))
        | {"session": int(body["session"]), "glossary": store.glossary(conn)}
    )


@route("GET", "/review/page", table=SESSION_ROUTES)
def run_review_page(conn, body):
    """The lesson page running session ?session=id, which has no lesson of its own: due
    reviews, then unfinished lesson cards."""
    return _page(
        {
            "title": "Review",
            "items": [],
            "steps": [],
            "session": int(body["session"]),
            "glossary": store.glossary(conn),
        }
    )


@route("GET", "/course", table=HOME_ROUTES)
def get_course(conn, body):
    return 200, courses.button(store.today(conn))


@route("GET", courses.PAGE, table=HOME_ROUTES)
def course_page(conn, body):
    return _page(courses.overview(store.today(conn)), "course_page.html")


def _page(data, name="lesson_page.html"):
    page = resources.files("learn").joinpath(name).read_text(encoding="utf-8")
    return 200, page.replace("/*DATA*/", json.dumps(data).replace("<", "\\u003c"))


def _checked_card(body):
    for f in ("prompt", "answer", "source"):
        if not isinstance(body.get(f), str) or not body[f].strip():
            raise ValueError("prompt, answer and source are required strings")
    units = body.get("idea_units", [])
    if not isinstance(units, list) or not all(isinstance(u, str) for u in units):
        raise ValueError("idea_units must be a list of strings")
    units = lessons.approved_units(body["prompt"], body["answer"], units)
    return {
        "prompt": body["prompt"],
        "answer": body["answer"],
        "source": body["source"],
        "idea_units": units,
        "notes": str(body.get("notes", "")),
    }


@route("POST", "/drafts", table=HOME_ROUTES)
def post_draft(conn, body):
    return 201, drafts.create(conn, _checked_card(body))


DRAFT = r"/drafts/([a-f0-9]{32})"


@route("GET", DRAFT + "/page", table=HOME_ROUTES)
def draft_page(conn, body, token):
    return 200, resources.files("learn").joinpath("draft_page.html").read_text(
        encoding="utf8"
    )


@route("GET", DRAFT, table=HOME_ROUTES)
def get_draft(conn, body, token):
    return 200, drafts.view(conn, token)


@route("POST", DRAFT + "/attempt", table=HOME_ROUTES)
def practice_draft(conn, body, token):
    return 200, drafts.attempt(conn, token, body.get("given"))


@route("POST", DRAFT + "/(save|skip|edit)", table=HOME_ROUTES)
def decide_draft(conn, body, token, action):
    return 200, drafts.decide(conn, token, action)


@route("POST", "/cards")
def post_card(conn, body):
    """An agent posts a card the learner approved; it enters reviews like an import."""
    cid = store.add_approved_card(conn, **_checked_card(body))
    if cid is None:
        raise LookupError("a card with this source and prompt already exists")
    return 201, {"card_id": cid}


@route("POST", r"/cards/(\d+)")
def post_card_edit(conn, body, card_id):
    """The learner edits a card, say from the review screen. A changed question or answer
    resets its schedule (see store.edit_card). After a tap (taps.py) the app's form holds
    the short option, so an edit of the answer is refused unless `"full_answer": true` says
    the client had the card's own answer."""
    card = store.get_card(conn, int(card_id))
    if card is None:
        raise KeyError(card_id)
    body = {
        k: v for k, v in body.items() if k != "timezone"
    }  # every endpoint takes one
    full = body.pop("full_answer", False)
    if not isinstance(full, bool):
        raise ValueError("full_answer must be true or false")
    if not body or set(body) - set(store.EDITABLE):
        raise ValueError(f"send one or more of {', '.join(store.EDITABLE)}")
    # A field sent back unchanged isn't an edit. He edits a book card as he sees it, in his
    # copy's numbering: unchanged text keeps its stored chapter tokens, and an edit gets its
    # chapter labels back as tokens, so store.edit_card compares like with like.
    shown = reading.shown(conn, card)
    seen = dict(
        shown, **{f: json.loads(shown[f] or "null") for f in ("options", "idea_units")}
    )
    body = {f: v for f, v in body.items() if v != seen[f]}
    if shown is not card:  # a book card
        body = reading.stored(conn, card, body)
    if not body:
        return 200, {"card_id": card["id"], "version": card["version"], "reset": False}
    strings = lambda v: isinstance(v, list) and all(isinstance(x, str) for x in v)
    for f, v in body.items():
        if f in ("idea_units", "options"):
            if not strings(v) and not (f == "options" and v is None):
                raise ValueError(f"{f} must be a list of strings")
        elif not isinstance(v, str) or f in ("prompt", "answer") and not v.strip():
            raise ValueError(
                f"{f} must be a{' non-empty' * (f in ('prompt', 'answer'))} string"
            )
    if body.get("kind", card["kind"]) not in ("free", "exact", "mc"):
        raise ValueError("kind must be free, exact or mc")
    if body.get("kind", card["kind"]) == "mc":
        options = (
            body["options"]
            if "options" in body
            else json.loads(card["options"] or "null")
        )
        if body.get("answer", card["answer"]) not in (options or []):
            raise ValueError(
                "a multiple-choice card's answer must be one of its options"
            )
    if "answer" in body and not full and taps.option_shown_as_answer(conn, card):
        raise LookupError(
            "Not saved. You tapped a short option, not this card's full answer. You can"
            " edit the answer after you next answer the card in your own words. To save a"
            " change to the question, cancel and edit only that."
        )
    reset = store.edit_card(conn, int(card_id), **body)
    return 200, {"card_id": card["id"], "version": card["version"] + 1, "reset": reset}


CARD_FIELDS = ("prompt", "answer", "source", "kind", "options", "explanation", "due")


@route("GET", "/cards")
def get_cards(conn, body):
    """Cards whose question or answer holds ?q= (all without it), newest first, at most
    ?limit= (default 50)."""
    # Literal: % and _ in the query are escaped, not wildcards.
    q = "%" + re.sub(r"([\\%_])", r"\\\1", body.get("q", "")) + "%"
    limit = int(body.get("limit", 50))
    rows = conn.execute(
        "SELECT * FROM cards WHERE prompt LIKE ? ESCAPE '\\' OR answer LIKE ?"
        " ESCAPE '\\' ORDER BY id DESC LIMIT ?",
        (q, q, limit),
    )
    return 200, {"cards": [_card(reading.shown(conn, r)) for r in rows]}


@route("GET", r"/cards/(\d+)")
def get_one_card(conn, body, card_id):
    """A card as he sees it (a book card in his copy's numbering), as POST /cards/{id} takes."""
    card = store.get_card(conn, int(card_id))
    if card is None:
        raise KeyError(card_id)
    return 200, _card(reading.shown(conn, card))


def _card(r):
    return {
        "card_id": r["id"],
        **{k: r[k] for k in CARD_FIELDS},
        "options": json.loads(r["options"] or "null"),
    }


@route("GET", "/concepts")
def get_concepts(conn, body):
    """His concepts and their state (known, learnable or unprobed); ?state= picks one."""
    rows = conn.execute(
        "SELECT name, state FROM concepts WHERE ? IN ('', state) ORDER BY name",
        (body.get("state", ""),),
    )
    return 200, {"concepts": [dict(r) for r in rows]}


@route("GET", "/glossary")
def get_glossary(conn, body):
    """The shared glossary flash cards take their tooltips from."""
    return 200, {"terms": store.glossary(conn)}


@route("POST", "/glossary")
def post_term(conn, body):
    """Add a term: {term, definition, aliases?, example?}."""
    return 201, {"term_id": _save_term(conn, None, body, new=True)}


@route("POST", r"/glossary/(\d+)")
def post_term_edit(conn, body, term_id):
    """Change any of a term's term, aliases, definition and example."""
    return 200, {"term_id": _save_term(conn, int(term_id), body, new=False)}


def _save_term(conn, term_id, body, new):
    body = {k: v for k, v in body.items() if k != "timezone"}
    if not body or set(body) - set(store.GLOSSARY_FIELDS):
        raise ValueError(f"send one or more of {', '.join(store.GLOSSARY_FIELDS)}")
    if new and not {"term", "definition"} <= set(body):
        raise ValueError("term and definition are required")
    for f, v in body.items():
        if f == "aliases":
            if not isinstance(v, list) or not all(
                isinstance(x, str) and x.strip() for x in v
            ):
                raise ValueError("aliases must be a list of non-empty strings")
            body[f] = [x.strip() for x in v]
        elif not isinstance(v, str) or f != "example" and not v.strip():
            raise ValueError(f"{f} must be a{' non-empty' * (f != 'example')} string")
        else:
            body[f] = v.strip()
    try:
        return store.save_term(conn, term_id, **body)
    except sqlite3.IntegrityError:
        raise LookupError("a term with this name already exists") from None


@route("POST", r"/steps/(\d+)/confusing")
def post_confusing(conn, body, step_id):
    """ "I don't get this" on an explanation card or a question: flags it for rewrite and
    answers with titled sections. A question first takes {"reason": r}, one of
    lessons.REASONS, and gets that reason's fix (lessons.confused). "unknown" before he
    answers records a miss and answers with it as "submitted", like POST .../attempts,
    even when the model's explanation fails ("error" then says why). {"deeper": text}
    builds a slower take on a section; {"question": text} answers what he still asks.
    Sections carry their kind; a card offered carries "answer" and "idea_units".
    confusion_id names the reply for POST /confusions/{id}/helped and .../card."""
    deeper, question, reason = (
        body.get("deeper"),
        body.get("question"),
        body.get("reason"),
    )
    for v in (deeper, question):
        if v is not None and (not isinstance(v, str) or not v.strip()):
            raise ValueError("deeper and question must be non-empty strings")
    if sum(v is not None for v in (deeper, question, reason)) > 1:
        raise ValueError("send one of reason, deeper and question")
    if reason is not None and reason not in lessons.REASONS:
        raise ValueError(f"reason must be one of {', '.join(lessons.REASONS)}")
    if question and body.get("practice") is True:
        # Recover a completed reply if the connection dropped before it arrived.
        # An edited draft or a later Ask tutor message is a new request.
        saved = conn.execute(
            "SELECT c.id, c.asked, c.reply FROM confusions c"
            " JOIN attempts a ON a.id = c.attempt_id"
            " WHERE c.step_id = ? AND c.mode = 'ask' AND a.tutor_question IS NOT NULL"
            " ORDER BY c.id DESC LIMIT 1",
            (int(step_id),),
        ).fetchone()
        if saved and saved["asked"] == question.strip() and saved["reply"]:
            return 200, {
                "confusion_id": saved["id"],
                "sections": json.loads(saved["reply"]),
            }
    missed = reason == "unknown" and session.dont_know(conn, int(step_id))
    try:
        cid, sections = lessons.confused(
            conn,
            int(step_id),
            deeper and deeper.strip(),
            question and question.strip(),
            reason,
        )
    except Exception as e:
        if not missed:
            raise
        # The miss is recorded: the app must still get it, and the answer, to show.
        return 200, {
            "confusion_id": None,
            "sections": [],
            "submitted": missed,
            "error": str(e)
            if isinstance(e, LookupError)
            else "Couldn't explain it further. Try again.",
        }
    return 200, {"confusion_id": cid, "sections": sections} | (
        {"submitted": missed} if missed else {}
    )


@route("POST", r"/steps/(\d+)/transcribe", ctype="audio/wav")
def post_transcribe(conn, body, step_id):
    """A spoken answer, as 16 kHz mono WAV, to text for the answer box: "" for silence."""
    return 200, {"text": speech.transcribe(conn, int(step_id), body)}


@route("POST", "/transcribe", ctype="audio/wav")
def post_transcribe_any(conn, body):
    """Speech with no question step, say a word to look up, as 16 kHz mono WAV, to text:
    "" for silence."""
    return 200, {"text": speech.transcribe(conn, None, body)}


@route("POST", r"/confusions/(\d+)/helped")
def post_helped(conn, body, confusion_id):
    """ "This helped" on version {"index": n} of a reply: kept once for a rewrite."""
    if not isinstance(body.get("index"), int) or isinstance(body["index"], bool):
        raise ValueError("index (int) is required")
    lessons.helped(conn, int(confusion_id), body["index"])
    return 200, {"helped": True}


@route("POST", r"/confusions/(\d+)/card")
def post_offered_card(conn, body, confusion_id):
    """Add the card offered as section {"index": n} of a reply to reviews; sent again, the
    same card."""
    if not isinstance(body.get("index"), int) or isinstance(body["index"], bool):
        raise ValueError("index (int) is required")
    return 201, {"card_id": lessons.add_offered(conn, int(confusion_id), body["index"])}


@route("GET", "/version")
def get_version(conn, body):
    return 200, {"version": version("learn")}


@route("GET", "/books")
def get_books(conn, body):
    """Each book with its bookmark and sections, chapters in his copy's numbering."""
    return 200, {"books": reading.all_books(conn)}


@route("POST", r"/books/(\d+)/bookmark")
def post_bookmark(conn, body, book_id):
    """{"chapter": n}: the last chapter he finished, in the source text's numbering (1 to
    the book's "chapters"; 0 for none). Answers with the book and the sections it passed.
    {"join": true} joins the book there (reading.move_bookmark); ignored once a section is
    passed."""
    if not isinstance(body.get("join", False), bool):
        raise ValueError("join must be true or false")
    return 200, reading.move_bookmark(
        conn, int(book_id), body.get("chapter"), body.get("join", False)
    )


@route("POST", r"/books/(\d+)/lookups")
def post_lookup(conn, body, book_id):
    """{"word": text}: its meaning as the book uses it, and the book's sentence using it
    with its chapter, from the chapter he is reading or the nearest before it (both null
    when none does). {"session": id} at a section break: from that section's last chapter
    or before, never the next section's.
    POST /lookups/{lookup_id}/accept saves it as a vocab card."""
    if not isinstance(body.get("word"), str) or not body["word"].strip():
        raise ValueError("word is required")
    session = body.get("session")
    if session is not None and (
        not isinstance(session, int) or isinstance(session, bool)
    ):
        raise ValueError("session must be a session id")
    return 201, lookups.lookup(conn, int(book_id), body["word"].strip(), session)


@route("POST", r"/lookups/(\d+)/accept")
def post_accept_lookup(conn, body, lookup_id):
    """Save a lookup as a vocab card in reviews: the word on the front; on the back the
    meaning, or {"definition": text} as he edited it, and the book's sentence. Sent again,
    it answers 200 with the card it made. 409 with "card_id" when another lookup of the
    word is already a card."""
    definition = body.get("definition")
    if definition is not None and (
        not isinstance(definition, str) or not definition.strip()
    ):
        raise ValueError("definition must be a non-empty string")
    cid, new = lookups.accept(conn, int(lookup_id), definition and definition.strip())
    card = reading.shown(conn, store.get_card(conn, cid))
    return 201 if new else 200, {
        "card_id": cid,
        "prompt": card["prompt"],
        "answer": card["answer"],
        "explanation": card["explanation"],
    }


@route("GET", "/reviews/upcoming")
def get_upcoming(conn, body):
    """?until=<ISO 8601 with offset>&limit=<1 to 30>: the reviews a new session could
    serve by then, questions only, for the app's notifications. Serves nothing."""
    try:
        until = datetime.fromisoformat(body.get("until", ""))
    except ValueError:
        until = None
    if until is None or until.utcoffset() is None:
        raise ValueError("until must be an ISO 8601 time with an offset")
    limit = body.get("limit", "")
    if not re.fullmatch("[0-9]{1,2}", limit) or not 1 <= int(limit) <= 30:
        raise ValueError("limit must be a whole number from 1 to 30")
    return 200, {"cards": session.upcoming(conn, until, int(limit))}


@route("POST", "/sessions")
def post_session(conn, body):
    """{"section": id} starts that book section's break instead of a normal session.
    {"single": true} starts one that serves a single due review, then done: "card_id" if
    it can be served now, else the next due."""
    replaces, section = body.get("replaces"), body.get("section")
    if replaces is not None and not isinstance(replaces, int):
        raise ValueError("replaces must be a session id")
    if section is not None and (
        not isinstance(section, int) or isinstance(section, bool)
    ):
        raise ValueError("section must be a book section id")
    single, card_id = body.get("single"), body.get("card_id")
    if single is not None and not isinstance(single, bool):
        raise ValueError("single must be true or false")
    # In SQLite's range: refused here, before `replaces` ends a session.
    if card_id is not None and (
        not isinstance(card_id, int)
        or isinstance(card_id, bool)
        or not 0 < card_id < 2**63
    ):
        raise ValueError("card_id must be a card id")
    return 201, {
        "session_id": session.start(conn, replaces, section, bool(single), card_id)
    } | session.estimate(conn)


@route("GET", r"/sessions/(\d+)")
def get_session(conn, body, sid):
    """Whether the server has the session, and whether it ended. Gone (a reset database),
    404 with an error of its own, NO_SESSION, so the app can tell it from any other 404."""
    row = conn.execute(
        "SELECT ended_at FROM sessions WHERE id = ?", (int(sid),)
    ).fetchone()
    if row is None:
        return 404, {"error": NO_SESSION}
    return 200, {"session_id": int(sid), "ended": row["ended_at"] is not None}


@route("POST", r"/sessions/(\d+)/end")
def post_end(conn, body, sid):
    session.end(conn, int(sid))
    return 200, {"ended": True}


@route("GET", "/attempts")
def get_attempts(conn, body):
    if body.get("needs_grade") != "1":
        raise ValueError("only ?needs_grade=1 is supported")
    return 200, {"attempts": session.needs_grade(conn)}


@route("POST", r"/sessions/(\d+)/next")
def post_next(conn, body, sid):
    """{"leaving": id} names the step the client has on screen, null before its first. If a
    later one was already served (a lost reply, a duplicate call), that one comes again and
    nothing moves on. Without the field, every call moves on (session.next_step)."""
    leaving = body.get("leaving")
    # In SQLite's range.
    if leaving is not None and (
        not isinstance(leaving, int)
        or isinstance(leaving, bool)
        or not 0 < leaving < 2**63
    ):
        raise ValueError("leaving must be a step id or null")
    if "leaving" in body:
        leaving = leaving or 0
    step = session.next_step(conn, int(sid), leaving)
    if (
        step is None
    ):  # a break_waiting break serves more once a grade or another break lets it
        waiting = reading.section_of(conn, int(sid)) and {
            "break_waiting": reading.waiting(conn, int(sid))
        }
        return 200, {"done": True} | (waiting or {}) | session.estimate(conn)
    return 200, step | {"lesson_bar": session.step_lesson_bar(conn, step["step_id"])}


@route("POST", r"/sessions/(\d+)/attempts")
def post_attempt(conn, body, sid):
    if not isinstance(body.get("step_id"), int) or not isinstance(
        body.get("answer"), str
    ):
        raise ValueError("step_id (int) and answer (string) are required")
    return 201, session.submit(
        conn, int(sid), body["step_id"], body["answer"], body.get("client") or {}
    )


@route("GET", r"/attempts/(\d+)")
def get_attempt(conn, body, aid):
    return 200, session.poll_feedback(conn, int(aid))


@route("POST", r"/attempts/(\d+)/probe")
def post_probe(conn, body, aid):
    """{"answer": text}: his reply to the attempt's follow-up question ("probe" in GET
    /attempts/{id}), once. 202: being checked; poll GET /attempts/{id} until the probe's
    status is no longer "checking". 409 once it is answered or closed: GET it to see where
    it stands. A probe left unanswered closes when he moves on, and the answer fails."""
    return 202, session.answer_probe(conn, int(aid), body.get("answer"))


@route("POST", r"/attempts/(\d+)/repair")
def post_repair(conn, body, aid):
    return 200, repairs.act(conn, int(aid), body)


@route("POST", r"/attempts/(\d+)/grade")
def post_grade(conn, body, aid):
    return 200, session.set_grade(conn, int(aid), body.get("grade"), body.get("client"))


@route("GET", "/progress")
def get_progress(conn, body):
    return 200, streak.progress(conn) | session.estimate(conn) | {
        "lesson_bar": session.lesson_bar(conn),
        "budget": session.budget(conn),
    }


@route("GET", "/today")
def get_today(conn, body):
    """{reviewed_today, streak, freezes, cards_paused_until}: the daily streak (streak.daily), for the app and
    the now widget. A day ends at 04:00 local. cards_paused_until is the card pause's last
    day, null when it is off: while it is set, no job or agent posts cards on its own."""
    return 200, streak.today_status(conn) | {
        "cards_paused_until": store.cards_paused_until(conn)
    }


@route("POST", "/timezone")
def post_timezone(conn, body):
    """Sets the timezone from its X-Timezone header or {"timezone": name}, as every JSON
    POST does; a GET never does. The app sends it before the GETs that count its days."""
    row = conn.execute("SELECT value FROM settings WHERE key = 'timezone'").fetchone()
    return 200, {"timezone": row and row[0]}


@route("POST", "/pauses")
def post_pause(conn, body):
    today = store.today(conn).isoformat()
    for f in ("start", "end"):
        if not isinstance(body.get(f) or "", str):
            raise ValueError(f"{f} must be an ISO date string")
    start = date.fromisoformat(body.get("start") or today)
    end = date.fromisoformat(body.get("end") or start.isoformat())
    return 201, {"id": streak.add_pause(conn, start, end)}


@route("DELETE", r"/pauses/(\d+)")
def delete_pause(conn, body, pid):
    streak.clear_pause(conn, int(pid))
    return 200, {"cleared": True}


LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def make_handler(path, allowed_hosts, token=None):
    """With `token`, a session's own server: it adds SESSION_ROUTES and refuses every
    request that doesn't carry the token, so no other page or process can use it."""
    routes = (SESSION_ROUTES if token else HOME_ROUTES) + ROUTES

    class Handler(BaseHTTPRequestHandler):
        def _dispatch(self, method):
            host = urllib.parse.urlsplit(f"//{self.headers.get('Host', '')}").hostname
            if host not in allowed_hosts:  # blocks DNS-rebinding pages in a browser
                return self._send(403, {"error": "unknown Host"})
            # The target as sent: self.path has a leading // already made one /.
            target = self.requestline.split()[1]
            if not target.startswith("/") or target.startswith(
                "//"
            ):  # absolute-form, //host
                return self._send(404, {"error": "not found"})
            url = urllib.parse.urlsplit(self.path)
            for r in routes:
                m, pattern, fn, want = r
                match = pattern.match(url.path)
                if m == method and match:
                    break
            else:
                match = None
            if token and not self._has_token(
                url, page=bool(match) and r in SESSION_ROUTES
            ):
                return self._send(403, {"error": "missing or wrong token"})
            if not match:
                return self._send(404, {"error": "not found"})
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            if length < 0:
                return self._send(400, {"error": "bad Content-Length"})
            if length > (MAX_AUDIO if want == "audio/wav" else MAX_BODY):
                return self._send(413, {"error": "body too large"})
            ctype = self.headers.get("Content-Type", "").split(";")[0].strip()
            # Every POST, even an empty one: a cross-site form can't send these types.
            if method == "POST" and ctype != want:
                return self._send(415, {"error": f"send Content-Type: {want}"})
            conn = store.connect(
                path
            )  # one connection per request: the server is threaded
            try:
                body = self.rfile.read(length)
                if want == "application/json":
                    body = json.loads(body or b"{}")
                    if not isinstance(body, dict):
                        raise ValueError("body must be a JSON object")
                if (
                    method == "GET"
                ):  # an older app's ?timezone= and X-Timezone: never stored
                    body = dict(
                        urllib.parse.parse_qsl(urllib.parse.urlsplit(self.path).query)
                    )
                # Only a JSON request other than a GET sets the timezone: any page can make
                # the browser send a GET (an <img>), but not that without a CORS preflight.
                elif ctype == "application/json":
                    tz = self.headers.get("X-Timezone") or body.get("timezone")
                    if not isinstance(tz, str | None):  # null: no zone sent
                        raise ValueError(f"unknown timezone {tz!r}")
                    if tz:
                        store.set_timezone(conn, tz)
                status, out = fn(conn, body, *match.groups())
            except KeyError:
                status, out = 404, {"error": "not found"}
            except session.Answered as e:
                status, out = (
                    409,
                    {"error": str(e), "attempt_id": e.attempt_id, "answered": True},
                )
            except session.NeedsGrade as e:
                status, out = 409, {"error": str(e), "attempt_id": e.attempt_id}
            except lookups.Exists as e:
                status, out = 409, {"error": str(e), "card_id": e.card_id}
            except (
                LookupError
            ) as e:  # a valid request that doesn't fit the session's state
                status, out = 409, {"error": str(e)}
            except (
                ValueError,
                OverflowError,
            ) as e:  # Overflow: an id too big for SQLite
                status, out = 400, {"error": str(e)}
            except (
                llm.Unavailable
            ) as e:  # its message is for him; its cause, for the log
                self.log_error("upstream failure")
                traceback.print_exc()  # not in log_error, which escapes the newlines
                status, out = 502, {"error": str(e)}
            except Exception:  # the detail goes to the server's log, not to the client
                self.log_error("internal error")
                traceback.print_exc()
                status, out = 500, {"error": "internal error"}
            finally:
                conn.close()
            self._send(status, out)

        def _has_token(self, url, page):
            sent = self.headers.get("X-Learn-Token", "")
            if page:  # the browser's first request carries it in its URL
                sent = sent or dict(urllib.parse.parse_qsl(url.query)).get("token", "")
            return hmac.compare_digest(sent.encode(), token.encode())

        def _send(self, status, out):
            html = isinstance(out, str)  # a page; every other reply is JSON
            data = out.encode() if html else json.dumps(out).encode()
            self.send_response(status)
            self.send_header(
                "Content-Type",
                "text/html; charset=utf-8" if html else "application/json",
            )
            self.send_header("Content-Length", str(len(data)))
            path = urllib.parse.urlsplit(self.path).path
            if (html and path in ("/", courses.PAGE)) or path.startswith("/drafts/"):
                self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
                self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            self._dispatch("GET")

        def do_POST(self):
            self._dispatch("POST")

        def do_DELETE(self):
            self._dispatch("DELETE")

    return Handler


def make_server(host="127.0.0.1", port=8765, path=None, allowed_hosts=()):
    """`allowed_hosts`: extra names clients may use, such as the tailnet name."""
    path = path or store.db_path()
    conn = store.connect(path)
    # Nothing is generating in a process that is only now starting.
    lessons.fail_unfinished(conn, why="interrupted by a server restart; start it again")
    session.recover(conn)  # grades lost to a restart are redone
    conn.close()
    return ThreadingHTTPServer(
        (host, port), make_handler(path, LOCAL_HOSTS | {host, *allowed_hosts})
    )
