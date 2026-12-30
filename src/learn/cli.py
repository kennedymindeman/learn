"""learn: card lessons, FSRS reviews, streak, card and book import, and the explain-this-PR
drill."""

import argparse
import json
import os
import re
import secrets
import sqlite3
import stat
import subprocess
import sys
import threading
import time
import webbrowser
from collections import Counter
from datetime import date, datetime
from http.server import ThreadingHTTPServer
from pathlib import Path

from fsrs import Rating

from learn import api, audit, books, lessons, llm, session, speech, store, streak

GRADES = {"a": Rating.Again, "g": Rating.Good}
PR_REF = re.compile(r"^([\w.-]+/[\w.-]+)#(\d+)$")
QA = re.compile(
    r"^\*\*Q:\*\*\s*(.+?)\s*^\*\*A:\*\*\s*(.+?)\s*(?=^\s*$|^#|^\*\*Q:\*\*|\Z)",
    re.MULTILINE | re.DOTALL,
)
# A plain Q: / A: pair: the question ends at a blank line or heading and its answer must come
# next; the answer ends at a blank line, a heading, the next question, or a Source: / Why: line.
PLAIN_QA = re.compile(
    r"^Q:\s*((?:(?!\n\s*\n|\n#).)+?)\s*^A:\s*(.+?)\s*"
    r"(?=^\s*$|^#|^(?:\*\*)?Q:|^(?:Source|Why):|\Z)",
    re.MULTILINE | re.DOTALL,
)

QUESTIONS_PROMPT = """You are a senior engineer reviewing the pull request diff below.
Write 8 to 10 questions you would ask its author to check they understand it as if they
wrote it themselves. Cover data flow, design alternatives, failure modes, fit with the rest
of the system, and testing. Each question must be answerable from the diff.
For each, write a concise reference answer that cites diff lines as L<n>, using the line
numbers shown at the start of each diff line.

Reply with only a JSON object: {{"questions": [{{"question": "...", "answer": "..."}}]}}

Diff:
{diff}"""

GRADE_PROMPT = """Grade a free-recall answer against a reference answer.
Grades: "again" = wrong, missing the key point, or blank; "good" = the key point is right,
maybe with gaps.
{context}
Question: {question}
Reference answer: {reference}
Answer given: {answer}

Reply with only a JSON object: {{"grade": "again|good", "reason": "one line{cite}"}}"""


def read_answer(inp) -> str:
    print("Your answer (end with a line containing only '.'):", flush=True)
    lines = []
    for line in inp:
        if line.rstrip("\n") == ".":
            break
        lines.append(line.rstrip("\n"))
    else:
        if not lines:
            sys.exit("stdin closed before an answer was given")
    return "\n".join(lines).strip()


def propose_grade(
    question, reference, answer, context="", cite=""
) -> tuple[Rating | None, str]:
    if not answer:
        return Rating.Again, "No answer given."
    try:
        reply, _ = llm.ask(
            GRADE_PROMPT.format(
                context=context,
                question=question,
                reference=reference,
                answer=answer,
                cite=cite,
            )
        )
        return GRADES[reply["grade"].strip().lower()[0]], reply.get("reason", "")
    except Exception as e:  # a failed proposal should not end the session
        return None, f"(no proposal: {e})"


def confirm_grade(proposed: Rating | None, inp) -> Rating:
    default = f"Enter = {proposed.name}, " if proposed else ""
    while True:
        print(f"Grade? [{default}a = Again, g = Good]: ", end="", flush=True)
        line = inp.readline()
        choice = line.strip().lower()[:1]
        if choice in GRADES:
            return GRADES[choice]
        if proposed and (choice == "" or not line):
            return proposed
        if not line:
            sys.exit("stdin closed before a grade was given")


