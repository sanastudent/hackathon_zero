# Architecture Research: Silver Tier AI Employee

**Feature**: 002-silver-tier
**Date**: 2026-02-14
**Status**: Complete

## Overview

This document consolidates all architectural decisions for Silver Tier, building on
proven Bronze Tier patterns. Each decision extends the existing architecture with
minimal disruption.

---

## R1: Gmail MCP Server Integration

### Decision
Use a Gmail MCP server for inbox monitoring and email sending, configured via
`.claude/mcp_config.json` and authenticated with OAuth2 credentials stored in `.env`.

### Context
Silver Tier requires two Gmail capabilities: (1) reading inbox for new emails
(Gmail watcher), and (2) sending approved email drafts. Both must route through
MCP to comply with Constitution Principle II (MCP-First Architecture).

### Rationale

**Why MCP Server for Gmail?**
1. **Constitution Compliance**: Principle II mandates all external integrations use MCP
2. **Standardized Interface**: MCP tools provide consistent invoke pattern for Claude Code
3. **Credential Isolation**: OAuth tokens managed by MCP server, never exposed to skills
4. **Independent Operation**: Gmail MCP failure does not affect other integrations (Principle V)

**Recommended MCP Server Options**:
- Community Gmail MCP servers available on GitHub (search `gmail-mcp-server`)
- Custom FastMCP wrapper around Gmail API (recommended for fine-grained control)
- Official Google MCP server (check `github.com/modelcontextprotocol/servers`)

**Required MCP Tools**:
- `gmail_list_unread` - List unread messages in inbox
- `gmail_get_message` - Get full message content by ID
- `gmail_send_message` - Send email (to, subject, body)
- `gmail_mark_read` - Mark message as read

### Alternatives Considered

**Option A: Direct Gmail API via Python Script**
- Pros: Full control, well-documented API
- Cons: Violates MCP-First principle, requires maintaining separate code
- Why Rejected: Constitution Principle II requires MCP

**Option B: IMAP/SMTP Integration**
- Pros: Standard protocol, works with any email provider
- Cons: No MCP wrapper available, would need custom build, less feature-rich
- Why Rejected: Gmail API via MCP provides richer functionality

**Option C: Playwright Browser Automation**
- Pros: No API credentials needed, mimics user
- Cons: Fragile, breaks on UI changes, slow, violates MCP-First
- Why Rejected: API-based approach is more reliable

### Tradeoffs

**Accepted**:
- OAuth2 setup requires initial user effort (one-time)
- Gmail API rate limits (250 quota units/second for sending)
- 5-minute polling latency (not instant push)

**Mitigations**:
- Quickstart guide documents OAuth setup step-by-step
- Rate limits far exceed expected volume (10-50 emails/day)
- 5-minute interval balances responsiveness with quota usage

### Recommendation
**Status**: ✅ **APPROVED** - Gmail MCP server is the correct approach.

---

## R2: LinkedIn MCP Server Integration

### Decision
Build a lightweight custom MCP server wrapping the LinkedIn "Share on LinkedIn"
REST API (`POST /rest/posts`) for text post publishing.

### Context
Silver Tier requires LinkedIn text posting with approval. No official LinkedIn MCP
server exists. The LinkedIn API has strict access controls but the "Share on
LinkedIn" product is self-serve and supports text posting.

### Rationale

**Why Custom MCP Server?**
1. No official or mature community LinkedIn MCP server available
2. LinkedIn "Share on LinkedIn" API product is self-serve (no partner approval needed)
3. Custom FastMCP wrapper is lightweight (~100 lines)
4. Full control over tool interface and error handling

**Required MCP Tools**:
- `linkedin_create_post` - Publish text post (content, visibility)
- `linkedin_get_profile` - Get authenticated user's profile (for URN)

**LinkedIn API Requirements**:
- Developer App registered at `developer.linkedin.com`
- "Share on LinkedIn" product added to app (self-serve)
- OAuth 2.0 3-legged flow for user authorization
- Access token stored in `.env` (refresh before expiry)
- Text posts only (images/videos require Marketing API - OOS)

### Alternatives Considered

**Option A: Playwright Browser Automation**
- Pros: No API key needed, posts as user
- Cons: Fragile, CAPTCHAs, rate limiting, violates MCP-First
- Why Rejected: Unreliable for production use

**Option B: Third-Party Service (Buffer, Hootsuite API)**
- Pros: Rich features, scheduling built-in
- Cons: External dependency, cost, violates local-only security
- Why Rejected: Adds external service dependency

**Option C: Skip LinkedIn in Silver Tier**
- Pros: Simpler scope, fewer integrations to maintain
- Cons: LinkedIn is key B2B channel per Company Handbook
- Why Rejected: High business value, manageable complexity

### Tradeoffs

**Accepted**:
- Text-only posts in Silver Tier (images/videos require Marketing API partner approval)
- Token refresh required periodically (LinkedIn tokens expire in 60 days)
- Limited to posting only (no engagement automation - OOS-002)

