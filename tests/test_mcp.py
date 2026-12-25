import asyncio
import sys
import threading

import pytest
from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from learn import api, mcp_server


@pytest.fixture
def learn_url(conn, fake, monkeypatch):
    server = api.make_server(port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    monkeypatch.setenv("LEARN_URL", url)
    yield url
    server.shutdown()
    server.server_close()


def test_tools_add_and_read_cards_and_terms(learn_url, conn):
    cid = mcp_server.add_card(
        "What does a closure keep?",
        "Its scope's variables",
        "conversation",
        ["scope variables"],
    )["card_id"]
    assert mcp_server.get_card(cid)["answer"] == "Its scope's variables"
    mcp_server.edit_card(cid, explanation="Captured, not copied.")
    assert [c["card_id"] for c in mcp_server.search_cards("closure")["cards"]] == [cid]
    tid = mcp_server.add_term("Closure", "A function bundled with what it captured.")[
        "term_id"
    ]
    mcp_server.edit_term(tid, aliases=["closures"])
    assert mcp_server.list_glossary()["terms"][0]["aliases"] == ["closures"]
    with pytest.raises(ValueError, match="409"):
        mcp_server.add_term("closure", "again")
    conn.execute("INSERT INTO concepts VALUES ('Closures', 'known', 'x')")
    conn.commit()
    assert mcp_server.list_concepts("known") == {
        "concepts": [{"name": "Closures", "state": "known"}]
    }


def test_learn_mcp_serves_its_tools_over_stdio(learn_url):
    async def tools():
        params = StdioServerParameters(
            command=sys.executable,
            args=["-c", 'from learn.cli import main; main(["mcp"])'],
            env={"LEARN_URL": learn_url},
        )
        async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
            await s.initialize()
            names = {t.name for t in (await s.list_tools()).tools}
            out = await s.call_tool("list_glossary", {})
            return names, out

    names, out = asyncio.run(tools())
    assert names == {
        "list_concepts",
        "search_cards",
        "get_card",
        "draft_card",
        "add_card",
        "edit_card",
        "list_glossary",
        "add_term",
        "edit_term",
    }
    assert not out.is_error
