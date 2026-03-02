# Data Model: Odoo ERP Integration

**Feature**: 003-odoo-erp-integration
**Date**: 2026-02-25

## Entities

### 1. BankTransaction (local state)

Represents a single row parsed from a bank statement CSV file.

**Fields**:
| Field | Type | Description |
|-------|------|-------------|
| `id` | str | SHA-256 hash of `date|amount|description` — deduplication key |
| `date` | str (ISO-8601) | Transaction date from CSV |
| `amount` | float | Positive = credit (incoming), Negative = debit (outgoing) |
| `direction` | str | `"credit"` or `"debit"` — derived from sign of amount |
| `description` | str | Transaction description/narrative from CSV |
| `source_file` | str | CSV filename this row came from |
| `status` | str | `"pending"` → `"processed"` or `"queued"` or `"failed"` |
| `processed_at` | str \| None | ISO-8601 datetime when processing completed |
| `odoo_invoice_id` | int \| None | Odoo `account.move` ID if invoice created |
| `odoo_expense_id` | int \| None | Odoo `account.move` ID if expense recorded |

**Constraints**:
- `id` is deterministic — same transaction hashed from same file always produces same ID
- `direction` is derived: `amount > 0` → `"credit"`, `amount < 0` → `"debit"`, `amount == 0` → skipped
- `status` can only transition forward: `pending → processed | pending → queued → processed | any → failed`

**State Transitions**:
```
pending ──[Odoo online, create succeeded]──► processed
pending ──[Odoo offline]───────────────────► queued
queued  ──[Odoo back online]───────────────► processed
pending/queued ──[error after retry]────────► failed
```

**Persistence**: JSON dedup state file at `.claude/utils/.finance_dedupe.json` (gitignored). Structure:
```json
{"transaction_id": "ISO-8601-processed-at", ...}
```

---

### 2. Invoice (Odoo mirror — account.move)

A business receivable created in Odoo for an incoming bank credit.

**Odoo Model**: `account.move` with `move_type = "out_invoice"`

**Relevant Fields**:
| Field | Type | Odoo Field |
|-------|------|------------|
| `id` | int | `id` (Odoo record ID) |
| `name` | str | `name` (INV/2026/00001 etc.) |
| `partner_name` | str | `partner_id.name` |
| `partner_id` | int | `partner_id` |
| `amount` | float | `amount_total` |
| `description` | str | `invoice_line_ids[0].name` |
| `invoice_date` | str | `invoice_date` (ISO-8601) |
| `state` | str | `state`: `"draft"` → `"posted"` |

**State Transitions**:
```
(created) draft ──[approval received + odoo.action_post]──► posted
draft ──[rejection]──► stays draft (approval file → Done/[REJECTED]_)
posted ──[manual cancel in Odoo]──► cancelled (out of scope for automation)
```

---

### 3. ExpenseRecord (Odoo mirror — account.move in_invoice)

A classified outgoing business transaction recorded in Odoo as a vendor bill.

**Odoo Model**: `account.move` with `move_type = "in_invoice"`

**Relevant Fields**:
| Field | Type | Odoo Field |
|-------|------|------------|
| `id` | int | `id` |
| `vendor_description` | str | `ref` (from bank description) |
| `category` | str | `invoice_line_ids[0].name` (expense category label) |
| `amount` | float | `amount_total` (absolute value of debit) |
| `date` | str | `invoice_date` |
| `transaction_id` | str | Stored in `narration` field for traceability |

---

### 4. ApprovalRequest (file-based)

A markdown file in `Pending_Approval/` representing a financial action awaiting human sign-off.

**File Naming**: `[AWAITING]_invoice_YYYYMMDD_AMOUNT.md`

**Fields (in YAML front-matter or structured markdown)**:
| Field | Type | Description |
|-------|------|-------------|
| `status` | str | `"AWAITING"` → `"APPROVED"` or `"REJECTED"` |
| `type` | str | `"odoo_invoice"` or `"odoo_expense"` |
| `action` | str | `"post_invoice"` or `"categorize_expense"` |
| `submitted` | str | ISO-8601 datetime |
| `odoo_invoice_id` | int | Draft invoice ID in Odoo |
| `partner_name` | str | Customer/vendor name |
| `amount` | float | Invoice amount |
| `description` | str | Transaction description |
| `source_file` | str | CSV filename |
| `decided_at` | str \| None | When decision was made |
| `decided_by` | str | `"user"` |

**State Transitions**:
```
Pending_Approval/[AWAITING]_*.md
  ──[user approves]──► Done/[POSTED]_*.md  (+ invoice posted in Odoo)
  ──[user rejects]───► Done/[REJECTED]_*.md (invoice stays draft in Odoo)
```

---

### 5. Customer (Odoo mirror — res.partner)

A business partner (customer) in Odoo, created when an unrecognized partner is encountered.

**Odoo Model**: `res.partner`

**Relevant Fields**:
| Field | Type | Odoo Field |
|-------|------|------------|
| `id` | int | `id` |
| `name` | str | `name` |
| `email` | str | `email` |
| `phone` | str | `phone` |
| `address` | str | `street` + `city` (concatenated) |
| `is_company` | bool | `is_company` (default True) |

**Deduplication**: Search by `name` (case-insensitive, trimmed) before creating. If match found, return existing partner ID (`created=false`).

---

### 6. PaymentMatch

An association between an incoming bank credit and an existing open invoice in Odoo.

**Not persisted as a separate entity** — result is embedded in the ApprovalRequest file and the Odoo payment record if approved.

**Fields**:
| Field | Type | Description |
|-------|------|-------------|
| `transaction_id` | str | BankTransaction dedup ID |
| `invoice_id` | int \| None | Matched Odoo invoice ID (None if unmatched) |
| `match_confidence` | str | `"exact"` (name + amount match), `"partial"` (name only), `"unmatched"` |
| `partner_name` | str \| None | Partner name if matched |
| `invoice_amount` | float \| None | Amount on matched invoice |

**Matching Algorithm**:
1. Search open invoices (`state = "draft"`, `move_type = "out_invoice"`)
2. Exact match: partner name substring found in transaction description AND amount matches within £0.01
3. Partial match: partner name substring found in description but amount differs
4. Unmatched: no partner name found in description

---

## Relationships

```
BankTransaction (1) ──── (0..1) Invoice          [credit transactions]
BankTransaction (1) ──── (0..1) ExpenseRecord     [debit transactions]
BankTransaction (1) ──── (0..1) ApprovalRequest   [awaiting human sign-off]
Invoice         (1) ──── (0..1) Customer          [partner on invoice]
Invoice         (1) ──── (0..1) PaymentMatch      [for payment reconciliation]
```

## Persistence Summary

| Entity | Where Stored | Format |
|--------|-------------|--------|
| BankTransaction | `.claude/utils/.finance_dedupe.json` | JSON |
| Invoice | Odoo PostgreSQL (`account.move`) | Odoo DB |
| ExpenseRecord | Odoo PostgreSQL (`account.move`) | Odoo DB |
| ApprovalRequest | `Pending_Approval/` or `Done/` | Markdown file |
| Customer | Odoo PostgreSQL (`res.partner`) | Odoo DB |
| PaymentMatch | Embedded in ApprovalRequest file | Markdown |
| Queued transactions | `Needs_Action/queued/` | Markdown file |
| Audit log | `Logs/actions.log` | Append-only text |
