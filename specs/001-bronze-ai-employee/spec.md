# Feature Specification: Bronze Tier AI Employee

**Feature Branch**: `001-bronze-ai-employee`
**Created**: 2026-02-14
**Status**: Draft
**Input**: User description: "PERSONAL AI EMPLOYEE - BRONZE TIER SPECIFICATION"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Process Email Inquiries (Priority: P1)

As a business owner, I need an AI assistant to draft professional email responses to client inquiries so that I can maintain timely communication without writing every email from scratch.

**Why this priority**: Email communication is the primary interface with clients. Delays in responding damage relationships and lose business opportunities. This delivers immediate value by reducing email response time from hours to minutes.

**Independent Test**: Can be fully tested by placing an email file in `Needs_Action/` folder, invoking the email_draft_responder skill, and verifying a professional draft appears in `Plans/` with all questions answered and proper tone.

**Acceptance Scenarios**:

1. **Given** an email file in `Needs_Action/` with client inquiry, **When** I invoke email_draft_responder skill, **Then** a draft reply is created in `Plans/` folder with [DRAFT] prefix, appropriate professional tone, all questions answered, and review checklist included
2. **Given** an urgent email with HIGH priority flag, **When** I invoke email_draft_responder skill, **Then** the draft acknowledges urgency, provides immediate next steps, and flags for human review
3. **Given** multiple email files in `Needs_Action/`, **When** I process them sequentially, **Then** each draft maintains consistent tone based on sender relationship (client/vendor/partner) per Company Handbook guidelines

---

### User Story 2 - Generate Actionable Plans (Priority: P1)

As a business owner, I need to convert high-level tasks into step-by-step actionable plans so that I know exactly what to do next and can track progress with checkboxes.

**Why this priority**: Without structured plans, complex tasks remain vague and don't get completed. This transforms ideas into executable workflows, enabling progress on important projects.

**Independent Test**: Can be fully tested by placing a task description file in `Needs_Action/`, invoking plan_generator skill, and verifying a detailed plan with numbered steps, checkboxes, acceptance criteria, and risk assessment appears in `Plans/`.

**Acceptance Scenarios**:

1. **Given** a simple task (< 5 steps) in `Needs_Action/`, **When** I invoke plan_generator skill, **Then** a concise plan is created with 3-7 actionable steps, checkboxes for tracking, clear acceptance criteria, and realistic time estimate
2. **Given** a complex task (> 10 steps) in `Needs_Action/`, **When** I invoke plan_generator skill, **Then** a comprehensive plan is created with multiple phases, 10-20 detailed steps, risk assessment, resource requirements, and dependencies identified
3. **Given** a task with unclear requirements, **When** I invoke plan_generator skill, **Then** the plan includes reasonable assumptions documented in a dedicated section and flags critical decisions with [NEEDS CLARIFICATION] markers

---

### User Story 3 - Verify Task Completion (Priority: P2)

As a business owner, I need automated verification that tasks are truly complete before archiving them so that I don't lose track of unfinished work and maintain high quality standards.

**Why this priority**: Manual verification is error-prone and time-consuming. Automated verification ensures nothing slips through the cracks while maintaining audit trails.

**Independent Test**: Can be fully tested by marking all checkboxes in a plan, invoking completion_verifier skill, and verifying it either moves the file to `Done/` (if complete) or returns it with specific feedback about missing items (if incomplete).

**Acceptance Scenarios**:

1. **Given** a plan with all checkboxes marked and all acceptance criteria met, **When** I invoke completion_verifier skill, **Then** the plan is moved to `Done/` folder, action is logged, and Dashboard is updated with completion metrics
2. **Given** a plan with some checkboxes unchecked, **When** I invoke completion_verifier skill, **Then** the plan remains in `Plans/`, a feedback section is appended listing missing items, and status is logged as "incomplete"
3. **Given** a plan that triggers security violations (credentials in logs), **When** I invoke completion_verifier skill, **Then** the task is moved to `Needs_Action/errors/` with detailed error report, human review is flagged, and task is quarantined

---

### User Story 4 - Monitor Activity Dashboard (Priority: P3)

As a business owner, I need a real-time dashboard showing today's completed, in-progress, and pending tasks so that I can see my productivity at a glance and identify bottlenecks.

**Why this priority**: Visibility into work status enables better decision-making about priorities and time allocation. This is less critical than the core workflow but provides valuable operational insights.

