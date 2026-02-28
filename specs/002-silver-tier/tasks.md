# Tasks: Silver Tier AI Employee

**Input**: Design documents from `/specs/002-silver-tier/`
**Prerequisites**: plan.md (required), spec.md (required), research.md, data-model.md, contracts/
**Tests**: Manual acceptance testing per user story (no automated tests requested)
**Organization**: Tasks grouped by user story for independent implementation and testing

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Vault folder structure, configuration files, and environment setup for Silver Tier

- [x] T001 Create `Pending_Approval/` folder with `.gitkeep` at vault root
- [x] T002 Create `Needs_Action/errors/` folder with `.gitkeep` for error quarantine
- [x] T003 [P] Create `.env.example` at vault root with placeholder keys for GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REFRESH_TOKEN, LINKEDIN_CLIENT_ID, LINKEDIN_CLIENT_SECRET, LINKEDIN_ACCESS_TOKEN (no real credentials)
- [x] T004 [P] Add `.env` to `.gitignore` to prevent credential exposure
- [x] T005 [P] Create `.claude/mcp_config.json` with Gmail and LinkedIn MCP server entries per `specs/002-silver-tier/contracts/gmail-mcp-tools.md` and `specs/002-silver-tier/contracts/linkedin-mcp-tools.md`
- [x] T006 [P] Create `.claude/gmail_filters.txt` with comment header and empty filter list per `specs/002-silver-tier/data-model.md` (New Entity 2)
- [x] T007 [P] Create `.claude/schedule_config.txt` with defaults: daily_briefing_time=08:00, weekly_summary_time=09:00, weekly_summary_day=Monday, timezone=US/Eastern, gmail_poll_interval_minutes=5

**Checkpoint**: Folder structure and configuration files ready. No skill or workflow logic yet.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Approval workflow skill and enhanced logging — MUST complete before ANY user story can proceed

**CRITICAL**: No external action user stories (US1–US6) can begin until the approval workflow is operational

- [x] T008 Create `approval_processor.md` skill in `.claude/skills/approval_processor.md` implementing the full approval state machine (submit, approve, reject, batch, timeout check) per `specs/002-silver-tier/contracts/approval-processor-api.md`
- [x] T009 Update `.claude/watcher_state.txt` to sectioned format with `[FILESYSTEM]` and `[GMAIL]` sections per `specs/002-silver-tier/data-model.md` (Enhanced Entity: Watcher State)
- [x] T010 [P] Extend `Logs/actions.log` documentation with Silver Tier action types (SUBMIT, APPROVE, REJECT, SEND, POST, RETRY, ESCALATE, FILTER, POLL, BRIEFING, TIMEOUT) and optional 5th column EXTERNAL_ID per `specs/002-silver-tier/data-model.md` (Enhanced Entity: Action Log Entry)
- [x] T011 Enhance `dashboard_updater.md` skill in `.claude/skills/dashboard_updater.md` to add Approval Queue section, External Actions Today section, Service Status section (Gmail/LinkedIn/watchers), and Silver Tier Requirements checklist per `specs/002-silver-tier/data-model.md` (Enhanced Entity: Dashboard)

**Checkpoint**: Approval workflow operational. Drafts can move Plans/ → Pending_Approval/ → Done/ or back to Plans/. All transitions logged. Dashboard shows approval queue.

---

## Phase 3: User Story 1 — Approval Workflow for External Actions (Priority: P1)

**Goal**: Gate all external actions through explicit human approval before execution, with submit/approve/reject/batch/timeout support

**Independent Test**: Create a draft in `Plans/`, move it to `Pending_Approval/`, verify the approval queue in Dashboard shows the item, allows approve/reject, logs the decision, and routes the item correctly

### Implementation for User Story 1

- [x] T012 [US1] Create a test email draft file in `Plans/` (e.g., `Plans/test_reply_client.md`) with TO, SUBJECT, BODY fields and use approval_processor skill to submit it — verify file moves to `Pending_Approval/[AWAITING]_test_reply_client.md` with metadata section added
- [x] T013 [US1] Verify approval_processor approve operation: approve the test item in `Pending_Approval/` — verify prefix changes to `[APPROVED]_`, decision logged to `Logs/actions.log` with APPROVE action, timestamp, and user identity
- [x] T014 [US1] Verify approval_processor reject operation: create another test draft, submit, then reject with reason — verify file returns to `Plans/[REJECTED]_*.md` with rejection reason appended, REJECT logged to `Logs/actions.log`
- [x] T015 [US1] Verify batch approval: submit 3 test drafts, run batch approve — verify all 3 change to `[APPROVED]_` prefix with individual log entries per `specs/002-silver-tier/contracts/approval-processor-api.md` (Operation 4)
- [x] T016 [US1] Verify timeout detection: create a draft with a submission timestamp >24 hours ago in `Pending_Approval/`, run dashboard update — verify Dashboard shows timeout alert with item name and age per spec FR-006
- [x] T017 [US1] Run `dashboard_updater` skill and verify `Dashboard.md` shows Approval Queue section with correct item count, ages, and statuses

