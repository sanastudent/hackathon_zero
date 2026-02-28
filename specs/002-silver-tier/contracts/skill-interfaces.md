# Contract: Silver Tier Skill Interfaces

**Feature**: 002-silver-tier
**Date**: 2026-02-14

---

## New Skills (Silver Tier)

### 1. email_sender

**Location**: `.claude/skills/email_sender.md`
**Purpose**: Send approved email drafts via Gmail MCP server

**Input**: Approved email file from `Pending_Approval/[APPROVED]_*.md` with type=email
**Output**: Sent email in `Done/[SENT]_*.md` or error in `Needs_Action/errors/`

**Interface**:
| Step | Action | MCP Tool | Log Entry |
|------|--------|----------|-----------|
| 1 | Validate fields (TO, SUBJECT, BODY) | — | — |
| 2 | Send email | `gmail_send_message` | `SEND \| [file] \| SUCCESS \| msg_id:[id]` |
| 3a | On success: move to Done/ with [SENT] prefix | — | `MOVE \| [file] \| DONE` |
| 3b | On fail: retry once after 60s | `gmail_send_message` | `RETRY \| [file] \| [status]` |
| 3c | On retry fail: move to errors/ | — | `ESCALATE \| [file] \| NEEDS_HUMAN_REVIEW` |

**Prerequisite**: Item MUST have `[APPROVED]` status. Never send without approval.

---

### 2. linkedin_poster

**Location**: `.claude/skills/linkedin_poster.md`
**Purpose**: Draft LinkedIn content and publish approved posts via LinkedIn MCP

**Mode 1 — Draft** (from content request):
**Input**: Content request file `Needs_Action/linkedin_*.md`
**Output**: Draft post in `Plans/[linkedin-topic-slug].md`

| Step | Action |
|------|--------|
| 1 | Read content request (topic, key points, audience) |
| 2 | Generate professional post with hashtags (3-5) and CTA |
| 3 | Validate: ≤ 3000 chars, professional tone |
| 4 | Save draft to Plans/ |

**Mode 2 — Publish** (from approved draft):
**Input**: Approved post from `Pending_Approval/[APPROVED]_*.md` with type=linkedin
**Output**: Published post in `Done/[POSTED]_*.md` or error in `Needs_Action/errors/`

| Step | Action | MCP Tool | Log Entry |
|------|--------|----------|-----------|
| 1 | Validate content (≤ 3000 chars) | — | — |
| 2 | Publish post | `linkedin_create_post` | `POST \| [file] \| SUCCESS \| url:[post_url]` |
| 3a | On success: move to Done/ with [POSTED] prefix | — | `MOVE \| [file] \| DONE` |
| 3b | On fail: retry once after 60s | `linkedin_create_post` | `RETRY \| [file] \| [status]` |
| 3c | On retry fail: move to errors/ | — | `ESCALATE \| [file] \| NEEDS_HUMAN_REVIEW` |

---

### 3. approval_processor

**Location**: `.claude/skills/approval_processor.md`
**Purpose**: Manage the approval queue (submit, approve, reject, batch, timeout)

See `approval-processor-api.md` for full contract.

---

### 4. weekly_summarizer

**Location**: `.claude/skills/weekly_summarizer.md`
**Purpose**: Generate daily briefings and weekly activity summaries

**Mode 1 — Daily Briefing**:
**Input**: Vault folders (Done/, Plans/, Needs_Action/, Pending_Approval/) + Logs/actions.log
**Output**: `Plans/briefing_[YYYYMMDD].md`

| Step | Action |
|------|--------|
| 1 | Count yesterday's completed tasks from Done/ (by file date) |
| 2 | Count today's pending tasks from Needs_Action/ and Plans/ |
| 3 | List approval queue items with age from Pending_Approval/ |
| 4 | Count external actions from Logs/actions.log (SEND, POST entries) |
| 5 | Generate briefing using schema from data-model.md |
| 6 | Log: `BRIEFING \| briefing_[date].md \| GENERATED` |

**Mode 2 — Weekly Summary**:
**Input**: 7 days of vault activity + Logs/actions.log + previous weekly summary
**Output**: `Plans/weekly_summary_[YYYYMMDD].md`

| Step | Action |
|------|--------|
| 1 | Aggregate 7 days of Done/ files by date and type |
| 2 | Count external actions (emails sent, posts published) from logs |
| 3 | Calculate approval metrics (avg time, approval rate, timeouts) |
| 4 | Load previous weekly summary for trend comparison |
| 5 | Generate summary using schema from data-model.md |
| 6 | Log: `BRIEFING \| weekly_summary_[date].md \| GENERATED` |

---

## Enhanced Skills (Bronze → Silver)

### dashboard_updater (Enhanced)

**New Sections Added**:
- **Approval Queue**: Items in Pending_Approval/ with age and status
- **External Actions Today**: Emails sent + LinkedIn posts from today's logs
- **Service Status**: Gmail/LinkedIn connection status + watcher status
- **Silver Tier Requirements**: Checklist of Silver capabilities

**New Data Sources**:
- `Pending_Approval/` folder contents
- `Logs/actions.log` filtered for SEND, POST, APPROVE, REJECT actions
- MCP server connection status (via tool availability check)

---

## Skill Dependency Graph

```
                    approval_processor
                    /        |        \
                   /         |         \
          email_sender  linkedin_poster  (timeout check)
               |              |              |
          gmail_send    linkedin_post   dashboard_updater
          (MCP tool)    (MCP tool)      (enhanced)
               |              |              |
           Done/[SENT]   Done/[POSTED]   Dashboard.md
```

**Bronze skills remain unchanged**:
- email_draft_responder: Creates drafts in Plans/ (feeds into approval_processor)
- plan_generator: Creates plans in Plans/ (no Silver changes)
- completion_verifier: Verifies and moves to Done/ (no Silver changes)
- dashboard_updater: Enhanced with Silver sections (backward compatible)
