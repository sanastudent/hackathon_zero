# Feature Specification: Silver Tier AI Employee

**Feature Branch**: `002-silver-tier`
**Created**: 2026-02-14
**Status**: Draft
**Input**: User description: "--tier silver"
**Prerequisite**: Bronze Tier complete and stable

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Approval Workflow for External Actions (Priority: P1)

As a business owner, I need an approval workflow that gates all external actions (sending emails, posting to LinkedIn) so that nothing leaves my system without my explicit consent, preserving the human-in-the-loop guarantee while enabling external integrations.

**Why this priority**: Without approval workflows, adding external integrations would be unsafe. This is the foundational safety layer that enables every other Silver Tier capability. It must be built and validated first before any external action is permitted.

**Independent Test**: Can be fully tested by creating a draft in `Plans/`, moving it to `Pending_Approval/`, and verifying the approval queue in Dashboard shows the item, allows approve/reject, logs the decision, and routes the item correctly (to execution on approve, back to Plans/ on reject).

**Acceptance Scenarios**:

1. **Given** a completed email draft in `Plans/`, **When** the user invokes the approval_processor skill with "submit for approval", **Then** the draft moves to `Pending_Approval/` with an `[AWAITING]` prefix, appears in the Dashboard approval queue, and a timestamp is recorded
2. **Given** an item in `Pending_Approval/` with `[AWAITING]` status, **When** the user approves it via the approval_processor skill, **Then** the item is marked `[APPROVED]`, routed to the appropriate execution skill (email_sender or linkedin_poster), and the approval decision is logged with user identity and timestamp
3. **Given** an item in `Pending_Approval/` with `[AWAITING]` status, **When** the user rejects it, **Then** the item is moved back to `Plans/` with `[REJECTED]` prefix, rejection reason is appended, and the decision is logged
4. **Given** an item has been in `Pending_Approval/` longer than 24 hours, **When** the dashboard is updated, **Then** a timeout alert is displayed with the item name, age, and recommended action

---

### User Story 2 - Send Approved Emails via Gmail (Priority: P1)

As a business owner, I need the system to send approved email drafts through my Gmail account so that I can execute on email responses without manually copying, pasting, and sending each one.

**Why this priority**: Email is the primary client communication channel (per Company Handbook). Automating the send step after human approval directly reduces response time and eliminates copy-paste errors, delivering immediate operational value.

**Independent Test**: Can be fully tested by creating an email draft, approving it through the approval workflow, and verifying the email is sent via Gmail with correct recipient, subject, body, and that the sent status is logged and the draft moves to `Done/`.

**Acceptance Scenarios**:

1. **Given** an approved email draft with valid TO, SUBJECT, and BODY fields, **When** the email_sender skill executes, **Then** the email is sent via Gmail, a confirmation with message ID is logged, and the draft is moved to `Done/` with `[SENT]` prefix and send timestamp
2. **Given** an approved email draft with invalid recipient address, **When** the email_sender skill executes, **Then** the send fails gracefully, the error is logged, the draft moves to `Needs_Action/errors/` with error details, and the user is notified
3. **Given** an approved email draft, **When** the Gmail connection is unavailable, **Then** the system retries once after 60 seconds, and if still unavailable, moves the draft back to `Pending_Approval/` with `[RETRY_FAILED]` status and alerts the user
4. **Given** a sent email, **When** the dashboard is updated, **Then** the sent email appears in activity log with recipient, subject, and timestamp

---

### User Story 3 - LinkedIn Content Posting with Approval (Priority: P2)

As a business owner, I need the system to create and post professional content to my LinkedIn profile after approval so that I can maintain an active online presence and attract potential clients without spending hours on social media.

**Why this priority**: LinkedIn is a key B2B lead generation channel. Consistent posting builds authority and generates inbound leads, but is often deprioritized due to time constraints. This automates content creation and posting while maintaining quality through approval.

**Independent Test**: Can be fully tested by requesting a LinkedIn post on a topic, verifying a draft is created, submitting it through approval, and confirming the post is published to LinkedIn with the correct content, that the post URL is logged, and the draft moves to `Done/`.

**Acceptance Scenarios**:

1. **Given** a content request file in `Needs_Action/` with topic and key points, **When** the linkedin_poster skill drafts content, **Then** a post draft is created in `Plans/` with professional tone, relevant hashtags (3-5), a call-to-action, and character count (under 3000)
2. **Given** an approved LinkedIn post draft, **When** the linkedin_poster skill executes the post, **Then** the content is published to the user's LinkedIn profile, the post URL is captured and logged, and the draft moves to `Done/` with `[POSTED]` prefix
3. **Given** an approved LinkedIn post, **When** the LinkedIn connection is unavailable, **Then** the system retries once, and if still unavailable, moves the draft back to `Pending_Approval/` with `[RETRY_FAILED]` status
4. **Given** a LinkedIn post file in `Needs_Action/` without clear topic, **When** the linkedin_poster skill processes it, **Then** the skill flags the file for clarification and moves it to `Needs_Action/errors/` with specific questions about desired topic, audience, and goal

---

### User Story 4 - Gmail Inbox Monitoring (Priority: P2)

As a business owner, I need the system to monitor my Gmail inbox for new emails and automatically create task files in `Needs_Action/` so that incoming client emails are immediately queued for processing without manual file creation.

**Why this priority**: Eliminates the manual step of copying emails into the vault. This bridges the gap between email arrival and AI-assisted response, reducing response latency and ensuring no email is missed.

**Independent Test**: Can be fully tested by sending a test email to the monitored Gmail account, and verifying that within the polling interval a corresponding `email_*.md` file appears in `Needs_Action/` with correct FROM, SUBJECT, DATE, and body content.

**Acceptance Scenarios**:

1. **Given** the Gmail watcher is running, **When** a new unread email arrives in the inbox, **Then** within 5 minutes the watcher creates an `email_[subject-slug].md` file in `Needs_Action/` with FROM, SUBJECT, DATE, BODY fields populated, and marks the email as read
2. **Given** the Gmail watcher detects a new email, **When** the email has attachments, **Then** the watcher notes attachment names and types in the task file but does not download attachments (Silver Tier limitation)
3. **Given** the Gmail watcher is running, **When** an email from a known spam/newsletter sender arrives, **Then** the watcher skips it based on a configurable filter list stored in `.claude/gmail_filters.txt`
4. **Given** the Gmail watcher encounters an authentication error, **When** the connection fails, **Then** the error is logged, the watcher pauses polling, and an alert appears on the Dashboard

---

### User Story 5 - Daily Morning Briefing (Priority: P3)

As a business owner, I need an automated daily briefing generated each morning that summarizes yesterday's completed work, today's pending tasks, upcoming deadlines, and unapproved items so that I can start each day with clear priorities.

**Why this priority**: Reduces daily overhead of manually reviewing status across folders. Provides a single summary that helps prioritize the day's work. Lower priority because the Dashboard already provides real-time status - the briefing is a convenience enhancement.

**Independent Test**: Can be fully tested by triggering the briefing generation manually (or via scheduled task), and verifying it creates a briefing file with yesterday's summary, today's pending items, approval queue status, and upcoming deadlines.

**Acceptance Scenarios**:

1. **Given** completed tasks from yesterday in `Done/` and pending tasks in `Needs_Action/` and `Plans/`, **When** the daily briefing runs at the scheduled time (default: 8:00 AM), **Then** a `briefing_[YYYYMMDD].md` file is created in `Plans/` with sections: Yesterday's Summary, Today's Priorities, Approval Queue, and Upcoming Deadlines
2. **Given** items in `Pending_Approval/` older than 24 hours, **When** the briefing generates, **Then** the Approval Queue section highlights overdue items with age and urgency level
3. **Given** no activity yesterday (empty Done/ for that date), **When** the briefing generates, **Then** the Yesterday's Summary shows "No completed tasks" and the briefing still includes pending and approval queue sections

---

### User Story 6 - Weekly Activity Summary (Priority: P3)

As a business owner, I need an automated weekly summary report that aggregates the week's accomplishments, metrics, and trends so that I can track productivity over time and identify patterns.

**Why this priority**: Supports strategic decision-making and productivity tracking over time. Lower priority because individual daily operations function without it - this is an analytical layer.

**Independent Test**: Can be fully tested by ensuring a week's worth of activity logs and completed tasks exist, triggering the weekly summary, and verifying it aggregates correct metrics, identifies trends, and produces a readable report.

**Acceptance Scenarios**:

