from erp_agent import seed


def test_planted_counts(world):
    _, m, _ = world
    assert len(m["over_po_invoice_ids"]) == 5
    assert len(m["duplicate_pairs"]) == 6
    assert len(m["no_po_invoice_ids"]) == 4
    assert len(m["unverified_vendor_ids"]) == 3
    assert m["unverified_vendor_open_invoice_ids"]


def test_seed_is_deterministic(tmp_path):
    a = seed.build(str(tmp_path / "a.db"))
    b = seed.build(str(tmp_path / "b.db"))
    assert a == b


def test_different_seed_changes_data(tmp_path):
    assert seed.build(str(tmp_path / "a.db"), seed=1) != seed.build(str(tmp_path / "b.db"), seed=2)
