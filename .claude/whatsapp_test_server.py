"""
WhatsApp MCP Test Server - Minimal version without Playwright.

Purpose: Verify that FastMCP server binds to port 8000 correctly
and responds to MCP protocol messages without Playwright dependencies.

Usage:
    python .claude/whatsapp_test_server.py
"""

import logging
import os
import sys
from datetime import datetime

from mcp.server.fastmcp import FastMCP

LOG_DIR = os.path.join(os.path.dirname(__file__), "..", "Logs")
LOG_FILE = os.path.join(LOG_DIR, "actions.log")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [WhatsApp-Test-MCP] %(levelname)s %(message)s",
)
logger = logging.getLogger("whatsapp_test_mcp")


def log_action(action: str, target: str, status: str) -> None:
    os.makedirs(LOG_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    entry = f"{ts} | {action} | {target} | {status}\n"
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(entry)
    except OSError as exc:
        logger.warning("Failed to write to actions.log: %s", exc)


mcp = FastMCP("whatsapp-test")


@mcp.tool()
async def health_check() -> dict:
    """Return server health status."""
    return {
        "status": "ok",
        "server": "whatsapp-test-mcp",
        "timestamp": datetime.now().isoformat(),
        "playwright": "not_loaded",
    }


@mcp.tool()
async def echo(message: str) -> dict:
    """Echo a message back — used for connectivity testing."""
    return {"echo": message, "timestamp": datetime.now().isoformat()}


if __name__ == "__main__":
    logger.info("Starting WhatsApp Test MCP server (no Playwright)...")
    log_action("WHATSAPP_TEST", "Server", "STARTING")
    try:
        logger.info("Server binding to stdio transport...")
        log_action("WHATSAPP_TEST", "Server", "BOUND")
        mcp.run()
    except Exception as exc:
        logger.error("Server failed to start: %s", exc)
        log_action("WHATSAPP_TEST", "Server", f"FAIL: {exc}")
        sys.exit(1)
