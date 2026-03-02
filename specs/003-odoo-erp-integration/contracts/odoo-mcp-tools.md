# Contract: Odoo MCP Tools

**Feature**: 003-odoo-erp-integration
**Server**: `odoo` (registered in `.mcp.json`)
**File**: `.claude/odoo_mcp.py`
**Protocol**: FastMCP over stdio
**Date**: 2026-02-25

---

## Tool 1: `create_invoice_draft`

Creates a draft invoice in Odoo for an incoming bank payment. Invoice is created in `draft` state — it is NOT posted until human approval is received.

### Input
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `partner_name` | str | Yes | Customer/partner name. Used to find or create `res.partner`. |
| `amount` | float | Yes | Invoice amount (positive, in GBP). Must be > 0. |
| `description` | str | Yes | Line item description (from bank transaction narrative). |
| `email` | str | No | Customer email. Used when creating a new partner. Default: `""`. |

### Output (success)
```json
{
  "invoice_id": 42,
  "invoice_name": "INV/2026/00001",
  "state": "draft",
  "partner_id": 7,
  "partner_name": "Acme Corp",
  "amount": 500.00,
  "created": true
}
```

### Output (error)
```json
{
  "error": "odoo_unreachable",
  "message": "Cannot connect to Odoo at http://localhost:8069"
}
```

### Error Codes
| Code | Meaning |
|------|---------|
| `odoo_unreachable` | Odoo XML-RPC endpoint not responding |
| `validation_error` | amount ≤ 0 or partner_name is empty |
| `auth_failed` | Odoo credentials invalid |

### Constraints
- Creates invoice in `draft` state only; never calls `action_post`
- If partner not found by name, creates a new `res.partner` with `is_company=True`
- Logs to `Logs/actions.log`: `YYYY-MM-DD HH:MM:SS | CREATE_INVOICE_DRAFT | partner_name | invoice_id`

---

## Tool 2: `get_unpaid_invoices`

Returns all posted but unpaid customer invoices from Odoo.

### Input
None.

### Output (success)
```json
[
  {
    "id": 42,
    "name": "INV/2026/00001",
    "partner": "Acme Corp",
    "amount_due": 500.00,
    "invoice_date": "2026-02-20",
    "days_overdue": 5
  },
  ...
]
```
Returns `[]` if no unpaid invoices exist.

### Output (error)
```json
{
  "error": "odoo_unreachable",
  "message": "Cannot connect to Odoo at http://localhost:8069"
}
```

### Query Logic
- Domain: `[('move_type', '=', 'out_invoice'), ('payment_state', '!=', 'paid'), ('state', '=', 'posted')]`
- `days_overdue`: `(today - invoice_date_due).days` if `invoice_date_due < today` else `0`
- Sorted by `invoice_date_due` ascending (most overdue first)

### Error Codes
| Code | Meaning |
|------|---------|
| `odoo_unreachable` | Odoo XML-RPC endpoint not responding |
| `auth_failed` | Odoo credentials invalid |

---

## Tool 3: `get_weekly_revenue`

Returns revenue collected (paid invoices) for the current calendar week (Monday–Sunday).

### Input
None.

### Output (success)
```json
{
  "week_start": "2026-02-23",
  "week_end": "2026-03-01",
  "total": 2750.00,
  "invoice_count": 4,
  "currency": "GBP"
}
```

### Output (error)
```json
{
  "error": "odoo_unreachable",
  "message": "Cannot connect to Odoo at http://localhost:8069"
}
```

### Query Logic
- Week start: most recent Monday (ISO week)
- Domain: `[('move_type', '=', 'out_invoice'), ('payment_state', '=', 'paid'), ('invoice_date', '>=', week_start), ('invoice_date', '<=', week_end)]`
- `total` = sum of `amount_total` across matching invoices

### Error Codes
| Code | Meaning |
|------|---------|
| `odoo_unreachable` | Odoo XML-RPC endpoint not responding |
| `auth_failed` | Odoo credentials invalid |

---

## Tool 4: `create_customer`

Creates or updates a customer (res.partner) in Odoo.

### Input
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `name` | str | Yes | Customer/company name |
| `email` | str | Yes | Customer email address |
| `phone` | str | No | Phone number. Default: `""`. |
| `address` | str | No | Street address. Default: `""`. |

### Output (success — new customer)
```json
{
  "partner_id": 12,
  "name": "Beta Industries",
  "email": "accounts@beta.com",
  "created": true
}
```

### Output (success — existing customer)
```json
{
  "partner_id": 7,
  "name": "Acme Corp",
  "email": "invoices@acme.com",
  "created": false
}
```

### Output (error)
```json
{
  "error": "validation_error",
  "message": "name is required"
}
```

