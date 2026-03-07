---
id: 036
title: facebook-instagram-playwright-implement
stage: green
date: 2026-02-26
surface: agent
model: claude-sonnet-4-6
feature: 004-fb-ig-playwright
branch: 004-fb-ig-playwright
user: User
command: /sp.implement
labels: ["facebook","instagram","playwright","mcp","watchers","skills","implementation"]
links:
  spec: specs/004-fb-ig-playwright/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - .claude/facebook_mcp.py (created — T010-T014, T028-T029, T040)
  - .claude/instagram_mcp.py (created — T016-T020, T032-T033, T041)
  - .claude/setup_facebook.ps1 (created — T015)
  - .claude/setup_instagram.ps1 (created — T021)
  - .claude/skills/facebook_poster.md (created — T022, T030)
  - .claude/skills/instagram_poster.md (created — T023, T034)
  - .claude/facebook_watcher.py (created — T024-T026, T031)
  - .claude/instagram_watcher.py (created — T025-T027, T035)
  - .claude/skills/social_content_planner.md (created — T036-T039)
  - .mcp.json (updated — T044-T045, added facebook + instagram server blocks)
  - Dashboard.md (updated — T042-T043, T046-T047)
  - .gitignore (updated — session dirs + watcher dedupe files)
  - specs/004-fb-ig-playwright/tasks.md (updated — T001-T047 checked off)
  - Secure/facebook_session/ (created — T001)
  - Secure/instagram_session/ (created — T002)
  - Logs/facebook_debug.log (created — T004)
  - Logs/instagram_debug.log (created — T004)
tests:
  - none (T048-T049 are manual smoke tests requiring live browser sessions)
---

## Prompt

/sp.implement (continued from context-compacted session)

Continuing Gold Tier Phase 2 implementation from where the previous context left off. Tasks T010-T021 (MCP servers) were completed in the prior session. Remaining work: T015 (setup_facebook.ps1), T021 (setup_instagram.ps1), T022-T027 (skills Mode 1 + watchers draft mode), T028-T035 (publish tools + skills Mode 2 + watchers publish mode), T036-T039 (social_content_planner), T040-T043 (dashboard), T044-T049 (mcp.json + final polish).

## Response snapshot

Completed all remaining implementation tasks (T015-T047) across 9 files created and 4 files updated:

**Setup scripts** (T015, T021): `setup_facebook.ps1` and `setup_instagram.ps1` — direct copies of `setup_whatsapp.ps1` with platform-specific substitutions: server script path, session directory, debug log, cookie domain filter, and login instructions (email/password instead of QR scan).

**Skills** (T022-T023, T030, T034): `facebook_poster.md` and `instagram_poster.md` — both contain Mode 1 (Draft) and Mode 2 (Publish) sections following the `linkedin_poster.md` pattern exactly. Instagram skill enforces mandatory image path at both draft and publish stages.

**Watchers** (T024-T027, T031, T035): `facebook_watcher.py` and `instagram_watcher.py` — standalone polling scripts (not BaseWatcher subclasses, as BaseWatcher is designed for outbound API watchers). Both monitor Needs_Action/ for draft requests (Mode 1) and Pending_Approval/ for approved posts (Mode 2). Instagram watcher includes early `Image Path:` field validation before skill dispatch — files without image are immediately routed to `Needs_Action/errors/` with an explanatory error file. Both use JSON-based deduplication files.

**Social planner** (T036-T039): `social_content_planner.md` — generates 3 coordinated drafts (LinkedIn professional, Facebook conversational, Instagram visual/emoji) from a single topic. Instagram draft always gets `[IMAGE REQUIRED]` placeholder. Includes consistency check and error handling for vague topics.

**MCP config** (T044-T045): `.mcp.json` updated with `facebook` and `instagram` server blocks, mirroring the `whatsapp` block with platform-specific `SESSION_PATH` and script paths.

**Dashboard** (T042-T043, T046-T047): Added Social Media Status table, two new MCP Health rows (facebook/instagram LOGIN_PENDING), Gold Phase 2 tier section with full component list, updated metrics table with Gold Phase 2 column (6 MCP servers, 6 watchers, 15 skills total).

**Remaining**: T048-T049 are manual smoke tests requiring live browser sessions — documented in tasks.md as pending.

## Outcome

- ✅ Impact: Gold Tier Phase 2 implementation complete (T001-T047). All 7 artifacts created: 2 MCP servers, 2 setup scripts, 2 watchers, 3 skills. System wired into .mcp.json and Dashboard.md. Session activation requires running setup_facebook.ps1 and setup_instagram.ps1.
- 🧪 Tests: T048-T049 manual smoke tests documented and pending (require live Facebook/Instagram accounts)
- 📁 Files: 13 files created/updated across .claude/, Dashboard.md, .mcp.json, .gitignore, tasks.md
- 🔁 Next prompts: Run `setup_facebook.ps1` → log into Facebook → verify `facebook_check_status` returns session_valid:true; same for Instagram; then run smoke tests T048-T049
- 🧠 Reflection: Watcher architecture decision: avoided extending BaseWatcher (designed for inbound API watchers) in favour of standalone polling scripts matching finance_watcher.py pattern. This is cleaner for file-system reaction watchers. Instagram watcher adds early image validation at detection time (not just at publish time) to fail fast and give clear error feedback.

## Evaluation notes (flywheel)

- Failure modes observed: none (all tasks completed without errors)
- Graders run and results (PASS/FAIL): checklist requirements.md — 12/12 PASS (pre-implementation)
- Prompt variant (if applicable): continuation from compacted context
- Next experiment (smallest change to try): test facebook_mcp.py startup with AUTO_INIT_BROWSER=false to confirm it loads without a browser session