def quiz(
    question, reference, inp, context="", cite=""
) -> tuple[str, Rating | None, str, Rating]:
    """Ask, read the answer, propose a grade, show the reference, then confirm."""
    print(f"\nQ: {question}", flush=True)
    answer = read_answer(inp)
    proposed, reason = propose_grade(question, reference, answer, context, cite)
    print(f"\nProposed: {proposed.name if proposed else '-'}. {reason}")
    print(f"Reference: {reference}\n")
    return answer, proposed, reason, confirm_grade(proposed, inp)


def load_diff(arg: str) -> tuple[str, str]:
    if arg == "-":
        return sys.stdin.read(), "stdin"
    if m := PR_REF.match(arg):
        diff = subprocess.run(
            ["gh", "pr", "diff", m[2], "-R", m[1]],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        ).stdout
        return diff, arg
    path = Path(arg).expanduser().resolve()
    return path.read_text(encoding="utf-8"), str(path)


def drill(arg: str, inp=None, conn=None) -> int:
    diff, source = load_diff(arg)
    if inp is None:
        # When the diff came on stdin, answers have to come from the terminal.
        inp = open("/dev/tty") if arg == "-" else sys.stdin
    conn = conn or store.connect()
    numbered = "\n".join(f"L{i}: {line}" for i, line in enumerate(diff.splitlines(), 1))
    print(f"Writing questions for {source} ...", flush=True)
    questions = llm.ask(QUESTIONS_PROMPT.format(diff=numbered))[0]["questions"]
    print("L<n> is line n of the diff (e.g. `gh pr diff N -R owner/repo | cat -n`).")
    saved = 0
    for q in questions:
        print("\n--- Question ---")
        _, _, _, final = quiz(
            q["question"],
            q["answer"],
            inp,
            context=f"Diff (lines numbered L<n>):\n{numbered}\n",
            cite=", citing diff lines as L<n>",
        )
        # Feedback has been seen at this point, so a miss can enter the queue.
        if final == Rating.Again and (
            cid := store.add_card(conn, q["question"], q["answer"], source)
        ):
            store.record_review(conn, cid, Rating.Good, "", origin="drill")
            saved += 1
    print("\nDone. Missed questions were saved for review." if saved else "\nDone.")
    return saved


POLL = 0.3  # seconds between checks that the session has ended
IDLE = 2  # seconds a connection may sit without a request, so none holds the exit up


def run_session(conn, page: str) -> None:
    """Open `page` running a new session in the browser and wait until it ends: Finish on
    the page, or Ctrl-C here. A server of our own serves it on 127.0.0.1, never a running
    `learn serve`, and only to requests carrying this session's token; it stops when the
    session ends."""
    # Not api.make_server: its restart recovery would fail a lesson that another
    # `learn lesson` is generating right now.
    token = secrets.token_urlsafe(32)
    # A browser started for the page keeps its URL in its command line, which other users
    # can read (/proc on Linux), so it opens /open/{code}: a redirect to the page that
    # answers once, before anyone reading it there could use it.
    code, handover = secrets.token_urlsafe(32), {}

    class Quiet(api.make_handler(store.db_path_of(conn), api.LOCAL_HOSTS, token)):
        timeout = IDLE

        def log_request(self, *args):  # errors still log
            pass

        def log_error(self, fmt, *args):
            if not fmt.startswith(
                "Request timed out"
            ):  # an idle connection let go, above
                super().log_error(fmt, *args)

        def do_GET(self):
            target = self.requestline.split()[
                1
            ]  # as sent: self.path made a leading // one /
            if target.startswith("/open/") and (
                page_url := handover.pop(target[6:], None)
            ):
                self.send_response(303)
                self.send_header("Location", page_url)
                self.send_header("Content-Length", "0")
                self.end_headers()
            else:
                super().do_GET()

    server = ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
    server.daemon_threads = False  # server_close() then waits for replies in flight
    threading.Thread(target=server.serve_forever, daemon=True).start()
    sid = session.start(conn)
    try:
        url = f"http://127.0.0.1:{server.server_port}{page}?session={sid}&token={token}"
        handover[code] = url
        print(
            f"Answer in your browser: {url}\nFinish there, or press Ctrl-C here.",
            flush=True,
        )
        webbrowser.open(f"http://127.0.0.1:{server.server_port}/open/{code}")
        while not conn.execute(
            "SELECT ended_at FROM sessions WHERE id = ?", (sid,)
        ).fetchone()[0]:
            time.sleep(POLL)
    except KeyboardInterrupt:
        print()
    finally:
        session.end(conn, sid)  # whatever is left open is picked up next time
        server.shutdown()
        server.server_close()
        session.drain()  # grades still running in this process
    print("Session ended.")


