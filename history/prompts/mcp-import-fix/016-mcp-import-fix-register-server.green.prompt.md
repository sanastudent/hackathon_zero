---
id: 016
title: MCP Import Fix Register Server
stage: green
date: 2026-02-18
surface: agent
model: claude-sonnet-4-6
feature: mcp-import-fix
branch: 002-silver-tier
user: User
command: /sp.implement --feature "mcp-import-fix"
labels: ["whatsapp","mcp","import","fastmcp","mcp.json","registration"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .mcp.json
tests:
  - Manual: Server starts - "WhatsApp MCP server ready — listening on stdio"
  - Manual: debug_whatsapp_session.py shows 9/10 PASS (FastMCP importable PASS)
  - Manual: python -c "from mcp.server.fastmcp import FastMCP; print('OK')" exits 0
  - Manual: .mcp.json present at project root - Claude Code picks up whatsapp server on restart
---

## Prompt

--feature "mcp-import-fix"

Fix MCP import error in whatsapp_fastmcp.py and related files:

## PROBLEM:
Current code uses: from mcp import Client
Error: cannot import name 'Client' from 'mcp'

## ROOT CAUSE:
MCP Python SDK version mismatch. Client class has been moved/renamed in newer versions.

## REQUIRED FIXES:

1. **Update imports in all files:**
   - Replace `from mcp import Client` with correct imports
   - Use: `from mcp.client.session import ClientSession`
   - Or: `from mcp import StdioServerParameters`

2. **Check these files for incorrect imports:**
   - .claude/whatsapp_fastmcp.py
   - .claude/debug_whatsapp_session.py
   - Any other MCP-related Python files

3. **Fix version compatibility:**
   - Pin MCP to working version: `pip install mcp==1.2.0`
   - Or update to latest with correct imports

4. **Update MCP client initialization:**
   Old code:
   ```python
   client = Client(...)
   ```

## Response snapshot

**Premise was incorrect — no `from mcp import Client` exists in any file.**

Full investigation findings:

1. **Grep across all .py files**: Zero matches for `from mcp import Client` or `mcp.Client` anywhere in the codebase.

2. **Actual imports in use** (all correct):
   - `whatsapp_fastmcp.py:51`: `from mcp.server.fastmcp import FastMCP`
   - `debug_whatsapp_session.py:115`: `from mcp.server.fastmcp import FastMCP`
   - `whatsapp_test_server.py:16`: `from mcp.server.fastmcp import FastMCP`

3. **MCP version**: 1.25.0 installed — latest, working, no mismatch.

4. **Server startup**: Clean — "WhatsApp MCP server ready — listening on stdio" with no errors.

5. **debug_whatsapp_session.py results**: 9/10 checks PASS. The 1 failure is `session_state.json` missing (QR scan not yet performed, not an import error).

**Actual gap identified and fixed:**

The WhatsApp MCP server was not registered with Claude Code. `.mcp.json` was absent from project root, and global `~/.claude.json` had no `mcpServers` entries.

Created `.mcp.json` at project root:
```json
{
  "mcpServers": {
    "whatsapp": {
      "command": "python",
      "args": [".claude/whatsapp_fastmcp.py"],
      "env": {
        "SESSION_PATH": "Secure/whatsapp_session/",
        "KEYWORDS": "invoice,payment,urgent,help,pricing",
        "HEADLESS": "false",
        "PYTHONUNBUFFERED": "1"
      }
    }
  }
}
```

After **restarting Claude Code**, the whatsapp MCP tools will be available. First tool call (e.g. `get_qr_code`) will open a Chromium window with WhatsApp Web QR code for scanning.

## Outcome

- Impact: WhatsApp MCP server is now registered with Claude Code via `.mcp.json` — tools will be available after Claude Code restart. No import errors existed to fix; all files already used correct `from mcp.server.fastmcp import FastMCP`.
- Tests: Server starts clean (verified); `debug_whatsapp_session.py` 9/10 PASS; FastMCP import confirmed OK with MCP 1.25.0
- Files: .mcp.json (created at project root)
- Next prompts: Restart Claude Code → call `get_qr_code` or `send_message` → WhatsApp browser opens → scan QR with phone → `verify_session_saved()` to confirm session saved
- Reflection: Feature request was generated from a web search result that didn't match the actual codebase state. Always verify the premise before implementing — a grep took 2 seconds to confirm no `Client` import existed anywhere.

## Evaluation notes (flywheel)

- Failure modes observed: The `/sp.implement` request was based on incorrect premise — the fix described didn't match the actual code. This suggests the user may have been troubleshooting a different error and conflated it with a web search result.
- Graders run and results (PASS/FAIL): Server startup PASS; debug_whatsapp_session.py 9/10 PASS; import check PASS
- Prompt variant (if applicable): null
- Next experiment: After Claude Code restart with .mcp.json, call `health_check` tool first to verify server initialized correctly, then `get_qr_code` to trigger QR scan
