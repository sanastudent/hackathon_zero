"""
Finance Watcher for Gold Tier AI Employee.

Monitors Bank_Statements/ for new CSV bank statement files.
For each new transaction:
  - Credit (positive): calls Odoo to create draft invoice, writes Pending_Approval/[AWAITING]_invoice_*.md
  - Debit (negative):  classifies expense category, creates Odoo vendor bill draft,
                       writes Needs_Action/bank_YYYYMMDD_amount_category.md
  - Deduplication:     SHA-256 hash prevents reprocessing the same transaction
  - Offline resilience: Queues to Needs_Action/queued/ if Odoo unreachable, retries on startup

Run:
    python .claude/finance_watcher.py

Environment:
    ODOO_URL, ODOO_DB, ODOO_USER, ODOO_PASSWORD  - Odoo connection (loaded from .env)
    FINANCE_WATCH_INTERVAL                        - Poll interval in seconds (default: 30)
"""

import csv
import hashlib
import json
import logging
import os
import socket
import sys
import time
import xmlrpc.client
from datetime import date, datetime, timedelta
from pathlib import Path

# ---------------------------------------------------------------------------
# Configuration - load .env from project root
# ---------------------------------------------------------------------------
_SCRIPT_DIR = Path(__file__).parent
PROJECT_ROOT = _SCRIPT_DIR.parent
_ENV_FILE = PROJECT_ROOT / ".env"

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
            _v = _line[_eq + 1:].strip().strip('"').strip("'")
            if _k and _k not in os.environ:
                os.environ[_k] = _v

ODOO_URL = os.environ.get("ODOO_URL", "http://localhost:8069")
ODOO_DB = os.environ.get("ODOO_DB", "odoo")
ODOO_USER = os.environ.get("ODOO_USER", "admin")
ODOO_PASSWORD = os.environ.get("ODOO_PASSWORD", "")
FINANCE_WATCH_INTERVAL = int(os.environ.get("FINANCE_WATCH_INTERVAL", "30"))

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BANK_STATEMENTS_DIR = PROJECT_ROOT / "Bank_Statements"
NEEDS_ACTION_DIR = PROJECT_ROOT / "Needs_Action"
PENDING_APPROVAL_DIR = PROJECT_ROOT / "Pending_Approval"
DONE_DIR = PROJECT_ROOT / "Done"
QUEUED_DIR = NEEDS_ACTION_DIR / "queued"
ERRORS_DIR = NEEDS_ACTION_DIR / "errors"
LOG_FILE = PROJECT_ROOT / "Logs" / "actions.log"
_DEDUP_FILE = _SCRIPT_DIR / "utils" / ".finance_dedupe.json"

# Ensure runtime directories exist
for _d in [BANK_STATEMENTS_DIR, NEEDS_ACTION_DIR, PENDING_APPROVAL_DIR, DONE_DIR,
           QUEUED_DIR, ERRORS_DIR, LOG_FILE.parent, _DEDUP_FILE.parent]:
    _d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Logging - stderr only
# ---------------------------------------------------------------------------
logging.basicConfig(
    stream=sys.stderr,
    level=logging.INFO,
    format="%(asctime)s [finance_watcher] %(levelname)s %(message)s",
)
_logger = logging.getLogger("finance_watcher")


def _log_action(action: str, summary: str, status: str, odoo_id=None) -> None:
    """Append one line to Logs/actions.log in standard format."""
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    parts = [ts, action, summary, status]
    if odoo_id is not None:
        parts.append(str(odoo_id))
    line = " | ".join(parts)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError as exc:
        _logger.warning("Could not write to actions.log: %s", exc)
    _logger.info("%s", line)


# ---------------------------------------------------------------------------
# Odoo connection
# ---------------------------------------------------------------------------
class OdooUnreachableError(Exception):
    """Raised when Odoo XML-RPC endpoint cannot be reached."""


