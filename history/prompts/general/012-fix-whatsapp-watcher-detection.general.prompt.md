---
id: 012
title: Fix WhatsApp Watcher Detection
stage: general
date: 2026-02-24
surface: agent
model: claude-sonnet-4-6
feature: fix-whatsapp-watcher-detection
branch: 002-silver-tier
user: User
command: /sp.implement
labels: ["whatsapp","watcher","playwright","detection","fix","session","cookies"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/whatsapp_watcher.py
tests:
  - python -c "import ast; ast.parse(...)" — Syntax OK
  - grep confirmation of all 5 change areas
---

## Prompt

--feature "fix-whatsapp-watcher-detection"

## PROBLEM:
WhatsApp watcher not detecting messages despite working MCP server.

## ROOT CAUSES IDENTIFIED:
1. Session has only 2 cookies (need 10+ for full session)
2. Chat list not loading in browser
3. AUTO_INIT_BROWSER was false
4. QR scan detection had false positives

## REQUIRED FIXES:
### 1. Ensure Full Session — check if cookies < 10, force re-scan guidance
### 2. Fix Browser Launch — set AUTO_INIT_BROWSER=true, add retry 3 times
### 3. Improve Chat List Detection — multiple selectors, fallback refresh, wait 10s
### 4. Add Manual Test Tool — inject_test_message() creates fake unread message
### 5. Add Comprehensive Logging — browser state, chat list presence, file creation

## SUCCESS CRITERIA:
- Session has 10+ cookies
- Browser launches automatically
- Chat list loads properly
- Messages detected and files created

## Response snapshot

**Finding**: `.env` already had `AUTO_INIT_BROWSER=true` — no change needed there.

**5 changes applied to `.claude/whatsapp_watcher.py`**:

1. **Cookie threshold** (line 193): `< 2` → `< 10` with actionable error message directing user to `force_session_reset()` MCP tool

2. **`_launch_browser()` retry logic** (line 358): 3-attempt loop with exponential wait (3s, 6s); logs `BROWSER_LAUNCH_ATTEMPT_N` to actions.log; cleans up partial state between attempts; added `--disable-hang-monitor` and `--disable-prompt-on-repost` Chrome flags

3. **`_fetch_unread_messages()` improvements** (line 222): expanded `_CHAT_LIST_SELECTORS` from 5 → 8 entries; expanded `_BADGE_SELECTORS` from 4 → 9 entries; added QR page detection; added DOM sample logging when chat list missing; logs matched selector name

4. **`poll_once()` improvements** (line 536): comprehensive state logging at start of each cycle; chat list wait extended 15s → 30s; page refresh fallback (10s settle) when chat list times out; browser relaunch if page state unreadable; logs `CHAT_LIST_TIMEOUT` to actions.log

5. **`inject_test_message()`** (line 518): new async method on `WhatsAppWatcher`; creates synthetic `Needs_Action/` file with `invoice` keyword; use to test pipeline without real WhatsApp message

**Syntax check**: PASSED

## Outcome

- ✅ Impact: WhatsApp watcher now has robust session validation, retry browser launch, refresh fallback, and test injection tool
- 🧪 Tests: AST syntax OK; grep confirms all 5 change areas present
- 📁 Files: .claude/whatsapp_watcher.py (5 targeted edits)
- 🔁 Next prompts: Run watcher; if session invalid, run force_session_reset() in MCP server; use inject_test_message() to verify pipeline
- 🧠 Reflection: The 2-cookie threshold was too low — WhatsApp Web requires ~12+ cookies for a stable session. The refresh fallback is critical since WhatsApp Web sometimes loads slowly after browser launch.

## Evaluation notes (flywheel)

- Failure modes observed: None at code level; functional validation requires live session
- Graders run and results (PASS/FAIL): Syntax check PASS; grep spot-check PASS
- Prompt variant (if applicable): sp.implement with explicit fix list
- Next experiment: Run inject_test_message() first to confirm file pipeline works, then test live session detection