### Deduplication Logic
1. Search: `[('name', 'ilike', name.strip()), ('email', '=', email.strip())]`
2. If match found: return existing record with `created=false`
3. If no match: create new `res.partner` with `is_company=True`

### Error Codes
| Code | Meaning |
|------|---------|
| `validation_error` | name is empty |
| `odoo_unreachable` | Odoo XML-RPC endpoint not responding |
| `auth_failed` | Odoo credentials invalid |

---

## Tool 5: `categorize_expense`

Assigns an expense category to a vendor bill in Odoo (created from an outgoing bank transaction).

### Input
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `transaction_id` | str | Yes | Dedup hash of the bank transaction |
| `category` | str | Yes | Expense category name (must be in valid category list) |

### Valid Categories
`Software & Subscriptions`, `Office Supplies`, `Travel & Transport`, `Food & Entertainment`, `Utilities`, `Marketing & Advertising`, `Professional Services`, `Equipment & Hardware`, `Uncategorized`

### Output (success)
```json
{
  "expense_id": 15,
  "category": "Software & Subscriptions",
  "status": "categorized"
}
```

### Output (error)
```json
{
  "error": "transaction_not_found",
  "message": "No expense record found for transaction_id abc123"
}
```

### Error Codes
| Code | Meaning |
|------|---------|
| `transaction_not_found` | No expense in Odoo linked to this transaction_id |
| `invalid_category` | Category string not in valid category list |
| `odoo_unreachable` | Odoo XML-RPC endpoint not responding |
| `auth_failed` | Odoo credentials invalid |

---

## Tool 6: `match_payment_to_invoice`

Searches open invoices to find a match for an incoming bank payment.

### Input
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `description` | str | Yes | Bank transaction description/narrative |
| `amount` | float | Yes | Payment amount (positive) |
| `date` | str | Yes | Payment date (ISO-8601: `YYYY-MM-DD`) |

### Output (success — exact match)
```json
{
  "invoice_id": 42,
  "invoice_name": "INV/2026/00001",
  "match_confidence": "exact",
  "partner": "Acme Corp",
  "invoice_amount": 500.00
}
```

### Output (success — no match)
```json
{
  "invoice_id": null,
  "invoice_name": null,
  "match_confidence": "unmatched",
  "partner": null,
  "invoice_amount": null
}
```

### Output (error)
```json
{
  "error": "odoo_unreachable",
  "message": "Cannot connect to Odoo at http://localhost:8069"
}
```

### Matching Algorithm
1. Fetch all open invoices: `[('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('payment_state', '!=', 'paid')]`
2. For each invoice, check if `partner_name.lower()` is a substring of `description.lower()`
3. **Exact match**: partner found in description AND `abs(invoice.amount_total - amount) < 0.01`
4. **Partial match**: partner found in description but amount differs
5. **Unmatched**: no partner name found in description
6. Return the best match (exact preferred over partial)

### Error Codes
| Code | Meaning |
|------|---------|
| `odoo_unreachable` | Odoo XML-RPC endpoint not responding |
| `auth_failed` | Odoo credentials invalid |

---

## MCP Server Registration (.mcp.json addition)

```json
"odoo": {
  "command": "python",
  "args": [".claude/odoo_mcp.py"],
  "env": {
    "PYTHONUNBUFFERED": "1"
  }
}
```

Note: `ODOO_URL`, `ODOO_DB`, `ODOO_USER`, `ODOO_PASSWORD` are loaded from `.env` by the server script — not hardcoded in `.mcp.json`.

## Environment Variables (.env additions)

```
ODOO_URL=http://localhost:8069
ODOO_DB=odoo
ODOO_USER=admin
ODOO_PASSWORD=your_odoo_password_here
```

## Logging Contract

All tools append to `Logs/actions.log` using this format:
```
YYYY-MM-DD HH:MM:SS | TOOL_NAME | SUMMARY | STATUS [| ODOO_ID]
```

Examples:
```
2026-02-25 10:00:01 | CREATE_INVOICE_DRAFT | Acme Corp £500.00 | DRAFT | 42
2026-02-25 10:05:33 | GET_UNPAID_INVOICES | 3 unpaid invoices | OK
2026-02-25 10:10:00 | CREATE_CUSTOMER | Beta Industries | CREATED | 12
2026-02-25 10:15:00 | CATEGORIZE_EXPENSE | tx_abc123 Software & Subscriptions | OK | 15
2026-02-25 10:20:00 | MATCH_PAYMENT | Acme Corp £500 | EXACT | 42
```

## Error Handling Contract

All tools:
1. Return a dict with `"error"` key on failure (never raise exceptions to caller)
2. Log the error to `Logs/actions.log` with status `ERROR`
3. If `odoo_unreachable`: trigger queuing in `Needs_Action/queued/`
4. Never expose credentials, stack traces, or internal paths in tool output
