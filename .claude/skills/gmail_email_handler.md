# Gmail Email Handler

## PURPOSE

Process incoming email task files from `Needs_Action/` (created by Gmail watcher), draft a
professional reply, and submit the draft through the approval workflow. This skill orchestrates
the full pipeline:

```
email_*.md in Needs_Action/
        ↓
gmail_email_handler   ← this skill
        ↓
Draft saved to Plans/
        ↓
approval_processor   (submit → human review)
        ↓
email_sender          (send approved reply via Gmail MCP)
```

## INPUT

An email task file in `Needs_Action/` with the structure created by the Gmail watcher:

```markdown
# Incoming Email

## Email Metadata
- **From**: sender@example.com
- **Subject**: Re: Partnership Proposal
- **Date**: 2026-02-21
- **Received by watcher**: 2026-02-21 09:05:00

## Body
[full email body text]

## Attachments (not downloaded)    ← optional
- report_q1.pdf (not downloaded)
```

## OUTPUT

1. **Draft reply** saved to `Plans/[YYYYMMDD]_reply_[subject-slug].md`
2. Draft automatically **submitted** to `Pending_Approval/` via `approval_processor`
3. Action **logged** to `Logs/actions.log`

## INSTRUCTIONS

### Step 1 — Read and parse the email file

1. Open the `Needs_Action/email_*.md` file specified by the user (or the most recent one if none specified)
2. Extract these fields:
   - `From` — sender address
   - `Subject` — email subject line
   - `Date` — date sent
   - `Body` — full message body
   - `Attachments` — list of attachment names (if present)

### Step 2 — Classify and triage

Determine the email type and urgency:

| Type | Signal | Action |
|------|--------|--------|
| **Client inquiry** | External domain, question about services/pricing | Draft professional reply |
| **Vendor/partner** | Known business domain, operational matter | Draft reply; note if action required |
| **Internal** | Company domain, colleague | Draft concise reply with status/next steps |
| **Spam / automated** | No-reply, newsletter, marketing | Flag as low-priority; move to `Needs_Action/errors/` with `[SPAM]` tag |
| **Urgent / sensitive** | Keywords: "urgent", "legal", "complaint", "breach" | Flag with `[URGENT]` and escalate to `Needs_Action/errors/[URGENT]_*.md` |

### Step 3 — Consult Company_Handbook.md

Read `Company_Handbook.md` for:
- Communication tone guidelines (formal vs casual)
- Common response templates for recurring topics
- Escalation criteria for sensitive subjects
- Contact list for CC/BCC if required

### Step 4 — Draft the reply

Write a professional email reply that:
- Opens with an appropriate greeting using the sender's first name
- Addresses **every** question or request in the original email
- Matches tone to relationship (client = formal, colleague = casual)
- Includes clear next steps or a call to action where appropriate
- Notes if attachments are referenced but not yet shared
- Closes with appropriate sign-off and signature placeholder

Character limit: ≤ 5000 characters (Gmail send limit for automated replies)

### Step 5 — Save draft to Plans/

Create the file `Plans/[YYYYMMDD]_reply_[subject-slug].md` with this structure:

```markdown
# Email Reply Draft

## Original Email
- **From**: [sender]
- **Subject**: [subject]
- **Date**: [date]
- **Attachments**: [list or "none"]

## Quoted Original
> [quoted body, max 500 chars]

## Drafted Reply

**TO**: [sender email]
**SUBJECT**: Re: [original subject]

---

[drafted reply body]

---
[Your Name]
[Title]

## Review Checklist
- [ ] Tone matches relationship (client / colleague / vendor)
- [ ] All questions answered
- [ ] Next steps are clear and realistic
- [ ] No typos or grammar issues
- [ ] Sensitive information excluded
- [ ] Attachments referenced correctly (if applicable)

## Approval Instructions
This draft must be approved before sending.
To approve: use approval_processor → approve → email_sender will send via Gmail MCP.
To reject: use approval_processor → reject with reason → draft returns here for revision.
```

### Step 6 — Submit to approval queue

Invoke the `approval_processor` skill to submit the draft:

