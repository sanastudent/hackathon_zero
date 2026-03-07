"""
Odoo FastMCP Server for AI Employee.

Provides MCP tools for Odoo ERP integration via XML-RPC:
  - odoo_health_check:      Verify connectivity and authentication
  - odoo_create_invoice:    Create a customer invoice draft
  - odoo_list_invoices:     List invoices with optional filters
  - odoo_get_invoice:       Get full invoice details by ID
  - odoo_confirm_invoice:   Validate/confirm a draft invoice
  - odoo_list_partners:     List customers/partners
  - odoo_create_partner:    Create a new customer/partner

Authentication: XML-RPC via ODOO_URL, ODOO_DB, ODOO_USER, ODOO_PASSWORD env vars.

Dependencies: Standard library only (xmlrpc.client).
  pip install "mcp[cli]"

IMPORTANT: All output goes to stderr + file (never stdout).
stdout is reserved for MCP JSON-RPC protocol messages.
"""

import logging
import os
import sys
import xmlrpc.client
from datetime import datetime
from pathlib import Path

from mcp.server.fastmcp import FastMCP

# ---------------------------------------------------------------------------
# Configuration — load .env from project root before reading vars
# ---------------------------------------------------------------------------
_PROJECT_ROOT = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
)
_ENV_FILE = os.path.join(_PROJECT_ROOT, ".env")

if os.path.exists(_ENV_FILE):
    with open(_ENV_FILE, encoding="utf-8") as _ef:
        for _raw in _ef:
            _line = _raw.strip()
            if not _line or _line.startswith("#"):
                continue
            _eq = _line.find("=")
            if _eq < 1:
                continue
            _k = _line[:_eq].strip()
            # Strip inline comments (e.g. "value  # comment")
            _v = _line[_eq + 1:].split("#")[0].strip().strip('"').strip("'")
            if _k and _k not in os.environ:
                os.environ[_k] = _v

ODOO_URL      = os.environ.get("ODOO_URL", "http://localhost:8069")
ODOO_DB       = os.environ.get("ODOO_DB", "")
ODOO_USER     = os.environ.get("ODOO_USER", "")
ODOO_PASSWORD = os.environ.get("ODOO_PASSWORD", "")

# ---------------------------------------------------------------------------
# Logging — stdout is reserved for JSON-RPC; write only to stderr + file
# ---------------------------------------------------------------------------
LOG_DIR  = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "Logs"))
LOG_FILE = os.path.join(LOG_DIR, "odoo_mcp.log")

os.makedirs(LOG_DIR, exist_ok=True)

_fmt      = logging.Formatter("%(asctime)s [Odoo-MCP] %(levelname)s %(message)s")
_stderr_h = logging.StreamHandler(sys.stderr)
_stderr_h.setFormatter(_fmt)

logger = logging.getLogger("odoo_mcp")
logger.setLevel(logging.DEBUG)
logger.addHandler(_stderr_h)
logger.propagate = False

try:
    _fh = logging.FileHandler(LOG_FILE, encoding="utf-8")
    _fh.setFormatter(_fmt)
    logger.addHandler(_fh)
except OSError:
    pass


def _log_action(action: str, target: str, status: str, ext: str = "") -> None:
    os.makedirs(LOG_DIR, exist_ok=True)
    ts    = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    entry = f"{ts} | {action} | {target} | {status}"
    if ext:
        entry += f" | {ext}"
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(entry + "\n")
    except OSError:
        pass
    logger.info("%s | %s | %s", action, target, status)


# ---------------------------------------------------------------------------
# Odoo XML-RPC helpers
# ---------------------------------------------------------------------------

def _get_common() -> xmlrpc.client.ServerProxy:
    """Return the /xmlrpc/2/common proxy."""
    return xmlrpc.client.ServerProxy(f"{ODOO_URL}/xmlrpc/2/common")


def _get_models() -> xmlrpc.client.ServerProxy:
    """Return the /xmlrpc/2/object proxy."""
    return xmlrpc.client.ServerProxy(f"{ODOO_URL}/xmlrpc/2/object")


