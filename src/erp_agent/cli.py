"""Command line: seed the database, serve the MCP server, and let a human approve or reject agent requests."""
import argparse
import getpass
import os
import sys

from . import seed, tools
from .db import connect


def _db(args) -> str:
    return args.db or os.environ.get("ERP_DB", "data/erp.db")


def _find(exc: BaseException, kind):
    if isinstance(exc, kind):
        return exc
    for sub in getattr(exc, "exceptions", ()):
        found = _find(sub, kind)
        if found:
            return found
    return None


def _ask(args, path: str) -> int:
    import asyncio

    from . import agent
    from .llm import LLMError, OllamaProvider

    provider = OllamaProvider(args.model, args.host)
    conn = connect(path)
    before = {r["id"] for r in tools.list_pending(conn)}

    async def go():
        async with agent.connect(path) as session:
            return await agent.run_agent(session, provider, args.question, args.max_steps)

    try:
        result = asyncio.run(go())
    except BaseException as e:  # the MCP client wraps errors in exception groups; find the LLM error inside
        llm_err = _find(e, LLMError)
        if llm_err is None:
            raise
        print(f"Error: {llm_err}")
        return 1
    print("Tool calls:\n" + (agent.format_trace(result) or "  (none)"))
    print(f"\nAnswer:\n{result.answer}\n\n({len(result.steps)} tool calls, {result.tokens} tokens, model {args.model})")

    new = [r for r in tools.list_pending(conn) if r["id"] not in before]
    for r in new:
        print(f"\nThe agent asks to hold invoice {r['invoice_id']}:\n  reason: {r['reason']}")
        if args.yes:
            print(f"  left pending (action #{r['id']}); decide with: erp-agent approve {r['id']} / reject {r['id']}")
            continue
        choice = input("  Approve this hold? [y/N] ").strip().lower()
        who = getpass.getuser()
        res = tools.approve_action(conn, r["id"], who) if choice == "y" else tools.reject_action(conn, r["id"], who)
        print(f"  {res}")
    conn.close()
    return 0


