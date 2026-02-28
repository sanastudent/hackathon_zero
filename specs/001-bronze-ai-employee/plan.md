# Implementation Plan: Bronze Tier AI Employee

**Branch**: `001-bronze-ai-employee` | **Date**: 2026-02-14 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/001-bronze-ai-employee/spec.md`

**Note**: This template is filled in by the `/sp.plan` command. See `.specify/templates/commands/plan.md` for the execution workflow.

## Summary

The Bronze Tier AI Employee is a **skill-based AI assistant system** that processes personal and business tasks through four reusable Agent Skills, with human-in-the-loop approval for all actions. The system uses an Obsidian vault for local storage, markdown files for all data, and provides a filesystem watcher for automated task detection. This implementation prioritizes reliability, auditability, and user control before advancing to autonomous capabilities in Silver/Gold tiers.

**Primary Requirement**: Enable business owner to delegate email drafting, task planning, completion verification, and activity monitoring to AI assistant while maintaining full human oversight.

**Technical Approach**: Agent Skills architecture with file-based workflow (Needs_Action/ → Plans/ → Done/), comprehensive audit logging, and Bronze Tier security constraints (no external APIs, no credential access, dry-run mode).

## Technical Context

**Language/Version**: N/A - Prompt-based system (Claude Code agent, no compiled code)
**Primary Dependencies**:
  - Claude Code (Anthropic CLI) - AI agent execution engine
  - Obsidian vault (optional) - Markdown file organization
  - Git Bash OR PowerShell - Watcher script execution
  - Markdown - All data format (Agent Skills, tasks, emails, plans, logs)

**Storage**: File-based (Obsidian vault structure):
  - Needs_Action/ - Incoming tasks
  - Plans/ - Work in progress
  - Done/ - Completed work
  - Logs/ - Audit trail (actions.log)
  - .claude/skills/ - Agent Skills definitions

**Testing**: Manual workflow testing + acceptance scenario validation (no unit tests - prompt-based system)

**Target Platform**: Windows 10+ with Git Bash OR PowerShell (cross-platform compatible)

**Project Type**: Skill-based AI assistant (no traditional source code, markdown-driven)

**Performance Goals**:
  - Skill invocation response: < 30 seconds
  - Watcher file detection: < 30 seconds (30s polling interval)
  - Dashboard update: < 5 seconds
  - Email draft generation: < 30 seconds
  - Plan generation: < 30 seconds

**Constraints**:
  - Bronze Tier security: No external API calls, no credential access, no auto-send
  - Human-in-the-loop: All actions require explicit human approval
  - Audit logging: Every action logged to Logs/actions.log
  - Dry-run mode: System operates in safe mode with manual execution
  - Local-only: All data stored in Obsidian vault, no cloud sync

**Scale/Scope**:
  - Single user system
  - 10-50 tasks per day expected load
  - 4 Bronze Agent Skills (extensible to 8+ in Silver, 12+ in Gold)
  - 1 filesystem watcher (Bronze limit)
  - Expected vault size: < 100MB (text files only)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

### Core Principles Alignment

✅ **Skill-Based Architecture** (Constitution: "All AI functionality SHALL be implemented as Agent Skills")
  - PASS: Four Agent Skills defined in `.claude/skills/` (email_draft_responder, plan_generator, dashboard_updater, completion_verifier)
  - Each skill has PURPOSE, INPUT, OUTPUT, INSTRUCTIONS, EXAMPLES sections
  - Skills are version controlled and reusable

✅ **Human-in-the-Loop** (Constitution: "No external actions without approval")
  - PASS: All drafts require human review before execution
  - FR-012: "System MUST NEVER send emails automatically"
  - FR-048: "System MUST require human approval for all external-facing actions"
  - Bronze Tier operates in dry-run mode

✅ **Audit & Traceability** (Constitution: "All actions logged for audit trail")
  - PASS: FR-003 requires logging every action to Logs/actions.log
  - Format: `YYYY-MM-DD HH:MM:SS | ACTION | FILE | STATUS`
  - Immutable append-only log
  - 90-day retention policy

✅ **Security First** (Constitution: "Bronze Tier: No credentials, No external APIs")
  - PASS: FR-044 through FR-050 enforce security constraints
  - No credential access (.env files never touched)
  - No external API calls
  - No automatic sending (email, social media, payments)
  - Errors quarantined to Needs_Action/errors/

✅ **Smallest Viable Change** (Constitution: "Prefer smallest viable diff")
  - PASS: Bronze Tier implements minimal feature set before Silver/Gold autonomy
  - Out of Scope section clearly defines Silver/Gold features
  - Incremental tier progression (Bronze → Silver → Gold)

### Gates Status

| Gate | Requirement | Status | Evidence |
| ---- | ----------- | ------ | -------- |
| G1 | No external API calls | ✅ PASS | FR-045, FR-046, Bronze Tier security model |
| G2 | Human approval required | ✅ PASS | FR-012, FR-048, All drafts review-only |
| G3 | Audit logging complete | ✅ PASS | FR-003, Logs/actions.log format defined |
| G4 | Skills documented | ✅ PASS | 4 skills with complete PURPOSE/INPUT/OUTPUT |
| G5 | Testable requirements | ✅ PASS | 15 acceptance scenarios in spec |

**Constitution Compliance**: ✅ **PASS** - All gates satisfied, no violations.

## Project Structure

### Documentation (this feature)

```text
specs/001-bronze-ai-employee/
├── spec.md              # Feature specification (COMPLETE)
├── plan.md              # This file - Implementation plan (IN PROGRESS)
├── research.md          # Phase 0 - Architecture decisions (PENDING)
├── data-model.md        # Phase 1 - Data entities (PENDING)
├── quickstart.md        # Phase 1 - User onboarding (PENDING)
├── contracts/           # Phase 1 - Skill contracts (PENDING)
└── checklists/
    └── requirements.md  # Spec quality validation (COMPLETE)