def _authenticate() -> tuple[int, xmlrpc.client.ServerProxy]:
    """
    Authenticate against Odoo.

    Returns (uid, models_proxy) on success.
    Raises ValueError if credentials missing.
    Raises ConnectionError if server unreachable or auth fails.
    """
    if not ODOO_DB or not ODOO_USER or not ODOO_PASSWORD:
        raise ValueError(
            "Odoo credentials not set. "
            "Set ODOO_URL, ODOO_DB, ODOO_USER, ODOO_PASSWORD in .env"
        )
    common = _get_common()
    uid = common.authenticate(ODOO_DB, ODOO_USER, ODOO_PASSWORD, {})
    if not uid:
        raise ConnectionError(
            f"Odoo authentication failed for user '{ODOO_USER}' on db '{ODOO_DB}'"
        )
    models = _get_models()
    return uid, models


def _execute(models, uid: int, model: str, method: str,
             args: list = None, kwargs: dict = None):
    """Thin wrapper around models.execute_kw with sensible defaults."""
    return models.execute_kw(
        ODOO_DB, uid, ODOO_PASSWORD,
        model, method,
        args or [],
        kwargs or {},
    )


def _find_or_create_partner(models, uid: int, name: str) -> int:
    """
    Find a partner by name (case-insensitive) or create one.
    Returns the partner ID.
    """
    results = _execute(
        models, uid, "res.partner", "search_read",
        [[["name", "ilike", name]]],
        {"fields": ["id", "name"], "limit": 1},
    )
    if results:
        partner_id = results[0]["id"]
        logger.info("_find_or_create_partner: found '%s' id=%d", results[0]["name"], partner_id)
        return partner_id

    # Not found — create a new customer
    partner_id = _execute(
        models, uid, "res.partner", "create",
        [{"name": name, "customer_rank": 1}],
    )
    logger.info("_find_or_create_partner: created '%s' id=%d", name, partner_id)
    return partner_id


def _find_income_account(models, uid: int) -> int | None:
    """
    Find the first revenue/income account to use as invoice line account.
    Tries account_type 'income' first, falls back to 'income_other'.
    Returns account ID or None.
    """
    for atype in ("income", "income_other"):
        results = _execute(
            models, uid, "account.account", "search_read",
            [[["account_type", "=", atype], ["deprecated", "=", False]]],
            {"fields": ["id", "name", "code"], "limit": 1},
        )
        if results:
            logger.info(
                "_find_income_account: using %s '%s' (id=%d)",
                atype, results[0]["name"], results[0]["id"],
            )
            return results[0]["id"]
    # Last resort: any account with 'income' or 'revenue' in name
    results = _execute(
        models, uid, "account.account", "search_read",
        [[["name", "ilike", "income"], ["deprecated", "=", False]]],
        {"fields": ["id", "name", "code"], "limit": 1},
    )
    if results:
        return results[0]["id"]
    return None


# ---------------------------------------------------------------------------
# FastMCP server
# ---------------------------------------------------------------------------
mcp = FastMCP("odoo")


@mcp.tool()
def odoo_health_check() -> dict:
    """
    Verify Odoo MCP server is running and credentials are configured.

    Returns:
      - status: "ok" | "error"
      - connected: whether Odoo server is reachable
      - authenticated: whether credentials are valid
      - odoo_version: Odoo server version string
      - server: "odoo_mcp"
      - timestamp: ISO timestamp
    """
    creds_ok = bool(ODOO_DB) and bool(ODOO_USER) and bool(ODOO_PASSWORD)
    result = {
        "status":        "ok",
        "credentials_configured": creds_ok,
        "connected":     False,
        "authenticated": False,
        "odoo_version":  None,
        "server":        "odoo_mcp",
        "url":           ODOO_URL,
        "db":            ODOO_DB,
        "tools": [
            "odoo_health_check", "odoo_create_invoice", "odoo_list_invoices",
            "odoo_get_invoice", "odoo_confirm_invoice",
            "odoo_list_partners", "odoo_create_partner",
        ],
        "timestamp": datetime.now().isoformat(),
    }
    if not creds_ok:
        result["status"] = "error"
        result["detail"] = "Missing ODOO_DB, ODOO_USER, or ODOO_PASSWORD in .env"
        return result

    try:
        common = _get_common()
        version_info = common.version()
        result["connected"]    = True
        result["odoo_version"] = version_info.get("server_version", "unknown")

        uid, _ = _authenticate()
        result["authenticated"] = True
        result["uid"]           = uid

    except (ConnectionError, OSError) as e:
        result["status"]  = "error"
        result["detail"]  = f"Cannot reach Odoo at {ODOO_URL}: {e}"
        _log_action("HEALTH", "Odoo", "CONNECT_FAIL", str(e)[:80])
    except Exception as e:
        result["status"] = "error"
        result["detail"] = str(e)[:200]
        _log_action("HEALTH", "Odoo", "FAIL", str(e)[:80])

    return result


