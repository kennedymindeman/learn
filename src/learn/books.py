"""Books: a book's sections and questions, imported only once every quote is checked
against the book's source text."""

import json
import re
import sqlite3
from collections import Counter
from pathlib import Path

from fsrs import Card

from learn import checks, store

ROLES = ("preview", "recall", "line_finish", "line_who", "line_why", "concept", "vocab")
TOKEN = re.compile(r"\{ch:(\d+)\}")      # a chapter reference in stored prose
VOLUMES_ONLY = re.compile(r"\{vol:([^{}]*)\}")  # text shown only under volume numbering
ROMAN = "I II III IV V VI VII VIII IX X".split()
HEADING = re.compile(r"(?m)^\s*(?:CHAPTER|Chapter) [IVXLC]+\.?\]?\s*$")
LEAK_RUN = 5    # words in a row of a line's ending that no other card may show


def chapter(book, ch: int) -> str:
    """Source chapter `ch` (1 to n) as his copy numbers it. `book` is a books row."""
    if book["numbering"] == "volumes":
        for vol, length in enumerate(json.loads(book["volumes"])):
            if ch <= length:
                return f"Vol. {ROMAN[vol]}, ch. {ch}"
            ch -= length
        raise ValueError("chapter past the last volume")
    return f"Chapter {ch}"


def render(book, text: str) -> str:
    """Stored prose with its {ch:N} tokens in the book's numbering, and its
    {vol:text} tokens shown only when that numbering has volumes."""
    text = VOLUMES_ONLY.sub(lambda m: m[1] if book["numbering"] == "volumes" else "", text)
    return TOKEN.sub(lambda m: chapter(book, int(m[1])), text)


def _norm(text: str) -> str:
    # Gutenberg marks italics with underscores; content may use curly quotes.
    text = re.sub(r"[“”]", '"', text)
    text = re.sub(r"[‘’]", "'", text).replace("_", "")
    return " ".join(text.split())


def chapters(text: str) -> dict[int, str]:
    """A Project Gutenberg text's chapters, 1 to n, normalized for quote matching."""
    text = text.split("*** END OF THE PROJECT GUTENBERG")[0]
    return {i: _norm(part) for i, part in enumerate(HEADING.split(text)) if i}


def questions(book: dict) -> list[dict]:
    """Every card the content asks, with the (chapter, quote) pairs it cites. `item` names
    the card within the book (its question's, key line's or concept's id), so a re-import
    finds it again after its text is corrected or it moves. None: the content has no id.
    `reveals` lists the items whose answer the card gives away (a finish card's answer is
    its line's ending): a line's who and why cards show their line, and each section's
    `reveals` list names the rest, card by card, with the reason."""
    out = []
    for i, s in enumerate(book["sections"]):
        for role in ("preview", "recall"):
            for it in s[role]:
                mc = it["type"] == "mc"
                item = it.get("id") and f"question-{it['id']}"
                out.append({"section": i, "item": item, "role": role, "ch": it["ch"],
                            "key": None, "prompt": it["q"], "kind": "mc" if mc else "free",
                            "answer": it["options"][it["answer"]] if mc else it["answer"],
                            "options": it.get("options"), "units": it.get("units", []),
                            "explanation": it.get("explanation", ""), "reveals": [],
                            "span": it["quote"], "quotes": [(e["ch"], e["quote"])
                                                            for e in [it, *it.get("also", [])]]})
        for q in s["quotes"]:
            line, who, finish = f"“{q['quote']}”", q.get("who"), f"line_finish-{q['id']}"
            base = {"section": i, "ch": q["ch"], "key": q["id"], "kind": "free", "options": None,
                    "explanation": "", "span": q["quote"], "quotes": [(q["ch"], q["quote"])]}
            # No who card when another line of the same scene would give its answer away
            # and be given away by it in turn; no why card when the content gives no why.
            # A card's own wording (finish_q, why_q, who's q) replaces the stock question.
            whos = [base | {"item": f"line_who-{q['id']}", "role": "line_who",
                            "prompt": who.get("q", f"Who says it, and when? {line}"),
                            "kind": "mc", "options": who["options"],
                            "answer": who["options"][who["answer"]],
                            "units": who.get("units", []), "reveals": [finish],
                            "asks_speaker": "q" not in who}] if who else []
            whys = [base | {"item": f"line_why-{q['id']}", "role": "line_why",
                            "prompt": q.get("why_q", f"Why does this line matter? {line}"),
                            "answer": q["why"], "units": q.get("why_units", []),
                            "explanation": q.get("why_explanation", ""),
                            "reveals": [finish]}] if "why" in q else []
            out += [base | {"item": finish, "role": "line_finish",
                            "prompt": q.get("finish_q", f"Finish the line: “{q['start']} …”"),
                            "answer": f"…{q['quote'][len(q['start']):].strip()}",
                            "units": q.get("finish_units", []),
                            "start": q["start"], "reveals": []},
                    *whos, *whys]
        for c in s["concepts"]:
            out.append({"section": i, "item": f"concept-{c['id']}", "role": "concept",
                        "ch": c["ch"], "key": None, "prompt": c["q"], "kind": "free",
                        "answer": c["answer"], "options": None, "units": c.get("units", []),
                        "explanation": c["title"],
                        "reveals": [], "span": c["quote"], "quotes": [(c["ch"], c["quote"])]})
    items = {q["item"]: q for q in out}
    for i, s in enumerate(book["sections"]):
        for e in s.get("reveals", []) if isinstance(s.get("reveals", []), list) else []:
            if not (isinstance(e, dict) and isinstance(e.get("card"), str)
                    and isinstance(e.get("reveals"), str)):
                continue  # problems() says why
            card, other = items.get(e["card"]), e["reveals"]
            if (card and card["section"] == i and other in items and other != card["item"]
                    and other not in card["reveals"]):
                card["reveals"].append(other)
    return out


