---
id: "035"
title: Facebook Instagram Playwright Tasks Generated
stage: tasks
date: 2026-02-26
surface: agent
model: claude-sonnet-4-6
feature: 004-fb-ig-playwright
branch: 004-fb-ig-playwright
user: User
command: /sp.tasks
labels: ["social-media","playwright","facebook","instagram","gold-tier","tasks"]
links:
  spec: specs/004-fb-ig-playwright/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - specs/004-fb-ig-playwright/tasks.md
  - history/prompts/004-fb-ig-playwright/035-facebook-instagram-playwright-tasks.tasks.prompt.md
tests:
  - "US1 Checkpoint: setup scripts run, sessions persist, check_status returns session_valid:true"
  - "US2 Checkpoint: draft appears in Plans/ within 60s; missing-image error file created for IG"
  - "US3 Checkpoint: approved post published, POSTED_ in Done/, RETRY_FAILED_ on failure"
  - "US4 Checkpoint: 3 coordinated drafts from single topic within 90s"
  - "US5 Checkpoint: check_status returns login_pending when session missing"
---

## Prompt

/sp.tasks (no additional arguments — operates on current branch 004-fb-ig-playwright)

## Response snapshot

Generated `specs/004-fb-ig-playwright/tasks.md` with 49 tasks across 9 phases.

**Task breakdown by user story**:
- Phase 1 Setup: T001–T004 (4 tasks) — directories, dependencies, log placeholders
- Phase 2 Foundational: T005–T009 (5 tasks) — confirm shared utility patterns from whatsapp_fastmcp.py
- Phase 3 US1-Facebook: T010–T015 (6 tasks) — facebook_mcp.py core + login + setup script
- Phase 4 US1-Instagram: T016–T021 (6 tasks) — instagram_mcp.py core + login + setup script [P with Phase 3]
- Phase 5 US2-Draft: T022–T027 (6 tasks) — facebook_poster/instagram_poster Mode 1 + watchers draft mode
- Phase 6 US3-Publish: T028–T035 (8 tasks) — create_post tools + poster Mode 2 + watcher publish mode
- Phase 7 US4-Planner: T036–T039 (4 tasks) — social_content_planner.md
- Phase 8 US5-Session: T040–T043 (4 tasks) — check_status accuracy + dashboard session status
- Phase 9 Polish: T044–T049 (6 tasks) — .mcp.json, dashboard, smoke tests

**Parallel opportunities**: 18 tasks marked [P]; Phases 3+4 fully parallel; Phases 5,6,7,8 have parallel FB/IG tracks

**MVP scope**: Phases 1+2+3 = 15 tasks = Working Facebook login with persistent session (demoable)

**Checklist format validation**: All 49 tasks follow `- [ ] T### [P?] [US#?] Description with file path` format

## Outcome

- Impact: Complete actionable task list for Gold Phase 2 — ready to execute with /sp.implement
- Tests: 5 phase checkpoints defined (one per user story) with independent test criteria
- Files: specs/004-fb-ig-playwright/tasks.md
- Next prompts: `/sp.implement` to execute implementation tasks
- Reflection: Foundational phase pattern (confirming utility signatures before copy) is important for accuracy — avoids drift from the established WhatsApp pattern

## Evaluation notes (flywheel)

- Failure modes observed: none — all tasks have file paths and story labels
- Graders run and results (PASS/FAIL): format validation PASS (49/49 tasks have checkbox + ID + file path)
- Prompt variant (if applicable): sp.tasks v1
- Next experiment: /sp.implement — watch for Instagram multi-step post flow complexity at T032
