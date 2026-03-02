"""
Odoo FastMCP Server for Gold Tier AI Employee.

Provides MCP tools for Odoo 19 Community ERP operations:
  - create_customer:            Find or create a res.partner record
  - create_invoice_draft:       Create a draft account.move (out_invoice)
  - post_invoice:               Post a draft invoice (after human approval)
  - get_unpaid_invoices:        List all posted but unpaid customer invoices
  - get_weekly_revenue:         Current week revenue from paid invoices
  - categorize_expense:         Update expense category on a vendor bill
  - match_payment_to_invoice:   Find open invoice matching a bank payment

Authentication: XML-RPC via ODOO_URL, ODOO_DB, ODOO_USER, ODOO_PASSWORD env vars.

IMPORTANT: All output goes to stderr + file (never stdout).
stdout is reserved for MCP JSON-RPC protocol messages.
"""

import logging
import os
import socket
import sys
import xmlrpc.client
from datetime import date, datetime, timedelta
from pathlib import Path

from mcp.server.fastmcp import FastMCP

# ---------------------------------------------------------------------------
# Configuration - load .env from project root before reading vars
# ---------------------------------------------------------------------------
_SCRIPT_DIR = Path(__file__).parent
_PROJECT_ROOT = _SCRIPT_DIR.parent
_ENV_FILE = _PROJECT_ROOT / ".env"

if _ENV_FILE.exists():
    with open(_ENV_FILE, encoding="utf-8") as _ef:
        for _raw in _ef:
            _line = _raw.strip()
            if not _line or _line.startswith("#"):
                continue
            _eq = _line.find("=")
            if _eq < 1:
                continue
            _k = _line[:_eq].strip()
            # Strip inline comments and quotes from value
            _v = _line[_eq + 1:].split("#")[0].strip().strip('"').strip("'")
            if _k:
                os.environ[_k] = _v  # always override so .env is authoritative

ODOO_URL = os.environ.get("ODOO_URL", "http://localhost:8069")
ODOO_DB = os.environ.get("ODOO_DB", "odoo")
ODOO_USER = os.environ.get("ODOO_USER", "admin")
ODOO_PASSWORD = os.environ.get("ODOO_PASSWORD", "")

# ---------------------------------------------------------------------------
# Logging - stderr only (stdout reserved for MCP JSON-RPC)
# ---------------------------------------------------------------------------
_LOG_FILE = _PROJECT_ROOT / "Logs" / "actions.log"
_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    stream=sys.stderr,
    level=logging.INFO,
    format="%(asctime)s [odoo_mcp] %(levelname)s %(message)s",
)
_logger = logging.getLogger("odoo_mcp")