def reveals(conn) -> set[tuple[int, int]]:
    """Every (card, revealed card) pair: the card gives away the other's answer (a finish
    card's: its line's ending), so ask the revealed card first."""
    return {tuple(r) for r in conn.execute("SELECT card_id, revealed_id FROM book_card_reveals")}


def revealed_by(conn, card_id: int) -> set[int]:
    """The cards whose answer card `card_id` gives away."""
    return {r[0] for r in conn.execute("SELECT revealed_id FROM book_card_reveals"
                                       " WHERE card_id = ?", (card_id,))}


def _cycles(graph: dict[str, list[str]]) -> list[list[str]]:
    """Cycles in the reveals graph, each as the path that closes it."""
    found, state = [], {}

    def visit(node, path):
        state[node] = "open"
        for nxt in graph.get(node, []):
            if state.get(nxt) == "open":
                found.append(path[path.index(nxt):] + [nxt])
            elif nxt not in state:
                visit(nxt, path + [nxt])
        state[node] = "done"

    for node in graph:
        if node not in state:
            visit(node, [node])
    return found


def _speaker(option: str, aliases: dict) -> str:
    """The option's speaker under their one name (the book's `aliases` map the others)."""
    said = option.split(",")[0].strip()
    return aliases.get(said, said)


def problems(book: dict, qs: list[dict], text: str) -> list[str]:
    """Why the content may not be imported; empty means it may."""
    exact = chapters(text)
    aliases = book.get("aliases", {})
    bad = [f"the book has no {field}" for field in ("slug", "title", "author", "source_url")
           if not (isinstance(book.get(field), str) and book[field].strip())]
    for item, n in Counter(q["item"] for q in qs).items():
        if item is None:
            bad.append(f"{n} preview or recall questions have no id")
        elif n > 1:
            bad.append(f"the id of {item!r} is used twice")
    for key, n in Counter(s.get("id") for s in book["sections"]).items():
        if key is None:
            bad.append(f"{n} sections have no id")
        elif n > 1:
            bad.append(f"the section id {key!r} is used twice")
    if book["numbering"] not in ("straight", "volumes"):
        bad.append(f"numbering must be straight or volumes, not {book['numbering']!r}")
    elif book["numbering"] == "volumes" and sum(book["volumes"]) != len(exact):
        bad.append(f"volumes {book['volumes']} don't add up to the text's {len(exact)} chapters")
    # Every chapter is in exactly one section, in order: a lookup files under its chapter's.
    nxt = 1
    for i, s in enumerate(book["sections"]):
        if (s["from"], s["to"]) != (nxt, max(s["to"], nxt)):
            bad.append(f"section {i + 1} covers chapters {s['from']} to {s['to']}; it must"
                       f" start at chapter {nxt} and not end before it")
        nxt = max(nxt, s["to"] + 1)
    if nxt != len(exact) + 1:
        bad.append(f"the sections end at chapter {nxt - 1}, not the text's last, {len(exact)}")
    prose =[s["summary"] for s in book["sections"]] + [
        t for q in qs for t in (q["prompt"], q["answer"], q["explanation"], *(q["options"] or []))]
    items = {q["item"]: q for q in qs}
    for i, s in enumerate(book["sections"]):
        listed = set()
        if not isinstance(s.get("reveals", []), list):
            bad.append(f"section {i + 1} reveals must be a list of entries, not"
                       f" {s['reveals']!r}")
            continue
        for e in s.get("reveals", []):
            if not (isinstance(e, dict) and isinstance(e.get("card"), str)
                    and isinstance(e.get("reveals"), str)):
                bad.append(f"section {i + 1} reveals: {e!r} needs a card and the card it"
                           " reveals, as item names")
                continue
            card, other = e["card"], e["reveals"]
            where = f"section {i + 1} reveals {card} -> {other}"
            for ref in (card, other):
                if ref not in items or items[ref]["section"] != i:
                    bad.append(f"{where}: {ref!r} is no card of section {i + 1}")
            implied = card in items and items[card]["role"] in ("line_who", "line_why") and (
                other == f"line_finish-{items[card]['key']}")
            if card == other:
                bad.append(f"{where}: a card can't reveal itself")
            elif (card, other) in listed:
                bad.append(f"{where}: listed twice")
            elif implied:
                bad.append(f"{where}: implied already (a line's who and why cards show it)")
            elif other in items and items[other]["role"] == "preview":
                bad.append(f"{where}: a preview is asked before its section is read, so"
                           " nothing in the section can give it away")
            elif card in items and items[card]["role"] == "preview":
                bad.append(f"{where}: a preview is shown before anything in its section is"
                           " asked, so no order can ask the other first; reword it")
            elif other in items and (items[other]["role"], items[other]["kind"]) == (
                    "recall", "mc"):
                bad.append(f"{where}: a multiple-choice recall card is asked only in"
                           " reviews, never at the break, so the break could never ask it"
                           " first; reword one of them")
            if not str(e.get("because", "")).strip():
                bad.append(f"{where}: says no reason (`because`)")
            listed.add((card, other))
    for cycle in _cycles({q["item"]: q["reveals"] for q in qs}):
        bad.append(f"reveals form a cycle, so no order asks each card first: "
                   f"{' -> '.join(cycle)}")
    for t in prose:
        # {vol:...} may not hold another token: rendering would leave its brace behind.
        if re.search(r"[{}]", TOKEN.sub("", VOLUMES_ONLY.sub("", t))):
            bad.append(f"malformed or nested token in {t!r}")
    for n in sorted({int(n) for t in prose for n in TOKEN.findall(t)}):
        if not 1 <= n <= len(exact):
            bad.append(f"chapter token {{ch:{n}}} is outside chapters 1 to {len(exact)}")
    # A line's ending, LEAK_RUN words in a row, never shows on another card's front, nor
    # on the back of a card in an earlier section (a spoiler), nor on the back of another
    # card in its section unless that card reveals the line's finish card: the section
    # break asks those cards alongside the line. A paraphrase is beyond this check, so
    # the content lists those in `reveals` too.
    endings = {q["key"]: (q["section"], checks.words(q["span"][len(q["start"]):]))
               for q in qs if q["role"] == "line_finish"}

    def runs(words):
        n = min(LEAK_RUN, len(words))
        return [" ".join(words[k:k + n]) for k in range(len(words) - n + 1)]

    # A section's summary shows once it is passed: it may not give away an ending or a
    # multiple-choice answer (3 words or more) of its own section or a later one.
    for i, s in enumerate(book["sections"]):
        shown = f" {' '.join(checks.words(s['summary']))} "
        for q in qs:
            if q["section"] < i:
                continue
            if q["role"] == "line_finish":
                given = [r for r in runs(endings[q["key"]][1]) if f" {r} " in shown]
            else:
                answer = " ".join(checks.words(q["answer"]))
                given = [answer] if q["kind"] == "mc" and len(answer.split()) >= 3 and (
                    f" {answer} " in shown) else []
            if given:
                bad.append(f"section {i + 1} summary gives away {q['item']}: {given[0]!r}")
    # A preview is shown at the previous section's break: its front may not hold that
    # section's multiple-choice recall answers (2 words or more), asked only in reviews
    # and so beyond any reveals edge. A paraphrase is beyond this check.
    for q in qs:
        if q["role"] != "preview" or not q["section"]:
            continue
        front = f" {' '.join(checks.words(' '.join([q['prompt'], *(q['options'] or [])])))} "
        for m in qs:
            answer = " ".join(checks.words(m["answer"]))
            if (m["section"] == q["section"] - 1 and (m["role"], m["kind"]) == ("recall", "mc")
                    and len(answer.split()) >= 2 and f" {answer} " in front):
                bad.append(f"section {q['section'] + 1} preview {q['prompt']!r} gives away"
                           f" {m['item']} of section {q['section']}, whose break shows it:"
                           f" {answer!r}")
    seen, positions, lengths = set(), {}, {}
    for q in qs:
        where = f"section {q['section'] + 1} {q['role']} {q['prompt']!r}"
        s = book["sections"][q["section"]]
        for ch in sorted({ch for ch, _ in q["quotes"]} - set(range(s["from"], s["to"] + 1))):
            bad.append(f"{where}: cites chapter {ch}, outside its section's chapters"
                       f" {s['from']} to {s['to']}")
        for ch, quote in q["quotes"]:
            # Matching ignores the text's italics underscores and line breaks, so a quote
            # holding either would pass the check yet show wrongly.
            if "_" in quote or re.search(r"[^\S ]|  |^ | $", quote):
                bad.append(f"{where}: quote has an underscore or stray whitespace: {quote!r}")
            elif not re.search(rf"(?<!\w){re.escape(_norm(quote))}(?!\w)", exact.get(ch, "")):
                bad.append(f"{where}: quote not found verbatim in chapter {ch} (matching case,"
                           f" whole words): {quote!r}")
        if "start" in q:
            start, rest = q["start"], q["span"][len(q["start"]):]
            if not q["span"].startswith(start):
                bad.append(f"{where}: the line doesn't begin with its start {start!r}")
            elif not rest.strip():
                bad.append(f"{where}: the start {start!r} is the whole line")
            elif re.search(r"\w$", start) and re.match(r"\w", rest):
                bad.append(f"{where}: the start {start!r} ends mid-word")
        if checks.gives_away(q["prompt"], q["answer"]):
            bad.append(f"{where}: front gives away its answer {q['answer']!r}")
        if q["prompt"] in seen:
            bad.append(f"{where}: the same question is asked twice")
        seen.add(q["prompt"])
        front = f" {' '.join(checks.words(' '.join([q['prompt'], *(q['options'] or [])])))} "
        back = f" {' '.join(checks.words(' '.join([q['answer'], q['explanation']])))} "
        for key, (section, w) in endings.items():
            if section == q["section"]:
                shows = front if f"line_finish-{key}" in q["reveals"] else front + back
            else:
                shows = front + back if section > q["section"] else front
            if key != q["key"] and (shown := [r for r in runs(w) if f" {r} " in shows]):
                bad.append(f"{where}: shows the ending of key line {key!r}: {shown[0]!r}")
        # A who card worded to ask whose thoughts and when may name one speaker throughout.
        if q["role"] == "line_who" and q["asks_speaker"]:
            said = _speaker(q["answer"], aliases)
            names = [said, *(a for a, name in aliases.items() if name == said)]
            wrong = [o for o in q["options"] if o != q["answer"]]
            if len({_speaker(o, aliases) for o in q["options"]}) < len(q["options"]):
                bad.append(f"{where}: two options have the same speaker")
            if any(re.search(rf"(?<!\w){re.escape(n)}(?!\w)", o) for o in wrong for n in names):
                bad.append(f"{where}: a wrong option names the speaker, {said}")
        if q["kind"] == "mc":
            k = len(q["options"])
            positions.setdefault(k, Counter())[q["options"].index(q["answer"])] += 1
            rest = [len(o) for o in q["options"] if o != q["answer"]]
            n = len(q["answer"])
            lengths.setdefault(k, []).append(
                "longest" if n > max(rest) else "shortest" if n < min(rest) else "between")
    # Neither an option's position nor its length may point at the answer. With k options
    # the answer sits at each position, and is the longest and the shortest option, in
    # about 1 of k questions (between half and one and a half times that). A book whose
    # answer is never the longest teaches him to rule the longest out.
    for k, ranks in sorted(lengths.items()):
        counts = [(f"option {'ABCDEFGH'[p]}", positions[k][p]) for p in range(k)]
        counts += [(f"the {r} option", ranks.count(r)) for r in ("longest", "shortest")]
        for what, n in counts:
            if not 0.5 / k <= n / len(ranks) <= 1.5 / k:
                bad.append(f"the answer is {what} in {n} of {len(ranks)} {k}-option"
                           f" questions; expected about 1 in {k}")
    return bad


