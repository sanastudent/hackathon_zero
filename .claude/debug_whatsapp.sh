#!/usr/bin/env bash
# WhatsApp MCP Server Debug Script (Bash)
# Tests server connectivity and reports status

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

echo "========================================"
echo " WhatsApp MCP Server Diagnostics"
echo "========================================"
echo ""

PASS=0
FAIL=0
WARN=0

ok()   { echo "  OK: $1"; ((PASS++)); }
fail() { echo "  FAIL: $1"; ((FAIL++)); }
warn() { echo "  WARN: $1"; ((WARN++)); }

# 1. Check Python
echo "[1/6] Checking Python..."
if command -v python3 &>/dev/null; then
    PY=python3
elif command -v python &>/dev/null; then
    PY=python
else
    fail "Python not found in PATH"
    exit 1
fi
PY_VER=$($PY --version 2>&1)
ok "$PY_VER"

# 2. Check MCP package
echo "[2/6] Checking mcp[cli] package..."
if $PY -c "import mcp; print(mcp.__version__)" 2>/dev/null; then
    ok "mcp package installed"
else
    fail "mcp package not installed. Fix: pip install 'mcp[cli]'"
fi

# 3. Check Playwright
echo "[3/6] Checking Playwright..."
if $PY -c "import playwright; print('installed')" 2>/dev/null; then
    ok "Playwright installed"
else
    warn "Playwright not installed. Fix: pip install playwright && playwright install chromium"
fi

# 4. Check session directory
echo "[4/6] Checking session directory..."
SESSION_PATH="$PROJECT_ROOT/Secure/whatsapp_session"
if [ -d "$SESSION_PATH" ]; then
    FILE_COUNT=$(find "$SESSION_PATH" -type f 2>/dev/null | wc -l)
    ok "Session dir exists ($FILE_COUNT files)"
else
    warn "Session dir does not exist (will be created on first run)"
fi

# 5. Check mcp_config.json
echo "[5/6] Checking MCP config..."
CONFIG_PATH="$SCRIPT_DIR/mcp_config.json"
if [ -f "$CONFIG_PATH" ]; then
    if $PY -c "import json; json.load(open('$CONFIG_PATH'))" 2>/dev/null; then
        if $PY -c "import json; c=json.load(open('$CONFIG_PATH')); assert 'whatsapp' in c['mcpServers']" 2>/dev/null; then
            ok "WhatsApp server configured in mcp_config.json"
        else
            warn "No whatsapp entry in mcpServers"
        fi
    else
        fail "Invalid JSON in mcp_config.json"
    fi
else
    fail "mcp_config.json not found"
fi

# 6. Check server script
echo "[6/6] Checking server script..."
SERVER_PATH="$SCRIPT_DIR/whatsapp_fastmcp.py"
if [ -f "$SERVER_PATH" ]; then
    ok "whatsapp_fastmcp.py exists"
    if $PY -c "import py_compile; py_compile.compile('$SERVER_PATH', doraise=True)" 2>/dev/null; then
        ok "No syntax errors"
    else
        fail "Syntax error in server script"
    fi
else
    fail "whatsapp_fastmcp.py not found"
fi

echo ""
echo "========================================"
echo " Results: $PASS passed, $FAIL failed, $WARN warnings"
echo "========================================"
