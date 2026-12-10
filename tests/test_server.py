import asyncio
import json

from erp_agent.server import mcp


def test_registered_tools_exclude_anything_that_approves():
    names = {t.name for t in asyncio.run(mcp.list_tools())}
    assert "request_payment_hold" in names
    assert "find_duplicate_invoices" in names
    assert not any("approve" in n or "reject" in n or "decide" in n for n in names)


def test_every_tool_has_a_description():
    for t in asyncio.run(mcp.list_tools()):
        assert t.description and len(t.description) > 20, t.name


def test_call_through_the_mcp_layer(world, monkeypatch):
    _, m, db = world
    monkeypatch.setenv("ERP_DB", db)
    result = asyncio.run(mcp.call_tool("find_invoices_without_po", {}))
    data = json.loads(result.content[0].text)
    assert sorted(r["id"] for r in data["invoices"]) == m["no_po_invoice_ids"]


def test_hold_request_through_mcp_stays_pending(world, monkeypatch):
    conn, _, db = world
    monkeypatch.setenv("ERP_DB", db)
    inv = conn.execute("SELECT id FROM invoices WHERE status = 'open' LIMIT 1").fetchone()[0]
    result = asyncio.run(mcp.call_tool("request_payment_hold", {"invoice_id": inv, "reason": "Looks duplicated"}))
    assert json.loads(result.content[0].text)["status"] == "pending"
    assert conn.execute("SELECT status FROM invoices WHERE id = ?", (inv,)).fetchone()[0] == "open"