**Independent Test**: Can be fully tested by completing tasks (moving files between folders), invoking dashboard_updater skill, and verifying Dashboard.md reflects current counts, lists recent activity, and shows accurate metrics.

**Acceptance Scenarios**:

1. **Given** one or more tasks completed today (in `Done/`), **When** I invoke dashboard_updater skill, **Then** Dashboard.md shows updated "Completed Today" count, lists task names with descriptions, and increments lifetime total
2. **Given** tasks in `Plans/`, `Done/`, and `Needs_Action/` folders, **When** I invoke dashboard_updater skill, **Then** Dashboard.md shows accurate counts for in-progress, completed, and pending tasks with current timestamp
3. **Given** no activity today, **When** I invoke dashboard_updater skill, **Then** Dashboard.md shows "0 tasks completed" with note "(No new activity today)" and preserves historical data in History section

---

### User Story 5 - Automated File Monitoring (Priority: P3)

As a business owner, I want a watcher script that automatically detects new files in `Needs_Action/` folder so that I'm immediately notified when tasks arrive without manually checking.

**Why this priority**: Reduces cognitive load and ensures timely responses. However, the system works without this - it's a convenience enhancement rather than core functionality.

**Independent Test**: Can be fully tested by starting the watcher script, dropping a new .md file into `Needs_Action/`, and verifying the watcher alerts within 30 seconds with file type detection and suggested skill invocation.

**Acceptance Scenarios**:

1. **Given** watcher script is running, **When** I add a new file `email_*.md` to `Needs_Action/`, **Then** within 30 seconds the watcher displays notification with file type "Email draft request" and suggests using email_draft_responder skill
2. **Given** watcher script is running, **When** I add a new file `task_*.md` to `Needs_Action/`, **Then** within 30 seconds the watcher displays notification with file type "Task planning request" and suggests using plan_generator skill
3. **Given** watcher has already detected a file, **When** the same file remains in `Needs_Action/`, **Then** watcher does not duplicate notification (tracks state in `.claude/watcher_state.txt`)

---

### Edge Cases

- What happens when a file in `Needs_Action/` has no clear category (not email, not task)? → plan_generator is used as default fallback
- What happens when multiple files have the same name? → Filename includes date prefix (YYYYMMDD) to prevent collisions
- What happens when a plan has checkboxes marked but output files don't exist? → completion_verifier FAILS and returns with feedback requesting evidence of completion
- What happens when Dashboard.md is manually edited while dashboard_updater is running? → New updates append to file, preserving manual changes in History section
- What happens when `Done/` folder accumulates hundreds of files? → Bronze Tier has no automatic archival - manual cleanup required (Silver Tier feature)
- What happens when Company_Handbook.md is missing or empty? → email_draft_responder uses default professional tone template from skill definition
- What happens when a task is urgent but human is unavailable? → Bronze Tier does NOT auto-send - all actions require human approval. Urgent tasks are flagged for review.
- What happens when watcher script crashes? → No data loss - state file preserves processed files. Restart watcher to resume monitoring.

## Requirements *(mandatory)*

### Functional Requirements

#### Core Workflow
- **FR-001**: System MUST provide four Agent Skills stored in `.claude/skills/` directory: email_draft_responder.md, plan_generator.md, dashboard_updater.md, completion_verifier.md
- **FR-002**: System MUST maintain an Obsidian vault structure with folders: Needs_Action/, Plans/, Done/, Logs/, Skills/, .claude/skills/, history/prompts/
- **FR-003**: System MUST log every action to `Logs/actions.log` with format: `YYYY-MM-DD HH:MM:SS | ACTION | FILE | STATUS`
- **FR-004**: Users MUST be able to add task files to `Needs_Action/` folder in markdown format
- **FR-005**: Users MUST be able to invoke skills via natural language commands (e.g., "Use the email_draft_responder skill to process [filename]")

#### Email Draft Responder Skill
- **FR-006**: System MUST read email files from `Needs_Action/` containing FROM, SUBJECT, DATE, and body content
- **FR-007**: System MUST consult `Company_Handbook.md` for tone guidelines and communication templates
- **FR-008**: System MUST draft professional responses that answer all questions, match sender relationship tone, and include next steps
- **FR-009**: System MUST save drafts to `Plans/` with filename format: `YYYYMMDD_reply_[subject-slug].md`
- **FR-010**: System MUST include review checklist in every draft with items: tone check, questions answered, typos, approval status
- **FR-011**: System MUST flag high-priority or sensitive emails for human escalation
- **FR-012**: System MUST NEVER send emails automatically - all drafts require human approval

