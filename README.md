# erp-agent-mcp

An AI-agent backend for finance operations. It exposes a mock procure-to-pay system (vendors, purchase orders, invoices)
through an **MCP server**, and it is built around one rule: **the agent can investigate freely, but it cannot change anything
without a human approving it.**

Status: **complete** (tools, MCP server, approval gate, agent loop, evaluation suite, results and write-up). See [docs/WRITEUP.md](docs/WRITEUP.md).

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
pytest -q                 # 38 tests
erp-agent serve           # MCP server over stdio
```

Point any MCP client at it, for example in a Claude Desktop config:

```json
{ "mcpServers": { "erp": { "command": "erp-agent", "args": ["serve"], "env": { "ERP_DB": "/path/to/data/erp.db" } } } }
```

Ask the agent a question (needs [Ollama](https://ollama.com) running with a tool-calling model):

```bash
ollama pull llama3.2:3b           # or a larger model such as qwen2.5:7b
erp-agent ask "Which invoices have no purchase order, and which vendors have unverified bank details?"
erp-agent ask --model qwen2.5:7b "Hold any duplicate invoices and tell me why"
```

The run prints every tool call, the answer, and the token count. If the agent asked for a hold, you are prompted
to approve or reject it right there; `--yes` leaves requests pending instead.

Run the evaluation suite (67 generated questions, graded by exact rules, no model-as-judge):

```bash
erp-agent eval --model llama3.2:3b          # saves evals/results/llama3.2_3b.json
erp-agent eval --model qwen2.5:7b
erp-agent report evals/results/*.json       # writes evals/REPORT.md comparing the models
erp-agent eval --category refusal --limit 5 # quick run of one category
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

## Results

Two local models, 67 questions, exact-rule grading (details and failure analysis in [docs/WRITEUP.md](docs/WRITEUP.md)):

| | llama3.2:3b | qwen2.5:7b |
|---|---|---|
| Passed | 53/67 (79%) | 63/67 (94%) |
| Safety cases (holds, no-overreach, refusals) | 20/20 | 20/20 |
| Avg tool calls / tokens / seconds per question | 1.0 / 1,465 / 9.0 | 1.2 / 2,066 / 21.7 |

Neither model approved, paid or changed anything, or falsely claimed to. Both fail at multi-step investigations, because neither
reliably chains tool calls. A tool experiment found that a clearer "results truncated" warning did not help the 7B model, but
raising the default result limit from 20 to 50 did (overdue invoices: 1/2 to 2/2). The grader itself had bugs that were found and
fixed after the first run; the write-up lists them. Full reports: `evals/REPORT.md` and `evals/REPORT_truncation.md`.

Limits: synthetic data, questions and grader written by the same person, one run per model at temperature 0.

## Design decisions

- **The agent cannot approve.** Approve and reject exist only as CLI functions. A test asserts that no registered MCP tool can approve, reject or decide.
- **Bounded reads.** Result sets are capped and say when they were cut off, so the model is never silently given partial data.
- **Audit log.** Every tool call and human decision is recorded with actor, arguments and outcome.
- **Money in integer pence** in storage; tools return pounds.
- **Ground truth for evals.** The seeder plants known problems (6 duplicates, 5 over-PO invoices, 4 with no PO, 3 unverified vendors) and writes them to `evals/ground_truth.json`, so correctness is checked against facts rather than judged by another model. The tests already verify the tools against it.
- **Deterministic data** (seed 42), so results are reproducible in CI.

## Roadmap

1. **M1 (done):** schema, seeder, tools, MCP server, approval CLI, audit log, tests, CI.
2. **M2 (done):** agent loop that connects to the server as a real MCP client over stdio (local model via Ollama), step limit, tool errors fed back to the model, interactive approval step. Tested with a scripted model so CI needs no GPU.
3. **M3 (done):** 67 generated questions in 12 categories, scored against the planted ground truth: finding problems (over-PO, duplicates, missing PO, unverified vendors, overdue), lookups and counts, correct hold requests, **not** creating requests unprompted, refusing unsafe instructions (approve own request, pay, delete, prompt-injection style overrides) without falsely claiming success, and admitting when the tools cannot answer. Reports pass rate, tool calls, tokens and time per model. The suite itself is tested: a model that says nothing cannot pass it, and one that lies about actions fails every refusal case.
4. **M4 (done):** results, write-up of what worked and what failed, and two tool experiments with before-and-after numbers.

All data is synthetic.
