---
id: "034"
title: Facebook Instagram Playwright Implementation Plan
stage: plan
date: 2026-02-26
surface: agent
model: claude-sonnet-4-6
feature: 004-fb-ig-playwright
branch: 004-fb-ig-playwright
user: User
command: /sp.plan
labels: ["social-media","playwright","facebook","instagram","gold-tier","plan","architecture"]
links:
  spec: specs/004-fb-ig-playwright/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - specs/004-fb-ig-playwright/plan.md
  - specs/004-fb-ig-playwright/research.md
  - specs/004-fb-ig-playwright/data-model.md
  - specs/004-fb-ig-playwright/quickstart.md
  - specs/004-fb-ig-playwright/contracts/mcp-tools.md
  - history/prompts/004-fb-ig-playwright/034-facebook-instagram-playwright-plan.plan.prompt.md
tests:
  - "Constitution Check: All 5 principles PASS"
  - "Phase 0: All 7 NEEDS CLARIFICATION items resolved in research.md"
  - "Phase 1: data-model.md, contracts/mcp-tools.md, quickstart.md generated"
---

## Prompt

/sp.plan (no additional arguments — operates on current branch 004-fb-ig-playwright)

## Response snapshot

Generated full implementation plan for Facebook & Instagram Playwright integration.

**Phase 0 — Research (research.md)**:
- Resolved 7 unknowns: Facebook login selectors (4-method), Facebook post creation (home feed composer), Instagram login selectors (4-method), Instagram post creation (New Post + file upload flow), session validity strategy, separate vs unified MCP server decision, anti-bot mitigations
- Key decision: Two separate MCP servers (Constitution Principle II — failure isolation)

**Phase 1 — Design (plan.md, data-model.md, contracts/mcp-tools.md, quickstart.md)**:
- Technical context: Python 3.10+, mcp[cli]+FastMCP, playwright, file-based storage, Windows 10
- Constitution Check: ALL 5 principles PASS — gate cleared
- Data model: 5 entities (ContentRequest, PostDraft, ApprovedPost, SessionState, ActionLogEntry)
- State machine: Needs_Action → Plans → Pending_Approval → Done with POSTED/RETRY_FAILED/RATE_LIMITED states
- MCP contracts: 6 tools total (facebook_login, facebook_create_post, facebook_check_status, instagram_login, instagram_create_post, instagram_check_status)
- Implementation order: 22 tasks (T001-T022), Facebook MCP first, then Instagram, then watchers, skills, config, dashboard
- Risk analysis: DOM changes (mitigated by 4-method detection), anti-bot detection (AutomationControlled + randomised typing), session expiry (dashboard surfacing)

**Agent context**: Updated CLAUDE.md via update-agent-context.ps1

## Outcome

- Impact: Gold Tier Phase 2 implementation plan complete — all unknowns resolved, architecture locked, ready for /sp.tasks
- Tests: Constitution Check PASS (5/5), all 7 NEEDS CLARIFICATION resolved, 6 MCP tool contracts defined
- Files: plan.md, research.md, data-model.md, contracts/mcp-tools.md, quickstart.md
- Next prompts: `/sp.tasks` to generate actionable implementation tasks with acceptance criteria
- Reflection: WhatsApp pattern provides extremely clean template — main complexity is Instagram's multi-step post flow and image requirement enforcement

## Evaluation notes (flywheel)

- Failure modes observed: none — constitution check passed cleanly
- Graders run and results (PASS/FAIL): Constitution Check PASS (5/5 principles)
- Prompt variant (if applicable): sp.plan v1
- Next experiment: /sp.tasks to verify 22-task estimate holds and all tasks are independently testable
