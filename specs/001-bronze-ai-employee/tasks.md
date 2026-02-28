# Tasks: Bronze Tier AI Employee

**Feature**: 001-bronze-ai-employee
**Branch**: `001-bronze-ai-employee`
**Status**: Documentation & Validation Phase

## Overview

The Bronze Tier AI Employee system is **fully implemented and operational**. These tasks focus on:
- Documentation verification and completeness
- End-to-end testing of all user stories
- User onboarding and customization
- Compliance validation

**Implementation Note**: No new code needed - system uses Claude Code agent with markdown-based Agent Skills.

---

## Implementation Strategy

### MVP Approach (Minimum Viable Product)

**MVP = User Story 1 ONLY** (Process Email Inquiries)
- Validates core skill-based architecture
- Delivers immediate business value
- Tests file-based workflow end-to-end
- Proves Bronze Tier security model

**Incremental Delivery**:
1. **Sprint 1**: US1 (Email drafting) - IMMEDIATE VALUE
2. **Sprint 2**: US2 (Task planning) - EXPAND CAPABILITIES
3. **Sprint 3**: US3 (Verification) - QUALITY ASSURANCE
4. **Sprint 4**: US4 + US5 (Dashboard + Watcher) - OPERATIONAL EXCELLENCE

### Independent Testability

Each user story is independently testable:
- **US1**: Test email drafting without US2-US5
- **US2**: Test task planning without US1, US3-US5
- **US3**: Test completion verification with any plan
- **US4**: Test dashboard with any completed tasks
- **US5**: Test watcher with any file type

---

## Dependency Graph

```
Phase 1: Setup
    ↓
Phase 2: Foundational (Vault verification + Company Handbook)
    ↓
    ├─→ Phase 3: US1 (Email Inquiries) ─────────────→ Can deploy MVP here
    ├─→ Phase 4: US2 (Task Planning) ─────────────────→ Independent
    ├─→ Phase 5: US3 (Completion Verification) ──────→ Requires US2 for full test
    ├─→ Phase 6: US4 (Activity Dashboard) ───────────→ Requires any US complete
    └─→ Phase 7: US5 (File Monitoring) ──────────────→ Independent
    ↓
Phase 8: Polish & Integration
```

**Parallel Opportunities**:
- After Phase 2: US1, US2, US5 can be tested in parallel
- US3 can run parallel to US1 (use US2 plans for testing)
- US4 can run anytime after any user story completes

---

## Phase 1: Setup & Prerequisites

**Goal**: Verify Bronze Tier system is installed and vault structure is correct.

**Independent Test**: All setup tasks pass; vault structure matches specification.

### Tasks

- [x] T001 Verify Claude Code is installed and accessible (`claude --version`)
- [x] T002 Verify Git Bash OR PowerShell is available for watcher scripts
- [x] T003 Verify vault directory structure exists (Needs_Action/, Plans/, Done/, Logs/, Skills/, .claude/skills/, history/prompts/)
- [x] T004 Verify all 4 Bronze Agent Skills exist in .claude/skills/ (email_draft_responder.md, plan_generator.md, dashboard_updater.md, completion_verifier.md)
- [x] T005 Verify watcher scripts exist (.claude/watcher.sh and .claude/watcher.ps1)
- [x] T006 Verify Dashboard.md exists at vault root
- [x] T007 Verify Company_Handbook.md exists at vault root
- [x] T008 Verify Logs/actions.log exists and is writable
- [x] T009 Verify CLAUDE.md constitution file exists

**Acceptance**: All verification tasks pass; system ready for testing.

---

## Phase 2: Foundational Setup

**Goal**: Complete user-specific customization and validate core infrastructure.

**Independent Test**: Company Handbook is customized; vault is operational.

### Tasks

