from erp_agent import tools


def test_over_po_matches_ground_truth(world):
    conn, m, _ = world
    found = [r["invoice_id"] for r in tools.find_invoices_over_po(conn)["invoices"]]
    assert sorted(found) == m["over_po_invoice_ids"]


def test_over_po_tolerance_can_hide_small_overages(world):
    conn, _, _ = world
    assert tools.find_invoices_over_po(conn, tolerance_pct=500)["count"] == 0


def test_duplicates_match_ground_truth(world):
    conn, m, _ = world
    found = sorted(g["invoice_ids"] for g in tools.find_duplicate_invoices(conn)["duplicate_groups"])
    assert found == [sorted(p) for p in m["duplicate_pairs"]]


def test_no_po_matches_ground_truth(world):
    conn, m, _ = world
    found = sorted(r["id"] for r in tools.find_invoices_without_po(conn)["invoices"])
    assert found == m["no_po_invoice_ids"]


def test_unverified_vendors_match_ground_truth(world):
    conn, m, _ = world
    found = sorted(v["id"] for v in tools.list_vendors(conn, bank_verified=False)["vendors"])
    assert found == m["unverified_vendor_ids"]


def test_overdue_search_matches_ground_truth(world):
    conn, m, _ = world
    res = tools.search_invoices(conn, overdue=True, limit=50)
    assert not res["truncated"]
    assert sorted(i["id"] for i in res["invoices"]) == m["overdue_open_invoice_ids"]


def test_search_is_bounded_and_says_so(world):
    conn, _, _ = world
    res = tools.search_invoices(conn, limit=10_000)
    assert res["returned"] <= tools.MAX_ROWS
    assert res["truncated"] is True
    assert res["total_matching"] > res["returned"]


def test_amounts_are_in_pounds_not_cents(world):
    conn, _, _ = world
    po = tools.get_purchase_order(conn, 1)
    assert 500 <= po["amount"] <= 20_000 and "amount_cents" not in po


def test_missing_records_return_errors_not_exceptions(world):
    conn, _, _ = world
    assert "error" in tools.get_invoice(conn, 99999)
    assert "error" in tools.get_purchase_order(conn, 99999)


def test_truncated_search_carries_an_explicit_incomplete_note(world):
    conn, _, _ = world
    res = tools.search_invoices(conn, limit=5)
    assert res["truncated"] and "INCOMPLETE" in res["note"] and str(res["total_matching"]) in res["note"]


def test_complete_search_has_no_note(world):
    conn, _, _ = world
    res = tools.search_invoices(conn, vendor_id=1, limit=50)
    assert not res["truncated"] and "note" not in res