```
Submit Plans/[YYYYMMDD]_reply_[subject-slug].md to approval queue
Type: email
Action: gmail_send (to be executed by email_sender after approval)
```

The draft moves to `Pending_Approval/[AWAITING]_[YYYYMMDD]_reply_[subject-slug].md`

### Step 7 — Log and update state

Log to `Logs/actions.log`:
```
YYYY-MM-DD HH:MM:SS | SUBMIT | [YYYYMMDD]_reply_[subject-slug].md | PENDING_APPROVAL | from:[sender]
```

Move the original `Needs_Action/email_*.md` to `Done/[PROCESSED]_email_*.md` to prevent
re-processing. (The original email is preserved in the draft's "Original Email" section.)

## ERROR HANDLING

| Situation | Action |
|-----------|--------|
| Missing `From` or `Subject` field | Add `[INCOMPLETE]` tag, move to `Needs_Action/errors/` |
| Urgent / legal / sensitive content | Add `[URGENT]` tag, move to `Needs_Action/errors/[URGENT]_*.md`, do NOT auto-draft |
| Email is clearly spam / automated | Add `[SPAM]` tag, move to `Needs_Action/errors/[SPAM]_*.md` |
| Draft > 5000 characters | Summarise and truncate; note truncation in Review Checklist |
| approval_processor unavailable | Save draft to Plans/ only; log `SUBMIT | [file] | DEFERRED` |

## EXAMPLES

### Example 1: Client Pricing Inquiry

**Input** (`Needs_Action/email_pricing_question_for_q1_project.md`):
```
- **From**: john@clientco.com
- **Subject**: Pricing question for Q1 project
- **Date**: 2026-02-21

Hi, can you send me the pricing breakdown for the Q1 project we discussed?
Thanks, John
```

**Output** (`Plans/20260221_reply_pricing_question_for_q1_project.md`):
```markdown
# Email Reply Draft

## Original Email
- **From**: john@clientco.com
- **Subject**: Pricing question for Q1 project
- **Date**: 2026-02-21

## Quoted Original
> Can you send me the pricing breakdown for the Q1 project we discussed?

## Drafted Reply

**TO**: john@clientco.com
**SUBJECT**: Re: Pricing question for Q1 project

---

Hi John,

Thank you for reaching out. I'd be happy to provide the pricing breakdown for
the Q1 project.

Based on our earlier discussions, here is a high-level overview:

- Phase 1 (Discovery & Scoping): [amount]
- Phase 2 (Implementation): [amount]
- Phase 3 (QA & Delivery): [amount]

I'll send you the full detailed proposal document within the next 2 business
hours. Would you like to schedule a brief call to walk through it together?

Best regards,
[Your Name]
[Title]

---

## Review Checklist
- [ ] Pricing amounts filled in before sending
- [ ] Detailed proposal document ready to attach
- [ ] Call offer timing is realistic
- [ ] Tone appropriate for client relationship

## Approval Instructions
Approve via approval_processor → email_sender will send via Gmail MCP.
```

### Example 2: Vendor Invoice Query

**Input** (`Needs_Action/email_invoice_123_query.md`):
```
- **From**: accounts@vendor.com
- **Subject**: Invoice #123 query
- **Date**: 2026-02-21

Hi, we haven't received payment for Invoice #123 (due 2026-02-15). Can you confirm status?
```

**Output draft** routes to `Pending_Approval/` after drafting, with:
- Reply confirming payment status or requesting internal check
- `[URGENT]` flag added if overdue > 30 days

## NOTES

- **Never send automatically** — always creates a draft for human approval first
- **Check Company_Handbook.md** for company-specific tone, templates, and escalation rules
- **Sensitive topics** (legal, complaints, breaches) skip drafting and go straight to errors/
- **Attachments** are noted but never downloaded by this skill (watcher only records names)
- **Complements** `email_draft_responder` (Bronze) — this skill adds Silver-tier features:
  automatic approval submission, structured logging, and richer Gmail metadata handling
- **Security**: Never include credentials, tokens, or internal system paths in drafted replies
