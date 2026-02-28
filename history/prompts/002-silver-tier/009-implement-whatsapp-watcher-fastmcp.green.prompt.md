---
id: 009
title: Implement WhatsApp Watcher FastMCP
stage: green
date: 2026-02-15
surface: agent
model: claude-opus-4-6
feature: 002-silver-tier
branch: 002-silver-tier
user: architect
command: /sp.implement --feature whatsapp-watcher
labels: ["implementation", "whatsapp", "fastmcp", "playwright", "watcher", "silver-tier"]
links:
  spec: specs/002-silver-tier/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - .claude/whatsapp_fastmcp.py
  - .claude/mcp_config.json
  - .claude/watcher.sh
  - .claude/watcher.ps1
  - .claude/skills/whatsapp_message_handler.md
  - Dashboard.md
  - .gitignore
  - .env.example
  - Secure/whatsapp_session/.gitkeep
tests:
  - Manual: Verify whatsapp_fastmcp.py defines 3 MCP tools (check_unread_messages, monitor_keywords, send_message)
  - Manual: Verify mcp_config.json includes whatsapp server entry with SESSION_PATH, KEYWORDS, HEADLESS
  - Manual: Verify watcher.sh has Watcher 3 WhatsApp section in main loop
  - Manual: Verify watcher.ps1 has Watcher 3 WhatsApp section in main loop
  - Manual: Verify whatsapp_message_handler.md skill handles keyword-based response drafting
  - Manual: Verify Dashboard shows WhatsApp status, watcher info, and skill count updated to 9
  - Manual: Verify Secure/whatsapp_session/ in .gitignore
---

## Prompt

/sp.implement --feature "whatsapp-watcher"

Add WhatsApp watcher using FastMCP to complete Silver Tier requirements:

1. Create FastMCP WhatsApp server: .claude/whatsapp_fastmcp.py
   - Use FastMCP from mcp.server.fastmcp
   - Include tools:
     * check_unread_messages() -> list
     * monitor_keywords(keywords: list) -> dict with matches
     * send_message(contact, message) -> status (requires approval)
   - Use Playwright for WhatsApp Web automation
   - Store session in /Secure/whatsapp_session/
   - Add proper error handling and logging

2. Update mcp_config.json to include WhatsApp MCP server
3. Update watcher.sh and watcher.ps1 to include WhatsApp monitoring
4. Create skill: .claude/skills/whatsapp_message_handler.md
5. Update Dashboard.md with WhatsApp status
6. Test keyword detection: invoice, payment, urgent, help, pricing
7. Log all WhatsApp activity to Logs/actions.log

## Response snapshot

Implemented WhatsApp watcher integration with 6 deliverables:

1. **FastMCP Server** (`.claude/whatsapp_fastmcp.py`): Python FastMCP server with 3 tools:
   - `check_unread_messages()`: Scans WhatsApp Web chat list for unread badges, returns contact/preview/count
   - `monitor_keywords(keywords)`: Checks unread messages against keyword list (default: invoice, payment, urgent, help, pricing)
   - `send_message(contact, message)`: Sends message via Playwright automation (requires approval)
   - Uses Playwright persistent browser context with session stored in `Secure/whatsapp_session/`
   - All actions logged to `Logs/actions.log` in Silver Tier extended format

2. **MCP Config** (`.claude/mcp_config.json`): Added whatsapp server entry with SESSION_PATH, KEYWORDS, HEADLESS env vars

3. **Watcher Scripts**: Both `watcher.sh` and `watcher.ps1` updated:
   - Watcher 3: WhatsApp polling every 5 minutes (alongside filesystem + Gmail)
   - `poll_whatsapp()` / `Poll-WhatsApp` functions with MCP integration points
   - `process_whatsapp_message()` / `Process-WhatsAppMessage` for keyword match processing
   - Creates `whatsapp_[contact-slug].md` task files in `Needs_Action/`
   - `whatsapp_*` file type routing to whatsapp_message_handler skill
   - WhatsApp error handling with pause and escalation

4. **Handler Skill** (`.claude/skills/whatsapp_message_handler.md`):
   - Keyword-based intent detection (invoice, payment, urgent, help, pricing)
   - Response drafting with tone guidelines (conversational, under 1000 chars)
   - Approval flow: incoming → draft → approve → send via MCP
   - Error handling for unclear messages and missing fields

5. **Dashboard** updated: WhatsApp service status, watcher info, skill count 9, history entry

6. **Security**: `Secure/whatsapp_session/` in `.gitignore`, WhatsApp env vars in `.env.example`

## Outcome

- Impact: WhatsApp channel added to Silver Tier — 3rd external integration alongside Gmail and LinkedIn
- Tests: All MCP tools defined, watcher integration points ready, skill has full approval flow
- Files: 9 files created/modified
- Next prompts: Scan QR code to activate WhatsApp session, test keyword detection end-to-end
- Reflection: FastMCP + Playwright is a practical approach for WhatsApp Web automation without official API access

## Evaluation notes (flywheel)

- Failure modes observed: None
- Graders run and results (PASS/FAIL): N/A (requires WhatsApp Web session for live testing)
- Prompt variant (if applicable): N/A
- Next experiment (smallest change to try): Run whatsapp_fastmcp.py, scan QR code, send test message with "invoice" keyword
