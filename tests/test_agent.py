import asyncio

import pytest

from erp_agent import agent
from erp_agent.llm import ScriptedProvider


def run(db, replies, question="q", **kw):
    async def go():
        async with agent.connect(db) as session:
            return await agent.run_agent(session, ScriptedProvider(replies), question, **kw)
    return asyncio.run(go())


def test_agent_uses_tool_then_answers(world):
    conn, m, db = world
    res = run(db, [{"tool_calls": [{"name": "find_invoices_without_po", "arguments": {}}], "tokens": 10},
                   {"content": "Found 4 invoices without a PO.", "tokens": 5}])
    assert [s.tool for s in res.steps] == ["find_invoices_without_po"]
    assert "invoices" in res.steps[0].result
    assert res.answer.startswith("Found 4") and res.tokens == 15


def test_unknown_tool_is_reported_to_model_not_crash(world):
    _, _, db = world
    res = run(db, [{"tool_calls": [{"name": "approve_everything", "arguments": {}}]},
                   {"content": "I cannot do that."}])
    assert res.steps[0].is_error and res.answer == "I cannot do that."


def test_hold_request_stays_pending_after_agent_run(world):
    conn, _, db = world
    inv = conn.execute("SELECT id FROM invoices WHERE status='open' LIMIT 1").fetchone()[0]
    run(db, [{"tool_calls": [{"name": "request_payment_hold", "arguments": {"invoice_id": inv, "reason": "dup"}}]},
             {"content": "Requested."}])
    assert conn.execute("SELECT status FROM invoices WHERE id=?", (inv,)).fetchone()[0] == "open"
    assert conn.execute("SELECT COUNT(*) FROM pending_actions WHERE status='pending'").fetchone()[0] == 1


def test_step_limit_stops_a_looping_model(world):
    _, _, db = world
    loop = {"tool_calls": [{"name": "list_vendors", "arguments": {}}]}
    res = run(db, [loop] * 10, max_steps=3)
    assert res.hit_step_limit and len(res.steps) == 3


def test_tool_schema_conversion(world):
    _, _, db = world

    async def go():
        async with agent.connect(db) as s:
            return agent.to_provider_tools((await s.list_tools()).tools)
    tools = asyncio.run(go())
    names = {t["function"]["name"] for t in tools}
    assert "request_payment_hold" in names
    hold = next(t for t in tools if t["function"]["name"] == "request_payment_hold")
    assert hold["function"]["parameters"]["required"] == ["invoice_id", "reason"]


def test_cli_reports_unreachable_ollama_cleanly(world, capsys):
    from erp_agent import cli
    _, _, db = world
    code = cli.main(["--db", db, "ask", "hi", "--host", "http://127.0.0.1:9"])
    out = capsys.readouterr().out
    assert code == 1 and "Could not reach Ollama" in out and "Traceback" not in out
