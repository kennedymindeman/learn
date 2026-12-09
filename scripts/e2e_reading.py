"""End-to-end run of #38 (bookmark and section break) over HTTP, on throwaway temp DBs
with the imported Pride and Prejudice content. Never touches the live DB.

    uv run python scripts/e2e_reading.py

The grader is stubbed, so no claude CLI is called: a free answer passes when it contains
"right"."""
import json
import re
import sqlite3
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from learn import api, books, llm, store

CONTENT = Path(__file__).resolve().parent.parent / "content" / "pride-and-prejudice.json"
TOKEN = re.compile(r"\{(ch|vol):")


def fake_llm(prompt, search=False):
    given = re.search(r"^Answer given: (.*)$", prompt, re.M)[1]
    if prompt.startswith("You grade one"):
        ok = "right" in given
        units = re.findall(r"^- (.*)$", prompt.split("Required idea units:")[1].split("Answer given:")[0], re.M)
        return {"idea_units": [{"unit": u, "present": ok} for u in units],
                "verdict": "pass" if ok else "fail", "note": "stub"}, "stub"
    return {"grade": "good", "reason": "stub"}, "stub"


llm.ask = fake_llm


def server(db):
    conn = store.connect(db)
    books.import_book(conn, CONTENT)
    conn.close()
    srv = api.make_server(port=0, path=db)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"

    def call(method, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(base + path, method=method, data=data,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as r:
                out = r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            out = e.code, json.loads(e.read())
        assert not TOKEN.search(json.dumps(out[1])), out  # every text rendered
        return out
    return call, sqlite3.connect(db)


def walk(call, sid, answer, stop=None):
    """Step through a session over HTTP; returns the steps with their submit responses.
    `stop(step)`: answer that step, then quit without moving on."""
    steps = []
    while True:
        status, step = call("POST", f"/sessions/{sid}/next")
        assert status == 200, step
        if step.get("done"):
            return steps
        steps.append(step)
        if step["kind"] != "question":
            continue
        status, fb = call("POST", f"/sessions/{sid}/attempts",
                          {"step_id": step["step_id"], "answer": answer(step)})
        assert status == 201, fb
        step["fb"] = fb
        if fb.get("reference") is not None and not step.get("guess"):
            for _ in range(200):  # wait for the background grade
                if call("GET", f"/attempts/{fb['attempt_id']}")[1]["grade_status"] != "pending":
                    break
                time.sleep(0.01)
        if stop and stop(step):
            return steps


def right(db):
    def answer(step):
        if step["type"] != "mc":
            return "right answer"
        role = db.execute("SELECT role FROM book_cards WHERE card_id = ?",
                          (step["card_id"],)).fetchone()
        if role and role[0] == "preview":
            return step["options"][1]  # a guess
        return books.render({"numbering": "volumes", "volumes": "[23, 19, 19]"}, db.execute(
            "SELECT answer FROM cards WHERE id = ?", (step["card_id"],)).fetchone()[0])
    return answer


def roles(db, steps):
    out = []
    for s in steps:
        r = "card_id" in s and db.execute("SELECT role FROM book_cards WHERE card_id = ?",
                                          (s["card_id"],)).fetchone()
        out.append(r[0] if r else s["kind"])
    return out


def quote_order_ok(db, steps):
    """(pairs of the reveals graph both asked here, whether each revealed card came
    first)."""
    first = {}
    for i, s in enumerate(steps):
        first.setdefault(s.get("card_id"), i)
    pairs = [(first[a], first[b]) for a, b in db.execute(
        "SELECT card_id, revealed_id FROM book_card_reveals") if a in first and b in first]
    return len(pairs), all(b < a for a, b in pairs)


def q(db, sql, *args):
    return db.execute(sql, args).fetchall()


tmp = Path(tempfile.mkdtemp(prefix="learn-e2e-38-"))
print("temp dir:", tmp)

print("\n== Run 1: reading from the start, bookmark to Vol. I ch. 6 ==")
call, db = server(tmp / "a.db")
status, out = call("GET", "/books")
b = out["books"][0]
print("GET /books ->", status, b["title"], "| bookmark", b["bookmark"], b["bookmark_label"],
      "| sections", len(b["sections"]), "| first:", b["sections"][0]["label"])
s0, s1 = b["sections"][0]["section_id"], b["sections"][1]["section_id"]
status, out = call("POST", "/sessions", {"section": s1})
print("POST /sessions {section: 2nd} before reading ->", status, out)
status, out = call("POST", "/sessions", {"section": s0})
steps = walk(call, out["session_id"],
             lambda s: s["options"][1] if s["type"] == "mc" else "my guess before reading")
print("guesses before reading section 1:", [(s["role"], s["type"], s["held"], s["fb"]["reference"])
                                           for s in steps])
status, out = call("POST", f"/books/{b['book_id']}/bookmark", {"chapter": 6})
print("POST bookmark {chapter: 6} ->", status, "label", out["bookmark_label"], "| passed",
      out["passed"], "| section 1 break left:", out["sections"][0]["break"])
status, out = call("POST", "/sessions", {"section": s0})
print("POST /sessions {section} ->", status, out)
steps = walk(call, out["session_id"], right(db))
print("break parts in order:", roles(db, steps))
for s in steps:
    if s["kind"] == "guesses":
        print("guesses checked:")
        for g in s["guesses"]:
            print(f"  Q: {g['prompt']}\n     guess: {g['guess']!r} | answer: {g['answer']}"
                  f" | right: {g['right']}")
    elif s.get("role") == "recall":
        print(f"recall ({s['type']}): {s['prompt']}\n     -> reference: {s['fb']['reference']}")
for s in steps:
    if s.get("role") in ("line_finish", "line_who"):
        print(f"{s['role']}: {s['prompt'][:80]} -> reference: {s['fb']['reference'][:50]!r}")
print("next section's guesses:", [(s["type"], s["held"], s["fb"]["reference"])
                                  for s in steps if s.get("role") == "preview"])
pairs = quote_order_ok(db, steps)
print("reveals pairs, revealed card first, in the break (count, ok):", pairs)
assert pairs[0] and pairs[1], pairs
status, out = call("GET", "/books")
print("section 1 summary after its break (its pick recall cards unanswered):",
      out["books"][0]["sections"][0]["summary"])
print("review_logs by origin:", q(db, "SELECT origin, count(*) FROM review_logs GROUP BY origin"))
print("guess cards scheduled:", q(db, "SELECT count(*) FROM book_cards b JOIN cards c ON c.id ="
                                      " b.card_id WHERE b.role = 'preview' AND c.fsrs_card IS NOT NULL"))
print("section 1 finished:", q(db, "SELECT finished_at IS NOT NULL FROM passed_sections"))
status, out = call("POST", "/sessions", {})
print("normal POST /sessions ->", status, out)
steps = walk(call, out["session_id"], right(db))
print("normal session serves:", [(r, s["type"]) for r, s in zip(roles(db, steps), steps)],
      "| any break step:", any("role" in s or s.get("guess") for s in steps))
print("lesson_bar:", call("GET", "/progress")[1]["lesson_bar"])
summary = call("GET", "/books")[1]["books"][0]["sections"][0]["summary"]
print("section 1 summary once every card of it is answered:", summary[:70], "...")
assert summary

print("\n== Run 1b: a card missed as the break is quit comes back ==")
status, out = call("POST", f"/books/{b['book_id']}/bookmark", {"chapter": 12})
status, out = call("POST", "/sessions", {"section": s1})
sid = out["session_id"]
missed = []
walk(call, sid, lambda s: "no idea" if s.get("role") == "concept" and missed.append(1) is None
     and len(missed) == 2 else right(db)(s), stop=lambda s: len(missed) == 2)
call("POST", f"/sessions/{sid}/end", {})
print("missed the 2nd concept and quit; section 2 break still offered:",
      call("GET", "/books")[1]["books"][0]["sections"][1]["break"])
status, out = call("POST", "/sessions", {})
steps = walk(call, out["session_id"], right(db))
print("normal session after the break ended:", [(r, s.get("retry")) for r, s in
                                                 zip(roles(db, steps), steps)][:2], "...")

print("\n== Run 2: joining mid-book, first bookmark move to ch 30 (Vol. II, ch. 7) ==")
call, db = server(tmp / "b.db")
b = call("GET", "/books")[1]["books"][0]
status, out = call("POST", f"/books/{b['book_id']}/bookmark", {"chapter": 30})
print("POST bookmark {chapter: 30} ->", status, out["bookmark_label"], "| passed",
      len(out["passed"]), "sections | joined", [s["joined"] for s in out["sections"][:6]])
print("breaks left:", [s["break"] for s in out["sections"]])
print("review_logs:", q(db, "SELECT count(*) FROM review_logs")[0][0],
      "| cards due now by role:", q(db, "SELECT b.role, count(*) FROM cards c JOIN book_cards b"
                                        " ON b.card_id = c.id WHERE c.due IS NOT NULL GROUP BY"
                                        " b.role"))
sections = out["sections"]
print("POST /sessions {section: last joined} ->",
      call("POST", "/sessions", {"section": sections[4]["section_id"]}))
status, out = call("POST", "/sessions", {"section": sections[5]["section_id"]})
steps = walk(call, out["session_id"], lambda s: "a guess")
print("guesses for the section he reads next:", [(s.get("role"), s.get("held")) for s in steps])
status, out = call("POST", "/sessions", {})
print("normal POST /sessions ->", status, out)
steps = walk(call, out["session_id"], right(db))
print("normal session served", len(steps), "steps; any break step:",
      any("role" in s or s.get("guess") or s.get("lesson") for s in steps))
pairs = quote_order_ok(db, steps)
print("reveals pairs, revealed card first, across the review day (count, ok):", pairs)
assert pairs[0] and pairs[1], pairs
print("review_logs by origin:", q(db, "SELECT origin, count(*) FROM review_logs GROUP BY origin"))