FIELDS = ("prompt", "answer", "kind", "options", "idea_units", "explanation", "source_span",
          "source_url")
UNIT = ("answer", "options", "kind", "idea_units")  # kept or replaced together


def import_book(conn, path: Path) -> tuple[Counter, Counter, Counter, Counter, list]:
    """Import a book's content file, all of it or nothing. Returns (added, updated,
    unchanged, removed) counts of sections and of cards by role, and the (item, fields)
    edits of his it kept. Raises ValueError naming every problem before anything is
    written. New cards stay out of reviews (no FSRS state) until served.

    A card already imported, found by its item wherever the content now puts it, takes
    the content's corrected text in place and keeps its FSRS state and history: a fix to
    the wording, a distractor or a chapter is still the same question to him. A field he
    edited himself since the last import keeps his edit (reported, never overwritten).
    A card whose question left the content is unlinked from the book and kept out of
    reviews, keeping its history; putting the question back links the card again. A
    section, found by its id, leaves only if reading never reached it, taking none of
    his vocab cards or lookups: they move to the section now holding their chapter. No card is added to one reading has reached, or moves in from one it hasn't.
    Vocab cards he linked to the book are his, not the content's: left alone."""
    try:
        book = json.loads(path.read_text(encoding="utf-8"))  # bad JSON: a ValueError
        text = (path.parent / book["source_text"]).read_text(encoding="utf-8")
        qs = questions(book)
        bad = problems(book, qs, text)
    except OSError as e:
        raise ValueError(f"can't read {e.filename}: {e.strerror}") from None
    except (KeyError, TypeError, IndexError, AttributeError) as e:
        raise ValueError(f"the content is malformed ({type(e).__name__}: {e})") from None
    if bad:
        raise ValueError("\n".join(bad))
    columns = {t: {r[1] for r in conn.execute(f"PRAGMA table_info({t})")}
               for t in ("book_sections", "book_card_reveals")}
    if "key" not in columns["book_sections"] or "revealed_id" not in columns[
            "book_card_reveals"]:
        raise ValueError("the DB holds book tables from an older importer. Drop them and"
                         " the book's cards (DROP TABLE book_card_reveals, book_card_state,"
                         " book_cards, book_sections, books; DELETE FROM cards WHERE source ="
                         f" {book['title']!r}), then import again")
    try:
        return _write(conn, book, qs)
    except sqlite3.IntegrityError as e:  # rolled back; the checks above should prevent it
        raise ValueError(f"the content clashes with what the DB holds: {e}") from None
    except sqlite3.OperationalError as e:  # rolled back, e.g. another writer holds the DB
        raise ValueError(f"the DB refused the import ({e}); try again once nothing else is"
                         " writing to it") from None


