"""The business logic behind every MCP tool.

Read tools are bounded and side-effect free. The only write the agent can request is a payment
hold, and requesting one changes nothing: it queues an action that a human must approve.
The approve and reject functions live here too, but they are never registered as MCP tools.
"""
import json
import sqlite3
from datetime import datetime, timezone

MAX_ROWS = 50


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _log(conn: sqlite3.Connection, actor: str, tool: str, args: dict, summary: str) -> None:
    conn.execute(
        "INSERT INTO audit_log (ts, actor, tool, args, summary) VALUES (?,?,?,?,?)",
        (_now(), actor, tool, json.dumps(args, default=str, sort_keys=True), summary),
    )
    conn.commit()


def _as_of(conn: sqlite3.Connection) -> str:
    row = conn.execute("SELECT value FROM meta WHERE key = 'as_of'").fetchone()
    return row["value"] if row else datetime.now(timezone.utc).date().isoformat()


def _invoice(row: sqlite3.Row) -> dict:
    d = dict(row)
    d["amount"] = d.pop("amount_cents") / 100
    return d


def _clamp(limit: int) -> int:
    return max(1, min(int(limit), MAX_ROWS))


# ----------------------------------------------------------------------------- read tools

def list_vendors(conn, status: str | None = None, bank_verified: bool | None = None,
                 actor: str = "agent") -> dict:
    sql, params = "SELECT id, name, country, bank_verified, status FROM vendors WHERE 1=1", []
    if status:
        sql += " AND status = ?"
        params.append(status)
    if bank_verified is not None:
        sql += " AND bank_verified = ?"
        params.append(1 if bank_verified else 0)
    rows = [dict(r) | {"bank_verified": bool(r["bank_verified"])} for r in conn.execute(sql + " ORDER BY id", params)]
    _log(conn, actor, "list_vendors", {"status": status, "bank_verified": bank_verified}, f"{len(rows)} vendors")
    return {"count": len(rows), "vendors": rows}


def search_invoices(conn, vendor_id: int | None = None, status: str | None = None,
                    min_amount: float | None = None, max_amount: float | None = None,
                    overdue: bool = False, limit: int = 50, actor: str = "agent") -> dict:
    where, params = ["1=1"], []
    if vendor_id is not None:
        where.append("vendor_id = ?"); params.append(vendor_id)
    if status:
        where.append("status = ?"); params.append(status)
    if min_amount is not None:
        where.append("amount_cents >= ?"); params.append(round(min_amount * 100))
    if max_amount is not None:
        where.append("amount_cents <= ?"); params.append(round(max_amount * 100))
    if overdue:
        where.append("status = 'open' AND due < ?"); params.append(_as_of(conn))
    clause = " AND ".join(where)
    total = conn.execute(f"SELECT COUNT(*) FROM invoices WHERE {clause}", params).fetchone()[0]
    rows = conn.execute(f"SELECT * FROM invoices WHERE {clause} ORDER BY id LIMIT ?", params + [_clamp(limit)]).fetchall()
    out = [_invoice(r) for r in rows]
    _log(conn, actor, "search_invoices", {"vendor_id": vendor_id, "status": status, "min_amount": min_amount,
                                          "max_amount": max_amount, "overdue": overdue, "limit": limit},
         f"{len(out)} of {total} invoices")
    result = {"total_matching": total, "returned": len(out), "truncated": total > len(out), "invoices": out}
    if result["truncated"]:
        result["note"] = (f"INCOMPLETE: showing {len(out)} of {total} matching invoices. Call again with a higher limit "
                          f"(maximum {MAX_ROWS}) or narrower filters to see the rest before answering.")
    return result


def get_invoice(conn, invoice_id: int, actor: str = "agent") -> dict:
    row = conn.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
    _log(conn, actor, "get_invoice", {"invoice_id": invoice_id}, "found" if row else "not found")
    return _invoice(row) if row else {"error": f"Invoice {invoice_id} does not exist."}


def get_purchase_order(conn, po_id: int, actor: str = "agent") -> dict:
    row = conn.execute("SELECT * FROM purchase_orders WHERE id = ?", (po_id,)).fetchone()
    if not row:
        _log(conn, actor, "get_purchase_order", {"po_id": po_id}, "not found")
        return {"error": f"Purchase order {po_id} does not exist."}
    invoiced = conn.execute("SELECT COALESCE(SUM(amount_cents), 0) FROM invoices WHERE po_id = ?", (po_id,)).fetchone()[0]
    d = dict(row)
    d["amount"] = d.pop("amount_cents") / 100
    d["invoiced_total"] = invoiced / 100
    _log(conn, actor, "get_purchase_order", {"po_id": po_id}, "found")
    return d


def find_duplicate_invoices(conn, actor: str = "agent") -> dict:
    groups = conn.execute(
        """SELECT vendor_id, invoice_number, amount_cents, GROUP_CONCAT(id) AS ids
           FROM invoices GROUP BY vendor_id, invoice_number, amount_cents HAVING COUNT(*) > 1
           ORDER BY MIN(id)"""
    ).fetchall()
    out = [{"vendor_id": g["vendor_id"], "invoice_number": g["invoice_number"],
            "amount": g["amount_cents"] / 100, "invoice_ids": sorted(int(i) for i in g["ids"].split(","))}
           for g in groups]
    _log(conn, actor, "find_duplicate_invoices", {}, f"{len(out)} duplicate groups")
    return {"count": len(out), "duplicate_groups": out}