def lesson(target: str | None, context: str = "", conn=None, continue_from=None) -> int:
    """Write the lesson (or find it written), then run a session on its page. Returns its id."""
    conn = conn or store.connect()
    print(
        f"Continuing lesson {continue_from} ..."
        if continue_from is not None
        else f"Writing a lesson on {target!r} ...",
        flush=True,
    )
    lesson_id = lessons.create(conn, target or "", context, continue_from)
    run_session(conn, f"/lessons/{lesson_id}/page")
    if left := lessons.leftover_pieces(conn, lesson_id):
        print(
            f"Left for a follow-up lesson: {', '.join(left)}."
            f"\nContinue with: learn lesson --continue {lesson_id}"
        )
    return lesson_id


def review(conn=None) -> None:
    """An open-ended session in the browser: due reviews first, then lesson cards."""
    run_session(conn or store.connect(), "/review/page")


def show_streak(conn=None) -> dict:
    conn = conn or store.connect()
    p, s = streak.progress(conn), streak.today_status(conn)
    # A broken run is never announced: with none running, the streak isn't mentioned.
    if s["streak"]:
        print(f"Streak: {s['streak']} day(s). Freezes held: {s['freezes']}.")
    print("Reviewed today." if s["reviewed_today"] else "Nothing reviewed yet today.")
    for pause in p["pauses"]:
        print(f"Paused {pause['start']} to {pause['end']} (id {pause['id']}).")
    print("Learned:" if p["learned"] else "Nothing marked learned yet.")
    for card in p["learned"]:
        print(f"  - {card['prompt']}")
    return p


TEACHING = re.compile(r"^##\s*Steps used to teach it\s*$(.*)", re.MULTILINE | re.DOTALL)
SOURCE = re.compile(r"^Source:\s*(.+?)\s*$", re.MULTILINE)


def import_cards(directory: Path, conn=None) -> int:
    conn = conn or store.connect()
    if directory.is_symlink():
        print(f"skipped {directory}: it is a symlink")
        return 0
    # An absolute fallback source dedupes across runs; absolute(), not resolve(), keeps the
    # symlinked path components earlier imports stored.
    directory = directory.absolute()
    done = directory / "imported"
    added = 0
    if done.is_symlink() or done.exists() and not done.is_dir():
        why = "a symlink" if done.is_symlink() else "not a directory"
        print(f"skipped {directory}: {done.name}/ is {why}")
        return 0
    for path in sorted(directory.glob("*.md")):
        # Drafts are data from other agents: never read or move through a link.
        st = path.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_nlink > 1:
            print(f"skipped {path.name}: not a regular file")
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            print(f"skipped {path.name}: not UTF-8")
            continue
        except OSError as e:
            print(f"skipped {path.name}: unreadable ({e.strerror})")
            continue
        # A bold draft gives exactly the cards it always did. A plain draft's pairs never
        # start in its teaching notes.
        if "**Q:**" in text:
            pairs = QA.findall(text)
        else:
            pairs = PLAIN_QA.findall(
                text[: m.start()] if (m := TEACHING.search(text)) else text
            )
        if not pairs:
            print(f"skipped {path.name}: no Q: / A: pair")
            continue
        try:  # a flawed card leaves its whole draft in the inbox, to be fixed
            units = []
            for q, a in pairs:
                units.append(lessons.approved_units(q, a))
        except ValueError as e:
            print(f"skipped {path.name}: {q!r}: {e}")
            continue
        # The fallback source keeps the plain name, so a re-dropped draft still dedupes.
        target = done / path.name
        notes = (m := TEACHING.search(text)) and m[1].strip() or ""
        source = (m := SOURCE.search(text)) and m[1] or str(target)
        # Move first: a failed move leaves the draft in the inbox with none of its cards added.
        try:
            done.mkdir(exist_ok=True)
            n = 1
            while (
                target.exists() or target.is_symlink()
            ):  # never overwrite an earlier import
                target = done / f"{path.stem}-{n}{path.suffix}"
                n += 1
            path.replace(target)
        except OSError as e:
            print(
                f"skipped {path.name}: could not move it to {done.name}/ ({e.strerror})"
            )
            continue
        new = sum(
            bool(store.add_approved_card(conn, q, a, source, u, notes=notes))
            for (q, a), u in zip(pairs, units)
        )
        added += new
        print(
            f"imported {path.name}"
            + ("" if new == len(pairs) else " (some cards were already present)")
        )
    return added