def _write(conn, book, qs):
    added, updated, unchanged, removed, kept = Counter(), Counter(), Counter(), Counter(), []
    now = store.now().isoformat()
    with conn:
        # A book already imported keeps its numbering: that is his setting now.
        conn.execute("INSERT OR IGNORE INTO books (slug, title, author, source_url, numbering,"
                     " volumes, created_at) VALUES (?,?,?,?,?,?,?)",
                     (book["slug"], book["title"], book["author"], book["source_url"],
                      book["numbering"], json.dumps(book.get("volumes", [])), now))
        conn.execute("UPDATE books SET title = ?, author = ?, source_url = ? WHERE slug = ?",
                     (book["title"], book["author"], book["source_url"], book["slug"]))
        book_id = conn.execute("SELECT id FROM books WHERE slug = ?",
                               (book["slug"],)).fetchone()[0]
        old_sections = {r["key"]: r for r in conn.execute(
            "SELECT * FROM book_sections WHERE book_id = ?", (book_id,))}
        # Free every position first, so sections can be reordered, merged or inserted.
        conn.execute("UPDATE book_sections SET idx = -1 - idx WHERE book_id = ?", (book_id,))
        sections = []
        for i, s in enumerate(book["sections"]):
            new = {"idx": i, "first_ch": s["from"], "last_ch": s["to"], "summary": s["summary"]}
            row = old_sections.get(s["id"])
            if row is None:
                sections.append(conn.execute(
                    "INSERT INTO book_sections (book_id, key, idx, first_ch, last_ch, summary)"
                    " VALUES (?,?,?,?,?,?)", (book_id, s["id"], *new.values())).lastrowid)
                added["sections"] += 1
                continue
            sections.append(row["id"])
            conn.execute("UPDATE book_sections SET idx = ?, first_ch = ?, last_ch = ?,"
                         " summary = ? WHERE id = ?", (*new.values(), row["id"]))
            (updated if any(row[f] != v for f, v in new.items()) else unchanged)["sections"] += 1

        # Cards are found through the book's links and its record of what each import
        # wrote, never by title or URL, which the content or he may change.
        links = conn.execute("SELECT b.*, s.key AS section FROM book_cards b JOIN book_sections"
                             " s ON s.id = b.section_id WHERE s.book_id = ?",
                             (book_id,)).fetchall()
        old = {r["item"]: r for r in links if r["role"] != "vocab"}
        state = {r["card_id"]: r for r in conn.execute(
            "SELECT * FROM book_card_state WHERE book_id = ?", (book_id,))}
        cards = {r["id"]: r for r in conn.execute(
            "SELECT * FROM cards WHERE id IN (SELECT card_id FROM book_card_state WHERE"
            " book_id = ?) OR id IN (SELECT card_id FROM book_cards WHERE section_id IN"
            " (SELECT id FROM book_sections WHERE book_id = ?))", (book_id, book_id))}
        old_reveals = {r["card_id"]: revealed_by(conn, r["card_id"]) for r in old.values()}
        # Settle every question's card before writing any: the card linked to its item,
        # else a removed card the content asked with this prompt (the question put back),
        # else a new one.
        rows = {q["item"]: cards[old[q["item"]]["card_id"]] for q in qs if q["item"] in old}
        mine = {r["id"] for r in rows.values()}
        # A card whose question was removed, or whose item left the content just now (its
        # id renamed), goes to a new item asking the prompt the content last gave it. No
        # other item's card is in this pool, so none is taken from its item.
        items_now = {q["item"] for q in qs}
        free = {}
        for cid in [r["card_id"] for r in state.values() if r["removed_at"]] + [
                link["card_id"] for link in old.values() if link["item"] not in items_now]:
            last = json.loads(state[cid]["imported"]) if cid in state else {}
            free[last.get("prompt", cards[cid]["prompt"])] = cards[cid]
        for q in qs:
            if q["item"] not in rows and q["prompt"] in free:
                rows[q["item"]] = free.pop(q["prompt"])
        mine = {r["id"] for r in rows.values()}
        reached = {k for k, r in old_sections.items() if _reached(conn, r["id"])}
        guard = [f"section {s['id']!r}: reading has reached it, so its chapters can't change"
                 f" from {old_sections[s['id']]['first_ch']} to"
                 f" {old_sections[s['id']]['last_ch']} to {s['from']} to {s['to']}"
                 for s in book["sections"] if s["id"] in reached and (
                     old_sections[s["id"]]["first_ch"], old_sections[s["id"]]["last_ch"]) != (
                     s["from"], s["to"])]
        # The section each settled card was in: its link's, or a removed card's last one.
        came = {link["card_id"]: link["section"] for link in old.values()} | {
            cid: json.loads(r["imported"]).get("section") for cid, r in state.items()
            if r["removed_at"]}
        for q in qs:
            row, key = rows.get(q["item"]), book["sections"][q["section"]]["id"]
            was = came.get(row["id"]) if row else None
            if key in reached and row and was is None:
                guard.append(f"{q['item']} can't be put back into section {key!r}, which"
                             " reading has reached: the importer that removed it didn't"
                             " record the section it was in")
            elif key in reached and was is None:
                guard.append(f"{q['item']} can't be added to section {key!r}, which reading"
                             " has reached")
            elif key in reached and was not in reached:
                guard.append(f"{q['item']} can't move from section {was!r} into"
                             f" {key!r}, which reading has reached")
        if guard:
            raise ValueError("\n".join(guard))
        plans = {}
        for q in qs:
            row = rows.get(q["item"])
            new = _fields(book, q)
            if row is None:
                plans[q["item"]] = (row, new)
                continue
            # His own edit since the last import: a field that no longer matches it. An
            # answer, its options, its idea units and the card's kind go together: an edit
            # to any of them keeps all four as he left them. An older import recorded no
            # units, so the content's apply.
            last = json.loads(state[row["id"]]["imported"]) if row["id"] in state else {}
            his = [f for f in FIELDS if f in last and row[f] != last[f]]
            if set(his) & set(UNIT):
                his = list(dict.fromkeys(his + list(UNIT)))
            final = {f: row[f] if f in his else v for f, v in new.items()}
            if final["kind"] == "mc" and final["answer"] not in json.loads(final["options"]):
                raise ValueError(f"{q['item']}: his edit left the answer {final['answer']!r}"
                                 " outside the card's options; fix the card, then import"
                                 " again")
            plans[q["item"]] = (row, final)
            if differ := [f for f in FIELDS if f in his and row[f] != new[f]]:
                kept.append((q["item"], differ))
        # Any other card with the book's title (a removed question's, a vocab card) keeps
        # its prompt.
        held = {r["prompt"]: r["id"] for r in conn.execute(
            "SELECT id, prompt FROM cards WHERE source = ?", (book["title"],))
            if r["id"] not in mine}
        for q in qs:
            prompt = plans[q["item"]][1]["prompt"]
            if prompt in held:
                raise ValueError(f"section {q['section'] + 1} {q['role']} {prompt!r}: card"
                                 f" {held[prompt]}, which no question in the content claims,"
                                 " already has that prompt; word it differently")
        # Free every prompt that changes, so two questions can swap prompts.
        for row, final in plans.values():
            if row and row["prompt"] != final["prompt"]:
                conn.execute("UPDATE cards SET prompt = ? WHERE id = ?",
                             (f"\0{row['id']}", row["id"]))
        content_links = ("FROM book_cards WHERE role != 'vocab' AND section_id IN"
                         " (SELECT id FROM book_sections WHERE book_id = ?)")
        conn.execute(f"DELETE FROM book_card_reveals WHERE card_id IN (SELECT card_id"
                     f" {content_links})", (book_id,))
        conn.execute(f"DELETE {content_links}", (book_id,))
        ids, changed = {}, {}
        for q in qs:
            row, final = plans[q["item"]]
            ids[q["item"]], changed[q["item"]] = _write_card(conn, book, final, row)
            conn.execute("INSERT INTO book_cards VALUES (?,?,?,?,?,?)",
                         (ids[q["item"]], sections[q["section"]], q["item"], q["role"],
                          q["ch"], q["key"]))
            conn.execute("INSERT OR REPLACE INTO book_card_state VALUES (?,?,?,NULL)",
                         (ids[q["item"]], book_id, json.dumps(_fields(book, q) | {
                             "section": book["sections"][q["section"]]["id"]})))
        for q in qs:
            cid, link, row = ids[q["item"]], old.get(q["item"]), plans[q["item"]][0]
            conn.executemany("INSERT INTO book_card_reveals VALUES (?,?)",
                             [(cid, ids[other]) for other in q["reveals"]])
            section = book["sections"][q["section"]]["id"]
            if row is None:
                added[q["role"]] += 1
            elif changed[q["item"]] or not link or old_reveals[cid] != {
                    ids[other] for other in q["reveals"]} or (
                    link["section"], link["role"], link["ch"], link["quote_key"]) != (
                    section, q["role"], q["ch"], q["key"]):
                updated[q["role"]] += 1
            else:
                unchanged[q["role"]] += 1
        for link in old.values():
            if link["card_id"] not in mine:
                removed[link["role"]] += 1
                card = cards[link["card_id"]]
                # The section it left goes into what an older import wrote too.
                conn.execute("INSERT INTO book_card_state VALUES (?,?,?,?) ON CONFLICT"
                             " (card_id) DO UPDATE SET removed_at = excluded.removed_at,"
                             " imported = json_set(imported, '$.section', ?)",
                             (card["id"], book_id, json.dumps({f: card[f] for f in FIELDS}
                                                              | {"section": link["section"]}),
                              now, link["section"]))
        # Every removed card stays out of reviews, whatever reviewed it since.
        conn.execute("UPDATE cards SET due = NULL WHERE id IN (SELECT card_id FROM"
                     " book_card_state WHERE book_id = ? AND removed_at IS NOT NULL)",
                     (book_id,))
        leaving = old_sections.keys() - {s["id"] for s in book["sections"]}
        for key in leaving:
            row = old_sections[key]
            if _reached(conn, row["id"]) or conn.execute(
                    "SELECT 1 FROM book_cards WHERE section_id = ? AND role != 'vocab'",
                    (row["id"],)).fetchone():
                raise ValueError(f"section {key!r} (chapters {row['first_ch']} to"
                                 f" {row['last_ch']}) left the content, but reading has"
                                 " reached it or cards are linked to it")
        # His vocab cards and lookups go to the section holding their chapter now (the
        # sections cover every chapter), out of one that left or whose chapters changed;
        # each card moved counts as updated.
        mine_now = (
            ("book_cards", "SELECT b.rowid, b.ch, b.section_id FROM book_cards b JOIN"
             " book_sections s ON s.id = b.section_id WHERE s.book_id = ? AND b.role ="
             " 'vocab'"),
            ("lookups", "SELECT rowid, ch, section_id FROM lookups WHERE book_id = ?"))
        for table, sql in mine_now:
            for rid, ch, sid in conn.execute(sql, (book_id,)).fetchall():
                i = next(i for i, s in enumerate(book["sections"]) if s["from"] <= ch <= s["to"])
                if sections[i] != sid:
                    conn.execute(f"UPDATE {table} SET section_id = ? WHERE rowid = ?",
                                 (sections[i], rid))
                    updated["vocab"] += table == "book_cards"
        for key in leaving:
            conn.execute("DELETE FROM book_sections WHERE id = ?", (old_sections[key]["id"],))
            removed["sections"] += 1
    return added, updated, unchanged, removed, kept