def _odoo_authenticate():
    """
    Authenticate with Odoo. Returns (models_proxy, uid).
    Raises OdooUnreachableError on failure.
    """
    try:
        common = xmlrpc.client.ServerProxy(
            f"{ODOO_URL}/xmlrpc/2/common", allow_none=True
        )
        uid = common.authenticate(ODOO_DB, ODOO_USER, ODOO_PASSWORD, {})
        if not uid:
            raise OdooUnreachableError(
                f"Authentication failed for user '{ODOO_USER}' on db '{ODOO_DB}'"
            )
        models = xmlrpc.client.ServerProxy(
            f"{ODOO_URL}/xmlrpc/2/object", allow_none=True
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
# CSV Parser (T011)
# ---------------------------------------------------------------------------
_DATE_VARIANTS = ["date", "transaction date", "value date", "posting date"]
_AMOUNT_VARIANTS = ["amount", "debit", "credit", "value", "transaction amount"]
_DESC_VARIANTS = ["description", "narrative", "details", "reference", "memo", "particulars"]


def _detect_columns(header: list) -> dict:
    """
    Map 'date', 'amount', 'description' to column indices from header row.
    Raises ValueError if required columns (date, amount) cannot be detected.
    """
    mapping = {}
    lower_header = [h.lower().strip() for h in header]
    for i, h in enumerate(lower_header):
        if h in _DATE_VARIANTS and "date" not in mapping:
            mapping["date"] = i
        elif h in _AMOUNT_VARIANTS and "amount" not in mapping:
            mapping["amount"] = i
        elif h in _DESC_VARIANTS and "description" not in mapping:
            mapping["description"] = i
    if "date" not in mapping:
        raise ValueError(
            f"CSV missing date column. Found: {header}. "
            f"Expected one of: {_DATE_VARIANTS}"
        )
    if "amount" not in mapping:
        raise ValueError(
            f"CSV missing amount column. Found: {header}. "
            f"Expected one of: {_AMOUNT_VARIANTS}"
        )
    return mapping


def parse_csv(csv_path: Path) -> list:
    """
    Parse a bank statement CSV file.
    Returns list of dicts: {date, amount, description, direction}.
    Skips zero-amount rows and malformed rows.
    """
    rows = []
    try:
        with open(csv_path, newline="", encoding="utf-8-sig") as f:
            reader = csv.reader(f)
            header = next(reader, None)
            if not header:
                _logger.warning("Empty CSV: %s", csv_path.name)
                return []
            try:
                col_map = _detect_columns(header)
            except ValueError as exc:
                _logger.error("Column detection failed for %s: %s", csv_path.name, exc)
                return []

            date_idx = col_map["date"]
            amount_idx = col_map["amount"]
            desc_idx = col_map.get("description")

            for line_num, row in enumerate(reader, start=2):
                if not any(row):
                    continue
                try:
                    raw_amount = row[amount_idx].strip().replace(",", "").replace("£", "").replace("$", "")
                    amount = float(raw_amount)
                except (ValueError, IndexError):
                    _logger.debug("Skipping malformed row %d in %s", line_num, csv_path.name)
                    continue
                if amount == 0:
                    continue
                tx_date = row[date_idx].strip() if date_idx < len(row) else ""
                description = row[desc_idx].strip() if desc_idx is not None and desc_idx < len(row) else ""
                direction = "credit" if amount > 0 else "debit"
                rows.append({
                    "date": tx_date,
                    "amount": amount,
                    "description": description,
                    "direction": direction,
                })
    except (OSError, UnicodeDecodeError) as exc:
        _logger.error("Cannot read CSV %s: %s", csv_path.name, exc)
    return rows


# ---------------------------------------------------------------------------
# Dedup State Manager (T012)
# ---------------------------------------------------------------------------
def _dedup_key(tx_date: str, amount: float, description: str) -> str:
    """Compute deterministic SHA-256 dedup key for a transaction row."""
    raw = f"{tx_date}|{amount:.2f}|{description}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class DedupeStore:
    """JSON-persisted deduplication state for bank transactions."""

    def __init__(self, path: Path = _DEDUP_FILE):
        self._path = path
        self._data: dict = {}
        self._load()

    def _load(self):
        try:
            with open(self._path, encoding="utf-8") as f:
                self._data = json.load(f)
        except (OSError, json.JSONDecodeError):
            self._data = {}

    def _save(self):
        try:
            with open(self._path, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2)
        except OSError as exc:
            _logger.warning("Cannot save dedup state: %s", exc)

    def is_processed(self, key: str) -> bool:
        return key in self._data

    def mark_processed(self, key: str) -> None:
        self._data[key] = datetime.now().isoformat()
        self._save()


# ---------------------------------------------------------------------------
# Expense Category Classifier (T026)
# ---------------------------------------------------------------------------
_EXPENSE_CATEGORIES = {
    "Software & Subscriptions": [
        "software", "saas", "subscription", "license", "hosting", "cloud",
        "notion", "slack", "github", "figma", "adobe", "microsoft",
    ],
    "Office Supplies": [
        "office", "supplies", "stationery", "printer", "paper", "ink",
        "staples", "amazon business",
    ],
    "Travel & Transport": [
        "uber", "taxi", "transport", "flight", "hotel", "travel",
        "train", "bus", "heathrow", "gatwick", "airbnb", "eurostar",
    ],
    "Food & Entertainment": [
        "restaurant", "cafe", "coffee", "food", "lunch", "dinner",
        "breakfast", "catering", "deliveroo", "just eat",
    ],
    "Utilities": [
        "electric", "gas", "water", "internet", "broadband", "phone",
        "mobile", "utility", "bt ", "virgin media", "sky ",
    ],
    "Marketing & Advertising": [
        "ads", "advertising", "marketing", "campaign", "facebook",
        "google ads", "linkedin ads", "meta ", "seo",
    ],
    "Professional Services": [
        "lawyer", "accountant", "consultant", "legal", "advisor",
        "solicitor", "barrister", "audit", "advisory",
    ],
    "Equipment & Hardware": [
        "equipment", "hardware", "computer", "laptop", "monitor",
        "server", "ipad", "iphone", "dell", "lenovo", "hp ",
    ],
}


def classify_expense(description: str) -> str:
    """Return expense category based on keyword matching. Default: Uncategorized."""
    desc_lower = description.lower()
    for category, keywords in _EXPENSE_CATEGORIES.items():
        for kw in keywords:
            if kw in desc_lower:
                return category
    return "Uncategorized"


def _safe_category_name(category: str) -> str:
    """Convert category to filesystem-safe string for filenames."""
    return category.replace(" ", "_").replace("&", "and").replace("/", "-")


# ---------------------------------------------------------------------------
# Approval File Writer (T013)
# ---------------------------------------------------------------------------
def write_invoice_approval_file(
    partner_name: str,
    amount: float,
    description: str,
    tx_date: str,
    source_file: str,
    invoice_id: int,
    transaction_id: str,
    match_confidence: str = "unmatched",
    matched_invoice_id=None,
    matched_invoice_name: str = "",
) -> Path:
    """
    Write Pending_Approval/[AWAITING]_invoice_YYYYMMDD_AMOUNT.md approval file.
    Returns the path of the created file.
    """
    date_slug = tx_date.replace("-", "").replace("/", "")[:8] or datetime.now().strftime("%Y%m%d")
    amount_slug = f"{abs(amount):.2f}"
    filename = f"[AWAITING]_invoice_{date_slug}_{amount_slug}.md"
    filepath = PENDING_APPROVAL_DIR / filename

    match_note = ""
    if match_confidence == "exact" and matched_invoice_id:
        match_note = f"\n- **Match Confidence**: exact\n- **Matched Invoice**: {matched_invoice_name} (ID: {matched_invoice_id})\n- **Note**: This payment likely settles the matched invoice."
    elif match_confidence == "partial" and matched_invoice_id:
        match_note = f"\n- **Match Confidence**: partial\n- **Matched Invoice**: {matched_invoice_name} (ID: {matched_invoice_id})\n- **Note**: Partner name matches but amount differs."
    else:
        match_note = "\n- **Match Confidence**: unmatched"

    submitted = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    content = f"""# Invoice Approval Request

## Approval Metadata
- **Status**: AWAITING
- **Type**: odoo_invoice
- **Action**: post_invoice
- **Submitted**: {submitted}
- **Odoo Invoice ID**: {invoice_id}
- **Transaction ID**: {transaction_id}
- **Submitted by**: finance_watcher{match_note}

## Invoice Details
- **Partner**: {partner_name}
- **Amount**: \u00a3{amount:.2f}
- **Description**: {description}
- **Bank Transaction Date**: {tx_date}
- **Source File**: Bank_Statements/{source_file}

## Decision
- [ ] **APPROVE** \u2014 odoo_invoice_handler skill will post invoice and move to Done/[POSTED]_
- [ ] **REJECT** \u2014 invoice stays in draft, file moves to Done/[REJECTED]_
"""
    filepath.write_text(content, encoding="utf-8")
    return filepath


# ---------------------------------------------------------------------------
# Queued Transaction Files
# ---------------------------------------------------------------------------
def write_queued_file(row: dict, source_file: str) -> Path:
    """Write a queued transaction to Needs_Action/queued/ for retry later."""
    date_slug = row["date"].replace("-", "").replace("/", "")[:8] or datetime.now().strftime("%Y%m%d")
    amount_slug = f"{abs(row['amount']):.2f}"
    filename = f"bank_{date_slug}_{amount_slug}.md"
    filepath = QUEUED_DIR / filename

    queued_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    content = f"""# Queued Bank Transaction

## Status
- **Status**: QUEUED
- **Queued At**: {queued_at}
- **Reason**: Odoo unreachable at time of processing

## Transaction Data
- **Date**: {row['date']}
- **Amount**: {row['amount']}
- **Description**: {row['description']}
- **Direction**: {row['direction']}
- **Source File**: {source_file}
"""
    filepath.write_text(content, encoding="utf-8")
    return filepath


def parse_queued_file(filepath: Path) -> dict | None:
    """Parse a queued transaction file back to a row dict."""
    try:
        text = filepath.read_text(encoding="utf-8")
        row = {}
        for line in text.splitlines():
            if line.startswith("- **Date**:"):
                row["date"] = line.split(":", 1)[1].strip()
            elif line.startswith("- **Amount**:"):
                row["amount"] = float(line.split(":", 1)[1].strip())
            elif line.startswith("- **Description**:"):
                row["description"] = line.split(":", 1)[1].strip()
            elif line.startswith("- **Direction**:"):
                row["direction"] = line.split(":", 1)[1].strip()
            elif line.startswith("- **Source File**:"):
                row["source_file"] = line.split(":", 1)[1].strip()
        if "date" in row and "amount" in row:
            return row
    except (OSError, ValueError):
        pass
    return None


# ---------------------------------------------------------------------------
# Credit Transaction Processor (T014, T030)
# ---------------------------------------------------------------------------
def _odoo_find_or_create_partner(models, uid, name: str) -> int:
    """Find partner by name or create new one. Returns partner_id."""
    existing = models.execute_kw(
        ODOO_DB, uid, ODOO_PASSWORD,
        "res.partner", "search_read",
        [[["name", "ilike", name.strip()], ["is_company", "=", True]]],
        {"fields": ["id"], "limit": 1},
    )
    if existing:
        return existing[0]["id"]
    return models.execute_kw(
        ODOO_DB, uid, ODOO_PASSWORD,
        "res.partner", "create",
        [{"name": name.strip(), "is_company": True, "customer_rank": 1}],
    )


def _odoo_create_invoice_draft(models, uid, partner_id: int, amount: float, description: str, tx_id: str) -> int:
    """Create draft account.move (out_invoice) in Odoo. Returns invoice_id."""
    return models.execute_kw(
        ODOO_DB, uid, ODOO_PASSWORD,
        "account.move", "create",
        [{
            "move_type": "out_invoice",
            "partner_id": partner_id,
            "invoice_date": str(date.today()),
            "narration": tx_id,
            "invoice_line_ids": [(0, 0, {
                "name": description or "Bank credit transaction",
                "quantity": 1,
                "price_unit": amount,
            })],
        }],
    )


def _odoo_match_payment(models, uid, description: str, amount: float) -> tuple:
    """
    Search open invoices for a match. Returns (match_confidence, invoice_id, invoice_name).
    """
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
    best_conf = "unmatched"
    for inv in open_invoices:
        partner = inv["partner_id"][1] if inv.get("partner_id") else ""
        if partner and partner.lower() in desc_lower:
            if abs(inv["amount_total"] - amount) < 0.01:
                return "exact", inv["id"], inv["name"]
            if best_conf != "exact":
                best_match = inv
                best_conf = "partial"
    if best_match:
        return best_conf, best_match["id"], best_match["name"]
    return "unmatched", None, ""


def process_credit(row: dict, source_file: str, dedup: DedupeStore) -> None:
    """
    Process one credit (incoming) bank transaction row.
    Creates draft invoice in Odoo and approval file in Pending_Approval/.
    Queues to Needs_Action/queued/ if Odoo unreachable.
    """
    tx_id = _dedup_key(row["date"], row["amount"], row["description"])
    if dedup.is_processed(tx_id):
        _logger.debug("Skipping already-processed credit: %s", tx_id[:12])
        return

    # Extract partner name: use last word of description or full description
    description = row["description"]
    partner_name = description.strip() or "Unknown"

    try:
        models, uid = _odoo_authenticate()

        # Attempt payment matching before creating invoice
        match_confidence, matched_inv_id, matched_inv_name = _odoo_match_payment(
            models, uid, description, abs(row["amount"])
        )

        # Find or create partner
        partner_id = _odoo_find_or_create_partner(models, uid, partner_name)

        # Create draft invoice
        invoice_id = _odoo_create_invoice_draft(
            models, uid, partner_id, abs(row["amount"]), description, tx_id
        )
        invoice_name = f"INV/{invoice_id}"

        # Write approval file
        approval_path = write_invoice_approval_file(
            partner_name=partner_name,
            amount=abs(row["amount"]),
            description=description,
            tx_date=row["date"],
            source_file=source_file,
            invoice_id=invoice_id,
            transaction_id=tx_id,
            match_confidence=match_confidence,
            matched_invoice_id=matched_inv_id,
            matched_invoice_name=matched_inv_name,
        )

        dedup.mark_processed(tx_id)
        _log_action(
            "DETECT_CREDIT",
            f"{partner_name} £{abs(row['amount']):.2f}",
            "DRAFT",
            invoice_id,
        )
        _logger.info(
            "Credit processed: %s -> invoice %d, approval: %s",
            partner_name, invoice_id, approval_path.name,
        )

    except OdooUnreachableError as exc:
        queued_path = write_queued_file(row, source_file)
        _log_action("QUEUE", f"£{abs(row['amount']):.2f} {description[:40]}", "ODOO_OFFLINE")
        _logger.warning("Odoo unreachable, queued: %s (%s)", queued_path.name, exc)


# ---------------------------------------------------------------------------
# Debit Transaction Processor (T027)
# ---------------------------------------------------------------------------
def _odoo_create_expense_draft(models, uid, amount: float, description: str, category: str, tx_id: str) -> int:
    """Create draft vendor bill (in_invoice) in Odoo. Returns bill_id."""
    return models.execute_kw(
        ODOO_DB, uid, ODOO_PASSWORD,
        "account.move", "create",
        [{
            "move_type": "in_invoice",
            "invoice_date": str(date.today()),
            "narration": tx_id,
            "invoice_line_ids": [(0, 0, {
                "name": category,
                "quantity": 1,
                "price_unit": abs(amount),
            })],
        }],
    )


def _write_expense_review_file(
    amount: float,
    description: str,
    tx_date: str,
    source_file: str,
    category: str,
    odoo_expense_id: int,
    tx_id: str,
) -> Path:
    """Write Needs_Action/bank_YYYYMMDD_amount_category.md."""
    date_slug = tx_date.replace("-", "").replace("/", "")[:8] or datetime.now().strftime("%Y%m%d")
    amount_slug = f"{abs(amount):.2f}"
    safe_cat = _safe_category_name(category)
    filename = f"bank_{date_slug}_{amount_slug}_{safe_cat}.md"
    filepath = NEEDS_ACTION_DIR / filename

    submitted = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    content = f"""# Expense Review

## Status
- **Status**: REVIEW
- **Type**: expense
- **Submitted**: {submitted}
- **Transaction ID**: {tx_id}
- **Odoo Expense ID**: {odoo_expense_id}

## Expense Details
- **Category**: {category}
- **Amount**: \u00a3{abs(amount):.2f}
- **Date**: {tx_date}
- **Vendor Description**: {description}
- **Source File**: Bank_Statements/{source_file}

## Actions
- Review and confirm category is correct
- To recategorize: ask Claude "recategorize this expense as [category]" with transaction ID: {tx_id}
- To confirm reviewed: ask Claude "confirm expense {tx_id} reviewed"
"""
    filepath.write_text(content, encoding="utf-8")
    return filepath


def process_debit(row: dict, source_file: str, dedup: DedupeStore) -> None:
    """
    Process one debit (outgoing) bank transaction row.
    Classifies expense category, creates Odoo vendor bill draft,
    writes Needs_Action/bank_*.md for review.
    """
    tx_id = _dedup_key(row["date"], row["amount"], row["description"])
    if dedup.is_processed(tx_id):
        _logger.debug("Skipping already-processed debit: %s", tx_id[:12])
        return

    description = row["description"]
    category = classify_expense(description)

    try:
        models, uid = _odoo_authenticate()
        expense_id = _odoo_create_expense_draft(
            models, uid, row["amount"], description, category, tx_id
        )
        review_path = _write_expense_review_file(
            amount=row["amount"],
            description=description,
            tx_date=row["date"],
            source_file=source_file,
            category=category,
            odoo_expense_id=expense_id,
            tx_id=tx_id,
        )
        dedup.mark_processed(tx_id)
        _log_action(
            "DETECT_DEBIT",
            f"{description[:40]} [{category}] £{abs(row['amount']):.2f}",
            "DRAFT",
            expense_id,
        )
        _logger.info(
            "Debit processed: %s -> expense %d, review: %s",
            category, expense_id, review_path.name,
        )
    except OdooUnreachableError as exc:
        queued_path = write_queued_file(row, source_file)
        _log_action("QUEUE", f"DEBIT £{abs(row['amount']):.2f} {description[:40]}", "ODOO_OFFLINE")
        _logger.warning("Odoo unreachable, queued debit: %s (%s)", queued_path.name, exc)


# ---------------------------------------------------------------------------
# Offline Queue Retry (T015)
# ---------------------------------------------------------------------------
def retry_queued(dedup: DedupeStore) -> None:
    """
    On startup, retry any transactions queued due to Odoo being offline.
    Processes credit queued files first, then debit.
    Successful retries delete the queued file.
    """
    queued_files = list(QUEUED_DIR.glob("bank_*.md"))
    if not queued_files:
        return
    _logger.info("Retrying %d queued transactions...", len(queued_files))
    for qf in queued_files:
        row = parse_queued_file(qf)
        if not row:
            _logger.warning("Cannot parse queued file, skipping: %s", qf.name)
            continue
        source_file = row.pop("source_file", "unknown.csv")
        prev_status_logged = False
        try:
            if row.get("direction") == "credit":
                process_credit(row, source_file, dedup)
            else:
                process_debit(row, source_file, dedup)
            # If we get here without OdooUnreachableError, delete the queued file
            tx_id = _dedup_key(row["date"], row["amount"], row["description"])
            if dedup.is_processed(tx_id):
                qf.unlink(missing_ok=True)
                _logger.info("Queued transaction processed and removed: %s", qf.name)
        except Exception as exc:
            _logger.warning("Retry failed for %s: %s", qf.name, exc)


# ---------------------------------------------------------------------------
# Main Polling Loop (T016)
# ---------------------------------------------------------------------------
def main() -> None:
    """
    Main polling loop. Runs continuously:
      1. Retry any queued (offline) transactions
      2. Scan Bank_Statements/ for new CSV files
      3. Process each new transaction row
      4. Sleep for FINANCE_WATCH_INTERVAL seconds
    """
    _logger.info(
        "Finance Watcher started | Odoo: %s | Poll: %ds | Watching: %s",
        ODOO_URL, FINANCE_WATCH_INTERVAL, BANK_STATEMENTS_DIR,
    )
    dedup = DedupeStore()

    while True:
        try:
            # Step 1: Retry queued transactions
            retry_queued(dedup)

            # Step 2: Scan Bank_Statements/ for CSV files
            csv_files = sorted(BANK_STATEMENTS_DIR.glob("*.csv"))
            if csv_files:
                _logger.info("Found %d CSV file(s) to process", len(csv_files))
            for csv_path in csv_files:
                _log_action("SCAN_CSV", csv_path.name, "PROCESSING")
                rows = parse_csv(csv_path)
                _logger.info("  %s: %d rows", csv_path.name, len(rows))
                for row in rows:
                    if row["direction"] == "credit":
                        process_credit(row, csv_path.name, dedup)
                    else:
                        process_debit(row, csv_path.name, dedup)
                _log_action("SCAN_CSV", csv_path.name, "DONE")

        except KeyboardInterrupt:
            _logger.info("Finance Watcher stopped by user")
            break
        except Exception as exc:
            _logger.error("Unexpected error in polling loop: %s", exc, exc_info=True)

        time.sleep(FINANCE_WATCH_INTERVAL)


if __name__ == "__main__":
    main()