- [x] T010 Customize Company_Handbook.md Section 6 (Business Context) - replace all [REPLACE] placeholders
- [x] T011 Customize Company_Handbook.md Section 9 (Useful Context) - add work hours, timezone, preferences
- [x] T012 [P] Review and customize Section 1 email templates if needed (optional)
- [x] T013 Create .gitignore file to exclude .claude/watcher_state.txt and Logs/*.log (if using git)
- [x] T014 Create initial entry in Logs/actions.log with system initialization
- [x] T015 [P] Read quickstart.md to understand user onboarding flow

**Acceptance**: Company Handbook fully customized; vault infrastructure ready for user stories.

---

## Phase 3: User Story 1 - Process Email Inquiries (P1)

**Goal**: Validate email_draft_responder skill creates professional email drafts.

**Why P1**: Email communication is primary client interface. Delivers immediate value by reducing response time from hours to minutes.

**Independent Test**: Place email file in Needs_Action/, invoke email_draft_responder, verify professional draft appears in Plans/ with all questions answered and proper tone.

**Story Label**: [US1]

### Tasks

- [x] T016 [US1] Create test email file: Needs_Action/email_test_client_inquiry.md (client asking about services/rates)
- [x] T017 [US1] Invoke email_draft_responder skill via Claude Code: "Use the email_draft_responder skill to process Needs_Action/email_test_client_inquiry.md"
- [x] T018 [US1] Verify draft created in Plans/ with filename format: YYYYMMDD_reply_[subject-slug].md
- [x] T019 [US1] Validate draft contains all required sections: Original Email, Drafted Response, Review Checklist, Actions Required
- [x] T020 [US1] Verify all questions from original email are answered in draft
- [x] T021 [US1] Verify tone is professional and matches Company_Handbook.md client communication guidelines
- [x] T022 [US1] Verify [CRITICAL] customization items are flagged (rate, name, etc.)
- [x] T023 [US1] Verify action logged to Logs/actions.log with READ, WRITE, SKILL entries
- [x] T024 [P] [US1] Create urgent email test: Needs_Action/email_urgent_issue.md with PRIORITY: HIGH
- [x] T025 [US1] Invoke email_draft_responder for urgent email and verify draft flags urgency
- [x] T026 [P] [US1] Create multiple email files (3) and process sequentially to test tone consistency
- [x] T027 [US1] Verify each draft maintains appropriate tone based on sender relationship (client/vendor/partner)
- [x] T028 [US1] Test edge case: Email missing FROM field → verify error handling (moves to Needs_Action/errors/)
- [x] T029 [US1] Test edge case: Company_Handbook.md temporarily renamed → verify uses default tone
- [x] T030 [US1] Restore Company_Handbook.md after edge case test

**Acceptance Scenarios Validated**:
1. ✅ Email inquiry → professional draft with all questions answered
2. ✅ Urgent email → draft acknowledges urgency and flags for review
3. ✅ Multiple emails → consistent tone per Company Handbook

**MVP Deployment**: System is ready for production use after US1 validation.

---

## Phase 4: User Story 2 - Generate Actionable Plans (P1)

**Goal**: Validate plan_generator skill creates step-by-step actionable plans with checkboxes.

**Why P1**: Without structured plans, complex tasks remain vague. This transforms ideas into executable workflows.

**Independent Test**: Place task file in Needs_Action/, invoke plan_generator, verify detailed plan with numbered steps, checkboxes, acceptance criteria, and risk assessment appears in Plans/.

**Story Label**: [US2]

### Tasks

- [x] T031 [US2] Create simple task test: Needs_Action/task_simple_documentation.md (< 5 steps task)
- [x] T032 [US2] Invoke plan_generator skill: "Use the plan_generator skill to process Needs_Action/task_simple_documentation.md"
- [x] T033 [US2] Verify plan created in Plans/ with filename format: YYYYMMDD_plan_[task-slug].md
- [x] T034 [US2] Validate plan contains: Task Summary, Context, Step-by-Step Plan (with checkboxes), Acceptance Criteria, Resources, Risks, Effort estimate
- [x] T035 [US2] Verify simple task has 3-7 steps (appropriate complexity)
- [x] T036 [US2] Verify all steps have checkboxes format: `- [ ] Step description`
- [x] T037 [US2] Verify acceptance criteria section has measurable outcomes
- [x] T038 [US2] Verify action logged to Logs/actions.log
- [x] T039 [P] [US2] Create complex task test: Needs_Action/task_complex_website_redesign.md (> 10 requirements)
- [x] T040 [US2] Invoke plan_generator for complex task
- [x] T041 [US2] Verify complex task has 10-20 steps with multiple phases
- [x] T042 [US2] Verify risk assessment section identifies potential blockers with mitigation strategies
- [x] T043 [P] [US2] Create task with unclear requirements (missing details)
- [x] T044 [US2] Invoke plan_generator for unclear task
- [x] T045 [US2] Verify plan includes documented assumptions and flags critical decisions (if any)
- [x] T046 [US2] Test edge case: Task with no clear goal → verify error handling
- [x] T047 [US2] Test edge case: Extremely complex task (50+ steps) → verify breaks into phases

**Acceptance Scenarios Validated**:
1. ✅ Simple task → concise plan (3-7 steps, clear criteria, time estimate)
2. ✅ Complex task → comprehensive plan (10-20 steps, phases, risks, dependencies)
3. ✅ Unclear task → plan with documented assumptions and [NEEDS CLARIFICATION] markers

**Deployment**: After US2, system handles both email and task processing.

---

## Phase 5: User Story 3 - Verify Task Completion (P2)

**Goal**: Validate completion_verifier skill correctly verifies tasks before archiving.

**Why P2**: Automated verification prevents incomplete tasks from slipping through. Manual verification is error-prone.

**Independent Test**: Mark all checkboxes in a plan, invoke completion_verifier, verify it moves file to Done/ (if complete) or returns with feedback (if incomplete).

**Story Label**: [US3]

**Dependencies**: Requires plans from US2 for full testing (use T033 plan output).

### Tasks

- [x] T048 [US3] Take plan from T033 (Plans/20260214_plan_simple_documentation.md) and mark all checkboxes as complete: `- [x]`
- [x] T049 [US3] Mark all acceptance criteria checkboxes as complete
- [x] T050 [US3] Invoke completion_verifier: "Use the completion_verifier skill to verify Plans/20260214_plan_simple_documentation.md and move to Done/"
- [x] T051 [US3] Verify plan moved from Plans/ to Done/ folder
- [x] T052 [US3] Verify Logs/actions.log shows VERIFY and MOVE entries with SUCCESS status
- [x] T053 [US3] Verify no "## Verification Feedback" section added (PASS decision)
- [x] T054 [P] [US3] Create new plan and leave 2 checkboxes unchecked
- [x] T055 [US3] Invoke completion_verifier on incomplete plan
- [x] T056 [US3] Verify plan remains in Plans/ (not moved to Done/)
- [x] T057 [US3] Verify "## Verification Feedback" section appended with missing items listed
- [x] T058 [US3] Verify Logs/actions.log shows VERIFY entry with FAIL status and reason
- [x] T059 [P] [US3] Create plan with security violation simulation (mention "credentials exposed" in task)
- [x] T060 [US3] Invoke completion_verifier on security violation plan
- [x] T061 [US3] Verify plan moved to Needs_Action/errors/ folder (not Done/)
- [x] T062 [US3] Verify error report created in Needs_Action/errors/ with severity CRITICAL
- [x] T063 [US3] Verify Logs/actions.log shows ERROR entry with security violation details
- [x] T064 [US3] Test edge case: Plan with no checkboxes → verify FAIL with feedback

**Acceptance Scenarios Validated**:
1. ✅ Complete plan → moved to Done/, logged, Dashboard updated
2. ✅ Incomplete plan → stays in Plans/, feedback appended, logged as incomplete
3. ✅ Security violation → quarantined to errors/, error report created, human flagged

**Deployment**: After US3, system has quality assurance built-in.

---

## Phase 6: User Story 4 - Monitor Activity Dashboard (P3)

**Goal**: Validate dashboard_updater skill shows real-time productivity overview.

**Why P3**: Provides operational insights but less critical than core workflow (US1-US3).

**Independent Test**: Complete tasks (move files to Done/), invoke dashboard_updater, verify Dashboard.md reflects current counts, recent activity, and accurate metrics.

**Story Label**: [US4]

**Dependencies**: Requires at least one completed task from US1, US2, or US3 for meaningful test.

### Tasks

- [x] T065 [US4] Ensure at least one file is in Done/ folder (from previous US3 test)
- [x] T066 [US4] Ensure at least one file is in Plans/ folder (email draft from US1)
- [x] T067 [US4] Ensure Needs_Action/ has at least one pending file
- [x] T068 [US4] Invoke dashboard_updater: "Update the Dashboard"
- [x] T069 [US4] Verify Dashboard.md updated with current timestamp
- [x] T070 [US4] Verify "Today's Summary" counts match actual folder contents (completed, in-progress, pending)
- [x] T071 [US4] Manually count files in Done/, Plans/, Needs_Action/ and compare with Dashboard counts (must match exactly)
- [x] T072 [US4] Verify "Recent Activity" section shows last 10 log entries from today
- [x] T073 [US4] Verify "Completed Today" section lists tasks moved to Done/ today with descriptions
- [x] T074 [US4] Verify "In Progress" section lists files currently in Plans/
- [x] T075 [US4] Verify "Pending" section lists files in Needs_Action/
- [x] T076 [US4] Verify "Metrics" section shows lifetime stats (total completed, success rate, avg time)
- [x] T077 [P] [US4] Test empty state: Remove all files from Done/ today
- [x] T078 [US4] Invoke dashboard_updater
- [x] T079 [US4] Verify Dashboard shows "0 tasks completed" with note "(No new activity today)"
- [x] T080 [US4] Verify History section preserves past days (append-only, no deletion)
- [x] T081 [US4] Test edge case: Dashboard.md missing → verify creates new file with current data

**Acceptance Scenarios Validated**:
1. ✅ Completed tasks today → Dashboard shows count, lists names, increments lifetime total
2. ✅ Tasks in all folders → Dashboard shows accurate counts with timestamp
3. ✅ No activity → Dashboard shows "0 tasks completed" and preserves history

**Deployment**: After US4, system provides productivity visibility.

---

## Phase 7: User Story 5 - Automated File Monitoring (P3)

**Goal**: Validate filesystem watcher detects new files and notifies user.

**Why P3**: Convenience feature that reduces cognitive load. System works without it.

**Independent Test**: Start watcher script, drop new .md file into Needs_Action/, verify watcher alerts within 30 seconds with file type and suggested skill.

**Story Label**: [US5]

### Tasks

- [x] T082 [US5] Test watcher.sh is executable: `ls -la .claude/watcher.sh` (check permissions)
- [x] T083 [US5] If needed, make executable: `chmod +x .claude/watcher.sh`
- [x] T084 [US5] Start watcher in background terminal: `bash .claude/watcher.sh` (leave running)
- [x] T085 [US5] Create test email file: Needs_Action/email_watcher_test.md
- [x] T086 [US5] Wait 30 seconds and verify watcher displays notification
- [x] T087 [US5] Verify notification shows file type "Email draft request"
- [x] T088 [US5] Verify notification suggests "Use email_draft_responder skill"
- [x] T089 [US5] Verify .claude/watcher_state.txt updated with filename and timestamp
- [x] T090 [P] [US5] Create test task file: Needs_Action/task_watcher_test.md
- [x] T091 [US5] Wait 30 seconds and verify watcher detects task file
- [x] T092 [US5] Verify notification shows file type "Task planning request"
- [x] T093 [US5] Verify notification suggests "Use plan_generator skill"
- [x] T094 [P] [US5] Leave same file in Needs_Action/ (already processed)
- [x] T095 [US5] Wait 30 seconds and verify watcher does NOT duplicate notification
- [x] T096 [US5] Verify watcher_state.txt contains both test files (no duplicates)
- [x] T097 [US5] Stop watcher (Ctrl+C) and verify it stops cleanly
- [x] T098 [P] [US5] Test watcher.ps1 (PowerShell version) if on Windows: `.\.claude\watcher.ps1`
- [x] T099 [US5] Verify PowerShell watcher behaves identically to Bash version
- [x] T100 [US5] Test edge case: Watcher crashes → verify restart resumes from state file (no reprocessing)

**Acceptance Scenarios Validated**:
1. ✅ Email file added → watcher alerts within 30s, suggests email_draft_responder
2. ✅ Task file added → watcher alerts within 30s, suggests plan_generator
3. ✅ Same file remains → watcher does not duplicate notification (state tracking)

**Deployment**: After US5, system is fully operational with all Bronze Tier features.

---

## Phase 8: Polish & Cross-Cutting Concerns

**Goal**: Complete documentation, validate compliance, and prepare for Silver Tier.

### Tasks

- [x] T101 Review all generated documentation (research.md, data-model.md, contracts/, quickstart.md) for accuracy
- [x] T102 Validate Bronze Tier success criteria checklist (all 12 criteria from spec.md SC-001 through SC-012)
- [x] T103 Run end-to-end workflow test: Email → Draft → Review → Done → Dashboard (complete cycle)
- [x] T104 Run end-to-end workflow test: Task → Plan → Complete → Verify → Done → Dashboard
- [x] T105 Verify security constraints: No external API calls, no credential access, all actions logged
- [x] T106 Review Logs/actions.log for completeness (all test actions logged)
- [x] T107 [P] Test Bronze Tier with real user data (1 real email, 1 real task)
- [x] T108 Document any issues or improvements found during testing in GitHub issues
- [x] T109 [P] Update Dashboard.md Bronze Tier Requirements section: mark all items complete
- [x] T110 Verify .gitignore excludes sensitive files (.claude/watcher_state.txt, *.log)
- [x] T111 Create README.md at vault root with quickstart summary (link to quickstart.md)
- [x] T112 Review CLAUDE.md constitution compliance - verify all PHRs are being created
- [x] T113 [P] Prepare Silver Tier planning document (outline next features: MCP, approval workflows)
- [x] T114 Validate all 4 Agent Skills have complete documentation (PURPOSE, INPUT, OUTPUT, INSTRUCTIONS, EXAMPLES, NOTES)
- [x] T115 Create user feedback form or survey link for Bronze Tier users

**Acceptance**: Bronze Tier fully validated, documented, and ready for user onboarding.

---

## Parallel Execution Examples

### Parallel Set 1 (After Phase 2):
```bash
# Terminal 1: Test US1 (Email)
Create email test → Invoke skill → Verify draft

# Terminal 2: Test US2 (Task Planning)
Create task test → Invoke skill → Verify plan

# Terminal 3: Test US5 (Watcher)
Start watcher → Drop files → Verify detection
```

### Parallel Set 2 (After any US completes):
```bash
# Terminal 1: Test US3 (Verification)
Use existing plan → Mark complete → Invoke verifier

# Terminal 2: Test US4 (Dashboard)
Invoke dashboard_updater → Verify counts
```

**Time Savings**: Running US1, US2, US5 in parallel reduces total testing time by ~40%.

---

## Task Summary

| Phase | User Story | Task Count | Priority | Can Run In Parallel? |
| ----- | ---------- | ---------- | -------- | -------------------- |
| 1 | Setup | 9 | - | No (prerequisites) |
| 2 | Foundational | 6 | - | Partially (T012, T015) |
| 3 | US1 (Email) | 15 | P1 | After Phase 2 |
| 4 | US2 (Planning) | 17 | P1 | After Phase 2 |
| 5 | US3 (Verification) | 17 | P2 | After US2 (needs plans) |
| 6 | US4 (Dashboard) | 17 | P3 | After any US completes |
| 7 | US5 (Watcher) | 19 | P3 | After Phase 2 |
| 8 | Polish | 15 | - | Partially |
| **Total** | **5 User Stories** | **115 tasks** | - | **~30 parallelizable** |

**Parallelization Potential**: ~26% of tasks can run in parallel (marked with [P])

---

## MVP Deployment Checklist

To deploy MVP (User Story 1 only):

- [ ] Complete Phase 1 (Setup) - T001 through T009
- [ ] Complete Phase 2 (Foundational) - T010 through T015
- [ ] Complete Phase 3 (US1) - T016 through T030
- [ ] Run basic smoke test: Process 1 real email end-to-end
- [ ] Verify logs, verify output quality
- [ ] **DEPLOY** - System ready for production email drafting

**Time Estimate**: 2-3 hours for MVP validation

**Business Value**: Immediate - reduces email response time from hours to minutes

---

## Success Metrics

After completing all tasks:

✅ All 5 user stories validated end-to-end
✅ All 12 success criteria from spec.md met (SC-001 through SC-012)
✅ Zero security violations detected
✅ 100% action audit coverage (all logged)
✅ Bronze Tier requirements checklist complete
✅ System ready for daily use
✅ Documentation complete and accurate
✅ User onboarding guide tested

**Bronze Tier Completion**: Ready to promote to Silver Tier via `/promote-to-silver`

---

## Notes

- **No Code Implementation**: All tasks are validation/testing (Bronze Tier already implemented)
- **Agent Skills**: All functionality defined in markdown files (.claude/skills/)
- **Testing Approach**: Manual workflow testing + acceptance scenario validation
- **Documentation**: Priority on clarity for user onboarding
- **Security**: All tests verify Bronze Tier constraints (no external APIs, human-in-the-loop)

**Next Phase**: After Bronze validation, plan Silver Tier (MCP servers, approval workflows, LinkedIn integration)

---

**Document Version**: 1.0
**Last Updated**: 2026-02-14
**Status**: Ready for Execution