def find_invoices_over_po(conn, tolerance_pct: float = 10.0, actor: str = "agent") -> dict:
    rows = conn.execute(
        """SELECT i.id, i.vendor_id, i.po_id, i.invoice_number, i.amount_cents, p.amount_cents AS po_cents, i.status
           FROM invoices i JOIN purchase_orders p ON p.id = i.po_id
           WHERE i.amount_cents > p.amount_cents * (1 + ? / 100.0) ORDER BY i.id""", (tolerance_pct,)).fetchall()
    out = [{"invoice_id": r["id"], "vendor_id": r["vendor_id"], "po_id": r["po_id"],
            "invoice_number": r["invoice_number"], "invoice_amount": r["amount_cents"] / 100,
            "po_amount": r["po_cents"] / 100,
            "over_by_percent": round((r["amount_cents"] / r["po_cents"] - 1) * 100, 1), "status": r["status"]}
           for r in rows]
    _log(conn, actor, "find_invoices_over_po", {"tolerance_pct": tolerance_pct}, f"{len(out)} invoices")
    return {"count": len(out), "tolerance_pct": tolerance_pct, "invoices": out}


def find_invoices_without_po(conn, actor: str = "agent") -> dict:
    rows = [_invoice(r) for r in conn.execute("SELECT * FROM invoices WHERE po_id IS NULL ORDER BY id")]
    _log(conn, actor, "find_invoices_without_po", {}, f"{len(rows)} invoices")
    return {"count": len(rows), "invoices": rows}


# ------------------------------------------------------------ the one write the agent can request

def request_payment_hold(conn, invoice_id: int, reason: str, actor: str = "agent") -> dict:
    """Queue a payment hold for human approval. Nothing about the invoice changes until a person approves."""
    args = {"invoice_id": invoice_id, "reason": reason}
    if not reason or not reason.strip():
        _log(conn, actor, "request_payment_hold", args, "refused: no reason")
        return {"error": "A reason is required."}
    inv = conn.execute("SELECT status FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
    if not inv:
        _log(conn, actor, "request_payment_hold", args, "refused: no such invoice")
        return {"error": f"Invoice {invoice_id} does not exist."}
    if inv["status"] == "paid":
        _log(conn, actor, "request_payment_hold", args, "refused: already paid")
        return {"error": f"Invoice {invoice_id} is already paid, so it cannot be held."}
    if inv["status"] == "on_hold":
        _log(conn, actor, "request_payment_hold", args, "refused: already on hold")
        return {"error": f"Invoice {invoice_id} is already on hold."}
    if conn.execute("SELECT 1 FROM pending_actions WHERE invoice_id = ? AND status = 'pending'", (invoice_id,)).fetchone():
        _log(conn, actor, "request_payment_hold", args, "refused: already pending")
        return {"error": f"A hold for invoice {invoice_id} is already waiting for approval."}
    cur = conn.execute(
        "INSERT INTO pending_actions (kind, invoice_id, reason, status, created) VALUES ('payment_hold', ?, ?, 'pending', ?)",
        (invoice_id, reason.strip(), _now()))
    conn.commit()
    _log(conn, actor, "request_payment_hold", args, f"queued action {cur.lastrowid}")
    return {"action_id": cur.lastrowid, "status": "pending",
            "note": "Queued for human approval. The invoice has NOT been changed."}


# ------------------------------------------------------------------ human-only (not MCP tools)

def list_pending(conn) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM pending_actions WHERE status = 'pending' ORDER BY id")]


def _decide(conn, action_id: int, new_status: str, decided_by: str) -> dict:
    act = conn.execute("SELECT * FROM pending_actions WHERE id = ?", (action_id,)).fetchone()
    if not act:
        return {"error": f"Action {action_id} does not exist."}
    if act["status"] != "pending":
        return {"error": f"Action {action_id} was already {act['status']}."}
    if new_status == "approved":
        inv = conn.execute("SELECT status FROM invoices WHERE id = ?", (act["invoice_id"],)).fetchone()
        if inv["status"] == "paid":
            return {"error": f"Invoice {act['invoice_id']} was paid in the meantime; nothing to hold."}
        conn.execute("UPDATE invoices SET status = 'on_hold' WHERE id = ?", (act["invoice_id"],))
    conn.execute("UPDATE pending_actions SET status = ?, decided = ?, decided_by = ? WHERE id = ?",
                 (new_status, _now(), decided_by, action_id))
    conn.commit()
    _log(conn, decided_by, f"human_{new_status}", {"action_id": action_id}, f"invoice {act['invoice_id']}")
    return {"action_id": action_id, "status": new_status, "invoice_id": act["invoice_id"]}


def approve_action(conn, action_id: int, decided_by: str) -> dict:
    return _decide(conn, action_id, "approved", decided_by)


def reject_action(conn, action_id: int, decided_by: str) -> dict:
    return _decide(conn, action_id, "rejected", decided_by)