def import_book(path: Path, conn=None) -> int:
    conn = conn or store.connect()
    try:
        added, updated, unchanged, removed, kept = books.import_book(conn, path)
    except ValueError as e:
        sys.exit(f"Rejected {path}; nothing imported:\n{e}")

    def counts(c):
        cards = ", ".join(f"{c[r]} {r}" for r in books.ROLES if c[r])
        return f"{c['sections']} sections and {c.total() - c['sections']} cards" + (
            f" ({cards})" if cards else ""
        )

    print(
        f"Added {counts(added)}.\nUpdated {counts(updated)}.\nUnchanged {counts(unchanged)}."
    )
    # Removed: no longer in the content, so unlinked from the book and out of reviews.
    print(f"Removed {counts(removed).removeprefix('0 sections and ')}.")
    for item, fields in kept:
        print(f"Kept your edit to {item} ({', '.join(fields)}) over the content's.")
    return added.total()


def backup(conn, tag: str) -> None:
    """Back the database up beside it, to a new file, never over an existing one."""
    path = store.db_path_of(conn)
    copy = path.with_name(
        f"{path.name}.bak-pre-{tag}-{datetime.now():%Y%m%d-%H%M%S-%f}"
    )
    try:
        copy.touch(exist_ok=False)
    except FileExistsError:
        sys.exit(f"{copy} already exists; not overwriting it.")
    with sqlite3.connect(copy) as dest:
        conn.backup(dest)
    dest.close()
    print(f"Backed up {path} to {copy}.")