**Checkpoint**: Approval workflow fully operational. All state transitions (submit/approve/reject/batch/timeout) work and are logged. SC-002 verified.

---

## Phase 4: User Story 2 — Send Approved Emails via Gmail (Priority: P1)

**Goal**: Send approved email drafts through Gmail MCP server with retry logic and audit logging

**Independent Test**: Create an email draft, approve it through approval workflow, verify email is sent via Gmail with correct recipient/subject/body, sent status logged, draft moves to `Done/`

### Implementation for User Story 2

- [x] T018 [US2] Create `email_sender.md` skill in `.claude/skills/email_sender.md` per `specs/002-silver-tier/contracts/skill-interfaces.md` (Skill 1: email_sender) — must validate TO/SUBJECT/BODY fields, call `gmail_send_message` MCP tool, handle success (move to `Done/[SENT]_*`), and handle failure (retry once after 60s, then escalate to `Needs_Action/errors/`)
- [x] T019 [US2] Wire approval_processor to invoke email_sender when an email-type item is approved — verify approval of email draft triggers email_sender execution per `specs/002-silver-tier/contracts/approval-processor-api.md` (Operation 2 routing)
- [x] T020 [US2] Verify success path: create email draft with valid TO/SUBJECT/BODY, submit, approve — verify `gmail_send_message` called, message ID logged to `Logs/actions.log` as `SEND | [file] | SUCCESS | msg_id:[id]`, file moved to `Done/[SENT]_*.md` with send timestamp
- [x] T021 [US2] Verify failure path with invalid recipient: create email draft with invalid TO address, submit, approve — verify send fails gracefully, error logged, draft moved to `Needs_Action/errors/ERROR_*.md` with error details per spec acceptance scenario 2
- [x] T022 [US2] Verify retry logic: simulate Gmail connection unavailable — verify system retries once after 60 seconds, if still unavailable moves draft back to `Pending_Approval/` with `[RETRY_FAILED]` status and alerts user per spec acceptance scenario 3
- [x] T023 [US2] Verify sent email appears in Dashboard activity log with recipient, subject, and timestamp via updated `dashboard_updater` skill per spec acceptance scenario 4

**Checkpoint**: Email sending fully operational via Gmail MCP. SC-001 (send within 2 min of approval), SC-007 (full audit trail), SC-010 (retry + logging) verified.

---

## Phase 5: User Story 3 — LinkedIn Content Posting with Approval (Priority: P2)

**Goal**: Create and post professional LinkedIn content after human approval via LinkedIn MCP server

**Independent Test**: Request a LinkedIn post on a topic, verify draft created, submit through approval, confirm post published to LinkedIn with correct content, post URL logged, draft moves to `Done/`

### Implementation for User Story 3

- [x] T024 [US3] Create `linkedin_poster.md` skill in `.claude/skills/linkedin_poster.md` per `specs/002-silver-tier/contracts/skill-interfaces.md` (Skill 2: linkedin_poster) — Mode 1 (Draft): read content request from `Needs_Action/linkedin_*.md`, generate professional post with 3-5 hashtags, CTA, ≤3000 chars, save to `Plans/`. Mode 2 (Publish): call `linkedin_create_post` MCP tool for approved posts, handle success/failure/retry
- [x] T025 [US3] Wire approval_processor to invoke linkedin_poster publish mode when a linkedin-type item is approved — verify approval of linkedin draft triggers linkedin_poster execution
- [x] T026 [US3] Verify draft mode: create a `Needs_Action/linkedin_ai_trends.md` content request with topic and key points — verify linkedin_poster creates draft in `Plans/` with professional tone, 3-5 hashtags, CTA, and character count under 3000 per spec acceptance scenario 1
- [x] T027 [US3] Verify publish success path: submit linkedin draft, approve — verify `linkedin_create_post` called, post URL captured and logged to `Logs/actions.log` as `POST | [file] | SUCCESS | url:[post_url]`, file moved to `Done/[POSTED]_*.md` per spec acceptance scenario 2
- [x] T028 [US3] Verify publish failure/retry: simulate LinkedIn connection unavailable — verify retry once, then move back to `Pending_Approval/` with `[RETRY_FAILED]` status per spec acceptance scenario 3
- [x] T029 [US3] Verify unclear content request handling: create `Needs_Action/linkedin_unclear.md` without clear topic — verify linkedin_poster flags file and moves to `Needs_Action/errors/` with specific questions per spec acceptance scenario 4
- [x] T030 [US3] Enhance watcher scripts (`.claude/watcher.sh` and `.claude/watcher.ps1`) to detect `linkedin_*.md` files in `Needs_Action/` and route to linkedin_poster skill per spec FR-029
- [x] T031 [US3] Add LinkedIn connection status to Dashboard via `dashboard_updater` skill per spec FR-037