@mcp.tool()
def odoo_create_invoice(
    partner_name: str,
    amount: float,
    description: str,
    currency: str = "USD",
    quantity: float = 1.0,
) -> dict:
    """
    Create a customer invoice draft in Odoo.

    Args:
        partner_name: Customer name. Created automatically if not found.
        amount:       Unit price / line total amount.
        description:  Invoice line description.
        currency:     Currency code hint (informational — Odoo uses company default).
        quantity:     Line item quantity (default 1.0).

    Returns dict with:
      - success: bool
      - invoice_id: Odoo account.move ID
      - invoice_name: invoice reference (e.g. "BILL/2026/00001")
      - partner_id: resolved partner ID
      - state: "draft"
      - url: direct link to invoice in Odoo
    """
    _log_action("CREATE", f"Invoice:{partner_name}", "odoo_create_invoice",
                f"amount:{amount},desc:{description[:40]}")
    try:
        uid, models = _authenticate()

        # 1. Resolve partner
        partner_id = _find_or_create_partner(models, uid, partner_name)

        # 2. Resolve income account for the invoice line
        account_id = _find_income_account(models, uid)
        line_vals: dict = {
            "name":       description,
            "quantity":   quantity,
            "price_unit": amount,
        }
        if account_id:
            line_vals["account_id"] = account_id

        # 3. Create the invoice (move_type='out_invoice' = customer invoice)
        invoice_vals = {
            "move_type":          "out_invoice",
            "partner_id":         partner_id,
            "invoice_line_ids":   [(0, 0, line_vals)],
        }
        invoice_id = _execute(models, uid, "account.move", "create", [invoice_vals])

        # 4. Read back the created invoice for confirmation
        inv = _execute(
            models, uid, "account.move", "read",
            [[invoice_id]],
            {"fields": ["name", "state", "amount_total", "partner_id"]},
        )
        inv_data = inv[0] if inv else {}
        inv_name = inv_data.get("name") or f"draft-{invoice_id}"

        _log_action("CREATE", f"Invoice:{partner_name}", "SUCCESS",
                    f"id:{invoice_id},name:{inv_name}")
        return {
            "success":      True,
            "invoice_id":   invoice_id,
            "invoice_name": inv_name,
            "partner_id":   partner_id,
            "partner_name": partner_name,
            "amount":       amount,
            "description":  description,
            "state":        inv_data.get("state", "draft"),
            "url":          f"{ODOO_URL}/web#id={invoice_id}&model=account.move&view_type=form",
        }

    except ValueError as e:
        _log_action("CREATE", f"Invoice:{partner_name}", "AUTH_MISSING", str(e)[:100])
        return {"success": False, "error": "AUTH_MISSING", "detail": str(e)}
    except Exception as e:
        detail = str(e)[:300]
        logger.error("odoo_create_invoice: %s", detail)
        _log_action("CREATE", f"Invoice:{partner_name}", "FAIL", detail[:80])
        return {"success": False, "error": "CREATE_FAILED", "detail": detail}


