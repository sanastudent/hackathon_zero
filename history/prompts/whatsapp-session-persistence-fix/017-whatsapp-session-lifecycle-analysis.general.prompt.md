---
id: 017
title: WhatsApp Session Lifecycle Analysis
stage: general
date: 2026-02-19
surface: agent
model: claude-sonnet-4-6
feature: whatsapp-session-persistence-fix
branch: 002-silver-tier
user: User
command: /sp.analyze --scope "whatsapp-session" --depth full
labels: ["analysis","whatsapp","session","spec-analyze","root-cause","constitution-conflict"]
links:
  spec: specs/002-silver-tier/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - specs/002-silver-tier/spec.md
  - specs/002-silver-tier/plan.md
  - specs/002-silver-tier/tasks.md
  - .specify/memory/constitution.md
  - .claude/whatsapp_fastmcp.py
  - Logs/whatsapp_debug.log
  - Secure/whatsapp_session/
tests:
  - "Read-only analysis — no tests run"
  - "Manual: call check_unread_messages() after server start to trigger _get_page()"
  - "Manual: verify session_state.json created with wa_cookies >= 3"
---

## Prompt

--scope "whatsapp-session" --depth full

Analyze WhatsApp session lifecycle to identify why session activates then deactivates after 2 minutes.

[Full prompt included analysis of QR Scan Phase, Post-Scan Phase, Connection Monitoring Phase, Deactivation Phase, Browser Flags, Session Save Mechanism, Keepalive Heartbeat, MCP Communication, and log examination. Requested timeline, root cause hypotheses, evidence, fixes, and verification steps.]

## Response snapshot

Cross-artifact analysis of spec.md/plan.md/tasks.md produced 3 CRITICAL issues and WhatsApp session lifecycle root cause analysis.

**CRITICAL Cross-Artifact Issues:**
- C1: Constitution mandates WhatsApp as first-class integration (Principle I, II, Tech Stack) but spec.md OOS-006 explicitly excludes it. `whatsapp_fastmcp.py` implemented anyway with zero spec/plan/tasks coverage.
- C2: Constitution Security Requirement "session files MUST be in /Secure/" — no tasks verify this.
- C3: 9 skills implemented vs 8 defined in spec FR-045–049. SC-009 count is wrong.

**WhatsApp Session Root Cause:**
`session_state.json` was NEVER created across all 185 log lines. `Secure/whatsapp_session/` has only `.gitkeep` and `test.txt` — no Chromium profile files. This proves `_get_page()` was never called in any logged session.

Primary root cause: Browser uses lazy initialization — only `_get_page()` on first tool call. No tool calls ever reached the server. The QR code never appeared. The 2-minute deactivation is WhatsApp's server timing out a linked device that never sent WebSocket heartbeats.

Secondary root cause: SIGINT handler does not properly await `_save_session()` before exit.

**Top 3 Fixes:**
1. P1: Call tool explicitly after start to trigger `_get_page()`, OR add `AUTO_INIT_BROWSER` option
2. P1: Fix `_handle_shutdown()` to properly await `_safe_close()` before exit
3. P2: Verify `.mcp.json` registration and that Claude Code is connecting to the server

## Outcome

- Impact: Identified that browser never launches — session lifecycle cannot be analyzed until first tool call triggers _get_page()
- Tests: Read-only analysis — no code modified
- Files: Analyzed 6 files, wrote 1 PHR
- Next prompts: Fix MCP registration → trigger first tool call → verify session save → then investigate 2-minute issue if it persists
- Reflection: The "2-minute deactivation" is a red herring — WhatsApp server-side timeout, not client-side bug. The real bug is no tool calls reaching the server.

## Evaluation notes (flywheel)

- Failure modes observed: Logs showed no browser events — analyzed absence of events as the primary signal
- Graders run and results (PASS/FAIL): Not applicable (read-only analysis)
- Prompt variant (if applicable): sp.analyze with custom scope/context
- Next experiment: Enable AUTO_INIT_BROWSER, restart server, observe if INITIALIZING log entry appears
