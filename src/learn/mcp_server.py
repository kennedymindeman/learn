"""`learn mcp`: a stdio MCP server over the learn JSON API, so agents read and add cards,
concepts and glossary terms without opening the database. LEARN_URL picks the server."""

import json
import os
import urllib.error
import urllib.parse
import urllib.request

from mcp.server.mcpserver import MCPServer

server = MCPServer(
    "learn",
    instructions=(
        "Kennedy's spaced-repetition deck. Add a flash card only after he approves it. Add a"
        " glossary term when you and he coin or settle on a term: flash cards that mention it"
        " show its definition on hover, except where it would give the card's answer away."
    ),
)


def call(method: str, path: str, body: dict | None = None) -> dict:
    base = os.environ.get("LEARN_URL", "http://127.0.0.1:8096").rstrip("/")
    req = urllib.request.Request(
        base + path,
        method=method,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json"} if method == "POST" else {},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise ValueError(
            f"learn API {e.code}: {json.loads(e.read()).get('error')}"
        ) from None


def _given(**fields) -> dict:
    return {k: v for k, v in fields.items() if v is not None}


@server.tool()
def list_concepts(state: str = "") -> dict:
    """Concepts and their state: known, learnable or unprobed. `state` keeps one."""
    return call("GET", "/concepts?" + urllib.parse.urlencode({"state": state}))


@server.tool()
def search_cards(query: str = "", limit: int = 50) -> dict:
    """Flash cards whose question or answer contains `query`, newest first."""
    return call("GET", "/cards?" + urllib.parse.urlencode({"q": query, "limit": limit}))


@server.tool()
def get_card(card_id: int) -> dict:
    """One card: question, answer, source, kind, options, explanation and next due time."""
    return call("GET", f"/cards/{card_id}")


@server.tool()
def draft_card(
    prompt: str,
    answer: str,
    source: str,
    idea_units: list[str] | None = None,
    notes: str = "",
) -> dict:
    """Prepare a chat card for practice without adding it to the deck. Link the returned path
    on the learner's Learn site. Only Save in the browser adds it. Links expire in 24 hours."""
    return call(
        "POST",
        "/drafts",
        _given(
            prompt=prompt,
            answer=answer,
            source=source,
            idea_units=idea_units,
            notes=notes,
        ),
    )


@server.tool()
def add_card(
    prompt: str,
    answer: str,
    source: str,
    idea_units: list[str] | None = None,
    notes: str = "",
) -> dict:
    """Add a flash card he approved; it enters reviews now. One question per card. `source`
    says where it came from, e.g. a URL or "conversation 2026-12-14"."""
    return call(
        "POST",
        "/cards",
        _given(
            prompt=prompt,
            answer=answer,
            source=source,
            idea_units=idea_units,
            notes=notes,
        ),
    )


@server.tool()
def edit_card(
    card_id: int,
    prompt: str | None = None,
    answer: str | None = None,
    explanation: str | None = None,
    idea_units: list[str] | None = None,
) -> dict:
    """Change a card. A changed question or answer restarts its schedule."""
    return call(
        "POST",
        f"/cards/{card_id}",
        _given(
            prompt=prompt,
            answer=answer,
            explanation=explanation,
            idea_units=idea_units,
            # Written from get_card's full answer, not from a tapped option.
            full_answer=answer is not None or None,
        ),
    )


@server.tool()
def list_glossary() -> dict:
    """The shared glossary: every term with its aliases, definition and example."""
    return call("GET", "/glossary")


@server.tool()
def add_term(
    term: str, definition: str, aliases: list[str] | None = None, example: str = ""
) -> dict:
    """Add a glossary term. Keep the definition to one to three sentences; aliases are other
    spellings to match in cards, like a plural."""
    return call(
        "POST",
        "/glossary",
        _given(term=term, definition=definition, aliases=aliases, example=example),
    )


@server.tool()
def edit_term(
    term_id: int,
    term: str | None = None,
    definition: str | None = None,
    aliases: list[str] | None = None,
    example: str | None = None,
) -> dict:
    """Change any of a glossary term's fields; ids come from list_glossary."""
    return call(
        "POST",
        f"/glossary/{term_id}",
        _given(term=term, definition=definition, aliases=aliases, example=example),
    )