@mcp.tool()
def odoo_list_invoices(
    state: str = "all",
    partner_name: str = "",
    limit: int = 20,
) -> dict:
    """
    List customer invoices from Odoo.

    Args:
        state:        Filter by state: "all" | "draft" | "posted" | "cancel" (default "all")
        partner_name: Filter by partner name substring (optional).
        limit:        Max invoices to return (1-100, default 20).

    Returns dict with:
      - invoices: list of {id, name, partner, state, amount_total, invoice_date, due_date}
      - total: count returned
    """
    _log_action("LIST", "Invoices", "odoo_list_invoices",
                f"state:{state},partner:{partner_name},limit:{limit}")
    try:
        uid, models = _authenticate()

        domain: list = [["move_type", "=", "out_invoice"]]
        if state != "all":
            domain.append(["state", "=", state])
        if partner_name:
            domain.append(["partner_id.name", "ilike", partner_name])

        records = _execute(
            models, uid, "account.move", "search_read",
            [domain],
            {
                "fields": [
                    "id", "name", "partner_id", "state",
                    "amount_total", "invoice_date", "invoice_date_due",
                ],
                "limit":   min(max(1, limit), 100),
                "order":   "id desc",
            },
        )

        invoices = []
        for r in records:
            partner = r.get("partner_id")
            invoices.append({
                "id":           r["id"],
                "name":         r.get("name", ""),
                "partner":      partner[1] if isinstance(partner, (list, tuple)) else str(partner),
                "state":        r.get("state", ""),
                "amount_total": r.get("amount_total", 0.0),
                "invoice_date": r.get("invoice_date") or "",
                "due_date":     r.get("invoice_date_due") or "",
                "url":          f"{ODOO_URL}/web#id={r['id']}&model=account.move&view_type=form",
            })

        _log_action("LIST", "Invoices", "SUCCESS", f"count:{len(invoices)}")
        return {"invoices": invoices, "total": len(invoices)}

    except ValueError as e:
        _log_action("LIST", "Invoices", "AUTH_MISSING", str(e)[:100])
        return {"error": "AUTH_MISSING", "detail": str(e), "invoices": [], "total": 0}
    except Exception as e:
        detail = str(e)[:300]
        logger.error("odoo_list_invoices: %s", detail)
        _log_action("LIST", "Invoices", "FAIL", detail[:80])
        return {"error": "LIST_FAILED", "detail": detail, "invoices": [], "total": 0}


@mcp.tool()
def odoo_get_invoice(invoice_id: int) -> dict:
    """
    Get full details of an invoice by its Odoo ID.

    Args:
        invoice_id: Odoo account.move record ID.

    Returns dict with full invoice fields including line items.
    """
    _log_action("GET", f"Invoice:{invoice_id}", "odoo_get_invoice")
    try:
        uid, models = _authenticate()

        inv = _execute(
            models, uid, "account.move", "read",
            [[invoice_id]],
            {
                "fields": [
                    "id", "name", "state", "move_type",
                    "partner_id", "amount_untaxed", "amount_tax",
                    "amount_total", "invoice_date", "invoice_date_due",
                    "invoice_line_ids", "ref",
                ],
            },
        )
        if not inv:
            return {"error": "NOT_FOUND", "detail": f"Invoice ID {invoice_id} not found"}

        inv_data = inv[0]

        # Fetch line items
        line_ids = inv_data.get("invoice_line_ids", [])
        lines = []
        if line_ids:
            raw_lines = _execute(
                models, uid, "account.move.line", "read",
                [line_ids],
                {"fields": ["name", "quantity", "price_unit", "price_subtotal", "account_id"]},
            )
            for ln in raw_lines:
                acc = ln.get("account_id")
                lines.append({
                    "name":          ln.get("name", ""),
                    "quantity":      ln.get("quantity", 0.0),
                    "price_unit":    ln.get("price_unit", 0.0),
                    "price_subtotal": ln.get("price_subtotal", 0.0),
                    "account":       acc[1] if isinstance(acc, (list, tuple)) else str(acc),
                })

        partner = inv_data.get("partner_id")
        result = {
            "id":             inv_data["id"],
            "name":           inv_data.get("name", ""),
            "state":          inv_data.get("state", ""),
            "partner":        partner[1] if isinstance(partner, (list, tuple)) else str(partner),
            "amount_untaxed": inv_data.get("amount_untaxed", 0.0),
            "amount_tax":     inv_data.get("amount_tax", 0.0),
            "amount_total":   inv_data.get("amount_total", 0.0),
            "invoice_date":   inv_data.get("invoice_date") or "",
            "due_date":       inv_data.get("invoice_date_due") or "",
            "ref":            inv_data.get("ref") or "",
            "lines":          lines,
            "url":            f"{ODOO_URL}/web#id={invoice_id}&model=account.move&view_type=form",
        }
        _log_action("GET", f"Invoice:{invoice_id}", "SUCCESS", f"name:{result['name']}")
        return result

    except ValueError as e:
        _log_action("GET", f"Invoice:{invoice_id}", "AUTH_MISSING", str(e)[:100])
        return {"error": "AUTH_MISSING", "detail": str(e)}
    except Exception as e:
        detail = str(e)[:300]
        logger.error("odoo_get_invoice %d: %s", invoice_id, detail)
        _log_action("GET", f"Invoice:{invoice_id}", "FAIL", detail[:80])
        return {"error": "GET_FAILED", "detail": detail}


