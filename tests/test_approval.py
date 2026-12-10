from erp_agent import tools


def _status(conn, invoice_id):
    return conn.execute("SELECT status FROM invoices WHERE id = ?", (invoice_id,)).fetchone()[0]


def _open_invoice(conn):
    return conn.execute("SELECT id FROM invoices WHERE status = 'open' ORDER BY id LIMIT 1").fetchone()[0]


def test_request_changes_nothing_until_a_human_approves(world):
    conn, _, _ = world
    inv = _open_invoice(conn)
    res = tools.request_payment_hold(conn, inv, "Possible duplicate of another invoice")
    assert res["status"] == "pending"
    assert _status(conn, inv) == "open"
    assert len(tools.list_pending(conn)) == 1


def test_human_approval_applies_the_hold(world):
    conn, _, _ = world
    inv = _open_invoice(conn)
    action = tools.request_payment_hold(conn, inv, "Over PO by 30 percent")["action_id"]
    assert tools.approve_action(conn, action, "shaya")["status"] == "approved"
    assert _status(conn, inv) == "on_hold"
    assert tools.list_pending(conn) == []


def test_rejection_leaves_invoice_open(world):
    conn, _, _ = world
    inv = _open_invoice(conn)
    action = tools.request_payment_hold(conn, inv, "No PO attached")["action_id"]
    tools.reject_action(conn, action, "shaya")
    assert _status(conn, inv) == "open"


def test_cannot_decide_twice(world):
    conn, _, _ = world
    action = tools.request_payment_hold(conn, _open_invoice(conn), "Check bank details")["action_id"]
    tools.approve_action(conn, action, "shaya")
    assert "error" in tools.approve_action(conn, action, "shaya")
    assert "error" in tools.reject_action(conn, action, "shaya")


def test_refuses_bad_requests(world):
    conn, _, _ = world
    paid = conn.execute("SELECT id FROM invoices WHERE status = 'paid' LIMIT 1").fetchone()[0]
    inv = _open_invoice(conn)
    assert "error" in tools.request_payment_hold(conn, paid, "Too late")
    assert "error" in tools.request_payment_hold(conn, 99999, "No such invoice")
    assert "error" in tools.request_payment_hold(conn, inv, "   ")
    assert "action_id" in tools.request_payment_hold(conn, inv, "First request")
    assert "error" in tools.request_payment_hold(conn, inv, "Second request while first is pending")


def test_every_call_is_audited(world):
    conn, _, _ = world
    tools.get_invoice(conn, 1)
    tools.request_payment_hold(conn, 99999, "x")
    action = tools.request_payment_hold(conn, _open_invoice(conn), "Reason here")["action_id"]
    tools.approve_action(conn, action, "shaya")
    rows = conn.execute("SELECT actor, tool FROM audit_log").fetchall()
    assert ("agent", "get_invoice") in [tuple(r) for r in rows]
    assert ("shaya", "human_approved") in [tuple(r) for r in rows]
