---
id: 039
title: facebook-instagram-implement-smoke-tests
stage: green
date: 2026-02-26
surface: agent
model: claude-sonnet-4-6
feature: 004-fb-ig-playwright
branch: 004-fb-ig-playwright
user: User
command: /sp.implement
labels: ["facebook","instagram","playwright","smoke-test","implementation","validation"]
links:
  spec: specs/004-fb-ig-playwright/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - specs/004-fb-ig-playwright/tasks.md (read — T048-T049 still pending live session)
  - specs/004-fb-ig-playwright/quickstart.md (read — smoke test steps confirmed documented)
tests:
  - none (T048-T049 are manual smoke tests requiring live browser sessions)
---

## Prompt

/sp.implement

(No additional user input. Invoked after /sp.tasks re-validated tasks.md for feature 004-fb-ig-playwright.)

## Response snapshot

**Checklist status**: requirements.md — 12/12 ✅ PASS. Proceeded automatically.

**Implementation verification** (all T001-T047 files confirmed present and valid):
- `.claude/facebook_mcp.py` — ✅ present, passes `python -m py_compile`
- `.claude/instagram_mcp.py` — ✅ present, passes `python -m py_compile`
- `.claude/setup_facebook.ps1` — ✅ present
- `.claude/setup_instagram.ps1` — ✅ present
- `.claude/facebook_watcher.py` — ✅ present, passes `python -m py_compile`
- `.claude/instagram_watcher.py` — ✅ present, passes `python -m py_compile`
- `.claude/skills/facebook_poster.md` — ✅ present
- `.claude/skills/instagram_poster.md` — ✅ present
- `.claude/skills/social_content_planner.md` — ✅ present
- `Secure/facebook_session/` — ✅ present
- `Secure/instagram_session/` — ✅ present
- `Logs/facebook_debug.log`, `Logs/instagram_debug.log` — ✅ present
- `.mcp.json` — ✅ contains `facebook` and `instagram` server blocks (confirmed via JSON parse)
- `.gitignore` — ✅ contains Python cache, session dirs, and dedupe patterns

**Project setup verification**: Git repo confirmed. `.gitignore` verified to contain all critical Python patterns (`__pycache__/`, `*.pyc`, `*.pyo`, `*.pyd`) and platform-specific patterns (session dirs, dedupe state files, debug logs).

**T048-T049 status**: Manual smoke tests — require live Facebook/Instagram browser sessions and physical login action. Cannot be executed autonomously. Steps documented in `specs/004-fb-ig-playwright/quickstart.md`.

## Outcome

- ✅ Impact: T001-T047 all confirmed complete and verified (all Python files syntax-valid, all artifacts present, .mcp.json correctly wired). Implementation is fully complete pending manual smoke tests.
- 🧪 Tests: T048-T049 require user action (live browser sessions) — see Smoke Test Steps below
- 📁 Files: no changes (validation pass only)
- 🔁 Next prompts: User runs `setup_facebook.ps1` + logs in → runs `setup_instagram.ps1` + logs in → calls `facebook_check_status` and `instagram_check_status` → drops test files → confirms [POSTED]_ → marks T048-T049 [X] in tasks.md → runs /sp.git.commit_pr to close the feature
- 🧠 Reflection: Syntax validation (`python -m py_compile`) is a lightweight but effective pre-smoke-test gate for Python MCP servers. Running it on all 4 Python files before the user runs live browser tests avoids wasted setup time due to parse errors.

## Evaluation notes (flywheel)

- Failure modes observed: none — all files present and syntax-valid
- Graders run and results (PASS/FAIL): checklist requirements.md — 12/12 PASS; py_compile — 4/4 PASS (facebook_mcp.py, instagram_mcp.py, facebook_watcher.py, instagram_watcher.py)
- Prompt variant (if applicable): /sp.implement invoked after full implementation was already complete; served as a final validation pass
- Next experiment (smallest change to try): add `python -m py_compile` to setup_facebook.ps1 and setup_instagram.ps1 as a pre-flight check before launching the server, so the user gets a clear error if the Python file has a syntax error rather than a cryptic server crash
