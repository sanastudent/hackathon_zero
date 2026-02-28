---
id: "019"
title: Diagnose and Fix QR False Positive Detection
stage: misc
date: 2026-02-21
surface: agent
model: claude-sonnet-4-6
feature: 002-silver-tier
branch: 002-silver-tier
user: User
command: /sp.analyze --scope "whatsapp-session-cookies" --depth full
labels: ["whatsapp","qr-scan","false-positive","cookies","diagnostics","selector"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/whatsapp_fastmcp.py
tests:
  - manual: call force_session_reset(), scan QR code — verify elapsed > 5s before detection
  - manual: let QR code expire (30s) without scanning — confirm no false save triggered
  - manual: after real scan, call inspect_cookies() — verify whatsapp_cookie_count >= 10
  - manual: restart MCP server — verify no "_keyword_polling_task" scope error in log
---

## Prompt

/sp.analyze --scope "whatsapp-session-cookies" --depth full

PROBLEM STATEMENT:
WhatsApp session cookies remain stuck at 2 despite multiple fixes and QR scans. Need full
session (10+ cookies) for proper functionality.

[Full analysis scope: session lifecycle, browser profile, cookie storage, QR detection,
error log analysis, MCP tool analysis, comparison with known good state]

## Response snapshot

**Root Cause Identified (CONFIRMED via debug log forensics):**

The `[aria-label="Chat list"]` selector exists on the WhatsApp QR scan page itself —
it is a structural DOM element present BEFORE login. The QR detection loop in
`_wait_for_qr_scan_and_save()` was treating this as a "scan complete" signal.

Evidence: `[QR-detect] DETECTED via aria-label=Chat list (elapsed=0s)` — fires
immediately (0 seconds after polling starts), which is impossible for a real QR scan.
This was happening every session, saving only WhatsApp's 2 pre-authentication cookies
(set on page load, not on login completion).

Secondary false positive: `qr-canvas-disappeared` fired at elapsed=6s and elapsed=13s
due to WhatsApp's QR code expiry refresh cycle (~30s), not from an actual scan.

**4 fixes applied to `.claude/whatsapp_fastmcp.py`:**

1. **Remove `aria-label="Chat list"` from QR detection** (was Method 1b):
   Deleted the `chat_aria` query_selector block. Only `data-testid="chat-list"` is
   reliable — it does NOT appear on the QR scan page, only after successful login.

2. **Add 15-second canvas minimum age guard** (Method 2 — canvas disappearance):
   Added `qr_canvas_first_seen` tracking. Canvas disappearance only triggers save if
   canvas was visible for >= 15s. QR expiry refreshes (6-13s) are now correctly
   identified and ignored; `qr_canvas_was_visible` is reset to allow re-detection.

3. **Increase QR scan timeout from 120s to 300s**:
   `_wait_for_qr_scan_and_save(_page, timeout_s=300)`. 120s was borderline — QR
   refreshes every 30s and user needs time to open phone app.

4. **Fix `_safe_close()` global scope bug**:
   Added `_keyword_polling_task` to the global declaration. Was causing
   "cannot access local variable '_keyword_polling_task'" on server shutdown.

## Outcome

- ✅ Root cause identified: `[aria-label="Chat list"]` false positive at elapsed=0s
- ✅ `aria-label="Chat list"` removed from QR detection (false positive eliminated)
- ✅ Canvas disappearance now requires 15s minimum visibility (QR expiry guard)
- ✅ QR detection timeout extended to 300s
- ✅ `_safe_close()` global scope error fixed
- ✅ Syntax verified clean
- 🧪 Tests: force_session_reset() then scan QR → detection should fire at elapsed >= 5s with cookies >= 10
- 📁 Files: `.claude/whatsapp_fastmcp.py` (QR detection fixes + timeout + scope fix)
- 🔁 Next prompts: After QR scan succeeds, verify session_state.json has 10+ WA cookies and chat-list loads on next server restart
- 🧠 Reflection: Log forensics was the key — the "elapsed=0s" detection timestamp was the smoking gun. Always check elapsed time when debugging event-driven detection code. The `[aria-label="Chat list"]` false positive had been silently sabotaging every session attempt.

## Evaluation notes (flywheel)

- Failure modes observed: False positive QR detection at elapsed=0s; QR expiry refresh triggering canvas-disappearance save; _keyword_polling_task scoping error on shutdown.
- Graders run and results (PASS/FAIL): ast.parse PASS; 4 fixes applied; debug log analysis confirmed root cause
- Prompt variant (if applicable): Used as diagnostic analysis (/sp.analyze) that led to immediate code fixes
- Next experiment (smallest change to try): Add `logger.info("[QR-detect] Canvas age=%.0fs visible", elapsed-qr_canvas_first_seen)` to debug poll to monitor canvas age in real time.