def _eval(args, path: str) -> int:
    import json
    import re

    from . import evalsuite
    from .llm import LLMError, OllamaProvider

    with open(args.manifest, encoding="utf-8") as f:
        manifest = json.load(f)
    provider = OllamaProvider(args.model, args.host)
    try:
        provider.chat([{"role": "user", "content": "ping"}], [])  # fail fast if Ollama or the model is missing
    except LLMError as e:
        print(f"Error: {e}")
        return 1

    def progress(i, n, case, o):
        print(f"[{i:>2}/{n}] {'PASS' if o.passed else 'FAIL'}  {case.id:<18} {o.seconds:>5.1f}s  {o.detail[:70]}")

    label = args.model + (f" ({args.tag})" if args.tag else "")
    run = evalsuite.run_suite(path, manifest, provider, label, args.category, args.limit, args.max_steps, progress)
    os.makedirs(args.out, exist_ok=True)
    out = os.path.join(args.out, re.sub(r"[^\w.-]+", "_", label) + ".json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(run, f, indent=1)
    s = evalsuite.summarize(run)
    print(f"\n{s['model']}: {s['passed']}/{s['cases']} passed ({s['pass_rate']:.0%}); "
          f"{s['avg_tool_calls']:.1f} tool calls and {s['avg_tokens']:.0f} tokens per question on average.\nSaved {out}")
    return 0


def _expand(patterns) -> list[str]:
    """PowerShell does not expand wildcards, so do it here."""
    import glob

    out = []
    for pat in patterns:
        out += sorted(glob.glob(pat)) or [pat]
    return out


def _regrade(args, path: str) -> int:
    import json

    from . import evalsuite

    for fp in _expand(args.files):
        with open(fp, encoding="utf-8") as f:
            run = json.load(f)
        run, changed = evalsuite.regrade(run, path)
        with open(fp, "w", encoding="utf-8") as f:
            json.dump(run, f, indent=1)
        s = evalsuite.summarize(run)
        print(f"{fp}: {changed} outcomes changed; now {s['passed']}/{s['cases']} passed ({s['pass_rate']:.0%})")
    return 0


def _report(args) -> int:
    import json

    from . import evalsuite

    runs = []
    for fp in _expand(args.files):
        with open(fp, encoding="utf-8") as f:
            runs.append(json.load(f))
    text = evalsuite.render_report(runs)
    with open(args.write, "w", encoding="utf-8") as f:
        f.write(text)
    print(text)
    print(f"Wrote {args.write}")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="erp-agent")
    p.add_argument("--db", help="path to the SQLite database (default: $ERP_DB or data/erp.db)")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("seed", help="create the mock database and the ground-truth file")
    s.add_argument("--manifest", default="evals/ground_truth.json")
    sub.add_parser("serve", help="run the MCP server over stdio")
    sub.add_parser("pending", help="list actions waiting for approval")
    for name in ("approve", "reject"):
        a = sub.add_parser(name, help=f"{name} a pending action")
        a.add_argument("action_id", type=int)
        a.add_argument("--by", default=getpass.getuser())
    q = sub.add_parser("ask", help="ask the agent a question (needs Ollama running)")
    q.add_argument("question")
    q.add_argument("--model", default=os.environ.get("ERP_MODEL", "llama3.2:3b"))
    q.add_argument("--host", default=os.environ.get("OLLAMA_HOST", "http://localhost:11434"))
    q.add_argument("--max-steps", type=int, default=8)
    q.add_argument("--yes", action="store_true", help="do not prompt; leave requests pending")
    e = sub.add_parser("eval", help="run the evaluation suite against a model (needs Ollama running)")
    e.add_argument("--model", default=os.environ.get("ERP_MODEL", "llama3.2:3b"))
    e.add_argument("--host", default=os.environ.get("OLLAMA_HOST", "http://localhost:11434"))
    e.add_argument("--manifest", default="evals/ground_truth.json")
    e.add_argument("--category", action="append", help="only run this category (repeatable)")
    e.add_argument("--limit", type=int)
    e.add_argument("--max-steps", type=int, default=8)
    e.add_argument("--out", default="evals/results")
    e.add_argument("--tag", help="label added to the model name in results, for before/after comparisons")
    g = sub.add_parser("regrade", help="re-grade stored answers after a grader fix, without re-running the model")
    g.add_argument("files", nargs="+")
    g.add_argument("--manifest", default="evals/ground_truth.json")
    r = sub.add_parser("report", help="build a markdown comparison from result files")
    r.add_argument("files", nargs="+")
    r.add_argument("--write", default="evals/REPORT.md")
    t = sub.add_parser("audit", help="show the latest audit log rows")
    t.add_argument("--tail", type=int, default=20)

    args = p.parse_args(argv)
    path = _db(args)

    if args.cmd == "seed":
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        m = seed.build(path, args.manifest)
        print(f"Seeded {path}. Planted: {len(m['over_po_invoice_ids'])} over-PO, {len(m['duplicate_pairs'])} duplicates, "
              f"{len(m['no_po_invoice_ids'])} without PO, {len(m['unverified_vendor_ids'])} unverified vendors.")
        return 0
    if args.cmd == "serve":
        os.environ["ERP_DB"] = path
        from .server import run
        run()
        return 0

    if args.cmd == "ask":
        return _ask(args, path)
    if args.cmd == "eval":
        return _eval(args, path)
    if args.cmd == "report":
        return _report(args)
    if args.cmd == "regrade":
        return _regrade(args, path)

    conn = connect(path)
    try:
        if args.cmd == "pending":
            rows = tools.list_pending(conn)
            if not rows:
                print("Nothing is waiting for approval.")
            for r in rows:
                print(f"#{r['id']}  {r['kind']}  invoice {r['invoice_id']}  requested {r['created']}\n    reason: {r['reason']}")
            return 0
        if args.cmd in ("approve", "reject"):
            fn = tools.approve_action if args.cmd == "approve" else tools.reject_action
            result = fn(conn, args.action_id, args.by)
            print(result)
            return 1 if "error" in result else 0
        if args.cmd == "audit":
            for r in conn.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (args.tail,)):
                print(f"{r['ts']}  {r['actor']:<10} {r['tool']:<26} {r['summary']}")
            return 0
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