**Mitigations**:
- Text posts sufficient for thought leadership content
- Token refresh can be manual in Silver Tier (automate in Gold)
- Engagement is lower priority than content publishing

### Recommendation
**Status**: ✅ **APPROVED** - Custom FastMCP LinkedIn server with Share API.

---

## R3: Approval Workflow Architecture

### Decision
Implement approval workflow as a **file-based state machine** using folder location
and filename prefixes, with the `approval_processor` skill as the single gatekeeper.

### Context
Constitution Principle I (Human-in-the-Loop, NON-NEGOTIABLE) requires all external
actions be explicitly approved. Need a simple, auditable approval mechanism that
integrates with the existing vault workflow.

### Rationale

**Why File-Based State Machine?**
1. **Extends Bronze pattern**: Same folder-as-state approach (Needs_Action → Plans → Done)
2. **No database needed**: Consistent with R2 from Bronze (file-based workflow)
3. **Visible to user**: User can see approval queue in file explorer/Obsidian
4. **Auditable**: Every state change logged to actions.log
5. **Simple implementation**: File move + prefix change

**State Encoding**:
```
Plans/[draft].md                    → Draft in progress
Pending_Approval/[AWAITING]_[draft].md → Submitted for review
Pending_Approval/[APPROVED]_[draft].md → Approved, pending execution
Plans/[REJECTED]_[draft].md         → Rejected, returned
Done/[SENT]_[draft].md              → Email sent successfully
Done/[POSTED]_[draft].md            → LinkedIn post published
Needs_Action/errors/ERROR_[draft].md → Failed, needs human review
```

**Approval Processor Skill Responsibilities**:
- Submit: Move draft from Plans/ to Pending_Approval/ with [AWAITING] prefix
- Approve: Change prefix to [APPROVED], invoke execution skill
- Reject: Move back to Plans/ with [REJECTED] prefix, append reason
- Batch: Process multiple items in single invocation
- Timeout: Flag items older than 24 hours in Dashboard

**Key Architectural Decision**: Approval logic lives in Agent Skills layer,
NOT in MCP servers. MCP servers remain stateless execution endpoints.

### Alternatives Considered

**Option A: Database-Backed Approval Queue**
- Pros: ACID transactions, query optimization, status history
- Cons: Adds database dependency, breaks file-based pattern
- Why Rejected: Overkill, breaks architectural consistency

**Option B: MCP-Level Gating (MCP server rejects unapproved calls)**
- Pros: Technical enforcement at execution layer
- Cons: MCP servers should be stateless, adds coupling
- Why Rejected: Violates separation of concerns

**Option C: Interactive Terminal Approval (prompt user inline)**
- Pros: Real-time approval, no separate folder
- Cons: Requires active terminal session, no async review
- Why Rejected: User may not be at terminal when approval needed

### Tradeoffs

**Accepted**:
- File moves are not atomic (small window for inconsistency)
- User must review Pending_Approval/ folder or Dashboard
- No push notification (polling-based awareness)

**Mitigations**:
- Logging provides audit trail even if file state inconsistent
- Dashboard shows approval queue prominently
- Daily briefing highlights overdue approvals

### Recommendation
**Status**: ✅ **APPROVED** - File-based approval with skill gatekeeper.

---

## R4: Scheduled Operations Architecture

### Decision
Use **OS-native task schedulers** (Windows Task Scheduler / cron) to invoke
Claude Code with specific prompts at scheduled times.

### Context
Silver Tier requires daily briefings (8:00 AM) and weekly summaries (Monday 9:00 AM).
Claude Code has no built-in scheduler.

### Rationale

