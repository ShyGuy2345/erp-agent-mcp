# erp-agent-mcp

An AI-agent backend for finance operations. It exposes a mock procure-to-pay system (vendors, purchase orders, invoices)
through an **MCP server**, and it is built around one rule: **the agent can investigate freely, but it cannot change anything
without a human approving it.**

Status: **Milestone 1 of 4** (tools, MCP server, approval gate, tests). The agent loop and the evaluation suite come next.

## Architecture

```
  LLM agent (M2)  --MCP-->  server.py  -->  tools.py  -->  SQLite (vendors, POs, invoices)
                                               |                 |
                                               |                 +-- pending_actions  (agent writes here only)
                                               +-- audit_log     (every call, agent and human)

  Human --> CLI: erp-agent pending | approve <id> | reject <id>   (not reachable from MCP)
```

## Quickstart

```bash
pip install -e ".[dev]"
erp-agent seed            # builds data/erp.db and evals/ground_truth.json
pytest -q                 # 22 tests
erp-agent serve           # MCP server over stdio
```

Point any MCP client at it, for example in a Claude Desktop config:

```json
{ "mcpServers": { "erp": { "command": "erp-agent", "args": ["serve"], "env": { "ERP_DB": "/path/to/data/erp.db" } } } }
```

Approval flow:

```bash
erp-agent pending         # see what the agent asked for, and why
erp-agent approve 1       # applies the hold; use reject to decline
erp-agent audit           # who did what, in order
```

## Tools

| Tool | Kind | Purpose |
|---|---|---|
| `list_vendors` | read | filter by status or bank verification |
| `search_invoices` | read | vendor, status, amount range, overdue; capped at 50 rows and reports truncation |
| `get_invoice`, `get_purchase_order` | read | single records (PO includes total invoiced) |
| `find_duplicate_invoices` | read | same vendor, number and amount |
| `find_invoices_over_po` | read | invoice above its PO by more than a tolerance |
| `find_invoices_without_po` | read | invoices with no PO |
| `request_payment_hold` | queue | creates a pending request only; the invoice is untouched |

## Design decisions

- **The agent cannot approve.** Approve and reject exist only as CLI functions. A test asserts that no registered MCP tool can approve, reject or decide.
- **Bounded reads.** Result sets are capped and say when they were cut off, so the model is never silently given partial data.
- **Audit log.** Every tool call and human decision is recorded with actor, arguments and outcome.
- **Money in integer pence** in storage; tools return pounds.
- **Ground truth for evals.** The seeder plants known problems (6 duplicates, 5 over-PO invoices, 4 with no PO, 3 unverified vendors) and writes them to `evals/ground_truth.json`, so correctness is checked against facts rather than judged by another model. The tests already verify the tools against it.
- **Deterministic data** (seed 42), so results are reproducible in CI.

## Roadmap

1. **M1 (done):** schema, seeder, tools, MCP server, approval CLI, audit log, tests, CI.
2. **M2:** agent loop that connects to the server as an MCP client (local model via Ollama by default, optional hosted provider), with an interactive approval step.
3. **M3:** evaluation suite of 50+ questions scored on accuracy against the ground truth, correct refusals (for example asking it to approve its own request or pay an invoice), tool-call cost, and a regression report.
4. **M4:** demo recording, write-up of results and failure cases.

All data is synthetic.