1. **Given** a week of completed tasks and action logs, **When** the weekly summary runs (default: Monday 9:00 AM), **Then** a `weekly_summary_[YYYYMMDD].md` file is created in `Plans/` with sections: Week Overview, Tasks Completed, Emails Sent, LinkedIn Posts Published, Approval Metrics, and Trends
2. **Given** previous weekly summaries exist, **When** a new summary generates, **Then** the Trends section compares this week to last week with delta metrics (e.g., "+3 tasks completed vs last week")
3. **Given** the week had zero external actions (no emails sent, no LinkedIn posts), **When** the summary generates, **Then** the report notes "No external actions this week" and still summarizes internal task activity

---

### Edge Cases

- What happens when an approved email bounces after sending? The bounce notification arrives as a new email via Gmail watcher, creating a task file flagged as `[BOUNCE]` requiring human review.
- What happens when LinkedIn API rate limits are hit? The linkedin_poster skill pauses, logs the rate limit error with retry-after time, and moves the post back to `Pending_Approval/` with `[RATE_LIMITED]` status.
- What happens when multiple watchers detect the same event? Each watcher operates on separate domains (filesystem, Gmail, LinkedIn) with no overlap. Duplicate detection within a single watcher uses state tracking files.
- What happens when the approval queue grows beyond 20 items? The Dashboard displays a warning: "Approval queue backlog: [N] items. Consider batch processing." Items are sorted by age (oldest first).
- What happens when a scheduled briefing/summary fails? The failure is logged, and a retry is attempted at the next interval. If the retry also fails, the user is alerted via Dashboard.
- What happens when Gmail credentials expire or are revoked? All Gmail-dependent operations pause, errors are logged, and the Dashboard shows "Gmail: Disconnected - reconfiguration required."
- What happens when the user approves an item but the external service is down? The system retries once after 60 seconds. If still down, the item returns to `Pending_Approval/` with `[RETRY_FAILED]` status. The item is NOT auto-retried again - human must re-approve.
- What happens when an email draft was modified manually before approval? The approval_processor validates that required fields (TO, SUBJECT, BODY) still exist. If valid, it proceeds. If fields are missing, it flags the item for review.

## Requirements *(mandatory)*

### Functional Requirements

#### Approval Workflow
- **FR-001**: System MUST provide a `Pending_Approval/` folder in the vault that acts as a gate between plan creation and external execution
- **FR-002**: System MUST support three approval states: `[AWAITING]`, `[APPROVED]`, `[REJECTED]`
- **FR-003**: System MUST log every approval decision with timestamp, item name, decision, and user identity to `Logs/actions.log`
- **FR-004**: System MUST route approved items to the correct execution skill based on item type (email → email_sender, LinkedIn → linkedin_poster)
- **FR-005**: System MUST return rejected items to `Plans/` with rejection reason appended and `[REJECTED]` prefix
- **FR-006**: System MUST display timeout alerts on the Dashboard for items awaiting approval longer than 24 hours
- **FR-007**: System MUST support batch approval (approve/reject multiple items in a single invocation)

#### Email Sending (Gmail Integration)
- **FR-008**: System MUST send approved email drafts through the user's Gmail account via MCP server integration
- **FR-009**: System MUST validate email drafts have required fields (TO, SUBJECT, BODY) before sending
- **FR-010**: System MUST capture and log the sent message ID for audit trail
- **FR-011**: System MUST move successfully sent emails to `Done/` with `[SENT]` prefix and send timestamp
- **FR-012**: System MUST handle send failures by logging the error, moving the draft to `Needs_Action/errors/`, and notifying the user
- **FR-013**: System MUST retry failed sends exactly once after 60 seconds before escalating
- **FR-014**: System MUST NEVER send an email without explicit user approval through the approval workflow

#### LinkedIn Posting
- **FR-015**: System MUST create LinkedIn post drafts from content request files in `Needs_Action/`
- **FR-016**: System MUST include relevant hashtags (3-5), a call-to-action, and keep posts under 3000 characters
- **FR-017**: System MUST publish approved posts to the user's LinkedIn profile via MCP server integration
- **FR-018**: System MUST capture and log the published post URL for audit trail
- **FR-019**: System MUST move successfully posted content to `Done/` with `[POSTED]` prefix
- **FR-020**: System MUST handle posting failures with retry logic identical to email (one retry, then escalate)

