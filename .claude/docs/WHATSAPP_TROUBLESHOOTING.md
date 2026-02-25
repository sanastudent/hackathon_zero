# WhatsApp MCP Server — Troubleshooting Guide

## Quick Start

### Prerequisites

```bash
pip install "mcp[cli]" playwright
playwright install chromium
```

### Start the Server

The server runs via stdio (standard MCP transport). Claude Code launches it automatically using `.claude/mcp_config.json`.

To test manually:

```bash
python .claude/whatsapp_fastmcp.py
```

### Run Diagnostics

```powershell
# PowerShell (Windows)
powershell -ExecutionPolicy Bypass -File .claude/debug_whatsapp.ps1

# Bash
bash .claude/debug_whatsapp.sh
```

---

## Common Issues and Solutions

### 1. "EOF while parsing a value" JSON Error

**Root Cause**: Log messages were written to stdout, corrupting the MCP JSON-RPC protocol stream. The MCP client reads stdout expecting valid JSON-RPC messages, and any non-JSON text causes parse failures.

**Fix Applied**: All logging now goes to **stderr** and **file** only. `logger.propagate = False` prevents the root logger from accidentally writing to stdout.

**If it recurs**: Check that no `print()` statements exist in the server code — use `logger.info()` instead.

### 2. Server Won't Start / Port Binding Failure

**Root Cause**: The MCP protocol uses **stdio** transport, not HTTP ports. There is no port 8000 to bind — the "port binding" confusion comes from mixing up MCP stdio with HTTP servers.

**How It Works**: Claude Code spawns the server as a subprocess, communicating via stdin/stdout JSON-RPC messages. No network port is needed.

**If you need HTTP**: Use `mcp.run(transport="sse")` instead of `mcp.run()` to serve over HTTP/SSE, but this is not the standard Claude Code MCP transport.

### 3. Playwright Not Installed

**Symptoms**: `health_check` returns `"playwright_installed": false`

**Fix**:

```bash
pip install playwright
playwright install chromium
```

**Note**: The server starts and responds to MCP calls even without Playwright. Browser-dependent tools (`check_unread_messages`, `send_message`, etc.) will return error messages rather than crashing the server.

### 4. Chromium Browser Won't Launch

**Symptoms**: Tools return `"Chromium launch failed"` errors

**Possible causes**:
- Chromium not installed: `playwright install chromium`
- Session directory permissions: Check `Secure/whatsapp_session/` is writable
- Another browser instance using the session: Close other Chromium instances using the same profile

### 5. QR Code Not Displaying

**Symptoms**: `AWAITING_QR_SCAN` in logs, no QR visible

**Fix**: Set `HEADLESS=false` in `.claude/mcp_config.json` (this is the default). When headless is false, Chromium opens a visible window where you can scan the QR code.

**After scanning**: The session is saved to `Secure/whatsapp_session/` and persists across restarts.

### 6. Session Expired / Re-login Required

**Symptoms**: Previously working server now shows QR code again

**Fix**: WhatsApp Web sessions expire periodically. Simply scan the QR code again. To force a fresh session, delete `Secure/whatsapp_session/` and restart.

### 7. MCP Config Not Found

**Symptoms**: Claude Code doesn't see WhatsApp tools

**Fix**: Verify `.claude/mcp_config.json` contains the whatsapp entry:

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

---

## Architecture

```
Claude Code  <--stdio JSON-RPC-->  whatsapp_fastmcp.py  <--Playwright-->  WhatsApp Web
                                         |
                                         v
                                   Logs/actions.log (audit)
                                   Secure/whatsapp_session/ (browser state)
```

- **Transport**: stdio (not HTTP)
- **Browser**: Playwright Chromium with persistent context
- **Session**: Saved in `Secure/whatsapp_session/` (gitignored)
- **Logging**: stderr + `Logs/actions.log` (never stdout)

## Tools Available

| Tool | Description | Requires Playwright |
|------|-------------|-------------------|
| `health_check` | Server status and diagnostics | No |
| `check_unread_messages` | List unread WhatsApp chats | Yes |
| `monitor_keywords` | Scan messages for keyword matches | Yes |
| `send_message` | Send a message (requires approval) | Yes |

## Log Locations

- **Server logs**: stderr (visible in Claude Code debug output)
- **Action audit**: `Logs/actions.log`
- **Browser console**: Visible in Chromium window when `HEADLESS=false`