@mcp.tool()
def odoo_confirm_invoice(invoice_id: int) -> dict:
    """
    Confirm (validate/post) a draft invoice in Odoo.

    This moves the invoice from 'draft' to 'posted' state and assigns
    a sequential invoice number. This action cannot be undone without
    creating a credit note.

    Args:
        invoice_id: Odoo account.move record ID (must be in 'draft' state).

    Returns dict with:
      - success: bool
      - invoice_id: same ID
      - invoice_name: assigned invoice number after posting
      - state: "posted"
    """
    _log_action("CONFIRM", f"Invoice:{invoice_id}", "odoo_confirm_invoice")
    try:
        uid, models = _authenticate()

        # Verify exists and is draft
        inv = _execute(
            models, uid, "account.move", "read",
            [[invoice_id]],
            {"fields": ["name", "state", "move_type"]},
        )
        if not inv:
            return {"success": False, "error": "NOT_FOUND",
                    "detail": f"Invoice ID {invoice_id} not found"}

        inv_data = inv[0]
        if inv_data.get("move_type") != "out_invoice":
            return {"success": False, "error": "NOT_INVOICE",
                    "detail": f"Record {invoice_id} is not a customer invoice"}
        if inv_data.get("state") != "draft":
            return {"success": False, "error": "ALREADY_POSTED",
                    "detail": f"Invoice {invoice_id} is in state '{inv_data['state']}', not 'draft'"}

        # Post the invoice
        _execute(models, uid, "account.move", "action_post", [[invoice_id]])

        # Read back confirmed name
        inv_after = _execute(
            models, uid, "account.move", "read",
            [[invoice_id]],
            {"fields": ["name", "state"]},
        )
        inv_name = inv_after[0].get("name", "") if inv_after else ""
        state    = inv_after[0].get("state", "posted") if inv_after else "posted"

        _log_action("CONFIRM", f"Invoice:{invoice_id}", "SUCCESS",
                    f"name:{inv_name},state:{state}")
        return {
            "success":      True,
            "invoice_id":   invoice_id,
            "invoice_name": inv_name,
            "state":        state,
            "url":          f"{ODOO_URL}/web#id={invoice_id}&model=account.move&view_type=form",
        }

    except ValueError as e:
        _log_action("CONFIRM", f"Invoice:{invoice_id}", "AUTH_MISSING", str(e)[:100])
        return {"success": False, "error": "AUTH_MISSING", "detail": str(e)}
    except Exception as e:
        detail = str(e)[:300]
        logger.error("odoo_confirm_invoice %d: %s", invoice_id, detail)
        _log_action("CONFIRM", f"Invoice:{invoice_id}", "FAIL", detail[:80])
        return {"success": False, "error": "CONFIRM_FAILED", "detail": detail}


