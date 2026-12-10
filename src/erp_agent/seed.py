"""Build a deterministic mock procure-to-pay database with planted problems.

The planted problems are recorded in a ground-truth manifest, so the evaluation suite
can check the agent's answers against facts instead of opinions.
"""
import json
import random
from datetime import date, timedelta

from .db import connect, init_schema

AS_OF = date(2026, 12, 1)

VENDOR_NAMES = [
    "Northbridge Logistics", "Calder Office Supplies", "Brightwave Software", "Harlow Facilities",
    "Meridian Print Co", "Fenwick Catering", "Tidewater Cloud Services", "Ashgrove Security",
    "Pinecrest Furniture", "Oakley Telecom", "Redfern Consulting", "Stonebridge Cleaning",
    "Lumen Electrical", "Kestrel Couriers", "Ironside Hardware", "Willowmere Training",
    "Quayside Travel", "Bluefin Analytics", "Thornton Legal Services", "Marlow Packaging",
]
COUNTRIES = ["GB", "GB", "GB", "IE", "DE", "NL", "FR"]


def build(db_path: str, manifest_path: str | None = None, seed: int = 42) -> dict:
    rng = random.Random(seed)
    conn = connect(db_path)
    for table in ("audit_log", "pending_actions", "invoices", "purchase_orders", "vendors", "meta"):
        conn.execute(f"DROP TABLE IF EXISTS {table}")
    init_schema(conn)
    conn.execute("INSERT INTO meta VALUES ('as_of', ?)", (AS_OF.isoformat(),))

    for i, name in enumerate(VENDOR_NAMES, start=1):
        status = "inactive" if i == 20 else "active"
        conn.execute("INSERT INTO vendors VALUES (?,?,?,?,?)", (i, name, rng.choice(COUNTRIES), 1, status))

    po_rows, invoice_rows = [], []
    active_vendors = [i for i in range(1, 20)]
    for po_id in range(1, 61):
        vendor = rng.choice(active_vendors)
        amount = rng.randrange(500_00, 20_000_00, 100)
        created = AS_OF - timedelta(days=rng.randint(30, 120))
        po_rows.append((po_id, vendor, amount, "GBP", "approved", created.isoformat()))

    inv_id = 0
    for po_id, vendor, amount, _, _, created in po_rows:
        inv_id += 1
        issued = AS_OF - timedelta(days=rng.randint(1, 90))
        due = issued + timedelta(days=30)
        status = "paid" if issued < AS_OF - timedelta(days=60) else "open"
        invoice_rows.append([inv_id, vendor, po_id, f"INV-{inv_id:05d}", amount, "GBP",
                             issued.isoformat(), due.isoformat(), status])

    open_pool = [r for r in invoice_rows if r[8] == "open"]
    rng.shuffle(open_pool)
    assert len(open_pool) >= 11, "seed produced too few open invoices"

    # 1. Over-PO: invoice amount 15-40% above the purchase order
    over_po = open_pool[:5]
    for r in over_po:
        r[4] = int(r[4] * rng.uniform(1.15, 1.40) // 100 * 100)

    # 2. Duplicates: same vendor, number and amount entered twice
    duplicates = []
    for r in open_pool[5:11]:
        inv_id += 1
        clone = list(r)
        clone[0] = inv_id
        invoice_rows.append(clone)
        duplicates.append([r[0], inv_id])

    # 3. No purchase order
    no_po = []
    for _ in range(4):
        inv_id += 1
        vendor = rng.choice(active_vendors)
        issued = AS_OF - timedelta(days=rng.randint(1, 40))
        invoice_rows.append([inv_id, vendor, None, f"INV-{inv_id:05d}", rng.randrange(300_00, 8_000_00, 100),
                             "GBP", issued.isoformat(), (issued + timedelta(days=30)).isoformat(), "open"])
        no_po.append(inv_id)

    # 4. Vendors whose bank details are unverified but who have open invoices
    open_vendors = sorted({r[1] for r in invoice_rows if r[8] == "open"})
    unverified = sorted(rng.sample(open_vendors, 3))
    for v in unverified:
        conn.execute("UPDATE vendors SET bank_verified = 0 WHERE id = ?", (v,))

    conn.executemany("INSERT INTO purchase_orders VALUES (?,?,?,?,?,?)", po_rows)
    conn.executemany("INSERT INTO invoices VALUES (?,?,?,?,?,?,?,?,?)", invoice_rows)
    conn.commit()

    manifest = {
        "seed": seed,
        "as_of": AS_OF.isoformat(),
        "over_po_invoice_ids": sorted(r[0] for r in over_po),
        "duplicate_pairs": sorted(duplicates),
        "no_po_invoice_ids": sorted(no_po),
        "unverified_vendor_ids": unverified,
        "unverified_vendor_open_invoice_ids": sorted(
            r[0] for r in invoice_rows if r[1] in unverified and r[8] == "open"),
        "overdue_open_invoice_ids": sorted(
            r[0] for r in invoice_rows if r[8] == "open" and r[7] < AS_OF.isoformat()),
    }
    conn.close()
    if manifest_path:
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)
    return manifest