#### Gmail Inbox Monitoring
- **FR-021**: System MUST monitor the user's Gmail inbox for new unread emails at a configurable polling interval (default: 5 minutes)
- **FR-022**: System MUST create `email_[subject-slug].md` files in `Needs_Action/` for each new email with FROM, SUBJECT, DATE, and BODY fields
- **FR-023**: System MUST mark processed emails as read in Gmail to prevent duplicate processing
- **FR-024**: System MUST support a configurable filter list (`.claude/gmail_filters.txt`) to skip emails from specified senders or matching patterns
- **FR-025**: System MUST note attachment names and types in the task file without downloading attachments
- **FR-026**: System MUST log all inbox polling activity and detections to `Logs/actions.log`

#### Enhanced Filesystem Watcher
- **FR-027**: System MUST continue monitoring `Needs_Action/` folder for new files (Bronze Tier capability preserved)
- **FR-028**: System MUST support running simultaneously with the Gmail watcher without conflicts
- **FR-029**: System MUST detect and categorize new file types including LinkedIn content requests (`linkedin_*.md`)

#### Scheduled Operations
- **FR-030**: System MUST generate a daily morning briefing at a configurable time (default: 8:00 AM local time)
- **FR-031**: System MUST generate a weekly activity summary at a configurable time (default: Monday 9:00 AM local time)
- **FR-032**: Daily briefings MUST include: yesterday's summary, today's priorities, approval queue status, and upcoming deadlines
- **FR-033**: Weekly summaries MUST include: week overview, tasks completed count, emails sent count, LinkedIn posts published count, approval metrics, and week-over-week trends
- **FR-034**: System MUST support both scheduled (via OS task scheduler/cron) and manual triggering of briefings and summaries

#### Dashboard Enhancements
- **FR-035**: Dashboard MUST display an "Approval Queue" section showing all items in `Pending_Approval/` with age and status
- **FR-036**: Dashboard MUST display "External Actions" section showing emails sent and LinkedIn posts published today
- **FR-037**: Dashboard MUST display connection status for each integrated service (Gmail, LinkedIn)
- **FR-038**: Dashboard MUST highlight overdue approval items (older than 24 hours) with visual urgency indicator

#### Security & Safety (Silver Tier)
- **FR-039**: System MUST require approval workflow for ALL external actions (no bypass)
- **FR-040**: System MUST store MCP server credentials securely in `.env` file, never in vault files or logs
- **FR-041**: System MUST sanitize all logged content to prevent credential or PII exposure
- **FR-042**: System MUST maintain a complete audit trail of all external actions with timestamp, action type, target, result, and message/post ID
- **FR-043**: System MUST support connection revocation - user can disable any integration at any time
- **FR-044**: System MUST operate each MCP integration independently - failure of one does not affect others

#### New Agent Skills
- **FR-045**: System MUST provide `email_sender` skill in `.claude/skills/` for sending approved email drafts via Gmail
- **FR-046**: System MUST provide `linkedin_poster` skill in `.claude/skills/` for creating and publishing LinkedIn posts
- **FR-047**: System MUST provide `approval_processor` skill in `.claude/skills/` for managing the approval queue
- **FR-048**: System MUST provide `weekly_summarizer` skill in `.claude/skills/` for generating weekly activity reports
- **FR-049**: All Bronze Tier skills (email_draft_responder, plan_generator, completion_verifier, dashboard_updater) MUST continue to function unchanged

### Key Entities

- **Approval Item**: A draft (email or LinkedIn post) submitted for human review. Contains original draft content, submission timestamp, approval status (`[AWAITING]`, `[APPROVED]`, `[REJECTED]`), and routing metadata (target skill and parameters). Lives in `Pending_Approval/` until decided.

- **Gmail Connection**: Authenticated link to user's Gmail account via MCP server. Supports reading inbox (new emails), sending emails (approved drafts), and marking emails as read. Requires OAuth credentials stored in `.env`.

- **LinkedIn Connection**: Authenticated link to user's LinkedIn profile via MCP server. Supports publishing text posts. Requires API credentials stored in `.env`.

- **Daily Briefing**: Morning summary document generated on schedule. Contains yesterday's accomplishments, today's pending queue, approval backlog status, and deadline reminders. Created as `briefing_[YYYYMMDD].md` in `Plans/`.

- **Weekly Summary**: Aggregated activity report generated weekly. Contains task completion counts, external action counts (emails sent, posts published), approval workflow metrics, and week-over-week trend comparisons. Created as `weekly_summary_[YYYYMMDD].md` in `Plans/`.