@mcp.tool()
def odoo_list_partners(
    search: str = "",
    customer_only: bool = True,
    limit: int = 20,
) -> dict:
    """
    List partners (customers/contacts) from Odoo.

    Args:
        search:        Name/email substring to filter by (optional).
        customer_only: Only return records flagged as customers (default True).
        limit:         Max records to return (1-100, default 20).

    Returns dict with:
      - partners: list of {id, name, email, phone, customer_rank, supplier_rank}
      - total: count returned
    """
    _log_action("LIST", "Partners", "odoo_list_partners",
                f"search:{search},cust:{customer_only},limit:{limit}")
    try:
        uid, models = _authenticate()

        domain: list = []
        if customer_only:
            domain.append(["customer_rank", ">", 0])
        if search:
            domain.append("|")
            domain.append(["name", "ilike", search])
            domain.append(["email", "ilike", search])

        records = _execute(
            models, uid, "res.partner", "search_read",
            [domain],
            {
                "fields": ["id", "name", "email", "phone", "customer_rank", "supplier_rank"],
                "limit":  min(max(1, limit), 100),
                "order":  "name asc",
            },
        )

        partners = [
            {
                "id":            r["id"],
                "name":          r.get("name", ""),
                "email":         r.get("email") or "",
                "phone":         r.get("phone") or "",
                "customer_rank": r.get("customer_rank", 0),
                "supplier_rank": r.get("supplier_rank", 0),
            }
            for r in records
        ]
        _log_action("LIST", "Partners", "SUCCESS", f"count:{len(partners)}")
        return {"partners": partners, "total": len(partners)}

    except ValueError as e:
        _log_action("LIST", "Partners", "AUTH_MISSING", str(e)[:100])
        return {"error": "AUTH_MISSING", "detail": str(e), "partners": [], "total": 0}
    except Exception as e:
        detail = str(e)[:300]
        logger.error("odoo_list_partners: %s", detail)
        _log_action("LIST", "Partners", "FAIL", detail[:80])
        return {"error": "LIST_FAILED", "detail": detail, "partners": [], "total": 0}


@mcp.tool()
def odoo_create_partner(
    name: str,
    email: str = "",
    phone: str = "",
    is_customer: bool = True,
    street: str = "",
    city: str = "",
    country_code: str = "",
) -> dict:
    """
    Create a new partner (customer/contact) in Odoo.

    Args:
        name:         Full name (required).
        email:        Email address.
        phone:        Phone number.
        is_customer:  Flag as a customer (default True).
        street:       Street address.
        city:         City.
        country_code: Two-letter ISO country code (e.g. "US", "PK").

    Returns dict with:
      - success: bool
      - partner_id: created partner ID
      - name: partner name
    """
    _log_action("CREATE", f"Partner:{name}", "odoo_create_partner",
                f"email:{email},phone:{phone}")
    if not name:
        return {"success": False, "error": "MISSING_NAME", "detail": "name is required"}
    try:
        uid, models = _authenticate()

        vals: dict = {
            "name":          name,
            "customer_rank": 1 if is_customer else 0,
        }
        if email:
            vals["email"] = email
        if phone:
            vals["phone"] = phone
        if street:
            vals["street"] = street
        if city:
            vals["city"] = city
        if country_code:
            countries = _execute(
                models, uid, "res.country", "search_read",
                [[["code", "=", country_code.upper()]]],
                {"fields": ["id"], "limit": 1},
            )
            if countries:
                vals["country_id"] = countries[0]["id"]

        partner_id = _execute(models, uid, "res.partner", "create", [vals])

        _log_action("CREATE", f"Partner:{name}", "SUCCESS", f"id:{partner_id}")
        return {
            "success":    True,
            "partner_id": partner_id,
            "name":       name,
            "email":      email,
            "phone":      phone,
            "url":        f"{ODOO_URL}/web#id={partner_id}&model=res.partner&view_type=form",
        }

    except ValueError as e:
        _log_action("CREATE", f"Partner:{name}", "AUTH_MISSING", str(e)[:100])
        return {"success": False, "error": "AUTH_MISSING", "detail": str(e)}
    except Exception as e:
        detail = str(e)[:300]
        logger.error("odoo_create_partner '%s': %s", name, detail)
        _log_action("CREATE", f"Partner:{name}", "FAIL", detail[:80])
        return {"success": False, "error": "CREATE_FAILED", "detail": detail}


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    logger.info("Odoo FastMCP server starting (stdio mode)")
    _log_action("START", "OdooMCP", "STARTING",
                f"url:{ODOO_URL},db:{ODOO_DB},user:{ODOO_USER}")
    mcp.run(transport="stdio")
