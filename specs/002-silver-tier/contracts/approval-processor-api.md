# Contract: Approval Processor Skill API

**Feature**: 002-silver-tier
**Date**: 2026-02-14
**Skill**: approval_processor
**Location**: `.claude/skills/approval_processor.md`

---

## Operations

### 1. Submit for Approval

**Trigger**: User says "submit [filename] for approval" or "send [filename] to approval"

**Input**: Draft file in `Plans/` (email or LinkedIn post)

**Process**:
1. Validate draft has required fields (type-dependent)
2. Add approval metadata section to file
3. Rename with `[AWAITING]_` prefix
4. Move from `Plans/` to `Pending_Approval/`
5. Log: `SUBMIT | [filename] | AWAITING_APPROVAL`

**Validation by Type**:
- **Email**: MUST have TO, SUBJECT, BODY fields
- **LinkedIn**: MUST have post text ≤ 3000 characters

**Output**: File at `Pending_Approval/[AWAITING]_[filename].md`

---

### 2. Approve Item

**Trigger**: User says "approve [filename]" or "approve all"

**Input**: File in `Pending_Approval/` with `[AWAITING]_` prefix

**Process**:
1. Change prefix from `[AWAITING]_` to `[APPROVED]_`
2. Update approval metadata (decision, timestamp, user identity)
3. Route to execution skill based on type:
   - `email` → `email_sender` skill
   - `linkedin` → `linkedin_poster` skill
4. Log: `APPROVE | [filename] | APPROVED`

**Output**: File at `Pending_Approval/[APPROVED]_[filename].md` (then processed by execution skill)

---

### 3. Reject Item

**Trigger**: User says "reject [filename]" with optional reason

**Input**: File in `Pending_Approval/` with `[AWAITING]_` prefix

**Process**:
1. Remove `[AWAITING]_` prefix, add `[REJECTED]_` prefix
2. Append rejection reason to file
3. Move from `Pending_Approval/` to `Plans/`
4. Log: `REJECT | [filename] | REJECTED`

**Output**: File at `Plans/[REJECTED]_[filename].md`

---

### 4. Batch Operations

**Trigger**: User says "approve all pending" or "reject all pending [reason]"

**Input**: All files in `Pending_Approval/` with `[AWAITING]_` prefix

**Process**:
1. List all `[AWAITING]_*` files in `Pending_Approval/`
2. Display list to user with count
3. Confirm: "Approve/reject [N] items? (y/n)"
4. Process each item sequentially (approve or reject)
5. Log each action individually

**Output**: All items processed, individual log entries for each

---

### 5. Check Timeouts

**Trigger**: Dashboard update or daily briefing

**Input**: All files in `Pending_Approval/`

**Process**:
1. For each `[AWAITING]_*` file, check submission timestamp
2. If age > 24 hours, flag as overdue
3. Log: `TIMEOUT | [filename] | OVERDUE_[age_hours]h`
4. Include in Dashboard approval queue with warning indicator

**Output**: Dashboard updated with timeout alerts

---

## State Machine

```
           submit
Plans/ ──────────────► Pending_Approval/[AWAITING]_*
  ▲                           │
  │                    ┌──────┴──────┐
  │                    │             │
  │                 approve       reject
  │                    │             │
  │                    ▼             │
  │  Pending_Approval/[APPROVED]_*  │
  │         │                       │
  │    execute skill                │
  │    ┌────┴────┐                  │
  │  success   fail                 │
  │    │         │                  │
  │    ▼         ▼                  │
  │  Done/   retry once             │
  │          ┌──┴──┐                │
  │        ok    fail               │
  │        │      │                 │
  │      Done/ Needs_Action/errors/ │
  │                                 │
  └─────────────────────────────────┘
        Plans/[REJECTED]_*
```

## Log Format

All operations log to `Logs/actions.log`:
```
YYYY-MM-DD HH:MM:SS | ACTION | TARGET | STATUS [| EXTERNAL_ID]
```

| Action | Status Values |
|--------|--------------|
| SUBMIT | AWAITING_APPROVAL |
| APPROVE | APPROVED |
| REJECT | REJECTED |
| TIMEOUT | OVERDUE_[N]h |