```

### Vault Structure (repository root)

```text
C:\Users\User\Desktop\hackathon_zero\
├── Needs_Action/               # Incoming tasks (email, task files)
├── Plans/                      # Work in progress (drafts, plans)
├── Done/                       # Completed work (verified)
├── Logs/                       # Audit trail
│   └── actions.log            # Immutable event log
├── Skills/                    # User reference materials
├── .claude/
│   ├── skills/                # Agent Skills (4 Bronze skills)
│   │   ├── email_draft_responder.md
│   │   ├── plan_generator.md
│   │   ├── dashboard_updater.md
│   │   └── completion_verifier.md
│   ├── watcher.sh             # Bash watcher script
│   ├── watcher.ps1            # PowerShell watcher script
│   ├── watcher_state.txt      # Processed files tracker
│   └── README_WATCHER.md      # Watcher documentation
├── history/
│   └── prompts/               # Prompt History Records
│       ├── constitution/      # Constitution-related PHRs
│       ├── 001-bronze-ai-employee/  # Feature PHRs
│       └── general/           # General PHRs
├── Dashboard.md               # Real-time activity overview
├── Company_Handbook.md        # Communication guidelines
└── CLAUDE.md                  # Constitution + rules

specs/001-bronze-ai-employee/  # This feature's documentation
└── [see above]
```

**Structure Decision**: **Vault-based architecture with Agent Skills pattern**

The Bronze Tier AI Employee uses a file-based workflow where:
1. User adds task files to `Needs_Action/`
2. Watcher (optional) detects and notifies
3. User invokes Agent Skill via Claude Code
4. Skill processes file and outputs to `Plans/`
5. User reviews, completes work, invokes completion_verifier
6. Verified work moves to `Done/`, dashboard updates

No traditional src/ directory needed - this is a prompt-based system where "code" is defined as Agent Skills (markdown files with structured instructions).

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

**Status**: N/A - No constitution violations detected. All Bronze Tier requirements align with project constitution.

## Phase 0: Research & Architectural Decisions

### Research Areas

**R1: Agent Skills Architecture Pattern**
- **Decision**: Markdown-based skill definitions with standardized sections (PURPOSE, INPUT, OUTPUT, INSTRUCTIONS, EXAMPLES)
- **Rationale**:
  - Skills are human-readable and version-controllable
  - No compilation or deployment needed - edit skill = instant update
  - Portable across any Claude Code installation
  - Examples provide self-documentation and training
- **Alternatives Considered**:
  - Python scripts: Requires code maintenance, testing, deployment
  - JSON configuration: Less human-readable, harder to explain
  - Hardcoded prompts: Not reusable, not version-controlled
- **Tradeoffs**: Skills require careful prompt engineering; no type checking
- **Validation**: All 4 Bronze skills successfully implemented and tested

**R2: File-Based Workflow (Obsidian Vault)**
- **Decision**: Use filesystem folders (Needs_Action/, Plans/, Done/) as workflow state machine
- **Rationale**:
  - No database needed - reduce complexity
  - Git-friendly - all data version-controllable
  - Obsidian-compatible - optional GUI for users
  - Files are self-documenting (markdown format)
  - Simple backup/restore (copy folder)
- **Alternatives Considered**:
  - SQLite database: Overkill for Bronze Tier, adds dependency
  - Cloud storage (Notion, Airtable): Violates local-first principle
  - Email-based workflow: Too complex, requires MCP server (Silver Tier)
- **Tradeoffs**: No ACID transactions; manual file management
- **Validation**: Vault structure created and tested end-to-end

**R3: Watcher Implementation (Filesystem Polling)**
- **Decision**: 30-second polling with state file tracking (.claude/watcher_state.txt)
- **Rationale**:
  - Simple implementation (no inotify/FSEvents complexity)
  - Cross-platform (Bash + PowerShell)
  - Low CPU usage (30s interval acceptable for Bronze Tier)
  - State file prevents duplicate notifications
  - Human-readable scripts (easy to debug)
- **Alternatives Considered**:
  - Inotify/FSEvents: Platform-specific, complex setup
  - Continuous polling (1s): Unnecessary CPU usage
  - No watcher: Manual checking (valid Bronze Tier option)
- **Tradeoffs**: 30-second latency; watcher must stay running
- **Validation**: Both watcher scripts (.sh, .ps1) implemented and tested

**R4: Audit Logging Strategy**
- **Decision**: Append-only text file (Logs/actions.log) with structured format
- **Rationale**:
  - Simple, reliable, immutable
  - Grep-friendly for analysis
  - No database dependency
  - Human-readable
  - Git-friendly (text diffs work)
- **Alternatives Considered**:
  - JSON logs: Harder to read, requires parser
  - Database logging: Overkill for Bronze Tier
  - No logging: Violates audit requirement
- **Tradeoffs**: No query optimization; manual log rotation needed
- **Validation**: Logging format defined and implemented in all skills

**R5: Bronze Tier Security Model**
- **Decision**: Dry-run mode with human-in-the-loop approval for all actions
- **Rationale**:
  - Build trust through reliability before autonomy
  - Prevent accidental damage (email sends, file deletes)
  - Audit trail of all actions
  - Clear upgrade path to Silver (add MCP) then Gold (full autonomy)
- **Alternatives Considered**:
  - Full automation from start: Too risky, violates "earn trust" principle
  - No security constraints: Dangerous, no safety net
- **Tradeoffs**: Requires manual action for every task
- **Validation**: All 50 functional requirements enforce security constraints

### Research Artifacts

📄 **[research.md](./research.md)** - Comprehensive architecture decisions document
  - Agent Skills pattern justification
  - Vault structure design rationale
  - Watcher implementation approach
  - Security model progression (Bronze → Silver → Gold)
  - Technology alternatives analysis

## Phase 1: Design & Contracts

### Data Model

**Entity 1: Agent Skill**
- **Purpose**: Reusable AI capability definition
- **Location**: `.claude/skills/[skill-name].md`
- **Structure**:
  ```markdown
  # [Skill Name]

  ## PURPOSE
  [What this skill does]

  ## INPUT
  [Expected input format and location]

  ## OUTPUT
  [Expected output format and location]

  ## INSTRUCTIONS
  [Step-by-step process]

  ## EXAMPLES
  [Real-world scenarios with input/output]

  ## NOTES
  [Special cases, security considerations]
  ```
- **Validation**: Must have all 6 sections; examples must be complete
- **State Transitions**: N/A (skills are stateless)

**Entity 2: Task File**
- **Purpose**: Incoming work requiring processing
- **Location**: `Needs_Action/[filename].md`
- **Types**:
  - `email_*.md` - Email requiring response
  - `task_*.md` - Task requiring planning
  - `*.md` - Default to task planning
- **Email Structure**:
  ```markdown
  FROM: [sender@example.com]
  SUBJECT: [subject line]
  DATE: [YYYY-MM-DD]

  [Email body content]
  ```
- **Task Structure**:
  ```markdown
  # [Task Title]

  ## Goal/Objective
  [What needs to be accomplished]

  ## Context/Background
  [Why this is needed]

  ## Constraints
  [Limitations, requirements]

  ## Deliverables
  [Expected outputs]

  Deadline: [date or "none"]
  ```
- **State Transitions**: Needs_Action → (processed) → Plans or Done

**Entity 3: Plan**
- **Purpose**: Structured execution guide for a task
- **Location**: `Plans/YYYYMMDD_plan_[task-slug].md`
- **Structure**:
  ```markdown
  # Plan: [Task Name]

  ## Task Summary
  [Brief description]

  ## Context
  [Background and constraints]

  ## Step-by-Step Plan
  - [ ] Step 1
  - [ ] Step 2
  ...

  ## Acceptance Criteria
  - [ ] Criterion 1
  - [ ] Criterion 2

  ## Resources Needed
  [Tools, access, information]

  ## Risks & Mitigation
  [Potential blockers and solutions]

  ## Estimated Effort
  [Time estimate]
  ```
- **Validation**: Completion verifier checks all checkboxes + acceptance criteria
- **State Transitions**: Plans → (verified) → Done

**Entity 4: Draft Email**
- **Purpose**: Proposed response to incoming email
- **Location**: `Plans/YYYYMMDD_reply_[subject-slug].md`
- **Structure**:
  ```markdown
  # Email Reply Draft

  ## Original Email
  [Quoted original with FROM/SUBJECT/DATE]

  ## Drafted Response
  [Proposed reply text]

  ## Review Checklist
  - [ ] Tone appropriate
  - [ ] All questions answered
  - [ ] No typos
  - [ ] Approval status

  ## Actions Required Before Sending
  [Customization needed]
  ```
- **Validation**: Human review required before sending
- **State Transitions**: Plans → (human sends) → Done

**Entity 5: Action Log Entry**
- **Purpose**: Immutable audit trail record
- **Location**: `Logs/actions.log` (append-only)
- **Format**: `YYYY-MM-DD HH:MM:SS | ACTION | FILE | STATUS`
- **Examples**:
  - `2026-02-14 10:00:00 | READ | Needs_Action/email_client.md | SUCCESS`
  - `2026-02-14 10:05:00 | WRITE | Plans/20260214_reply_client.md | SUCCESS`
  - `2026-02-14 10:10:00 | VERIFY | Plans/20260214_plan_task.md | FAIL - incomplete`
  - `2026-02-14 10:15:00 | MOVE | Plans/20260214_plan_task.md -> Done/ | SUCCESS`
- **Retention**: 90 days per constitution
- **State Transitions**: N/A (logs are immutable)

**Entity 6: Dashboard**
- **Purpose**: Real-time activity and metrics overview
- **Location**: `Dashboard.md` (root)
- **Structure**:
  ```markdown
  # Dashboard

  **Last Updated**: YYYY-MM-DD HH:MM

  ## Today's Summary
  ✅ [N] tasks completed
  🚧 [N] tasks in progress
  📥 [N] tasks pending

  ## Recent Activity
  [Timeline of recent actions]

  ## Completed Today
  [List with descriptions]

  ## In Progress
  [Current work]

  ## Pending
  [Waiting tasks]

  ## Metrics
  [Lifetime stats]

  ## History
  [Past days summaries]
  ```
- **Update Frequency**: On-demand (user invokes dashboard_updater skill)
- **State Transitions**: N/A (dashboard is computed from folder states)

### Agent Skill Contracts

#### Contract 1: email_draft_responder

**Purpose**: Generate professional email reply drafts from incoming email files

**Input Contract**:
- **Type**: Email file in Needs_Action/
- **Format**: Markdown with FROM, SUBJECT, DATE, body
- **Location**: `Needs_Action/email_*.md`
- **Required Fields**: FROM (email address), SUBJECT (string), DATE (YYYY-MM-DD), body (text)
- **Optional Fields**: PRIORITY (HIGH/MEDIUM/LOW)

**Output Contract**:
- **Type**: Draft email reply
- **Format**: Markdown with original + draft + checklist
- **Location**: `Plans/YYYYMMDD_reply_[subject-slug].md`
- **Contents**:
  - Quoted original email with metadata
  - Drafted response (professional tone, all questions answered)
  - Review checklist (tone, completeness, typos, approval)
  - Actions required before sending (customizations needed)
  - Priority flag if HIGH
- **Guarantees**:
  - All questions from original email addressed
  - Tone matches sender relationship per Company_Handbook.md
  - No automatic sending (human approval required)
  - All actions logged to Logs/actions.log

**Error Handling**:
- Missing FROM/SUBJECT/DATE → Error logged, file moved to Needs_Action/errors/
- Company_Handbook.md missing → Use default professional tone template
- Unclear tone/relationship → Default to formal professional

**Performance**: < 30 seconds to generate draft

---

#### Contract 2: plan_generator

**Purpose**: Generate step-by-step actionable plans from task descriptions

**Input Contract**:
- **Type**: Task file in Needs_Action/
- **Format**: Markdown with goal, context, constraints, deliverables
- **Location**: `Needs_Action/task_*.md` or `Needs_Action/*.md`
- **Required Fields**: Goal or title (string)
- **Optional Fields**: Context, constraints, deadline, deliverables

**Output Contract**:
- **Type**: Execution plan
- **Format**: Markdown with steps, criteria, risks
- **Location**: `Plans/YYYYMMDD_plan_[task-slug].md`
- **Contents**:
  - Task summary
  - Context and constraints
  - Step-by-step plan with checkboxes (3-7 for simple, 10+ for complex)
  - Acceptance criteria (measurable outcomes)
  - Resources needed
  - Risks and mitigation strategies
  - Estimated effort
- **Guarantees**:
  - Plan complexity matches task complexity
  - All steps are actionable and ordered by dependencies
  - Acceptance criteria are testable
  - Assumptions documented if requirements unclear
  - All actions logged

**Error Handling**:
- No clear goal → Error logged, request clarification
- Extremely complex (50+ steps) → Break into phases
- Missing deadline → Estimate based on complexity

**Performance**: < 30 seconds for simple tasks, < 60 seconds for complex

---

#### Contract 3: completion_verifier

**Purpose**: Verify task completion before archiving to Done/

**Input Contract**:
- **Type**: Plan file in Plans/
- **Format**: Markdown with checkboxes and acceptance criteria
- **Location**: `Plans/YYYYMMDD_plan_*.md`
- **Required Fields**: Step-by-step plan with checkboxes, acceptance criteria

**Output Contract**:
- **Type**: Verification decision + action
- **Decisions**:
  - **PASS**: All criteria met → Move to Done/, log success
  - **FAIL**: Missing items → Append feedback section, keep in Plans/, log incomplete
  - **ERROR**: Security violation → Move to Needs_Action/errors/, create error report, log error
- **PASS Actions**:
  - Move file from Plans/ to Done/
  - Log: `YYYY-MM-DD HH:MM:SS | MOVE | [file] -> Done/ | SUCCESS`
- **FAIL Actions**:
  - Append "## Verification Feedback" section with missing items
  - Keep file in Plans/
  - Log: `YYYY-MM-DD HH:MM:SS | VERIFY | [file] | FAIL - [reason]`
- **ERROR Actions**:
  - Create error report in Needs_Action/errors/[date]_ERROR_[task].md
  - Log with CRITICAL severity
  - Flag for human review

**Verification Checks**:
1. All checkboxes marked [x]
2. All acceptance criteria satisfied
3. No ERROR entries in Logs/actions.log for this task
4. Bronze Tier security (no credentials exposed, no external API calls)
5. Output files exist if expected

**Error Handling**:
- Plan has no checkboxes → FAIL with feedback
- Log file missing → ERROR, cannot verify
- Security violation detected → ERROR, quarantine

**Performance**: < 5 seconds for verification

---

#### Contract 4: dashboard_updater

**Purpose**: Update Dashboard.md with current activity and metrics

**Input Contract**:
- **Type**: Folder scan + log parsing
- **Sources**:
  - Done/ folder (completed tasks)
  - Plans/ folder (in-progress tasks)
  - Needs_Action/ folder (pending tasks)
  - Logs/actions.log (today's activity)
- **No explicit input file** (reads from multiple sources)

**Output Contract**:
- **Type**: Updated dashboard
- **Format**: Markdown with metrics and activity
- **Location**: `Dashboard.md` (root)
- **Contents**:
  - Last updated timestamp
  - Today's summary (counts: completed, in-progress, pending)
  - Recent activity timeline (last 10 actions)
  - Completed tasks today (list with descriptions)
  - In-progress tasks (current status)
  - Pending tasks (list)
  - Lifetime metrics (total completed, avg time, success rate)
  - History section (append today's summary)
- **Guarantees**:
  - Counts match actual folder contents (verified by file count)
  - Activity timeline reflects Logs/actions.log entries
  - History preserves past days (append-only)
  - Empty states handled gracefully ("No activity today")

**Metrics Calculations**:
- **Completed**: Count .md files in Done/ modified today
- **In Progress**: Count .md files in Plans/
- **Pending**: Count .md files in Needs_Action/ (exclude .gitkeep, tests/)
- **Success Rate**: (Total completed / Total attempted) * 100
- **Avg Completion Time**: Parse log timestamps (first action to MOVE to Done/)

**Error Handling**:
- Dashboard.md missing → Create new file with current data
- Folder missing → Count as 0, log warning
- Log parsing error → Use folder counts only, note in dashboard

**Performance**: < 5 seconds to update

---

### API / Integration Points

**No external APIs in Bronze Tier** - System operates entirely locally.

**Future Integration Points (Silver/Gold Tier)**:
- Email API (Gmail MCP server) - Silver Tier
- WhatsApp API (FastMCP server) - Gold Tier
- LinkedIn API (MCP server) - Silver Tier
- Odoo API (JSON-RPC) - Gold Tier
- Social media APIs (Facebook, Instagram, Twitter) - Gold Tier

**Bronze Tier Boundaries**:
- All data stored locally in Obsidian vault
- No network calls
- No cloud services
- No external authentication
- Human invocation required for all actions

### Quickstart Guide

**User Onboarding Flow**:

1. **Prerequisites Check**
   - Claude Code installed
   - Git Bash OR PowerShell available
   - Obsidian (optional but recommended)

2. **Vault Initialization**
   - Clone repository or create folder structure
   - Verify folders exist: Needs_Action/, Plans/, Done/, Logs/, .claude/skills/

3. **Customize Company Handbook**
   - Open Company_Handbook.md
   - Fill in business context (Section 6)
   - Update communication templates (Section 1)
   - Set work hours and preferences (Section 9)

4. **Test Workflow (First Task)**
   - Create test email file in Needs_Action/
   - Invoke: "Use the email_draft_responder skill to process [filename]"
   - Review draft in Plans/
   - Mark as complete and verify
   - Check Dashboard for metrics

5. **Start Watcher (Optional)**
   - Bash: `bash .claude/watcher.sh`
   - PowerShell: `.\.claude\watcher.ps1`
   - Leave running in separate terminal

6. **Bronze Tier Usage Loop**
   - Add task → Invoke skill → Review output → Complete work → Verify → Update dashboard

📄 **[quickstart.md](./quickstart.md)** - Comprehensive user onboarding guide

### Agent Context Update

**Status**: Bronze Tier system is fully implemented. No agent context update needed for planning phase.

**For future implementation phases**:
- Run: `.specify/scripts/powershell/update-agent-context.ps1 -AgentType claude`
- Add Bronze Tier patterns to Claude Code context
- Document skill invocation patterns
- Preserve manual additions between markers

## Phase 2: Task Breakdown

**Status**: Planning phase complete. Task breakdown will be generated via `/sp.tasks` command.

**Expected task categories**:
1. Documentation updates (Company Handbook customization)
2. Workflow testing (end-to-end validation)
3. Bronze Tier completion verification
4. Silver Tier planning (future)

**Note**: This plan documents existing implemented system. No new code implementation needed for Bronze Tier.

## Architectural Decisions Requiring ADRs

📋 **Architectural decision detected**: **Agent Skills as primary architecture pattern**
  - **Impact**: Defines all AI functionality structure across Bronze/Silver/Gold tiers
  - **Alternatives**: Python scripts, JSON configs, hardcoded prompts
  - **Rationale**: Skills are human-readable, version-controllable, portable, self-documenting
  - **Recommendation**: Document reasoning and tradeoffs? Run `/sp.adr "Agent Skills Architecture Pattern"`

📋 **Architectural decision detected**: **File-based workflow (Obsidian vault)**
  - **Impact**: No database, all data in markdown files, git-friendly
  - **Alternatives**: SQLite, cloud storage, email-based
  - **Rationale**: Simplicity, local-first, Obsidian-compatible, easy backup
  - **Recommendation**: Document reasoning and tradeoffs? Run `/sp.adr "File-Based Workflow Architecture"`

📋 **Architectural decision detected**: **Bronze → Silver → Gold tier progression**
  - **Impact**: Defines autonomy roadmap and feature gating
  - **Alternatives**: Single fully-automated tier, no progression
  - **Rationale**: "Earn trust before freedom" - build reliability before autonomy
  - **Recommendation**: Document reasoning and tradeoffs? Run `/sp.adr "Tiered Autonomy Progression Model"`

## Next Steps

### Immediate Actions

1. ✅ **Complete this plan.md** - DONE
2. ⏭️ **Generate research.md** - Document all architectural decisions in detail
3. ⏭️ **Generate data-model.md** - Document all 6 entities with schemas
4. ⏭️ **Generate contracts/** - Formalize all 4 skill contracts
5. ⏭️ **Generate quickstart.md** - User onboarding guide
6. ⏭️ **Run `/sp.tasks`** - Generate task breakdown from this plan

### Future Phases (Silver Tier)

- Add MCP servers for email, LinkedIn integration
- Implement approval workflows (Pending_Approval/ folder)
- Add multiple watchers (Gmail + filesystem + LinkedIn)
- Scheduled operations via cron
- Increase watcher count from 1 to 3

### Future Phases (Gold Tier)

- WhatsApp automation via FastMCP
- Social media management (Facebook, Instagram, Twitter)
- Odoo accounting integration
- Full cross-domain orchestration
- CEO Briefing automation
- Weekly audit automation

## Status Summary

| Phase | Artifact | Status | Notes |
| ----- | -------- | ------ | ----- |
| Spec | spec.md | ✅ COMPLETE | Comprehensive 50 FR specification |
| Spec | checklists/requirements.md | ✅ COMPLETE | All quality checks PASS |
| Plan | plan.md | ✅ COMPLETE | This file |
| Plan | research.md | 📋 PENDING | `/sp.plan` generates |
| Plan | data-model.md | 📋 PENDING | `/sp.plan` generates |
| Plan | contracts/ | 📋 PENDING | `/sp.plan` generates |
| Plan | quickstart.md | 📋 PENDING | `/sp.plan` generates |
| Tasks | tasks.md | ⏭️ NEXT | Run `/sp.tasks` |

**Implementation Status**: Bronze Tier is **fully implemented and operational**. This plan documents existing architecture for specification and future Silver/Gold upgrades.
