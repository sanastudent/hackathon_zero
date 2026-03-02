---
id: 037
title: facebook-instagram-playwright-plan-regenerate
stage: plan
date: 2026-02-26
surface: agent
model: claude-sonnet-4-6
feature: 004-fb-ig-playwright
branch: 004-fb-ig-playwright
user: User
command: /sp.plan
labels: ["facebook","instagram","playwright","mcp","plan","regenerate"]
links:
  spec: specs/004-fb-ig-playwright/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - specs/004-fb-ig-playwright/plan.md (regenerated — overwrote template written by setup-plan.ps1)
tests:
  - none
---

## Prompt

/sp.plan

(No additional user input. Invoked after /sp.implement had already completed the full implementation for feature 004-fb-ig-playwright.)

## Response snapshot

`setup-plan.ps1 -Json` returned FEATURE_SPEC and IMPL_PLAN for `004-fb-ig-playwright` but had overwritten the existing plan.md (written in the prior session) with a fresh template copy. All Phase 0/1 design artifacts (research.md, data-model.md, contracts/mcp-tools.md, quickstart.md) were intact on disk.

Regenerated `specs/004-fb-ig-playwright/plan.md` in full using existing design artifacts:

**Summary**: Two Playwright MCP servers (Facebook + Instagram) mirroring `whatsapp_fastmcp.py`. No API keys — standard browser login. Instagram requires image. Full `[APPROVED]_` → `[POSTED]_` approval workflow.

**Technical Context**: Python 3.10+, `mcp[cli]`+FastMCP, `playwright` async API, `asyncio` background tasks. Windows 10 target. Session state persisted to `Secure/<platform>_session/`.

**Constitution Check**: ✅ PASS — all 5 principles satisfied:
- Principle I: `[APPROVED]_` prefix gate enforced
- Principle II: Two separate MCP servers; failure isolation guaranteed
- Principle III: Gold Phase 2 after Phase 1 stable; Silver Tier unaffected
- Principle IV: All actions logged to Logs/actions.log
- Principle V: Fail safely with retry once + escalation

**Project Structure**: Full file layout from `.claude/facebook_mcp.py` through Dashboard.md updates.

**Shared Utility Pattern**: Complete table of WhatsApp utilities reused verbatim with platform-specific substitutions documented.

**Risk Register**: 6 risks identified with mitigations (DOM changes, session expiry, dual-browser conflict, missing image, anti-bot detection, server crash).

Also ran `update-agent-context.ps1 -AgentType claude` to update CLAUDE.md.

## Outcome

- ✅ Impact: plan.md fully regenerated with accurate post-implementation status. All Phase 0/1 design artifacts confirmed present and referenced.
- 🧪 Tests: none (plan is a documentation artifact)
- 📁 Files: specs/004-fb-ig-playwright/plan.md (1 file updated)
- 🔁 Next prompts: Run smoke tests T048-T049 (setup_facebook.ps1 → login → facebook_check_status → test post workflow)
- 🧠 Reflection: setup-plan.ps1 overwrites an existing plan.md with a template on each run — a known destructive pattern. The plan was regenerated from scratch using the intact Phase 0/1 design artifacts (research.md, data-model.md, contracts/, quickstart.md) which were not affected. Recommendation: next time, check if plan.md already has non-template content before overwriting.

## Evaluation notes (flywheel)

- Failure modes observed: setup-plan.ps1 overwrote existing completed plan.md with template
- Graders run and results (PASS/FAIL): Constitution Check — PASS (5/5 principles)
- Prompt variant (if applicable): /sp.plan invoked after implementation complete
- Next experiment (smallest change to try): add a plan.md overwrite guard to setup-plan.ps1 (check for non-template content before copying)