**Why OS-Native Schedulers?**
1. **No custom code needed**: Leverage existing OS capability
2. **Reliable**: Task Scheduler/cron are battle-tested
3. **Configurable**: Time, frequency, retry easily adjustable
4. **Platform-appropriate**: PowerShell Task Scheduler on Windows (user's platform)

**Implementation**:
```powershell
# Daily briefing
$action = New-ScheduledTaskAction -Execute "claude" `
  -Argument "Generate the daily morning briefing" `
  -WorkingDirectory "C:\Users\User\Desktop\hackathon_zero"
$trigger = New-ScheduledTaskTrigger -Daily -At 8:00AM
Register-ScheduledTask -Action $action -Trigger $trigger `
  -TaskName "AI_Employee_DailyBriefing"

# Weekly summary
$action = New-ScheduledTaskAction -Execute "claude" `
  -Argument "Generate the weekly activity summary" `
  -WorkingDirectory "C:\Users\User\Desktop\hackathon_zero"
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At 9:00AM
Register-ScheduledTask -Action $action -Trigger $trigger `
  -TaskName "AI_Employee_WeeklySummary"
```

**Configuration File**: `.claude/schedule_config.txt`
```
daily_briefing_time=08:00
weekly_summary_time=09:00
weekly_summary_day=Monday
timezone=US/Eastern
```

### Alternatives Considered

**Option A: Built-in Scheduler (Custom Script Loop)**
- Pros: Self-contained, no OS dependency
- Cons: Requires background process, custom implementation
- Why Rejected: Reinventing the wheel; OS schedulers are better

**Option B: No Scheduling (Manual Only)**
- Pros: Simplest, no setup
- Cons: User forgets to run briefings, less value
- Why Rejected: Scheduled briefings are key Silver Tier feature

### Tradeoffs

**Accepted**:
- OS-specific setup (PowerShell on Windows, cron on Linux/Mac)
- Claude Code must be available as CLI command
- Scheduled tasks run even when user is away

**Mitigations**:
- Quickstart guide documents platform-specific setup
- Briefings write to Plans/ (user reviews when available)
- Manual trigger always available as fallback

### Recommendation
**Status**: ✅ **APPROVED** - OS-native schedulers for Silver Tier operations.

---

## R5: Multi-Watcher Architecture

### Decision
Extend Bronze filesystem watcher to support concurrent watchers for filesystem
and Gmail inbox, each with independent state tracking.

### Context
Silver Tier requires at least 2 concurrent watchers: filesystem (Bronze, enhanced)
and Gmail inbox (new). Must operate independently per Constitution Principle V.

### Rationale

**Why Independent Watchers?**
1. **Fault isolation**: Gmail watcher failure does not affect filesystem watcher
2. **Separate domains**: No overlap between filesystem events and email events
3. **Independent state**: Each watcher tracks its own processed items
4. **Configurable intervals**: Filesystem at 30s, Gmail at 5 min

**Watcher State File Enhancement**:
```text
# .claude/watcher_state.txt
[FILESYSTEM]
task_improve_onboarding.md|2026-02-14 09:00:00|detected
email_client_pricing.md|2026-02-14 09:30:00|detected

[GMAIL]
msg_abc123|2026-02-14 10:00:00|processed
msg_def456|2026-02-14 10:05:00|processed
```

**Enhanced Filesystem Watcher**:
- New file type: `linkedin_*.md` → linkedin_poster skill
- Bronze file types preserved: `email_*.md`, `task_*.md`

**Gmail Watcher**:
- Runs as separate script or integrated into enhanced watcher
- Uses Gmail MCP server to poll inbox
- Creates `email_[subject-slug].md` files in Needs_Action/
- Respects filter list (`.claude/gmail_filters.txt`)

### Recommendation
**Status**: ✅ **APPROVED** - Independent watchers with sectioned state file.

---

## R6: Enhanced Audit Logging for External Actions

### Decision
Extend Bronze Tier log format to include external action IDs (message ID, post URL)
per Constitution Principle IV.

### Context
Silver Tier performs external actions (send email, post to LinkedIn) that produce
external identifiers. These must be logged for audit trail.

### Rationale

**Extended Log Format**:
```
YYYY-MM-DD HH:MM:SS | ACTION | TARGET | STATUS [| EXTERNAL_ID]
```

**Examples**:
```
2026-02-14 10:00:00 | SUBMIT | reply_client.md | AWAITING_APPROVAL
2026-02-14 10:05:00 | APPROVE | reply_client.md | APPROVED
2026-02-14 10:06:00 | SEND | reply_client.md | SUCCESS | msg_id:abc123
2026-02-14 11:00:00 | POST | linkedin_ai_trends.md | SUCCESS | url:linkedin.com/posts/xyz
2026-02-14 12:00:00 | SEND | reply_vendor.md | FAIL | error:invalid_recipient
2026-02-14 12:01:00 | RETRY | reply_vendor.md | FAIL | error:invalid_recipient
2026-02-14 12:01:00 | ESCALATE | reply_vendor.md | NEEDS_HUMAN_REVIEW
```

**Backward Compatibility**: Extended format is backward-compatible with Bronze.
The optional 5th field (EXTERNAL_ID) is only present for external actions.

### Recommendation
**Status**: ✅ **APPROVED** - Extended log format with optional external IDs.

---

## Summary of Decisions

| Research Area | Decision | Status | Risk Level |
| ------------- | -------- | ------ | ---------- |
| R1: Gmail MCP | Gmail MCP server with OAuth2 | ✅ APPROVED | MEDIUM |
| R2: LinkedIn MCP | Custom FastMCP with Share API | ✅ APPROVED | MEDIUM |
| R3: Approval Workflow | File-based state machine with skill gatekeeper | ✅ APPROVED | LOW |
| R4: Scheduled Ops | OS-native task schedulers | ✅ APPROVED | LOW |
| R5: Multi-Watcher | Independent watchers with sectioned state | ✅ APPROVED | LOW |
| R6: Enhanced Logging | Extended format with external IDs | ✅ APPROVED | LOW |

**Overall Risk Assessment**: **LOW-MEDIUM** - Gmail and LinkedIn integrations carry
moderate risk due to external API dependencies and OAuth setup complexity.
All other decisions are low risk, extending proven Bronze patterns.

---

**Document Version**: 1.0
**Last Updated**: 2026-02-14
