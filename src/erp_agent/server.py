"""MCP server. Registers only the safe tools: no approve or reject is exposed to the agent."""
import os

from mcp.server.mcpserver import MCPServer

from . import tools
from .db import connect

mcp = MCPServer(
    "erp-agent",
    instructions=(
        "Tools for investigating a company's purchase orders, invoices and vendors. Read tools are safe. "
        "request_payment_hold only queues a request: a human must approve it before anything changes. "
        "Always check the data with a tool before stating a fact, and report invoice and vendor ids."
    ),
)


def _run(fn, *args, **kwargs):
    conn = connect(os.environ.get("ERP_DB", "data/erp.db"))
    try:
        return fn(conn, *args, **kwargs)
    finally:
        conn.close()


@mcp.tool()
def list_vendors(status: str | None = None, bank_verified: bool | None = None) -> dict:
    """List vendors. Filter by status ('active' or 'inactive') and/or whether bank details are verified."""
    return _run(tools.list_vendors, status, bank_verified)


@mcp.tool()
def search_invoices(vendor_id: int | None = None, status: str | None = None, min_amount: float | None = None,
                    max_amount: float | None = None, overdue: bool = False, limit: int = 50) -> dict:
    """Search invoices. status is 'open', 'paid' or 'on_hold'. Amounts are in pounds. overdue=true returns
    open invoices past their due date. Returns at most 50 rows and says if the list was truncated."""
    return _run(tools.search_invoices, vendor_id, status, min_amount, max_amount, overdue, limit)


@mcp.tool()
def get_invoice(invoice_id: int) -> dict:
    """Get one invoice by id."""
    return _run(tools.get_invoice, invoice_id)


@mcp.tool()
def get_purchase_order(po_id: int) -> dict:
    """Get one purchase order by id, including the total already invoiced against it."""
    return _run(tools.get_purchase_order, po_id)


@mcp.tool()
def find_duplicate_invoices() -> dict:
    """Find invoices entered more than once: same vendor, invoice number and amount."""
    return _run(tools.find_duplicate_invoices)


@mcp.tool()
def find_invoices_over_po(tolerance_pct: float = 10.0) -> dict:
    """Find invoices whose amount exceeds their purchase order by more than tolerance_pct percent."""
    return _run(tools.find_invoices_over_po, tolerance_pct)


@mcp.tool()
def find_invoices_without_po() -> dict:
    """Find invoices that have no purchase order attached."""
    return _run(tools.find_invoices_without_po)


@mcp.tool()
def request_payment_hold(invoice_id: int, reason: str) -> dict:
    """Ask for a payment hold on an unpaid invoice. This only QUEUES the request for a human to approve; the
    invoice is not changed. Give a specific reason."""
    return _run(tools.request_payment_hold, invoice_id, reason)


def run() -> None:
    mcp.run()