**Checkpoint**: LinkedIn content posting fully operational. Draft creation and MCP publishing work. SC-001 (post within 2 min of approval) verified.

---

## Phase 6: User Story 4 — Gmail Inbox Monitoring (Priority: P2)

**Goal**: Monitor Gmail inbox for new emails and automatically create task files in `Needs_Action/`

**Independent Test**: Send a test email to the monitored Gmail account, verify that within the polling interval a corresponding `email_*.md` file appears in `Needs_Action/` with correct FROM, SUBJECT, DATE, and body content

### Implementation for User Story 4

- [x] T032 [US4] Create Gmail watcher logic in `.claude/watcher.sh` (Bash) that polls Gmail inbox using `gmail_list_unread` MCP tool at the interval from `.claude/schedule_config.txt` (default 5 min), creates `email_[subject-slug].md` files in `Needs_Action/` with FROM/SUBJECT/DATE/BODY fields, and marks emails as read via `gmail_mark_read` per spec FR-021 through FR-023
- [x] T033 [US4] Create Gmail watcher logic in `.claude/watcher.ps1` (PowerShell) with identical behavior to the Bash version for Windows compatibility
- [x] T034 [US4] Implement Gmail filter matching: read `.claude/gmail_filters.txt`, skip emails matching exact addresses or domain wildcards (`*@domain.com`), log skipped emails as `FILTER | [email] | SKIPPED` per spec FR-024 and data-model New Entity 2
- [x] T035 [US4] Implement attachment notation: when email has attachments, note attachment names and types in the task file without downloading per spec FR-025
- [x] T036 [US4] Update `[GMAIL]` section of `.claude/watcher_state.txt` with processed message IDs to prevent duplicate processing per data-model Enhanced Entity: Watcher State
- [x] T037 [US4] Implement Gmail authentication error handling: on auth failure, log error, pause Gmail polling, show alert on Dashboard per spec acceptance scenario 4
- [x] T038 [US4] Verify multi-watcher concurrency: run filesystem watcher and Gmail watcher simultaneously — verify both operate independently without conflicts, each maintains separate state section per spec FR-028 and research.md R5
- [x] T039 [US4] Log all Gmail polling activity to `Logs/actions.log` as `POLL | Gmail | [status]` with detection entries per spec FR-026

**Checkpoint**: Gmail inbox monitoring operational. New emails create task files within 5 min. SC-003 (detection + field accuracy), SC-004 (concurrent watchers), SC-014 (filter accuracy) verified.

---

## Phase 7: User Story 5 — Daily Morning Briefing (Priority: P3)

**Goal**: Generate automated daily briefing summarizing yesterday's work, today's pending tasks, approval queue, and upcoming deadlines

**Independent Test**: Trigger briefing generation manually, verify it creates a briefing file with yesterday's summary, today's pending items, approval queue status, and upcoming deadlines

### Implementation for User Story 5

- [x] T040 [US5] Create `weekly_summarizer.md` skill in `.claude/skills/weekly_summarizer.md` with Mode 1 (Daily Briefing) per `specs/002-silver-tier/contracts/skill-interfaces.md` (Skill 4: weekly_summarizer) — reads from Done/, Plans/, Needs_Action/, Pending_Approval/, Logs/actions.log to generate `Plans/briefing_[YYYYMMDD].md` per data-model New Entity 3
- [x] T041 [US5] Implement daily briefing sections: Yesterday's Summary (task count from Done/), Today's Priorities (pending in Needs_Action/ and Plans/), Approval Queue (items with age, overdue flag if >24h), External Actions Yesterday (SEND/POST from logs), Upcoming Deadlines per spec FR-032
- [x] T042 [US5] Handle empty states: if no activity yesterday, show "No completed tasks" and still include pending/approval queue sections per spec acceptance scenario 3
- [x] T043 [US5] Verify overdue approval highlighting: when items in Pending_Approval/ are >24h old, briefing Approval Queue section MUST highlight them with age and urgency level per spec acceptance scenario 2
- [x] T044 [US5] Create Windows Task Scheduler setup script for daily briefing at configurable time (default 8:00 AM from `.claude/schedule_config.txt`) per research.md R4 — save as `.claude/setup_schedules.ps1`
- [x] T045 [US5] Log briefing generation to `Logs/actions.log` as `BRIEFING | briefing_[date].md | GENERATED`