def _log_action(tool: str, summary: str, status: str, odoo_id=None) -> None:
    """Append one line to Logs/actions.log in standard format."""
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    parts = [ts, tool, summary, status]
    if odoo_id is not None:
        parts.append(str(odoo_id))
    line = " | ".join(parts)
    try:
        with open(_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError as exc:
        _logger.warning("Could not write to actions.log: %s", exc)
    _logger.info("%s", line)


# ---------------------------------------------------------------------------
# Odoo connection helpers
# ---------------------------------------------------------------------------

class OdooUnreachableError(Exception):
    """Raised when Odoo XML-RPC endpoint cannot be reached."""


def _odoo_authenticate():
    """
    Authenticate with Odoo and return (models_proxy, uid).

    Re-authenticates on every call to handle session expiry.
    Raises OdooUnreachableError on connection failure.
    """
    try:
        common = xmlrpc.client.ServerProxy(
            f"{ODOO_URL}/xmlrpc/2/common",
            allow_none=True,
        )
        uid = common.authenticate(ODOO_DB, ODOO_USER, ODOO_PASSWORD, {})
        if not uid:
            raise OdooUnreachableError(
                f"Authentication failed for user '{ODOO_USER}' on db '{ODOO_DB}'"
            )
        models = xmlrpc.client.ServerProxy(
            f"{ODOO_URL}/xmlrpc/2/object",
            allow_none=True,
        )
        return models, uid
    except (ConnectionRefusedError, socket.gaierror, OSError) as exc:
        raise OdooUnreachableError(
            f"Cannot connect to Odoo at {ODOO_URL}: {exc}"
        ) from exc
    except xmlrpc.client.Fault as exc:
        raise OdooUnreachableError(
            f"Odoo XML-RPC fault: {exc.faultString}"
        ) from exc


# ---------------------------------------------------------------------------
# FastMCP server instance
# ---------------------------------------------------------------------------
mcp = FastMCP("odoo")

# ---------------------------------------------------------------------------
# Valid expense categories (shared constant)
# ---------------------------------------------------------------------------
VALID_EXPENSE_CATEGORIES = [
    "Software & Subscriptions",
    "Office Supplies",
    "Travel & Transport",
    "Food & Entertainment",
    "Utilities",
    "Marketing & Advertising",
    "Professional Services",
    "Equipment & Hardware",
    "Uncategorized",
]


# ---------------------------------------------------------------------------
# Tool 1: create_customer
# ---------------------------------------------------------------------------
@mcp.tool()
def create_customer(
    name: str,
    email: str,
    phone: str = "",
    address: str = "",
) -> dict:
    """
    Find or create a customer (res.partner) in Odoo.

    Searches by name (case-insensitive) and is_company=True.
    Returns existing record with created=False if found, else creates new.

    Args:
        name: Customer/company name (required).
        email: Customer email address (required).
        phone: Phone number (optional).
        address: Street address (optional).

    Returns:
        dict with partner_id, name, email, created (bool).
    """
    if not name or not name.strip():
        return {"error": "validation_error", "message": "name is required"}

    try:
        models, uid = _odoo_authenticate()
    except OdooUnreachableError as exc:
        _log_action("CREATE_CUSTOMER", name, "ERROR_UNREACHABLE")
        return {"error": "odoo_unreachable", "message": str(exc)}

    try:
        existing = models.execute_kw(
            ODOO_DB, uid, ODOO_PASSWORD,
            "res.partner", "search_read",
            [[["name", "ilike", name.strip()], ["is_company", "=", True]]],
            {"fields": ["id", "name", "email"], "limit": 1},
        )
        if existing:
            record = existing[0]
            _log_action("CREATE_CUSTOMER", f"{name} (existing)", "OK", record["id"])
            return {
                "partner_id": record["id"],
                "name": record["name"],
                "email": record.get("email") or "",
                "created": False,
            }

        new_vals = {
            "name": name.strip(),
            "email": email.strip() if email else "",
            "phone": phone.strip() if phone else "",
            "street": address.strip() if address else "",
            "is_company": True,
            "customer_rank": 1,
        }
        partner_id = models.execute_kw(
            ODOO_DB, uid, ODOO_PASSWORD,
            "res.partner", "create",
            [new_vals],
        )
        _log_action("CREATE_CUSTOMER", f"{name} (new)", "CREATED", partner_id)
        return {
            "partner_id": partner_id,
            "name": name.strip(),
            "email": email.strip() if email else "",
            "created": True,
        }
    except xmlrpc.client.Fault as exc:
        _log_action("CREATE_CUSTOMER", name, "ERROR")
        return {"error": "odoo_error", "message": exc.faultString}


# ---------------------------------------------------------------------------
# Tool 2: create_invoice_draft
# ---------------------------------------------------------------------------
@mcp.tool()
def create_invoice_draft(
    partner_name: str,
    amount: float,
    description: str,
    email: str = "",
) -> dict:
    """
    Create a draft customer invoice (account.move) in Odoo.

    Invoice is created in DRAFT state - never posted automatically.
    Human approval via Pending_Approval/ workflow is required before posting.

    Args:
        partner_name: Customer name. Creates partner if not found.
        amount: Invoice amount (must be > 0).
        description: Line item description (from bank transaction).
        email: Customer email (used when creating a new partner).

    Returns:
        dict with invoice_id, invoice_name, state, partner_id, partner_name, amount.
    """
    if not partner_name or not partner_name.strip():
        return {"error": "validation_error", "message": "partner_name is required"}
    if not amount or amount <= 0:
        return {"error": "validation_error", "message": "amount must be greater than 0"}

    # Resolve or create partner
    customer_result = create_customer(partner_name, email)
    if "error" in customer_result:
        return customer_result
    partner_id = customer_result["partner_id"]

    try:
        models, uid = _odoo_authenticate()
    except OdooUnreachableError as exc:
        _log_action("CREATE_INVOICE_DRAFT", f"{partner_name} £{amount:.2f}", "ERROR_UNREACHABLE")
        return {"error": "odoo_unreachable", "message": str(exc)}

    try:
        invoice_vals = {
            "move_type": "out_invoice",
            "partner_id": partner_id,
            "invoice_date": str(date.today()),
            "invoice_line_ids": [
                (0, 0, {
                    "name": description or "Bank transaction",
                    "quantity": 1,
                    "price_unit": amount,
                })
            ],
        }
        invoice_id = models.execute_kw(
            ODOO_DB, uid, ODOO_PASSWORD,
            "account.move", "create",
            [invoice_vals],
        )
        invoice_data = models.execute_kw(
            ODOO_DB, uid, ODOO_PASSWORD,
            "account.move", "read",
            [[invoice_id]],
            {"fields": ["name", "state"]},
        )
        invoice_name = invoice_data[0]["name"] if invoice_data else f"INV/{invoice_id}"
        _log_action(
            "CREATE_INVOICE_DRAFT",
            f"{partner_name} £{amount:.2f}",
            "DRAFT",
            invoice_id,
        )
        return {
            "invoice_id": invoice_id,
            "invoice_name": invoice_name,
            "state": "draft",
            "partner_id": partner_id,
            "partner_name": partner_name.strip(),
            "amount": amount,
        }
    except xmlrpc.client.Fault as exc:
        _log_action("CREATE_INVOICE_DRAFT", f"{partner_name} £{amount:.2f}", "ERROR")
        return {"error": "odoo_error", "message": exc.faultString}


# ---------------------------------------------------------------------------
# Tool 3: post_invoice
# ---------------------------------------------------------------------------
@mcp.tool()
def post_invoice(invoice_id: int) -> dict:
    """
    Post a draft invoice in Odoo (marks it as confirmed/sent).

    MUST only be called after human approval via Pending_Approval/ workflow.
    Calls action_post on the account.move record.

    Args:
        invoice_id: Odoo account.move record ID.

    Returns:
        dict with invoice_id, state, status.
    """
    try:
        models, uid = _odoo_authenticate()
    except OdooUnreachableError as exc:
        _log_action("POST_INVOICE", f"invoice_id={invoice_id}", "ERROR_UNREACHABLE")
        return {"error": "odoo_unreachable", "message": str(exc)}

    try:
        models.execute_kw(
            ODOO_DB, uid, ODOO_PASSWORD,
            "account.move", "action_post",
            [[invoice_id]],
        )
        _log_action("POST_INVOICE", f"invoice_id={invoice_id}", "POSTED", invoice_id)
        return {"invoice_id": invoice_id, "state": "posted", "status": "ok"}
    except xmlrpc.client.Fault as exc:
        msg = exc.faultString
        _log_action("POST_INVOICE", f"invoice_id={invoice_id}", "ERROR")
        return {"error": "odoo_error", "message": msg}


# ---------------------------------------------------------------------------
# Tool 4: get_unpaid_invoices
# ---------------------------------------------------------------------------
@mcp.tool()
def get_unpaid_invoices() -> list:
    """
    Return all posted but unpaid customer invoices from Odoo.

    Sorted by due date ascending (most overdue first).

    Returns:
        list of dicts: id, name, partner, amount_due, invoice_date, days_overdue.
        Returns error dict on failure.
    """
    try:
        models, uid = _odoo_authenticate()
    except OdooUnreachableError as exc:
        _log_action("GET_UNPAID_INVOICES", "query", "ERROR_UNREACHABLE")
        return [{"error": "odoo_unreachable", "message": str(exc)}]

    try:
        records = models.execute_kw(
            ODOO_DB, uid, ODOO_PASSWORD,
            "account.move", "search_read",
            [[
                ["move_type", "=", "out_invoice"],
                ["payment_state", "!=", "paid"],
                ["state", "=", "posted"],
            ]],
            {
                "fields": [
                    "id", "name", "partner_id",
                    "amount_total", "invoice_date", "invoice_date_due",
                ],
                "order": "invoice_date_due asc",
            },
        )
        today = date.today()
        result = []
        for r in records:
            due = r.get("invoice_date_due")
            if due:
                due_date = date.fromisoformat(due)
                days_overdue = max(0, (today - due_date).days)
            else:
                days_overdue = 0
            partner = r["partner_id"][1] if r.get("partner_id") else "Unknown"
            result.append({
                "id": r["id"],
                "name": r["name"],
                "partner": partner,
                "amount_due": r["amount_total"],
                "invoice_date": r.get("invoice_date") or "",
                "days_overdue": days_overdue,
            })
        _log_action("GET_UNPAID_INVOICES", f"{len(result)} unpaid invoices", "OK")
        return result
    except xmlrpc.client.Fault as exc:
        _log_action("GET_UNPAID_INVOICES", "query", "ERROR")
        return [{"error": "odoo_error", "message": exc.faultString}]


# ---------------------------------------------------------------------------
# Tool 5: get_weekly_revenue
# ---------------------------------------------------------------------------
@mcp.tool()
def get_weekly_revenue() -> dict:
    """
    Return revenue collected (paid invoices) for the current calendar week.

    Week runs Monday to Sunday (ISO week).

    Returns:
        dict with week_start, week_end, total, invoice_count, currency.
    """
    try:
        models, uid = _odoo_authenticate()
    except OdooUnreachableError as exc:
        _log_action("GET_WEEKLY_REVENUE", "query", "ERROR_UNREACHABLE")
        return {"error": "odoo_unreachable", "message": str(exc)}

    try:
        today = date.today()
        week_start = today - timedelta(days=today.weekday())  # Monday
        week_end = week_start + timedelta(days=6)             # Sunday

        records = models.execute_kw(
            ODOO_DB, uid, ODOO_PASSWORD,
            "account.move", "search_read",
            [[
                ["move_type", "=", "out_invoice"],
                ["payment_state", "=", "paid"],
                ["invoice_date", ">=", str(week_start)],
                ["invoice_date", "<=", str(week_end)],
            ]],
            {"fields": ["amount_total"]},
        )
        total = sum(r["amount_total"] for r in records)
        result = {
            "week_start": str(week_start),
            "week_end": str(week_end),
            "total": total,
            "invoice_count": len(records),
            "currency": "GBP",
        }
        _log_action("GET_WEEKLY_REVENUE", f"£{total:.2f} ({len(records)} invoices)", "OK")
        return result
    except xmlrpc.client.Fault as exc:
        _log_action("GET_WEEKLY_REVENUE", "query", "ERROR")
        return {"error": "odoo_error", "message": exc.faultString}


# ---------------------------------------------------------------------------
# Tool 6: categorize_expense
# ---------------------------------------------------------------------------
@mcp.tool()
def categorize_expense(transaction_id: str, category: str) -> dict:
    """
    Assign or update the expense category on a vendor bill in Odoo.

    Finds the vendor bill whose narration contains the transaction_id,
    then updates the first line item name to the given category.

    Args:
        transaction_id: SHA-256 dedup hash of the bank transaction.
        category: Expense category (must be in VALID_EXPENSE_CATEGORIES).

    Returns:
        dict with expense_id, category, status.
    """
    if category not in VALID_EXPENSE_CATEGORIES:
        return {
            "error": "invalid_category",
            "message": f"'{category}' is not a valid category. Valid: {VALID_EXPENSE_CATEGORIES}",
        }

    try:
        models, uid = _odoo_authenticate()
    except OdooUnreachableError as exc:
        _log_action("CATEGORIZE_EXPENSE", f"{transaction_id} -> {category}", "ERROR_UNREACHABLE")
        return {"error": "odoo_unreachable", "message": str(exc)}

    try:
        bills = models.execute_kw(
            ODOO_DB, uid, ODOO_PASSWORD,
            "account.move", "search_read",
            [[
                ["move_type", "=", "in_invoice"],
                ["narration", "ilike", transaction_id],
            ]],
            {"fields": ["id", "invoice_line_ids"], "limit": 1},
        )
        if not bills:
            return {
                "error": "transaction_not_found",
                "message": f"No expense bill found for transaction_id {transaction_id}",
            }
        bill = bills[0]
        expense_id = bill["id"]
        line_ids = bill.get("invoice_line_ids", [])
        if line_ids:
            models.execute_kw(
                ODOO_DB, uid, ODOO_PASSWORD,
                "account.move.line", "write",
                [[line_ids[0]], {"name": category}],
            )
        _log_action("CATEGORIZE_EXPENSE", f"{transaction_id} -> {category}", "OK", expense_id)
        return {"expense_id": expense_id, "category": category, "status": "categorized"}
    except xmlrpc.client.Fault as exc:
        _log_action("CATEGORIZE_EXPENSE", f"{transaction_id} -> {category}", "ERROR")
        return {"error": "odoo_error", "message": exc.faultString}


# ---------------------------------------------------------------------------
# Tool 7: match_payment_to_invoice
# ---------------------------------------------------------------------------
@mcp.tool()
def match_payment_to_invoice(
    description: str,
    amount: float,
    date_str: str,
) -> dict:
    """
    Search open posted invoices to find a match for an incoming bank payment.

    Matching algorithm:
      1. Fetch all open (posted, unpaid) customer invoices.
      2. For each invoice, check if partner_name appears in description.
      3. exact: partner found AND amount matches within £0.01
      4. partial: partner found but amount differs
      5. unmatched: no partner name found in description

    Args:
        description: Bank transaction description/narrative.
        amount: Payment amount (positive float).
        date_str: Payment date (YYYY-MM-DD).

    Returns:
        dict with invoice_id, invoice_name, match_confidence, partner, invoice_amount.
    """
    try:
        models, uid = _odoo_authenticate()
    except OdooUnreachableError as exc:
        _log_action("MATCH_PAYMENT", f"£{amount:.2f} {date_str}", "ERROR_UNREACHABLE")
        return {"error": "odoo_unreachable", "message": str(exc)}

    try:
        open_invoices = models.execute_kw(
            ODOO_DB, uid, ODOO_PASSWORD,
            "account.move", "search_read",
            [[
                ["move_type", "=", "out_invoice"],
                ["state", "=", "posted"],
                ["payment_state", "!=", "paid"],
            ]],
            {"fields": ["id", "name", "partner_id", "amount_total"]},
        )

        desc_lower = description.lower()
        best_match = None
        best_confidence = "unmatched"

        for inv in open_invoices:
            partner_name = inv["partner_id"][1] if inv.get("partner_id") else ""
            if not partner_name:
                continue
            if partner_name.lower() in desc_lower:
                inv_amount = inv["amount_total"]
                if abs(inv_amount - amount) < 0.01:
                    # Exact match — take immediately
                    best_match = inv
                    best_confidence = "exact"
                    break
                elif best_confidence != "exact":
                    best_match = inv
                    best_confidence = "partial"

        if best_match:
            partner = best_match["partner_id"][1] if best_match.get("partner_id") else ""
            _log_action(
                "MATCH_PAYMENT",
                f"£{amount:.2f} -> {partner} ({best_confidence})",
                best_confidence.upper(),
                best_match["id"],
            )
            return {
                "invoice_id": best_match["id"],
                "invoice_name": best_match["name"],
                "match_confidence": best_confidence,
                "partner": partner,
                "invoice_amount": best_match["amount_total"],
            }
        else:
            _log_action("MATCH_PAYMENT", f"£{amount:.2f} no match", "UNMATCHED")
            return {
                "invoice_id": None,
                "invoice_name": None,
                "match_confidence": "unmatched",
                "partner": None,
                "invoice_amount": None,
            }
    except xmlrpc.client.Fault as exc:
        _log_action("MATCH_PAYMENT", f"£{amount:.2f} {date_str}", "ERROR")
        return {"error": "odoo_error", "message": exc.faultString}


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    _logger.info("Starting Odoo FastMCP server (ODOO_URL=%s, DB=%s)", ODOO_URL, ODOO_DB)
    mcp.run()