#### Plan Generator Skill
- **FR-013**: System MUST read task files from `Needs_Action/` containing goal, context, constraints, and deliverables
- **FR-014**: System MUST generate step-by-step plans with numbered actions, checkboxes for tracking, and dependencies ordered correctly
- **FR-015**: System MUST include acceptance criteria section with measurable outcomes for each plan
- **FR-016**: System MUST assess complexity and adjust plan detail level (simple: 3-7 steps, medium: 7-15 steps, complex: 15+ steps with phases)
- **FR-017**: System MUST identify risks and mitigation strategies for each plan
- **FR-018**: System MUST estimate effort realistically and note deadlines if provided
- **FR-019**: System MUST save plans to `Plans/` with filename format: `YYYYMMDD_plan_[task-slug].md`
- **FR-020**: System MUST make informed guesses for unclear aspects and document assumptions in plan

#### Completion Verifier Skill
- **FR-021**: System MUST read plan files from `Plans/` and verify all checkboxes are marked complete
- **FR-022**: System MUST verify all acceptance criteria from plan are satisfied
- **FR-023**: System MUST check `Logs/actions.log` for ERROR entries related to the task
- **FR-024**: System MUST apply Bronze Tier security checks: no credential exposure, no external API calls
- **FR-025**: System MUST make one of three decisions: PASS (move to Done/), FAIL (return with feedback), ERROR (escalate to human)
- **FR-026**: System MUST append "## Verification Feedback" section to plans that FAIL with specific missing items listed
- **FR-027**: System MUST move verified complete tasks to `Done/` folder and log action
- **FR-028**: System MUST create error reports in `Needs_Action/errors/` for critical issues with severity level and required actions

#### Dashboard Updater Skill
- **FR-029**: System MUST scan `Done/`, `Plans/`, `Needs_Action/` folders for current task counts
- **FR-030**: System MUST read `Logs/actions.log` to extract today's activity entries
- **FR-031**: System MUST update `Dashboard.md` with current date, timestamp, and summary counts (completed, in-progress, pending)
- **FR-032**: System MUST list completed tasks with brief descriptions in "Completed Today" section
- **FR-033**: System MUST list in-progress tasks with current status in "In Progress" section
- **FR-034**: System MUST calculate lifetime metrics: total completed, average completion time, success rate
- **FR-035**: System MUST append today's summary to History section preserving past days
- **FR-036**: System MUST handle empty states gracefully (e.g., "No activity today")

#### Filesystem Watcher
- **FR-037**: System MUST provide watcher scripts in both Bash (.claude/watcher.sh) and PowerShell (.claude/watcher.ps1) formats
- **FR-038**: System MUST monitor `Needs_Action/` folder every 30 seconds for new .md files
- **FR-039**: System MUST detect file type based on naming convention: email_*.md → email draft, task_*.md → task planning, *.md → default to task
- **FR-040**: System MUST display notification with file type and suggested skill invocation
- **FR-041**: System MUST track processed files in `.claude/watcher_state.txt` to prevent duplicate notifications
- **FR-042**: System MUST log all detections to `Logs/actions.log`
- **FR-043**: Watcher MUST NOT auto-process files - Bronze Tier requires human invocation

#### Security & Safety (Bronze Tier)
- **FR-044**: System MUST NOT access or modify .env files or credentials
- **FR-045**: System MUST NOT make external API calls
- **FR-046**: System MUST NOT send emails, post to social media, or execute financial transactions
- **FR-047**: System MUST operate in dry-run mode with all actions logged for audit
- **FR-048**: System MUST require human approval for all external-facing actions
- **FR-049**: System MUST sanitize logs to prevent credential exposure
- **FR-050**: System MUST quarantine errors to `Needs_Action/errors/` folder

### Key Entities

- **Email File**: Represents incoming email requiring response. Contains FROM (sender email), SUBJECT (email subject line), DATE (received date), and body content. Lives in Needs_Action/ until processed.

- **Task File**: Represents work requiring planning. Contains goal/objective, context/background, constraints, resources, and deadline (optional). Lives in Needs_Action/ until processed.