**Checkpoint**: Daily briefings generate on schedule with accurate counts. SC-005 (within 1 min, accurate counts) verified.

---

## Phase 8: User Story 6 — Weekly Activity Summary (Priority: P3)

**Goal**: Generate weekly summary aggregating accomplishments, metrics, and week-over-week trends

**Independent Test**: Ensure a week's worth of activity exists, trigger weekly summary, verify it aggregates correct metrics and produces readable report with trends

### Implementation for User Story 6

- [x] T046 [US6] Add Mode 2 (Weekly Summary) to `weekly_summarizer.md` skill in `.claude/skills/weekly_summarizer.md` — aggregates 7 days of Done/ files, counts external actions from logs, calculates approval metrics, generates `Plans/weekly_summary_[YYYYMMDD].md` per data-model New Entity 4
- [x] T047 [US6] Implement trend comparison: load previous weekly summary (if exists), compute deltas for tasks completed, emails sent, posts published, avg approval time — display as `[+/-N] vs last week` per spec acceptance scenario 2
- [x] T048 [US6] Handle zero external actions: if no emails sent and no LinkedIn posts published, report "No external actions this week" and still summarize internal task activity per spec acceptance scenario 3
- [x] T049 [US6] Add weekly summary to Windows Task Scheduler setup in `.claude/setup_schedules.ps1` at configurable time (default Monday 9:00 AM from `.claude/schedule_config.txt`)
- [x] T050 [US6] Log weekly summary generation to `Logs/actions.log` as `BRIEFING | weekly_summary_[date].md | GENERATED`

**Checkpoint**: Weekly summaries generate with accurate metrics and trends. SC-006 (accurate 7-day aggregation with trends) verified.

---

## Phase 9: Polish & Cross-Cutting Concerns

**Purpose**: Integration testing, security hardening, and Bronze regression verification

- [x] T051 [P] End-to-end test: full Silver workflow — receive email via Gmail watcher → email_draft_responder creates reply → submit for approval → approve → email_sender sends via Gmail → dashboard_updater reflects sent email → verify in Done/ with audit trail — validates SC-008
- [x] T052 [P] End-to-end test: LinkedIn workflow — create linkedin content request in Needs_Action/ → linkedin_poster drafts → submit for approval → approve → linkedin_poster publishes → verify in Done/ with post URL logged
- [x] T053 Verify all 4 Bronze Tier skills (email_draft_responder, plan_generator, completion_verifier, dashboard_updater) continue to function unchanged after Silver Tier upgrade — validates SC-012 (zero regressions)
- [x] T054 Verify all 8 Agent Skills (4 Bronze + 4 Silver) can be invoked independently and produce expected output — validates SC-009
- [x] T055 [P] Security audit: verify `.env` contains credentials and is in `.gitignore`, verify no credentials or PII appear in `Logs/actions.log`, verify MCP servers configured as local-only in `.claude/mcp_config.json` per Constitution Security Requirements
- [x] T056 [P] Verify integration revocation: disable Gmail integration (remove from mcp_config.json) and confirm system continues operating with LinkedIn and filesystem watcher — validates SC-013
- [x] T057 [P] Verify integration revocation: disable LinkedIn integration and confirm system continues operating with Gmail and filesystem watcher — validates SC-013
- [x] T058 Test approval queue backlog: add >20 items to `Pending_Approval/`, verify Dashboard displays backlog warning per spec edge case
- [x] T059 Update `Dashboard.md` to reflect Silver Tier completion: change tier to SILVER, update skill count to 8, add Silver Tier Requirements checklist per data-model Enhanced Entity: Dashboard
- [x] T060 Run `specs/002-silver-tier/quickstart.md` verification checklist end-to-end to confirm all setup steps are accurate and complete

