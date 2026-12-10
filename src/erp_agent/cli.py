"""Command line: seed the database, serve the MCP server, and let a human approve or reject agent requests."""
import argparse
import getpass
import os
import sys

from . import seed, tools
from .db import connect


def _db(args) -> str:
    return args.db or os.environ.get("ERP_DB", "data/erp.db")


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
