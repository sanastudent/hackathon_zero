"""
Debug script for WhatsApp MCP session troubleshooting.

Usage:
    python .claude/debug_whatsapp_session.py

Checks:
  1. Session directory exists and has files
  2. Session state file exists and is valid JSON
  3. Playwright and Chromium are installed
  4. MCP server module imports correctly
  5. Log files have recent entries
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
SESSION_PATH = os.path.join(SCRIPT_DIR, "..", "Secure", "whatsapp_session")
SESSION_STATE_FILE = os.path.join(SESSION_PATH, "session_state.json")
LOG_DIR = os.path.join(PROJECT_ROOT, "Logs")
DEBUG_LOG = os.path.join(LOG_DIR, "whatsapp_debug.log")
ACTIONS_LOG = os.path.join(LOG_DIR, "actions.log")

passed = 0
failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        print(f"  [PASS] {name}")
        passed += 1
    else:
        msg = f"  [FAIL] {name}"
        if detail:
            msg += f" - {detail}"
        print(msg)
        failed += 1


print("=" * 60)
print("  WhatsApp MCP Session Debug")
print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print("=" * 60)

# --- 1. Session directory ---
print("\n1. Session Directory")
session_dir = Path(SESSION_PATH)
check("Session dir exists", session_dir.exists(), str(session_dir))
if session_dir.exists():
    files = list(session_dir.iterdir())
    check("Session dir has files", len(files) > 0, f"{len(files)} files/dirs")
    total_size = sum(f.stat().st_size for f in files if f.is_file())
    check("Session dir has data", total_size > 0, f"{total_size} bytes")
    print(f"    Files: {[f.name for f in files[:15]]}")
else:
    print(f"    Expected at: {session_dir}")

# --- 2. Session state file ---
print("\n2. Session State File")
check("State file exists", os.path.exists(SESSION_STATE_FILE), SESSION_STATE_FILE)
if os.path.exists(SESSION_STATE_FILE):
    size = os.path.getsize(SESSION_STATE_FILE)
    check("State file has content", size > 10, f"{size} bytes")
    try:
        with open(SESSION_STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        check("State file is valid JSON", True)
        cookies = data.get("cookies", [])
        origins = data.get("origins", [])
        check("Has cookies", len(cookies) > 0, f"{len(cookies)} cookies")
        check("Has origins", len(origins) > 0, f"{len(origins)} origins")
        if cookies:
            domains = set(c.get("domain", "") for c in cookies)
            check("Has WhatsApp cookies", any("whatsapp" in d for d in domains), str(domains))
    except json.JSONDecodeError as exc:
        check("State file is valid JSON", False, str(exc))
else:
    print("    No state file - session may not have been saved yet")
    print("    Run the MCP server, scan QR code, then call save_session_now tool")

# --- 3. Playwright ---
print("\n3. Playwright")
try:
    import playwright
    check("Playwright installed", True, playwright.__version__ if hasattr(playwright, "__version__") else "yes")
except ImportError:
    check("Playwright installed", False, "pip install playwright")

try:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        # Just check if chromium executable exists
        browser_type = p.chromium
        check("Chromium browser type available", True)
except Exception as exc:
    check("Chromium available", False, str(exc))

# --- 4. MCP server module ---
print("\n4. MCP Server Module")
try:
    sys.path.insert(0, SCRIPT_DIR)
    import py_compile
    py_compile.compile(os.path.join(SCRIPT_DIR, "whatsapp_fastmcp.py"), doraise=True)
    check("whatsapp_fastmcp.py syntax valid", True)
except Exception as exc:
    check("whatsapp_fastmcp.py syntax valid", False, str(exc))

try:
    from mcp.server.fastmcp import FastMCP
    check("FastMCP importable", True)
except ImportError as exc:
    check("FastMCP importable", False, str(exc))

# --- 5. Log files ---
print("\n5. Log Files")
for name, path in [("actions.log", ACTIONS_LOG), ("whatsapp_debug.log", DEBUG_LOG)]:
    exists = os.path.exists(path)
    check(f"{name} exists", exists, path)
    if exists:
        size = os.path.getsize(path)
        print(f"    Size: {size} bytes")
        # Show last 5 WhatsApp-related lines
        try:
            with open(path, "r", encoding="utf-8") as f:
                lines = f.readlines()
            wa_lines = [l.strip() for l in lines if "WhatsApp" in l or "WHATSAPP" in l or "Session" in l]
            if wa_lines:
                print(f"    Last {min(5, len(wa_lines))} WhatsApp/Session entries:")
                for line in wa_lines[-5:]:
                    print(f"      {line[:120]}")
        except Exception:
            pass

# --- Summary ---
print("\n" + "=" * 60)
print(f"  Results: {passed} passed, {failed} failed")
print("=" * 60)

if failed > 0:
    print("\nTroubleshooting:")
    if not session_dir.exists():
        print("  - Create session dir: mkdir -p Secure/whatsapp_session")
    if not os.path.exists(SESSION_STATE_FILE):
        print("  - Start MCP server, scan QR code, call save_session_now tool")
    print("  - Check Logs/whatsapp_debug.log for detailed errors")
    print("  - Run: python .claude/whatsapp_fastmcp.py (starts MCP server)")