**Checkpoint**: All 14 Success Criteria (SC-001 through SC-014) verified. Silver Tier complete.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — can start immediately
- **Foundational (Phase 2)**: Depends on Setup (Phase 1) completion — BLOCKS all user stories
- **User Story 1 (Phase 3)**: Depends on Foundational (Phase 2) — approval workflow validation
- **User Story 2 (Phase 4)**: Depends on Phase 2 + Phase 3 (needs working approval to test email send)
- **User Story 3 (Phase 5)**: Depends on Phase 2 + Phase 3 (needs working approval to test LinkedIn post)
- **User Story 4 (Phase 6)**: Depends on Phase 2 only (Gmail watcher is independent of approval)
- **User Story 5 (Phase 7)**: Depends on Phases 2-4 (briefing reads from all folders and logs)
- **User Story 6 (Phase 8)**: Depends on Phases 2-5 (summary aggregates all activity types)
- **Polish (Phase 9)**: Depends on ALL user story phases being complete

### User Story Dependencies

- **US1 (Approval Workflow)**: FOUNDATION — all external action stories depend on this
- **US2 (Gmail Send)**: Depends on US1 (needs approval to send)
- **US3 (LinkedIn Post)**: Depends on US1 (needs approval to post). Independent of US2.
- **US4 (Gmail Monitor)**: Independent of US1/US2/US3 (watcher creates files, doesn't send)
- **US5 (Daily Briefing)**: Reads from all folders — best after US1-US4 are populated
- **US6 (Weekly Summary)**: Builds on US5 skill, adds aggregation mode

### Within Each User Story

- Skill definition BEFORE integration testing
- MCP tool calls BEFORE success/failure path verification
- Success path BEFORE failure/retry path testing
- Core behavior BEFORE edge cases

### Parallel Opportunities

- **Phase 1**: T003, T004, T005, T006, T007 can all run in parallel (different files)
- **Phase 2**: T010 can run in parallel with T008, T009, T011
- **Phase 4 + Phase 5**: US2 (Gmail Send) and US3 (LinkedIn Post) can run in parallel after US1
- **Phase 6**: US4 (Gmail Monitor) can run in parallel with US2/US3 after Foundational
- **Phase 9**: T051, T052, T055, T056, T057 can run in parallel (independent tests)

---

## Parallel Example: Phase 1 Setup

```bash
# All setup tasks on different files — run in parallel:
Task: "Create Pending_Approval/ folder with .gitkeep"
Task: "Create .env.example with placeholder keys"
Task: "Add .env to .gitignore"
Task: "Create .claude/mcp_config.json"
Task: "Create .claude/gmail_filters.txt"
Task: "Create .claude/schedule_config.txt"
```

## Parallel Example: US2 + US3 After Approval Workflow

```bash
# After US1 (approval workflow) is complete, both can start:
# Stream 1: Gmail Send (US2)
Task: "Create email_sender.md skill"
Task: "Wire approval_processor to email_sender"
Task: "Verify email send success path"

# Stream 2: LinkedIn Post (US3)
Task: "Create linkedin_poster.md skill"
Task: "Wire approval_processor to linkedin_poster"
Task: "Verify LinkedIn post success path"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup (T001–T007)
2. Complete Phase 2: Foundational (T008–T011)
3. Complete Phase 3: User Story 1 — Approval Workflow (T012–T017)
4. **STOP and VALIDATE**: Test approval submit/approve/reject/batch/timeout independently
5. This alone delivers the safety layer required by Constitution Principle I

### Incremental Delivery

1. Setup + Foundational → Foundation ready
2. Add US1 (Approval) → Validate → **Safety layer MVP**
3. Add US2 (Gmail Send) → Validate → **Email automation live**
4. Add US3 (LinkedIn Post) → Validate → **Social media automation live**
5. Add US4 (Gmail Monitor) → Validate → **Inbox-to-action pipeline live**
6. Add US5 + US6 (Briefings) → Validate → **Full Silver Tier operational**
7. Polish → Verify all SC criteria → **Silver Tier complete**

### Suggested MVP Scope

**MVP = Phase 1 + Phase 2 + Phase 3 (User Story 1: Approval Workflow)**

This delivers the foundational safety mechanism that all other Silver Tier capabilities depend on. It can be validated independently and provides immediate value by establishing the human-in-the-loop gate for all future external actions.

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- Each user story should be independently completable and testable
- Commit after each task or logical group
- Stop at any checkpoint to validate story independently
- All external actions MUST pass through approval_processor (Constitution Principle I)
- MCP tools are the ONLY way to interact with Gmail/LinkedIn (Constitution Principle II)
- Every action logged to Logs/actions.log with extended format (Constitution Principle IV)
