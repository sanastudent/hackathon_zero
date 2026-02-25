---
id: 001
title: Fix browser auto-launch for QR code
stage: green
date: 2026-02-17
surface: agent
model: claude-opus-4-6
feature: auto-qr-browser-fix
branch: 002-silver-tier
user: architect
command: /sp.implement
labels: ["whatsapp","browser","qr-code","playwright"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/whatsapp_fastmcp.py
tests:
  - .claude/debug_whatsapp_session.py (9/10 pass - 1 expected failure for missing session)
---

## Prompt

Fix browser auto-launch for QR code:
1. Ensure Playwright launches browser with correct profile
2. Add force headless=False with visible UI
3. Add manual URL option with instructions
4. Log browser launch attempts

## Response snapshot

Enhanced `_get_page()` in whatsapp_fastmcp.py with: (1) `_has_existing_session()` helper that checks session_state.json for WhatsApp cookies to determine if QR scan is needed. (2) Auto-forces `headless=False` when no saved session exists, respects HEADLESS env var when session exists. (3) Adds `--window-size=1280,900` and `--window-position=100,100` args plus viewport config for visible browser. (4) On Chromium launch failure, prints manual URL fallback instructions to stderr with troubleshooting steps. (5) On navigation failure, prints manual URL hint. (6) During QR scan wait, prints step-by-step phone instructions to stderr. (7) On QR timeout, prints hint about save_session_now tool. (8) Granular logging at every launch stage: headless decision, engine start, launch args, profile dir, page ready.

## Outcome

- Impact: Browser now auto-opens visible window for QR scan; falls back to manual instructions on failure
- Tests: debug_whatsapp_session.py 9/10 pass (1 expected: no session_state.json yet)
- Files: 1 file modified (.claude/whatsapp_fastmcp.py)
- Next prompts: Start MCP server, scan QR code, verify browser opens visible window, test save_session_now
- Reflection: Separating session detection from headless config ensures first-time users always see the QR code

## Evaluation notes (flywheel)

- Failure modes observed: Browser launch can fail silently in headless mode, user never sees QR code
- Graders run and results (PASS/FAIL): 9/10 PASS (1 expected FAIL - no session yet)
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): Start server and verify visible browser opens with QR code on first run
