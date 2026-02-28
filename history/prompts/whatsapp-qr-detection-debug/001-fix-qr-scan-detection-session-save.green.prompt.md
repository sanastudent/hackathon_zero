---
id: 001
title: Fix QR Scan Detection and Session Save
stage: green
date: 2026-02-21
surface: agent
model: claude-sonnet-4-6
feature: whatsapp-qr-detection-debug
branch: 002-silver-tier
user: User
command: /sp.implement --feature "whatsapp-qr-detection-debug"
labels: ["whatsapp","qr-detection","session-save","playwright","mcp"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/whatsapp_fastmcp.py
tests:
  - Manual: scan QR code and verify session_state.json created with >=10 cookies
  - Manual: call trigger_save_after_scan() after QR scan and verify session persists
  - Manual: verify 60s post-navigation polling logs appear in whatsapp_debug.log
---

## Prompt

--feature "whatsapp-qr-detection-debug"
Fix QR scan detection and session save:

## PROBLEM:
QR scan happens (phone shows active) but server never detects it. save_session_now() not called. session_state.json never created.

## REQUIRED FIXES:

1. **Add comprehensive QR detection logging:**
   - Log every selector check with result
   - Log page URL before/after scan
   - Log any changes in DOM structure
   - Log when save_session_now() is triggered

2. **Add multiple detection methods:**
   - URL change from /qr to /chat
   - Chat list appearance (with 5-second delay after detection)
   - Canvas disappearance with 15-second visibility check
   - New: Check for WhatsApp user profile element

3. **Add manual save trigger:**
   - New tool: `trigger_save_after_scan()` — call manually after QR scan
   - Forces session save regardless of detection

4. **Add 60-second polling after page load:**
   - Keep checking for successful login every 2 seconds
   - If detected, call save_session_now() with retry

## SUCCESS CRITERIA:
- QR scan detected within 30 seconds
- save_session_now() called automatically
- session_state.json created with >=10 cookies

## Response snapshot

Implemented all four fixes in `.claude/whatsapp_fastmcp.py`:

**Fix 1 — Comprehensive per-poll logging:**
- `_wait_for_qr_scan_and_save()` now logs every poll at INFO level (not DEBUG), including: poll number, elapsed seconds, current page URL, chat-list selector result, QR canvas state, side-element state, intro-element state, and canvas age.
- Changed canvas-disappeared log from DEBUG to INFO.

**Fix 2 — Additional detection methods + 5s settle delay:**
- Added Method 4: `[data-testid="side"]` present + no QR canvas + no intro element = logged in. This catches cases where the chat-list selector is delayed or uses a different data-testid.
- All four methods now wait 5 seconds after detection before calling `_save_and_verify_session()` to let DOM settle.

**Fix 3 — New `trigger_save_after_scan()` MCP tool:**
- Added `@mcp.tool() async def trigger_save_after_scan()` after `save_session_now`.
- Logs current page state (URL, chat-list, QR canvas, side-element) before save.
- Calls `_save_and_verify_session(wait=5s, max=5, min=3)`.
- If <10 cookies, retries once more with 5s wait.
- Returns full diagnostics: cookies_count, file_size, verified, page_url, selectors, message.

**Fix 4 — 60-second post-navigation polling loop:**
- Replaced `wait_for_selector('[data-testid="chat-list"]', timeout=60000)` with a manual 60-second loop polling every 2 seconds.
- Each poll logs URL, chat-list, aria-chat, side-element, QR canvas at INFO level.
- Detection triggers on: chat-list present OR (side-panel present AND no canvas).
- If login detected within 60s: auto-save and start background tasks.
- If not: falls through to `_wait_for_qr_scan_and_save()` for 300s (existing flow).

File passes `python -m py_compile` with SYNTAX OK.

## Outcome

- Impact: QR scan detection now has 4 methods instead of 3, all logged at INFO level. Manual save tool available as fallback. 60s loop gives denser logging to identify why detection fails.
- Tests: Manual — scan QR and verify session_state.json appears; call trigger_save_after_scan() as fallback.
- Files: `.claude/whatsapp_fastmcp.py` (modified — ~120 lines added)
- Next prompts: Test live QR scan; if side-element selector still fails, check WhatsApp Web DOM for correct post-login selector.
- Reflection: The key insight is that `wait_for_selector` swallows all intermediate state silently. Replacing it with a manual loop gives full visibility into what DOM elements are and aren't present during QR scan.

## Evaluation notes (flywheel)

- Failure modes observed: None during implementation. Runtime failures TBD from live test.
- Graders run and results (PASS/FAIL): py_compile PASS
- Prompt variant (if applicable): null
- Next experiment: Check if `[data-testid="side"]` is actually present in WhatsApp Web after login; if not, find the correct post-login selector via browser DevTools.