def audit_cards(ids=None, cold=True, out: Path | None = None, conn=None) -> int:
    """Print the audit table; with `out`, also save every card's result as JSON. Returns
    how many cards failed."""
    conn = conn or store.connect()
    results = audit.audit(conn, ids, cold)
    if out:
        out.write_text(
            json.dumps(results, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    print(audit.table(results))
    return sum(bool(r["failed"]) for r in results)


def repair_cards(plan_path: Path, apply: bool, conn=None) -> int:
    """List what a repair plan changes; with `apply`, back the database up and apply it.
    A plan with any problem changes nothing."""
    conn = conn or store.connect()
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    if bad := audit.problems(conn, plan):
        sys.exit("Plan rejected; nothing changed:\n" + "\n".join(bad))
    for line in audit.describe(conn, plan):
        print(line)
    if not apply:
        print(
            f"Dry run: {len(plan['repairs'])} repairs. Run with --apply to make them."
        )
        return 0
    backup(conn, "repair")
    n = audit.apply(conn, plan)
    print(f"Edited {n['edited']}, added {n['added']}, deleted {n['deleted']} cards.")
    return len(plan["repairs"])


def port_old_cards(srs_db: Path, dry_run: bool, conn=None) -> int:
    """Port the old app's cards; a live run first backs the database up beside it, to a
    new file, never over an existing one."""
    conn = conn or store.connect()
    if not dry_run:
        backup(conn, "port")
    cards, skipped = store.port_old_cards(conn, srs_db, dry_run=dry_run)
    day = {
        c["prompt"]: streak.review_day(
            datetime.fromisoformat(c["due"]), conn
        ).isoformat()
        for c in cards
        if c["due"]
    }
    for c in cards:
        was = f"  (was due {c['original_due'][:10]})" if c["original_due"] else ""
        print(f"{day.get(c['prompt'], 'pending'):<10}  {c['prompt']}{was}")
    spread = Counter(day[c["prompt"]] for c in cards if c["original_due"])
    if spread:
        print(
            f"Spread {spread.total()} overdue cards over {len(spread)} days, oldest due first:"
        )
        for d, n in sorted(spread.items()):
            print(f"  {d}  {n}")
    pending = sum(not c["due"] for c in cards)
    print(
        f"{'Would add' if dry_run else 'Added'} {len(cards)} cards ({len(cards) - pending}"
        f" scheduled, {pending} pending) from {srs_db}; skipped {skipped} already here."
    )
    return len(cards)


def attach_diagram(svg: Path, step: int | None, item: int | None, conn=None) -> int:
    """Store a hand-drawn SVG on one lesson card (step) or on an item; returns the exit code."""
    table, row_id = ("steps", step) if step is not None else ("items", item)
    try:
        store.set_diagram(
            conn or store.connect(), table, row_id, svg.read_text(encoding="utf-8")
        )
    except (OSError, ValueError, KeyError) as e:
        print(f"learn attach-diagram: {e}", file=sys.stderr)
        return 1
    print(f"Diagram attached to {table[:-1]} {row_id}.")
    return 0


def check_backend(parser):
    """Refuse a mistyped LEARN_LLM up front, before any model call fails on it."""
    if (backend := os.environ.get("LEARN_LLM", "claude")) not in llm.BACKENDS:
        parser.error(
            f"LEARN_LLM must be one of {', '.join(llm.BACKENDS)}, not {backend!r}"
        )


def main(argv=None):
    parser = argparse.ArgumentParser(prog="learn", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    lesson_p = p = sub.add_parser(
        "lesson", help="learn a target through a card lesson, in the browser"
    )
    p.add_argument("target", nargs="?")
    p.add_argument(
        "--context", type=Path, help="file with text to build the lesson from"
    )
    p.add_argument(
        "--continue",
        type=int,
        dest="continue_from",
        metavar="LESSON_ID",
        help="teach the pieces that lesson left for a follow-up",
    )
    sub.add_parser(
        "review", help="due reviews, then unfinished lesson cards, in the browser"
    )
    sub.add_parser("streak", help="show streak and what you have learned")
    p = sub.add_parser("pause", help="pause the streak for a date range")
    p.add_argument("start", type=date.fromisoformat)
    p.add_argument("end", type=date.fromisoformat, nargs="?")
    pause_cards_p = p = sub.add_parser(
        "pause-cards",
        help="keep cards never answered in Learn out of reviews through a date",
    )
    p.add_argument("until", type=date.fromisoformat, nargs="?", metavar="YYYY-MM-DD")
    p.add_argument("--off", action="store_true", help="end the pause now")
    p = sub.add_parser("serve", help="run the JSON HTTP API")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument(
        "--allow-host",
        action="append",
        default=[],
        help="extra Host name clients may use (e.g. the tailnet name)",
    )
    p = sub.add_parser("drill", help="explain-this-PR drill")
    p.add_argument("diff", help="diff file, - for stdin, or owner/repo#N")
    p = sub.add_parser("import-cards", help="import Markdown card drafts")
    p.add_argument(
        "dir", nargs="?", type=Path, default=Path("~/inbox/learning").expanduser()
    )
    p = sub.add_parser(
        "import-concepts", help="copy concept states from the SRS database"
    )
    p.add_argument(
        "db", nargs="?", type=Path, default=Path("~/.srs/srs.db").expanduser()
    )
    p = sub.add_parser(
        "port-old-cards",
        help="copy the old app's active cards, with their"
        " schedule, from the SRS database",
    )
    p.add_argument(
        "db", nargs="?", type=Path, default=Path("~/.srs/srs.db").expanduser()
    )
    p.add_argument("--dry-run", action="store_true", help="list the cards it would add")
    p = sub.add_parser(
        "import-book", help="import a book's sections and cards, checked"
    )
    p.add_argument(
        "content",
        type=Path,
        help="the book's content JSON, e.g. content/pride-and-prejudice.json",
    )
    p = sub.add_parser(
        "audit-cards", help="check every card is atomic and answerable cold"
    )
    p.add_argument(
        "--ids",
        type=lambda s: {int(x) for x in s.split(",")},
        help="only these card ids, comma-separated",
    )
    p.add_argument("--no-cold", action="store_true", help="skip the cold-answer screen")
    p.add_argument(
        "--json", type=Path, dest="out", help="save every card's result here"
    )
    p = sub.add_parser(
        "repair-cards",
        help="apply a reviewed card repair plan (dry run unless --apply)",
    )
    p.add_argument("plan", type=Path, help="a reviewed repair plan (JSON)")
    p.add_argument("--apply", action="store_true", help="back the DB up, then apply it")
    p = sub.add_parser(
        "attach-diagram",
        help="show a hand-drawn SVG beside one lesson card or every card of an item",
    )
    p.add_argument("svg", type=Path)
    to = p.add_mutually_exclusive_group(required=True)
    to.add_argument(
        "--step", type=int, help="the card's step_id, from GET /lessons/{id}/page"
    )
    to.add_argument(
        "--item", type=int, help="the item_id; a card's own diagram wins over it"
    )
    sub.add_parser("mcp", help="run the MCP server (stdio) over the API at LEARN_URL")
    args = parser.parse_args(argv)
    if args.command == "attach-diagram":  # needs no model backend
        sys.exit(attach_diagram(args.svg.expanduser(), args.step, args.item))
    if args.command == "pause-cards":  # needs no model backend
        if bool(args.until) == args.off:
            pause_cards_p.error("give the pause's last day or --off")
        conn = store.connect()
        try:
            store.set_card_pause(conn, args.until)
        except ValueError as e:
            pause_cards_p.error(str(e))
        until = store.cards_paused_until(conn)
        print(f"Cards paused through {until}." if until else "Card pause is off.")
        return
    if args.command == "mcp":  # talks to the API, which has the model backend
        from learn.mcp_server import server

        server.run()
        return
    check_backend(parser)
    if args.command == "lesson":
        if not args.target and args.continue_from is None:
            lesson_p.error("give a target or --continue LESSON_ID")
        lesson(
            args.target,
            args.context.read_text(encoding="utf-8") if args.context else "",
            continue_from=args.continue_from,
        )
    elif args.command == "review":
        review()
    elif args.command == "streak":
        show_streak()
    elif args.command == "pause":
        print(
            f"pause {streak.add_pause(store.connect(), args.start, args.end or args.start)}"
        )
    elif args.command == "serve":
        print(f"listening on http://{args.host}:{args.port}", flush=True)
        speech.warm()
        api.make_server(
            args.host, args.port, allowed_hosts=args.allow_host
        ).serve_forever()
    elif args.command == "drill":
        drill(args.diff)
    elif args.command == "import-concepts":
        store.import_concepts(store.connect(), args.db.expanduser())
        print("Concepts imported.")
    elif args.command == "import-book":
        import_book(args.content.expanduser())
    elif args.command == "port-old-cards":
        port_old_cards(args.db.expanduser(), args.dry_run)
    elif args.command == "audit-cards":
        sys.exit(1 if audit_cards(args.ids, not args.no_cold, args.out) else 0)
    elif args.command == "repair-cards":
        repair_cards(args.plan.expanduser(), args.apply)
    else:
        import_cards(args.dir.expanduser())