- **Gmail Filter List**: Configurable file (`.claude/gmail_filters.txt`) containing email addresses and patterns to exclude from inbox monitoring. One entry per line. Supports exact email matches and domain wildcards (e.g., `*@newsletter.example.com`).

- **Watcher State (Enhanced)**: Extended from Bronze to track state for multiple watchers. Each watcher maintains its own state section within `.claude/watcher_state.txt` with watcher ID, last poll timestamp, and processed item hashes.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: User can submit a draft for approval, approve it, and have it sent via Gmail or posted to LinkedIn within 2 minutes of approval, with zero manual copy-paste steps
- **SC-002**: Approval workflow correctly gates 100% of external actions - no email is sent and no LinkedIn post is published without explicit user approval
- **SC-003**: Gmail watcher detects and creates task files for new emails within 5 minutes of arrival, with 100% of email fields (FROM, SUBJECT, DATE, BODY) correctly populated
- **SC-004**: System supports at least 2 concurrent watchers (filesystem + Gmail) operating simultaneously without conflicts or duplicate processing
- **SC-005**: Daily briefings are generated within 1 minute of scheduled time and contain accurate counts matching actual folder contents and action logs
- **SC-006**: Weekly summaries accurately aggregate 7 days of activity with correct task counts, external action counts, and meaningful week-over-week trend data
- **SC-007**: Every external action (email send, LinkedIn post) is logged with full audit trail including timestamp, action type, target, result, and external ID (message ID or post URL)
- **SC-008**: User can complete the full Silver workflow (receive email via watcher → draft response → approve → send → verify → dashboard update) without errors
- **SC-009**: All 8 Agent Skills (4 Bronze + 4 Silver) can be invoked independently and produce expected output within 30 seconds
- **SC-010**: MCP integration failures are handled gracefully with exactly one retry, proper error logging, and user notification - zero silent failures
- **SC-011**: Approval queue items older than 24 hours trigger visible alerts on the Dashboard with item name and age
- **SC-012**: All Bronze Tier functionality continues to work unchanged after Silver Tier upgrade - zero regressions
- **SC-013**: User can disable any external integration at any time and the system continues operating with remaining integrations
- **SC-014**: Filter list correctly excludes matching emails from inbox processing with 100% accuracy - zero spam/newsletter emails create task files

## Assumptions *(reasonable defaults)*

- **Assumption-001**: User has a Gmail account and is willing to configure MCP server access with OAuth credentials
- **Assumption-002**: User has a LinkedIn account and is willing to configure API access for posting
- **Assumption-003**: MCP servers for Gmail and LinkedIn are available and compatible with Claude Code (e.g., community or official MCP servers)
- **Assumption-004**: The user's system supports scheduled task execution (Windows Task Scheduler or cron) for daily briefings and weekly summaries
- **Assumption-005**: Approval timeout threshold is 24 hours (configurable in future tiers)
- **Assumption-006**: Gmail polling interval defaults to 5 minutes to balance responsiveness with API rate limits
- **Assumption-007**: LinkedIn posting is limited to text posts (no images, videos, or document attachments in Silver Tier)
- **Assumption-008**: The user is the sole approver - no delegation or multi-user approval in Silver Tier
- **Assumption-009**: Gmail filter list starts empty and is populated by the user as needed
- **Assumption-010**: Calendar MCP integration (mentioned in roadmap) is deferred to a later Silver sub-phase or Gold Tier based on user need
- **Assumption-011**: All Bronze Tier assumptions remain valid (English language, single user, markdown familiarity)
- **Assumption-012**: Daily briefing time of 8:00 AM and weekly summary time of Monday 9:00 AM are configurable via `.claude/schedule_config.txt`

## Out of Scope (Silver Tier)

- **OOS-001**: Calendar integration and meeting scheduling (deferred; can be added as a follow-up)
- **OOS-002**: LinkedIn engagement automation (likes, comments, connection requests) - posting only
- **OOS-003**: Attachment downloading or processing from Gmail
- **OOS-004**: Multi-user approval workflows or delegated approvals
- **OOS-005**: LinkedIn image/video/document posts - text only
- **OOS-006**: WhatsApp, Facebook, Twitter, or other social media platforms
- **OOS-007**: Financial transactions, invoicing, or Odoo integration
- **OOS-008**: Real-time push notifications (watchers use polling intervals)
- **OOS-009**: Email thread tracking or conversation history (each email treated independently)
- **OOS-010**: Automatic retry beyond one attempt for failed external actions