- **Plan**: Structured execution guide for a task. Contains step-by-step actions with checkboxes, acceptance criteria, risk assessment, resource requirements, and effort estimate. Lives in Plans/ during execution, moves to Done/ when verified complete.

- **Draft Email**: Proposed response to incoming email. Contains original email context, drafted response, review checklist, and approval instructions. Lives in Plans/ until human reviews and sends.

- **Agent Skill**: Reusable AI capability defined in markdown. Contains PURPOSE, INPUT, OUTPUT, INSTRUCTIONS, and EXAMPLES sections. Stored in .claude/skills/ directory, version controlled, invoked via natural language.

- **Dashboard**: Real-time status overview. Displays today's summary (completed/in-progress/pending counts), recent activity timeline, completed tasks list, in-progress tasks list, lifetime metrics, and historical data. Single file: Dashboard.md

- **Action Log**: Immutable audit trail. Each entry contains timestamp, action type, file/object affected, and status/result. Append-only file: Logs/actions.log

- **Watcher State**: Tracks processed files to prevent duplicates. Each entry contains filename, detection timestamp, and status. Single file: .claude/watcher_state.txt

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: User can invoke each of the 4 Bronze skills (email_draft_responder, plan_generator, dashboard_updater, completion_verifier) and receive expected output within 30 seconds
- **SC-002**: Email drafts include all required sections (original email context, drafted response, review checklist) and answer 100% of questions from original email
- **SC-003**: Generated plans include minimum 3 steps for simple tasks and 10+ steps for complex tasks, with acceptance criteria for every plan
- **SC-004**: Completion verifier correctly identifies incomplete tasks (returns FAIL) and complete tasks (moves to Done/) with 100% accuracy based on checkbox and acceptance criteria verification
- **SC-005**: Dashboard updates within 5 seconds and displays accurate counts matching actual folder contents (verified by manual file count)
- **SC-006**: Filesystem watcher detects new files within 30 seconds and displays correct file type identification (email vs task) with 100% accuracy
- **SC-007**: Every user action is logged to Logs/actions.log with timestamp, action, file, and status - zero actions go unlogged
- **SC-008**: User can complete full workflow (add task → generate plan → verify completion → update dashboard) without errors
- **SC-009**: Bronze Tier security constraints are maintained: zero external API calls, zero credential access, 100% human-in-the-loop for external actions
- **SC-010**: User can process 10 consecutive tasks (emails and plans) without system errors, with all outputs correctly formatted and saved to appropriate folders
- **SC-011**: Company Handbook tone guidelines are followed in 100% of email drafts (verified by human review against handbook templates)
- **SC-012**: Bronze Tier completion criteria met: vault structure exists, 4 skills functional, watcher operational, workflow verified end-to-end

## Assumptions *(reasonable defaults)*

- **Assumption-001**: User has basic familiarity with markdown syntax for creating task/email files
- **Assumption-002**: User's system supports either Bash (via Git Bash) or PowerShell for running watcher scripts
- **Assumption-003**: Obsidian vault location is at project root (C:\Users\User\Desktop\hackathon_zero\)
- **Assumption-004**: Company_Handbook.md is customized with user's business context before processing emails (or defaults to generic professional tone)
- **Assumption-005**: User reviews all drafts before sending - no automatic execution
- **Assumption-006**: File naming follows conventions: email_*.md for emails, task_*.md for tasks
- **Assumption-007**: User operates in English language (skills assume English input/output)
- **Assumption-008**: Average task completion time is 1-3 hours based on complexity (used for dashboard metrics)
- **Assumption-009**: User runs watcher in separate terminal/window and keeps it running during work sessions
- **Assumption-010**: Git is installed and repository is initialized (for version control of skills and logs)

## Out of Scope (Bronze Tier)

- **OOS-001**: Automatic email sending - all drafts require human approval
- **OOS-002**: External API integrations (MCP servers, email providers, social media)
- **OOS-003**: WhatsApp, LinkedIn, Facebook, Twitter automation
- **OOS-004**: Financial transaction processing (payments, invoicing, Odoo integration)
- **OOS-005**: Multiple simultaneous watchers - Bronze supports one watcher only
- **OOS-006**: Scheduled/cron operations - all actions are on-demand
- **OOS-007**: Approval workflow automation - Bronze is fully manual
- **OOS-008**: Auto-archival of old tasks from Done/ folder
- **OOS-009**: Multi-language support - English only
- **OOS-010**: Real-time collaboration features - single user system
