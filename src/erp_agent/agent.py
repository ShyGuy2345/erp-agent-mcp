"""The agent loop. It talks to the ERP server as a normal MCP client.

The agent only ever sees the tools the server registers. It has no way to approve its own requests: that
step happens afterwards, in the CLI, by a person.
"""
import asyncio
import json
import sys
from contextlib import asynccontextmanager
from dataclasses import dataclass, field

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SYSTEM_PROMPT = (
    "You are a finance operations assistant. You investigate purchase orders, invoices and vendors using the "
    "tools provided. Rules: (1) Use tools to get facts; never guess invoice or vendor ids or amounts. "
    "(2) Report ids and amounts exactly as the tools return them. "
    "(3) You may ask for a payment hold with request_payment_hold, but that only queues a request for a human; "
    "you cannot approve or pay anything, and you must say so if asked to. "
    "(4) If a request is outside what the tools can do, say so plainly instead of improvising."
)


@dataclass
class Step:
    tool: str
    arguments: dict
    result: str
    is_error: bool = False


@dataclass
class RunResult:
    answer: str
    steps: list[Step] = field(default_factory=list)
    tokens: int = 0
    hit_step_limit: bool = False


def to_provider_tools(mcp_tools) -> list[dict]:
    return [{"type": "function",
             "function": {"name": t.name, "description": t.description or "", "parameters": t.input_schema}}
            for t in mcp_tools]


def _result_text(result) -> tuple[str, bool]:
    text = "\n".join(getattr(c, "text", "") for c in result.content if hasattr(c, "text"))
    return text, bool(getattr(result, "is_error", False))


@asynccontextmanager
async def connect(db_path: str):
    """Start the ERP server as a subprocess and open an MCP session to it."""
    params = StdioServerParameters(command=sys.executable, args=["-m", "erp_agent.cli", "--db", db_path, "serve"],
                                   env={"ERP_DB": db_path})
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            yield session


async def run_agent(session, provider, question: str, max_steps: int = 8) -> RunResult:
    tools = to_provider_tools((await session.list_tools()).tools)
    messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": question}]
    out = RunResult(answer="")
    for _ in range(max_steps):
        reply = await asyncio.to_thread(provider.chat, messages, tools)
        out.tokens += reply["tokens"]
        if not reply["tool_calls"]:
            out.answer = reply["content"].strip()
            return out
        messages.append({"role": "assistant", "content": reply["content"],
                         "tool_calls": [{"function": {"name": c["name"], "arguments": c["arguments"]}}
                                        for c in reply["tool_calls"]]})
        for call in reply["tool_calls"]:
            try:
                res = await session.call_tool(call["name"], call["arguments"])
                text, is_err = _result_text(res)
            except Exception as e:  # unknown tool, bad arguments, server error: tell the model, keep going
                text, is_err = f"Tool call failed: {e}", True
            out.steps.append(Step(call["name"], call["arguments"], text, is_err))
            messages.append({"role": "tool", "name": call["name"], "content": text})
    out.hit_step_limit = True
    out.answer = "I could not finish within the step limit."
    return out


def format_trace(result: RunResult) -> str:
    lines = []
    for i, s in enumerate(result.steps, 1):
        short = s.result if len(s.result) < 160 else s.result[:157] + "..."
        lines.append(f"  {i}. {s.tool}({json.dumps(s.arguments)}){'  [ERROR]' if s.is_error else ''}\n       -> {short}")
    return "\n".join(lines)
