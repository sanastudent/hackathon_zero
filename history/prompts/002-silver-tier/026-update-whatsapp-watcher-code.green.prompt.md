---
id: "026"
title: Update WhatsApp Watcher Code
stage: green
date: 2026-02-25
surface: agent
model: claude-sonnet-4-6
feature: 002-silver-tier
branch: 002-silver-tier
user: User
command: /sp.implement --feature update-whatsapp-watcher-code
labels: ["whatsapp", "watcher", "playwright", "refactor", "implementation"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/whatsapp_watcher.py
  - .claude/whatsapp_watcher.py.bak
tests:
  - python -c "import ast; ast.parse(open('.claude/whatsapp_watcher.py').read()); print('Syntax OK')"
---

## Prompt

Replace the existing WhatsApp watcher file with new improved code.

FILE PATH: .claude/whatsapp_watcher.py

The new code introduces a proper class-based `WhatsAppWatcher(BaseWatcher)` architecture with:
- Playwright browser automation for WhatsApp Web
- Persistent session management via `launch_persistent_context` (QR code scan only once)
- Monitored contacts filter (monitors ALL messages from specified contacts loaded from Company_Handbook.md)
- Urgent keyword detection for non-monitored contacts (urgent, help, asap, invoice, payment, emergency, critical)
- Silver tier schema with approval workflow (ActionItemSchema, determine_risk_level)
- Graceful session expiration handling with Needs_Action/ notification
- CDP remote debugging port for MCP server connection
- Contact identifier normalization (phone number vs saved name deduplication)
- Priority determination based on keyword presence and unread count

## Response snapshot

- Read existing `.claude/whatsapp_watcher.py` (standalone async polling script, ~200 lines)
- Created backup at `.claude/whatsapp_watcher.py.bak`
- Wrote new `WhatsAppWatcher(BaseWatcher)` class code (1213 lines, 48957 bytes)
- Fixed typo from user-provided code: `full_essage_body` -> `full_message_body`
- Verified Python syntax with `ast.parse()`: PASS, no errors
- Key improvements over old code:
  - Extends BaseWatcher (OOP vs standalone script)
  - Persistent browser context (vs JSON session file)
  - CDP port for MCP server integration
  - Monitored contacts filter from Company_Handbook.md
  - Robust multi-selector chat/message detection with debug logging
  - Session expiration creates Needs_Action notification file

## Outcome

- Impact: WhatsApp watcher upgraded to class-based architecture with persistent context, monitored contacts, and improved message detection
- Tests: Syntax check passed (ast.parse, 1213 lines, no errors)
- Files: .claude/whatsapp_watcher.py replaced; .claude/whatsapp_watcher.py.bak created as backup
- Next prompts: Test with actual WhatsApp session; verify BaseWatcher/DedupeTracker imports resolve
- Reflection: The new code imports from `watchers.base_watcher`, `utils.dedupe_state`, `utils.frontmatter_utils`, and `models.action_item` — these modules must exist in the project for runtime use

## Evaluation notes (flywheel)

- Failure modes observed: User-provided code had one typo (`full_essage_body`); corrected in written version
- Graders run and results (PASS/FAIL): Syntax check PASS
- Prompt variant (if applicable): null
- Next experiment: Verify import chain works when running from project root