def _reached(conn, section_id: int) -> bool:
    """Whether reading has passed the section or run its break (#38's tables)."""
    return any(conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
                            (table,)).fetchone()
               and conn.execute(f"SELECT 1 FROM {table} WHERE section_id = ?",
                                (section_id,)).fetchone()
               for table in ("passed_sections", "book_sessions"))


def _fields(book, q) -> dict:
    """The card fields the content gives question `q`."""
    return {"prompt": q["prompt"], "answer": q["answer"], "kind": q["kind"],
            "options": json.dumps(q["options"]) if q["options"] else None,
            "idea_units": json.dumps(q["units"]),
            "explanation": q["explanation"], "source_span": q["span"],
            "source_url": book["source_url"]}


def _write_card(conn, book, new, row) -> tuple[int, bool]:
    """Store fields `new` as a new card, or into `row`: its card, imported before or put
    back. Returns the card id and whether the card changed."""
    new = new | {"source": book["title"]}
    if row is None:
        return conn.execute(
            f"INSERT INTO cards ({', '.join(new)}, created_at)"
            f" VALUES ({', '.join('?' * (len(new) + 1))})",
            (*new.values(), store.now().isoformat())).lastrowid, True
    changes = {f: v for f, v in new.items() if row[f] != v}
    if changes:
        conn.execute(f"UPDATE cards SET {', '.join(f'{f} = ?' for f in changes)},"
                     " version = version + 1 WHERE id = ?", (*changes.values(), row["id"]))
        conn.execute("INSERT INTO card_versions VALUES (?,?,?,?,?)",
                     (row["id"], row["version"] + 1,
                      json.dumps(changes | ({"options": json.loads(new["options"] or "null")}
                                            if "options" in changes else {})),
                      0, store.now().isoformat()))
    if row["fsrs_card"] and not row["due"]:  # put back: back into reviews
        conn.execute("UPDATE cards SET due = ? WHERE id = ?",
                     (Card.from_json(row["fsrs_card"]).due.isoformat(), row["id"]))
    return row["id"], bool(changes)
