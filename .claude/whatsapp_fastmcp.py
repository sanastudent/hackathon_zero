"""
WhatsApp FastMCP Server for Silver Tier AI Employee.

Provides MCP tools for WhatsApp Web automation via Playwright:
  - health_check: Verify server is running and check Playwright status
  - check_unread_messages: List unread WhatsApp messages
  - monitor_keywords: Scan messages for keyword matches
  - monitor_connection_status: Check connection health, auto-reconnect if dropped
  - send_message: Send a message (requires human approval)
  - debug_session: Full session diagnostics
  - save_session_now: Force-save current session
  - get_session_status: Session status summary

Dependencies:
  pip install "mcp[cli]" playwright
  playwright install chromium

Session stored in Secure/whatsapp_session/ for persistent login.

Fixes applied:
  - Logging redirected to stderr + file (never stdout) to prevent JSON-RPC corruption
  - Playwright lazy-initialized on first tool call, not at server startup
  - Playwright instance persisted globally across reconnects (no duplicate engines)
  - Graceful error handling for missing Playwright/Chromium
  - Health check tool for connectivity verification
  - Session directory auto-created before Playwright launch
  - BrowserContext 'close' event handler: auto-reconnects after unexpected close
  - Session save uses 3-attempt retry with atomic write (tmp file + os.replace)
  - 30-second connection health monitor (2-level: browser + WhatsApp chat-list selector)
  - monitor_connection_status() MCP tool for on-demand status + reconnect trigger
  - CONNECTION_MONITOR_INTERVAL env var configures health check interval (default 30s)
  - JS keepalive heartbeat every 10s: overrides document.hidden, dispatches visibility events
    to prevent Chromium throttling the WhatsApp Web WebSocket (KEEPALIVE_INTERVAL env var)
  - Exponential backoff reconnect: 2s,4s,8s,16s,32s cap, up to 5 attempts (RECONNECT_* env vars)
  - _save_and_verify_session(): 5-attempt cookie verification after QR scan (auto-retry)
  - 3s cookie settle wait before save (WhatsApp needs time to set all session cookies)
  - add_init_script(): visibility override injected at page-load level (survives navigation)
  - File integrity check: session_state.json must be >100 bytes to be treated as valid
  - 5 extra Chrome flags for window visibility management (--disable-hang-monitor, etc.)
  - _wait_for_qr_scan_and_save(): 4-method QR detection with per-poll INFO logging
      (chat-list, canvas-disappear, url-change, side-element+no-canvas)
  - trigger_save_after_scan() MCP tool: manual save regardless of auto-detection
  - 60-second post-navigation polling loop (every 2s) with full selector logging
  - 5-second settle delay after each detection before calling _save_and_verify_session
  - Visual confirmation logs to stderr: "QR SCAN DETECTED", "Session saved with X cookies", etc.
  - Auto-save fallback command printed to stderr if 5-attempt save fails
  - _clear_stale_locks(): removes lockfile/SingletonLock/etc. before each launch (fixes exitCode=21)
  - Pre-launch write permission check for session directory
  - Four-attempt launch: Chromium-full -> Chromium-minimal -> Chrome(channel) -> Edge(channel)
  - Chromium executable path + existence logged before every launch attempt
  - Exact exception type+message logged on each launch failure
  - diagnose_browser_launch() MCP tool: checks Playwright, Chromium, locks, Chrome processes
  - Background keyword polling: auto-polls for keyword matches every KEYWORD_POLL_INTERVAL (5min)
    Creates task files in Needs_Action/ automatically without external calls
  - diagnose_whatsapp_status() MCP tool: full session+connection+keyword status
  - force_message_check() MCP tool: manually trigger keyword poll + file creation
  - reset_whatsapp_connection() MCP tool: page refresh to unstick broken session
  - test_message_detection() MCP tool: creates synthetic test file in Needs_Action/
"""

import asyncio
import json
import logging
import os
import sys
import traceback
from datetime import datetime
from pathlib import Path

from mcp.server.fastmcp import FastMCP

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
# Resolve to absolute normalized path — eliminates ".." segments that can confuse
# Windows file operations and logging (e.g. "..\Secure" → "C:\...\Secure")
SESSION_PATH = os.path.normpath(os.path.abspath(
    os.environ.get(
        "SESSION_PATH",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Secure", "whatsapp_session"),
    )
))
KEYWORDS = [
    k.strip()
    for k in os.environ.get("KEYWORDS", "invoice,payment,urgent,help,pricing").split(",")
    if k.strip()
]
HEADLESS = os.environ.get("HEADLESS", "false").lower() == "true"
LOG_DIR = os.path.join(os.path.dirname(__file__), "..", "Logs")
LOG_FILE = os.path.join(LOG_DIR, "actions.log")

# ---------------------------------------------------------------------------
# Logging — CRITICAL: only write to stderr and file, NEVER stdout.
# stdout is reserved for MCP JSON-RPC protocol messages. Writing anything
# else to stdout causes "EOF while parsing a value" JSON errors.
# ---------------------------------------------------------------------------
os.makedirs(LOG_DIR, exist_ok=True)

_log_formatter = logging.Formatter("%(asctime)s [WhatsApp-MCP] %(levelname)s %(message)s")

# stderr handler (safe — MCP reads stdout only)
_stderr_handler = logging.StreamHandler(sys.stderr)
_stderr_handler.setFormatter(_log_formatter)

# file handler
try:
    _file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    _file_handler.setFormatter(_log_formatter)
except OSError:
    _file_handler = None

logger = logging.getLogger("whatsapp_mcp")
logger.setLevel(logging.DEBUG)
logger.addHandler(_stderr_handler)
if _file_handler:
    logger.addHandler(_file_handler)

# Dedicated debug log for session troubleshooting
_DEBUG_LOG = os.path.join(LOG_DIR, "whatsapp_debug.log")
try:
    _debug_handler = logging.FileHandler(_DEBUG_LOG, encoding="utf-8")
    _debug_handler.setFormatter(logging.Formatter(
        "%(asctime)s.%(msecs)03d [%(levelname)s] %(funcName)s:%(lineno)d %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    ))
    _debug_handler.setLevel(logging.DEBUG)
    logger.addHandler(_debug_handler)
except OSError:
    pass

# Prevent propagation to root logger (which may have a stdout handler)
logger.propagate = False


def log_action(action: str, target: str, status: str, external_id: str = "") -> None:
    """Append a line to Logs/actions.log in the Silver Tier extended format."""
    os.makedirs(LOG_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    entry = f"{ts} | {action} | {target} | {status}"
    if external_id:
        entry += f" | {external_id}"
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(entry + "\n")
    except OSError as exc:
        logger.warning("Failed to write to actions.log: %s", exc)


# ---------------------------------------------------------------------------
# Playwright browser management (lazy initialization)
# ---------------------------------------------------------------------------
_browser = None
_page = None
_playwright_available = None  # None = not checked, True/False = result
_playwright_instance = None  # Persistent Playwright engine (reused across reconnects)
_last_session_save: float = 0.0  # timestamp of last successful session save
_periodic_save_task = None  # asyncio.Task for background periodic saves
_connection_monitor_task = None  # asyncio.Task for 30s health checks
_keepalive_task = None  # asyncio.Task for JS heartbeat to keep WebSocket alive
_reconnecting = False  # Guard: prevent concurrent reconnection attempts
_reconnect_attempt = 0  # Current exponential backoff attempt number
_keyword_polling_task = None  # asyncio.Task for background keyword polls
_chat_list_missing_since: float = 0.0  # Timestamp when chat-list was first found missing
_last_message_check_time: float = 0.0  # Timestamp of last message check call
_chat_list_missing_since: float = 0.0  # Timestamp when chat-list was first found missing
_last_message_check_time: float = 0.0  # Timestamp of last monitor_keywords/message check call
SESSION_SAVE_INTERVAL = int(os.environ.get("SESSION_SAVE_INTERVAL", "120"))  # seconds (default 2 min)
CONNECTION_MONITOR_INTERVAL = int(os.environ.get("CONNECTION_MONITOR_INTERVAL", "30"))  # seconds
KEEPALIVE_INTERVAL = int(os.environ.get("KEEPALIVE_INTERVAL", "10"))  # seconds between JS heartbeats
KEYWORD_POLL_INTERVAL = int(os.environ.get("KEYWORD_POLL_INTERVAL", "300"))  # seconds between keyword polls (default 5 min)
RECONNECT_BASE_DELAY = int(os.environ.get("RECONNECT_BASE_DELAY", "2"))  # seconds base for backoff
RECONNECT_MAX_DELAY = int(os.environ.get("RECONNECT_MAX_DELAY", "60"))  # seconds cap
RECONNECT_MAX_ATTEMPTS = int(os.environ.get("RECONNECT_MAX_ATTEMPTS", "5"))   # give up after N tries
AUTO_INIT_BROWSER = os.environ.get("AUTO_INIT_BROWSER", "false").lower() == "true"
SESSION_STATE_FILE = os.path.join(SESSION_PATH, "session_state.json")


def _check_playwright() -> bool:
    """Check if playwright is importable without launching anything."""
    global _playwright_available
    if _playwright_available is not None:
        return _playwright_available
    try:
        import playwright  # noqa: F401
        _playwright_available = True
        logger.info("Playwright package found")
    except ImportError:
        _playwright_available = False
        logger.warning("Playwright package not installed. Install with: pip install playwright && playwright install chromium")
    return _playwright_available


def _has_existing_session() -> bool:
    """Check if a saved session exists on disk (valid file with WhatsApp cookies).

    Additional checks beyond file existence:
      - File must be > 100 bytes (corrupt/empty files are treated as missing)
      - JSON must parse successfully
      - At least one WhatsApp domain cookie must be present
    """
    if not os.path.exists(SESSION_STATE_FILE):
        return False
    # Guard against corrupt/empty files (< 100 bytes)
    try:
        file_size = os.path.getsize(SESSION_STATE_FILE)
        if file_size < 100:
            logger.warning("Session file too small (%d bytes) — treating as missing", file_size)
            return False
    except OSError:
        return False
    try:
        with open(SESSION_STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        cookies = data.get("cookies", [])
        has_wa = any("whatsapp" in c.get("domain", "") for c in cookies)
        logger.debug("Session file check: %d cookies, whatsapp_cookies=%s, size=%d bytes",
                     len(cookies), has_wa, file_size)
        return has_wa
    except Exception as exc:
        logger.debug("Session file check failed: %s", exc)
        return False


def _kill_conflicting_processes(session_dir: "Path") -> int:
    """Kill Chrome/Chromium processes that are locking the WhatsApp session profile.

    Only kills processes whose command line contains the session directory path
    (i.e., launched with --user-data-dir=<session_dir>).  This avoids killing the
    user's regular Chrome browser.

    Returns the number of processes killed.
    """
    import subprocess as _sp_kill
    import re as _re_kill

    session_str = str(session_dir).replace("\\", "\\\\")
    killed = 0

    for proc_name in ("chrome.exe", "chromium.exe", "msedge.exe"):
        try:
            # Get PID + CommandLine for matching processes
            wmic_out = _sp_kill.check_output(
                ["wmic", "process", "where", f"name='{proc_name}'",
                 "get", "processid,commandline"],
                stderr=_sp_kill.DEVNULL, text=True, timeout=8,
            )
            for line in wmic_out.splitlines():
                line = line.strip()
                if not line or "ProcessId" in line:
                    continue
                # Check if command line references our session dir
                if str(session_dir).lower() in line.lower() or \
                        "ms-playwright" in line.lower():
                    # Extract PID (last whitespace-separated token)
                    parts = line.split()
                    if parts:
                        pid_str = parts[-1]
                        if pid_str.isdigit():
                            try:
                                _sp_kill.run(
                                    ["taskkill", "/F", "/PID", pid_str],
                                    check=True, capture_output=True, timeout=5,
                                )
                                killed += 1
                                logger.info(
                                    "_kill_conflicting_processes: killed %s PID=%s",
                                    proc_name, pid_str,
                                )
                                log_action("WHATSAPP", "Browser", "PROCESS_KILLED",
                                           f"proc:{proc_name},pid:{pid_str}")
                            except Exception as _exc_kill:
                                logger.warning(
                                    "_kill_conflicting_processes: could not kill %s PID=%s: %s",
                                    proc_name, pid_str, _exc_kill,
                                )
        except Exception as _exc_wmic:
            logger.debug("_kill_conflicting_processes: wmic query failed for %s: %s",
                         proc_name, _exc_wmic)

    if killed:
        logger.info("_kill_conflicting_processes: terminated %d conflicting process(es)", killed)
        log_action("WHATSAPP", "Browser", "PROCESSES_KILLED", f"count:{killed}")
    else:
        logger.debug("_kill_conflicting_processes: no conflicting processes found for profile %s",
                     session_dir)
    return killed


def _clear_stale_locks(session_dir: "Path") -> list:
    """Remove stale Chromium lock files that block relaunch after exitCode=21 crashes.

    Chromium writes lockfiles to the profile directory to signal an active instance.
    When Chromium crashes (exitCode=21), these files are NOT cleaned up, causing the
    next launch to fail with "Target page, context or browser has been closed".

    Candidates cleared:
      lockfile           — top-level profile lock (most common cause of exitCode=21)
      Default/lockfile   — default profile lock
      SingletonLock      — Chrome singleton symlink
      SingletonCookie    — Chrome singleton cookie
      SingletonSocket    — Chrome singleton socket

    Returns list of paths successfully removed.
    """
    cleaned = []
    lock_candidates = [
        session_dir / "lockfile",
        session_dir / "Default" / "lockfile",
        session_dir / "SingletonLock",
        session_dir / "SingletonCookie",
        session_dir / "SingletonSocket",
    ]
    for lock_path in lock_candidates:
        if lock_path.exists():
            try:
                lock_path.unlink()
                cleaned.append(str(lock_path))
                logger.info("Cleared stale lock: %s", lock_path)
                log_action("WHATSAPP", "Browser", "LOCK_CLEARED", str(lock_path))
            except OSError as exc:
                logger.warning("Could not clear lock %s: %s", lock_path, exc)
    if cleaned:
        logger.info("Pre-launch cleanup: removed %d stale lock(s): %s", len(cleaned), cleaned)
        log_action("WHATSAPP", "Browser", "LOCKS_CLEARED", f"count:{len(cleaned)}")
    else:
        logger.debug("Pre-launch cleanup: no stale locks found")
    return cleaned


async def _get_page():
    """Return a persistent Playwright page connected to WhatsApp Web.

    Browser launch logic:
      - If no saved session exists, forces headless=False so the user can
        scan the QR code in a visible browser window.
      - If a saved session exists, respects the HEADLESS env var.
      - On launch failure, prints a manual URL fallback to stderr.

    Raises descriptive errors if Playwright is not installed or Chromium
    is not available, rather than crashing the MCP server.
    """
    global _browser, _page, _playwright_instance

    # Check existing page is still alive
    if _page is not None:
        try:
            await _page.title()
            return _page
        except Exception:
            logger.info("Existing page stale, reconnecting...")
            _page = None
            _browser = None

    # Verify playwright is importable
    if not _check_playwright():
        raise RuntimeError(
            "Playwright is not installed. Run: pip install playwright && playwright install chromium"
        )

    # Check session recovery status before launching browser
    recovery = _check_session_recovery()
    if recovery["recoverable"]:
        logger.info("Session should be restored automatically from persistent context")
    else:
        logger.info("No recoverable session: %s", recovery["reason"])

    logger.info("Initializing Playwright browser...")
    log_action("WHATSAPP", "Playwright", "INITIALIZING")

    try:
        from playwright.async_api import async_playwright
    except ImportError as exc:
        logger.error("Failed to import playwright.async_api: %s", exc)
        log_action("WHATSAPP", "Playwright", "IMPORT_FAIL", str(exc))
        raise RuntimeError(f"Playwright import failed: {exc}") from exc

    # Ensure session directory exists
    session_dir = Path(SESSION_PATH)
    try:
        session_dir.mkdir(parents=True, exist_ok=True)
        logger.info("Session directory ready: %s", session_dir)
    except OSError as exc:
        logger.error("Cannot create session directory %s: %s", session_dir, exc)
        log_action("WHATSAPP", "Session", "DIR_FAIL", str(exc))
        raise RuntimeError(f"Cannot create session directory: {exc}") from exc

    # Kill any Chromium processes holding a lock on our session profile (Windows fix).
    # These are processes launched with --user-data-dir=<session_dir> or from ms-playwright.
    # Does NOT kill the user's regular Chrome browser.
    _killed = _kill_conflicting_processes(session_dir)
    if _killed:
        logger.info("Pre-launch: killed %d conflicting process(es) — waiting 1s for cleanup",
                    _killed)
        import time as _time_kill_wait
        _time_kill_wait.sleep(1)  # brief sync wait; browser not started yet so blocking is OK

    # Clear stale Chromium lock files BEFORE launch (primary fix for exitCode=21)
    # exitCode=21 = CHROME_CRASHED; leftover lockfiles cause "has been closed" on relaunch
    _clear_stale_locks(session_dir)

    # Verify directory is writable (permissions check)
    try:
        test_file = session_dir / ".write_test"
        test_file.write_text("ok")
        test_file.unlink()
        logger.debug("Session directory write test: OK")
    except OSError as exc:
        logger.error("Session directory not writable: %s — %s", session_dir, exc)
        log_action("WHATSAPP", "Browser", "DIR_NOT_WRITABLE", str(exc))
        raise RuntimeError(f"Session directory not writable: {session_dir}: {exc}") from exc

    # Determine headless mode: force visible when QR scan is needed
    has_session = _has_existing_session()
    if has_session:
        use_headless = HEADLESS
        logger.info("Existing session found — using headless=%s (from config)", use_headless)
    else:
        use_headless = False
        logger.info("No existing session — forcing headless=False for QR code scan")
    log_action("WHATSAPP", "Browser", "HEADLESS_DECISION",
               f"has_session:{has_session},headless:{use_headless}")

    # Launch (or reuse) Playwright engine
    try:
        if _playwright_instance is None:
            logger.info("Starting Playwright engine...")
            _playwright_instance = await async_playwright().start()
            logger.info("Playwright engine started successfully")
            log_action("WHATSAPP", "Playwright", "STARTED")
        else:
            logger.info("Reusing existing Playwright engine")
            log_action("WHATSAPP", "Playwright", "REUSED")
        pw = _playwright_instance
    except Exception as exc:
        logger.error("Playwright engine failed to start: %s\n%s", exc, traceback.format_exc())
        log_action("WHATSAPP", "Playwright", "ENGINE_FAIL", str(exc))
        _playwright_instance = None
        raise RuntimeError(f"Playwright engine failed: {exc}") from exc

    # Build browser launch args — Windows-optimized set for Playwright + exitCode=21 fix.
    # Flags address GPU compositing crashes, shared-memory limits, and WhatsApp throttling.
    launch_args_full = [
        "--no-sandbox",                              # Required on Windows in automation
        "--disable-gpu",                             # Prevents GPU crash (exitCode=21 fix)
        "--disable-gpu-compositing",                 # Disable GPU compositing (Windows crash fix)
        "--disable-software-rasterizer",             # Prevent software rasterizer fallback crash
        "--disable-dev-shm-usage",                   # Avoid /dev/shm exhaustion (Windows)
        "--disable-setuid-sandbox",                  # Disable setuid sandbox (not needed on Win)
        "--disable-blink-features=AutomationControlled",   # Stealth mode
        "--no-first-run",                            # Skip first-run wizard
        "--no-default-browser-check",                # Skip default browser dialog
        "--window-size=1280,900",                    # Fixed window size for WhatsApp Web layout
        "--disable-features=TranslateUI,BlinkGenPropertyTrees,CalculateNativeWinOcclusion",
        # Anti-throttling: prevents WhatsApp WebSocket from disconnecting when window is hidden
        "--disable-background-timer-throttling",
        "--disable-renderer-backgrounding",
        "--disable-backgrounding-occluded-windows",
    ]
    # Absolute minimal args for fallback attempt (if full args cause crash)
    launch_args_minimal = [
        "--no-sandbox",
        "--disable-gpu",
        "--disable-gpu-compositing",
        "--disable-dev-shm-usage",
        "--disable-blink-features=AutomationControlled",
        "--no-first-run",
        "--no-default-browser-check",
    ]
    if not use_headless:
        for arg_set in [launch_args_minimal]:
            arg_set.extend(["--window-size=1280,900", "--window-position=100,100"])

    # Log Chromium version/path before launch (diagnostic item 2)
    try:
        chromium_exe = pw.chromium.executable_path
        chromium_exists = os.path.exists(chromium_exe)
        logger.info("Chromium executable: %s (exists=%s)", chromium_exe, chromium_exists)
        log_action("WHATSAPP", "Browser", "CHROMIUM_PATH",
                   f"path:{chromium_exe},exists:{chromium_exists}")
        if not chromium_exists:
            logger.warning("Chromium binary not found — run: playwright install chromium")
            print("\n[WhatsApp] Chromium not found. Run: playwright install chromium\n",
                  file=sys.stderr)
    except Exception as _ve:
        logger.warning("Could not determine Chromium executable path: %s", _ve)

    # Four-attempt launch strategy (Chromium bundled -> Chrome -> Edge):
    #   1. Bundled Chromium + full anti-throttling args
    #   2. Bundled Chromium + minimal args     (exitCode=21 flag-conflict fallback)
    #   3. System Chrome   + minimal args     (channel fallback if Playwright Chromium broken)
    #   4. System Edge     + minimal args     (last resort on Windows)
    # Each attempt clears locks before trying.
    launch_attempts = [
        ("chromium-full",    None,       launch_args_full),
        ("chromium-minimal", None,       launch_args_minimal),
        ("chrome",           "chrome",   launch_args_minimal),
        ("msedge",           "msedge",   launch_args_minimal),
    ]

    last_exc = None
    for attempt_label, channel, attempt_args in launch_attempts:
        logger.info("Launching browser (strategy=%s, channel=%s, headless=%s)...",
                    attempt_label, channel or "bundled", use_headless)
        logger.info("  user_data_dir: %s", session_dir)
        logger.info("  args (%d flags): %s", len(attempt_args), attempt_args)
        log_action("WHATSAPP", "Browser", "LAUNCHING",
                   f"strategy:{attempt_label},channel:{channel or 'bundled'},"
                   f"headless:{use_headless},flags:{len(attempt_args)}")

        try:
            launch_kwargs = dict(
                user_data_dir=str(session_dir),
                headless=use_headless,
                args=attempt_args,
                viewport={"width": 1280, "height": 900} if not use_headless else None,
            )
            if channel is not None:
                launch_kwargs["channel"] = channel

            import time as _time_launch
            _t0 = _time_launch.time()
            _browser = await pw.chromium.launch_persistent_context(**launch_kwargs)
            _elapsed_ms = int((_time_launch.time() - _t0) * 1000)
            logger.info("Browser launched OK (strategy=%s, channel=%s, headless=%s, profile=%s, elapsed=%dms)",
                        attempt_label, channel or "bundled", use_headless, session_dir, _elapsed_ms)
            log_action("WHATSAPP", "Browser", "LAUNCHED",
                       f"strategy:{attempt_label},channel:{channel or 'bundled'},"
                       f"headless:{use_headless},elapsed_ms:{_elapsed_ms}")

            # Register close event handler to detect unexpected context closure
            _browser.on("close", _on_context_closed)
            logger.info("Browser context close handler registered")
            last_exc = None
            break  # Success — no more attempts needed

        except Exception as exc:
            last_exc = exc
            # Log the exact error type and message for diagnostics (item 5)
            exc_type = type(exc).__name__
            exc_msg = str(exc)
            # Try to extract exitCode from error message (e.g. "exitCode=21")
            import re as _re_exc
            _exit_code_m = _re_exc.search(r"exitCode[=:](\d+)", exc_msg)
            _exit_code = _exit_code_m.group(1) if _exit_code_m else "?"
            logger.error(
                "Browser launch failed (strategy=%s, channel=%s, exitCode=%s): "
                "[%s] %s\nTraceback:\n%s",
                attempt_label, channel or "bundled", _exit_code,
                exc_type, exc_msg, traceback.format_exc()
            )
            log_action("WHATSAPP", "Browser",
                       f"LAUNCH_FAIL_{attempt_label.upper().replace('-', '_')}",
                       f"type:{exc_type},exitCode:{_exit_code},msg:{exc_msg[:200]}")

            # Clear locks before next attempt (crash may have recreated them)
            _clear_stale_locks(session_dir)

    if last_exc is not None:
        # All 4 launch attempts failed — print full diagnostics
        exc = last_exc
        print(
            "\n" + "=" * 60 + "\n"
            "  BROWSER LAUNCH FAILED (all 4 strategies tried)\n"
            "  Tried: bundled-Chromium-full, bundled-Chromium-minimal, Chrome, Edge\n"
            "  " + "=" * 56 + "\n"
            f"  Last error: [{type(exc).__name__}] {exc}\n\n"
            "  Common fixes for exitCode=21 on Windows:\n"
            "  1. Run: playwright install chromium\n"
            "  2. Close all open Chrome/Chromium windows\n"
            "  3. Delete lock files in: " + str(session_dir) + "\n"
            "     (lockfile, SingletonLock, SingletonCookie, SingletonSocket)\n"
            "  4. Install Chrome: https://www.google.com/chrome/\n\n"
            "  Manual workaround:\n"
            "  1. Open Chrome: https://web.whatsapp.com\n"
            "  2. Scan QR code with your phone\n"
            "  3. Then call save_session_now to persist the session\n"
            "=" * 60,
            file=sys.stderr,
        )
        log_action("WHATSAPP", "Browser", "ALL_LAUNCH_ATTEMPTS_FAILED",
                   f"type:{type(exc).__name__},msg:{str(exc)[:200]}")

        raise RuntimeError(
            f"Browser launch failed after all 4 strategies [{type(exc).__name__}]: {exc}. "
            "Run 'playwright install chromium', close other Chrome windows, "
            "delete lockfile in session dir, or install Chrome/Edge and retry."
        ) from exc

    _page = _browser.pages[0] if _browser.pages else await _browser.new_page()
    logger.info("Browser page ready (url=%s)", _page.url)

    # ── Post-launch DOM status diagnostic ─────────────────────────────────────
    try:
        _pg_title = await _page.title()
        _pg_url = _page.url
        _pg_ready = await _page.evaluate("() => document.readyState")
        _chat_el = await _page.query_selector('div[data-testid="chat-list"]')
        _qr_el = await _page.query_selector('canvas')
        logger.info(
            "Post-launch page status: title=%r url=%s readyState=%s "
            "chat-list=%s QR-canvas=%s",
            _pg_title, _pg_url, _pg_ready,
            "PRESENT" if _chat_el else "absent",
            "PRESENT" if _qr_el else "absent",
        )
        log_action("WHATSAPP", "Browser", "PAGE_STATUS",
                   f"title:{_pg_title[:40]},readyState:{_pg_ready},"
                   f"chat_list:{'yes' if _chat_el else 'no'},"
                   f"qr:{'yes' if _qr_el else 'no'}")
    except Exception as _exc_dom:
        logger.debug("Post-launch DOM status check failed: %s", _exc_dom)

    # ── Profile directory contents log ───────────────────────────────────────
    # Verify launch_persistent_context is using the correct user_data_dir and
    # that Chromium is actually writing profile files to disk.
    try:
        _prof_dir = Path(SESSION_PATH)
        _prof_top = [(p.name, p.stat().st_size if p.is_file() else "(dir)")
                     for p in sorted(_prof_dir.iterdir())] if _prof_dir.exists() else []
        logger.info("Profile dir contents (%d entries): %s", len(_prof_top), _prof_top[:15])
        # Check for Chromium's native cookies file (confirms profile is being written)
        _cookies_file = _prof_dir / "Default" / "Cookies"
        _net_cookies = _prof_dir / "Default" / "Network" / "Cookies"
        if _cookies_file.exists():
            logger.info("Chromium Cookies file: %s (%d bytes)", _cookies_file, _cookies_file.stat().st_size)
        elif _net_cookies.exists():
            logger.info("Chromium Network/Cookies file: %s (%d bytes)", _net_cookies, _net_cookies.stat().st_size)
        else:
            logger.warning("Chromium Cookies file not found in profile — "
                           "may indicate profile not persisting (user_data_dir=%s)", _prof_dir)
        log_action("WHATSAPP", "Browser", "PROFILE_DIR_CHECK",
                   f"entries:{len(_prof_top)},cookies_file:{'yes' if (_cookies_file.exists() or _net_cookies.exists()) else 'no'}")
    except Exception as _exc_prof:
        logger.debug("Profile dir check failed: %s", _exc_prof)

    # Inject visibility override at page-load level (runs before any page JS, survives navigation)
    try:
        await _page.add_init_script(script=_INIT_SCRIPT_VISIBILITY)
        logger.info("Visibility init script injected (document.hidden always returns false)")
        log_action("WHATSAPP", "Browser", "INIT_SCRIPT_INJECTED")
    except Exception as exc:
        logger.warning("Failed to inject init script: %s", exc)

    # Navigate to WhatsApp Web if not already there
    current_url = _page.url
    if "web.whatsapp.com" not in current_url:
        logger.info("Navigating to https://web.whatsapp.com ...")
        log_action("WHATSAPP", "Navigation", "LOADING")
        try:
            await _page.goto("https://web.whatsapp.com", wait_until="domcontentloaded")
            logger.info("Navigation complete — page loaded")
        except Exception as exc:
            logger.error("Failed to navigate to WhatsApp Web: %s", exc)
            log_action("WHATSAPP", "Navigation", "FAIL", str(exc))

            # Print manual URL fallback
            print(
                "\n  Navigation failed. Open manually: https://web.whatsapp.com\n",
                file=sys.stderr,
            )
            raise RuntimeError(f"Cannot reach web.whatsapp.com: {exc}") from exc

        # ── 60-second post-navigation polling loop (Fix 4) ───────────────────
        # Poll every 2 seconds for up to 60 seconds for login indicators.
        # Logs every selector check result (Fix 1: comprehensive logging).
        # If login detected within 60s, auto-save and start background tasks.
        # If not, fall through to QR scan detection (300s).
        import time as _time_postload
        _POSTLOAD_TIMEOUT = 60
        _POSTLOAD_INTERVAL = 2
        _postload_start = _time_postload.monotonic()
        _login_detected_postload = False
        _login_method_postload = None

        logger.info(
            "[postload-poll] Starting 60s login detection loop "
            "(interval=%ds, url=%s)", _POSTLOAD_INTERVAL, _page.url
        )

        _poll_count = 0
        while True:
            _elapsed_pl = _time_postload.monotonic() - _postload_start
            if _elapsed_pl >= _POSTLOAD_TIMEOUT:
                logger.info("[postload-poll] 60s elapsed without login detection")
                break

            _poll_count += 1
            try:
                _pl_url = _page.url
                _pl_chat = await _page.query_selector('[data-testid="chat-list"]')
                _pl_aria = await _page.query_selector('[aria-label="Chat list"]')
                _pl_side = await _page.query_selector('[data-testid="side"]')
                _pl_canvas = await _page.query_selector('canvas[aria-label]')

                logger.info(
                    "[postload-poll] #%d (%.0fs) url=%s chat-list=%s aria-chat=%s "
                    "side=%s qr-canvas=%s",
                    _poll_count, _elapsed_pl, _pl_url,
                    "YES" if _pl_chat else "no",
                    "YES" if _pl_aria else "no",
                    "YES" if _pl_side else "no",
                    "YES" if _pl_canvas else "no",
                )

                if _pl_chat is not None:
                    _login_detected_postload = True
                    _login_method_postload = "chat-list"
                    logger.info(
                        "[postload-poll] LOGIN DETECTED via chat-list at %.0fs", _elapsed_pl
                    )
                    break
                if _pl_side is not None and _pl_canvas is None:
                    # side panel present + no QR canvas = logged in
                    _login_detected_postload = True
                    _login_method_postload = "side-panel+no-canvas"
                    logger.info(
                        "[postload-poll] LOGIN DETECTED via side-panel+no-canvas at %.0fs",
                        _elapsed_pl,
                    )
                    break
            except Exception as _exc_pl:
                logger.debug("[postload-poll] #%d poll error: %s", _poll_count, _exc_pl)

            await asyncio.sleep(_POSTLOAD_INTERVAL)

        if _login_detected_postload:
            logger.info(
                "WhatsApp Web loaded - session active (method=%s).", _login_method_postload
            )
            log_action("WHATSAPP", "Session", "CONNECTED", f"method:{_login_method_postload}")

            # Auto-save session immediately after login (wait 3s for cookies to settle)
            logger.info("Session connected — auto-saving after 3s cookie settle delay...")
            log_action("WHATSAPP", "Session", "POST_LOGIN_SAVE_STARTING")
            verify = await _save_and_verify_session(
                wait_before_save=3, max_attempts=5, min_cookies=3, label="post-login"
            )
            _login_cookies = verify.get("cookies_count", 0)
            logger.info("Session auto-saved after login: cookies=%d, size=%d bytes, ok=%s",
                        _login_cookies, verify.get("file_size", 0),
                        verify.get("verified", False))
            if _login_cookies < 10:
                logger.warning(
                    "Post-login cookie count %d < 10 (ideal). "
                    "Retrying save in 5s to collect remaining cookies...", _login_cookies,
                )
                log_action("WHATSAPP", "Session", "LOGIN_LOW_COOKIE_RETRY",
                           f"cookies:{_login_cookies},threshold:10")
                _retry = await _save_and_verify_session(
                    wait_before_save=5.0, max_attempts=3, min_cookies=10, label="post-login-retry"
                )
                if _retry.get("cookies_count", 0) >= 10:
                    logger.info("Post-login cookie retry OK: %d cookies",
                                _retry.get("cookies_count", 0))
                else:
                    logger.warning("Post-login cookie retry: still %d cookies (<10). "
                                   "Call save_session_now() in 30s if session seems unstable.",
                                   _retry.get("cookies_count", 0))

            # Start background tasks: periodic save, connection monitor, keepalive heartbeat
            _start_periodic_save()
            _start_connection_monitor()
            _start_keepalive()
            _start_keyword_polling()

        else:
            logger.warning(
                "WhatsApp Web did not show login within 60s. "
                "You may need to scan the QR code."
            )
            log_action("WHATSAPP", "Session", "AWAITING_QR_SCAN")

            if not use_headless:
                print(
                    "\n" + "=" * 60 + "\n"
                    "  SCAN QR CODE NOW\n"
                    "  " + "=" * 56 + "\n"
                    "  A browser window should be open with WhatsApp Web.\n"
                    "  1. Open WhatsApp on your phone\n"
                    "  2. Go to Settings > Linked Devices > Link a Device\n"
                    "  3. Scan the QR code shown in the browser\n"
                    "  4. Wait for messages to load (up to 120s)\n"
                    "=" * 60,
                    file=sys.stderr,
                )

            # Wait for QR scan via multi-selector polling (300s timeout)
            # Increased from 120s: QR refreshes every ~30s, user needs time to open phone
            logger.info("Waiting up to 300s for QR code scan (multi-selector detection)...")
            scan_result = await _wait_for_qr_scan_and_save(_page, timeout_s=300)

            if scan_result["detected"]:
                log_action(
                    "WHATSAPP", "Session", "QR_AUTO_SAVE_COMPLETE",
                    f"method:{scan_result.get('method')},cookies:{scan_result.get('cookies_count', 0)},"
                    f"size:{scan_result.get('file_size', 0)},ok:{scan_result.get('verified', False)}",
                )
                # Start background tasks after successful QR scan
                _start_periodic_save()
                _start_connection_monitor()
                _start_keepalive()
                _start_keyword_polling()
            else:
                logger.warning("QR code not scanned within 120s. Session not established.")
                log_action("WHATSAPP", "Session", "QR_SCAN_TIMEOUT")
                print(
                    "\n  QR scan timed out. You can still scan the QR code --\n"
                    "  then call save_session_now to persist the session.\n",
                    file=sys.stderr,
                )

    return _page


async def _safe_close():
    """Gracefully close the browser context and stop background tasks."""
    global _browser, _page, _periodic_save_task, _connection_monitor_task, _keepalive_task, _keyword_polling_task
    # Cancel periodic save
    if _periodic_save_task is not None and not _periodic_save_task.done():
        _periodic_save_task.cancel()
        _periodic_save_task = None
        logger.info("Periodic session save task stopped")
    # Cancel connection monitor
    if _connection_monitor_task is not None and not _connection_monitor_task.done():
        _connection_monitor_task.cancel()
        _connection_monitor_task = None
        logger.info("Connection monitor task stopped")
    # Cancel keepalive heartbeat
    if _keepalive_task is not None and not _keepalive_task.done():
        _keepalive_task.cancel()
        _keepalive_task = None
        logger.info("Keepalive heartbeat task stopped")
    # Cancel keyword polling
    if _keyword_polling_task is not None and not _keyword_polling_task.done():
        _keyword_polling_task.cancel()
        _keyword_polling_task = None
        logger.info("Keyword polling task stopped")
    if _browser:
        try:
            # Save session before closing
            await _save_session()
            await _browser.close()
            logger.info("Browser closed gracefully")
        except Exception as exc:
            logger.warning("Error closing browser: %s", exc)
    _browser = None
    _page = None


async def _save_session() -> dict:
    """Save browser session state to disk.

    Uses persistent context's user_data_dir as primary storage (automatic).
    Additionally saves explicit storage_state as a backup/verification file.

    Returns dict with save status details.
    """
    result = {"primary": "skipped", "backup": "skipped", "session_file": SESSION_STATE_FILE}

    if _browser is None:
        logger.warning("_save_session called but no browser is active")
        return result

    # Primary: persistent context auto-saves to user_data_dir (no action needed)
    session_dir = Path(SESSION_PATH)
    primary_files = list(session_dir.glob("*"))
    result["primary"] = "ok"
    result["session_dir_files"] = len(primary_files)
    logger.info("Session dir has %d files/dirs (auto-saved by persistent context)", len(primary_files))
    log_action("WHATSAPP", "Session", "PRIMARY_SAVE_OK", f"files:{len(primary_files)}")

    # Backup: explicit storage_state save with 3-attempt retry
    if _page is not None:
        import time as _time
        for attempt in range(1, 4):
            try:
                logger.info(
                    "=== SESSION SAVE attempt %d/3 ===\n"
                    "  Target file : %s\n"
                    "  Session dir : %s\n"
                    "  Browser    : %s\n"
                    "  Page URL   : %s",
                    attempt, SESSION_STATE_FILE, SESSION_PATH,
                    "active" if _browser else "NONE",
                    _page.url if _page else "NONE"
                )
                log_action("WHATSAPP", "Session", "SAVE_ATTEMPT_STARTED",
                           f"attempt:{attempt},target:{SESSION_STATE_FILE}")

                # Ensure the target directory exists before writing
                os.makedirs(os.path.dirname(SESSION_STATE_FILE), exist_ok=True)

                # Primary: get storage_state from page context
                logger.info("Calling _page.context.storage_state() ...")
                storage = await _page.context.storage_state()
                wa_cookies = [c for c in storage.get("cookies", [])
                              if "whatsapp" in c.get("domain", "")]
                logger.info("storage_state() returned: %d total cookies, %d WhatsApp cookies, "
                            "%d origins, raw_size=%d bytes",
                            len(storage.get("cookies", [])), len(wa_cookies),
                            len(storage.get("origins", [])), len(json.dumps(storage)))

                # Fallback: if page context returned no WA cookies, try _browser directly
                if not wa_cookies and _browser is not None:
                    logger.warning("Page context has no WhatsApp cookies — trying _browser.storage_state() fallback")
                    storage_browser = await _browser.storage_state()
                    wa_cookies_browser = [c for c in storage_browser.get("cookies", [])
                                          if "whatsapp" in c.get("domain", "")]
                    if len(wa_cookies_browser) > len(wa_cookies):
                        logger.info("Browser fallback has more cookies (%d) — using browser state",
                                    len(wa_cookies_browser))
                        storage = storage_browser
                        wa_cookies = wa_cookies_browser
                    log_action("WHATSAPP", "Session", "BROWSER_FALLBACK_STORAGE",
                               f"page_wa:{len(wa_cookies)},browser_wa:{len(wa_cookies_browser)}")

                storage_json = json.dumps(storage, indent=2)
                log_action("WHATSAPP", "Session", "STORAGE_STATE_FETCHED",
                           f"attempt:{attempt},wa_cookies:{len(wa_cookies)},size:{len(storage_json)}")

                # Write atomically via temp file to prevent partial writes
                tmp_path = SESSION_STATE_FILE + ".tmp"
                with open(tmp_path, "w", encoding="utf-8") as f:
                    f.write(storage_json)
                os.replace(tmp_path, SESSION_STATE_FILE)

                file_size = os.path.getsize(SESSION_STATE_FILE)
                logger.info("Session saved (attempt %d): %s (%d bytes)",
                            attempt, SESSION_STATE_FILE, file_size)
                log_action("WHATSAPP", "Session", "BACKUP_SAVE_OK",
                           f"attempt:{attempt},file:{SESSION_STATE_FILE},size:{file_size}")
                result["backup"] = "ok"
                result["backup_size"] = file_size
                result["saved_at"] = datetime.now().isoformat()

                # Update last save timestamp
                global _last_session_save
                _last_session_save = _time.time()
                logger.info("Session save complete (file=%s, size=%d, time=%s)",
                            SESSION_STATE_FILE, file_size,
                            datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
                break  # Success — no retry needed

            except Exception as exc:
                logger.error("Session save attempt %d/3 failed: %s", attempt, exc)
                log_action("WHATSAPP", "Session", f"BACKUP_SAVE_FAIL_ATTEMPT_{attempt}", str(exc))
                if attempt < 3:
                    logger.info("Retrying session save in 1s...")
                    await asyncio.sleep(1)
                else:
                    logger.error("All 3 session save attempts failed: %s\n%s",
                                 exc, traceback.format_exc())
                    log_action("WHATSAPP", "Session", "BACKUP_SAVE_ALL_FAIL", str(exc))
                    result["backup"] = f"all 3 attempts failed: {exc}"

    return result


def _verify_session() -> dict:
    """Check session files on disk without requiring a browser."""
    session_dir = Path(SESSION_PATH)
    result = {
        "session_dir": str(session_dir),
        "session_dir_exists": session_dir.exists(),
        "state_file": SESSION_STATE_FILE,
        "state_file_exists": os.path.exists(SESSION_STATE_FILE),
    }

    if session_dir.exists():
        files = list(session_dir.iterdir())
        result["session_dir_file_count"] = len(files)
        result["session_dir_files"] = [f.name for f in files[:20]]
        total_size = sum(f.stat().st_size for f in files if f.is_file())
        result["session_dir_total_size_bytes"] = total_size
    else:
        result["session_dir_file_count"] = 0

    if os.path.exists(SESSION_STATE_FILE):
        size = os.path.getsize(SESSION_STATE_FILE)
        result["state_file_size"] = size
        try:
            with open(SESSION_STATE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            result["state_file_valid_json"] = True
            result["state_cookies_count"] = len(data.get("cookies", []))
            result["state_origins_count"] = len(data.get("origins", []))
        except Exception as exc:
            result["state_file_valid_json"] = False
            result["state_file_error"] = str(exc)
    else:
        result["state_file_size"] = 0

    logger.info("Session verification: dir_exists=%s, files=%d, state_file=%s, state_size=%d",
                result["session_dir_exists"],
                result.get("session_dir_file_count", 0),
                result["state_file_exists"],
                result.get("state_file_size", 0))

    return result


async def _save_and_verify_session(
    wait_before_save: float = 3.0,
    max_attempts: int = 5,
    min_cookies: int = 3,
    label: str = "session",
) -> dict:
    """Save session and verify >= min_cookies WhatsApp cookies are present.

    Strategy:
      1. Wait wait_before_save seconds (lets WhatsApp finish setting cookies after QR scan)
      2. Call _save_session() (already has 3-attempt atomic write retry)
      3. Check session_state.json has >= min_cookies WhatsApp cookies AND size > 100 bytes
      4. If not, wait 2s and retry the whole process (up to max_attempts total)
      5. Log cookie count and file size after every attempt

    Returns dict with keys: cookies_count, file_size, verified, attempts_used, label
    """
    result = {
        "label": label,
        "cookies_count": 0,
        "file_size": 0,
        "verified": False,
        "attempts_used": 0,
    }

    if _browser is None or _page is None:
        logger.warning("_save_and_verify_session(%s): no active browser — skipping", label)
        return result

    logger.info("[%s] Starting save-and-verify (wait=%.1fs, max=%d, min_cookies=%d)",
                label, wait_before_save, max_attempts, min_cookies)

    for attempt in range(1, max_attempts + 1):
        result["attempts_used"] = attempt

        # Wait before each save attempt (1st attempt uses wait_before_save; retries use 2s)
        wait = wait_before_save if attempt == 1 else 2.0
        logger.info("[%s] Attempt %d/%d: waiting %.1fs for cookies to settle...",
                    label, attempt, max_attempts, wait)
        await asyncio.sleep(wait)

        # Save session (3-attempt atomic write inside _save_session)
        save_result = await _save_session()
        log_action("WHATSAPP", "Session", f"SAVE_VERIFY_ATTEMPT_{attempt}",
                   f"label:{label},backup:{save_result.get('backup','?')}")

        # Check file integrity: exists, size > 100 bytes, valid JSON, cookies >= min
        if not os.path.exists(SESSION_STATE_FILE):
            logger.warning("[%s] Attempt %d: session_state.json not found after save", label, attempt)
            continue

        file_size = os.path.getsize(SESSION_STATE_FILE)
        result["file_size"] = file_size

        if file_size < 100:
            logger.warning("[%s] Attempt %d: file too small (%d bytes < 100) — likely corrupt",
                           label, attempt, file_size)
            # Remove corrupt file and retry
            try:
                os.remove(SESSION_STATE_FILE)
                logger.info("[%s] Corrupt file removed — will retry save", label)
            except OSError as exc:
                logger.warning("[%s] Could not remove corrupt file: %s", label, exc)
            continue

        # Parse and count WhatsApp cookies
        try:
            with open(SESSION_STATE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            cookies = data.get("cookies", [])
            wa_cookies = [c for c in cookies if "whatsapp" in c.get("domain", "")]
            cookie_count = len(wa_cookies)
            result["cookies_count"] = cookie_count
        except Exception as exc:
            logger.warning("[%s] Attempt %d: invalid JSON in session file: %s", label, attempt, exc)
            try:
                os.remove(SESSION_STATE_FILE)
                logger.info("[%s] Invalid JSON file removed — will retry save", label)
            except OSError:
                pass
            continue

        logger.info("[%s] Attempt %d: cookies=%d (need>=%d), size=%d bytes",
                    label, attempt, cookie_count, min_cookies, file_size)
        log_action("WHATSAPP", "Session", "SAVE_VERIFY_STATUS",
                   f"label:{label},attempt:{attempt},cookies:{cookie_count},size:{file_size}")

        if cookie_count >= min_cookies:
            result["verified"] = True
            logger.info("[%s] Session verified OK on attempt %d: %d cookies, %d bytes",
                        label, attempt, cookie_count, file_size)
            log_action("WHATSAPP", "Session", "SAVE_VERIFY_OK",
                       f"label:{label},attempt:{attempt},cookies:{cookie_count},size:{file_size}")
            return result

        # Not enough cookies yet — WhatsApp may still be setting them
        if attempt < max_attempts:
            logger.warning("[%s] Attempt %d: only %d/%d cookies — retrying in 2s...",
                           label, attempt, cookie_count, min_cookies)
        else:
            logger.warning(
                "[%s] All %d attempts done: still only %d cookies (need >=%d). "
                "Session may not persist. Consider calling save_session_now() again later. "
                "Tip: ideal WhatsApp session has 10+ cookies; <5 may cause instability.",
                label, max_attempts, cookie_count, min_cookies
            )
            # Warn specifically about low cookie counts
            if cookie_count < 5:
                logger.warning(
                    "[%s] COOKIE COUNT WARNING: only %d cookies (ideal: 10+). "
                    "This may indicate an incomplete session save. "
                    "Try: 1) Restart server with HEADLESS=false, 2) Re-scan QR code, "
                    "3) Call save_session_now immediately after chat-list loads.",
                    label, cookie_count
                )
                log_action("WHATSAPP", "Session", "LOW_COOKIE_COUNT_WARNING",
                           f"label:{label},cookies:{cookie_count},min_ideal:10")
            log_action("WHATSAPP", "Session", "SAVE_VERIFY_LOW_COOKIES",
                       f"label:{label},cookies:{cookie_count},min:{min_cookies}")

    return result


async def _wait_for_qr_scan_and_save(page, timeout_s: int = 120) -> dict:
    """Poll for QR scan via multiple detection methods, then auto-save session.

    Detection strategy (any trigger initiates save):
      1. [data-testid="chat-list"] appears (primary login indicator)
      2. QR code canvas disappears after >=15s visible (avoids QR refresh false positives)
      3. URL no longer contains "qr" AND chat-list present
      4. WhatsApp side/profile element present with no QR canvas (Fix 2: new method)

    After detection:
      - Waits 5s for DOM to settle (Fix 2: delay before save)
      - Calls _save_and_verify_session() with 5 retries + 3s settle wait
      - Logs visual confirmations to stderr and logger
      - On failure, prints manual save command to stderr

    Returns dict: detected, method, cookies_count, file_size, verified, attempts_used
    """
    result = {
        "detected": False,
        "method": None,
        "cookies_count": 0,
        "file_size": 0,
        "verified": False,
        "attempts_used": 0,
    }

    qr_canvas_was_visible = False
    qr_canvas_first_seen: float = 0.0  # monotonic timestamp when canvas first appeared
    poll_interval = 2.0  # seconds between polls
    _poll_num = 0

    logger.info("[QR-detect] Polling started (timeout=%ds, interval=%.1fs)", timeout_s, poll_interval)
    print(
        f"\n[WhatsApp] Waiting for QR scan (up to {timeout_s}s)...\n"
        f"[WhatsApp] Session target: {SESSION_STATE_FILE}",
        file=sys.stderr,
    )

    import time as _time_qr
    start = _time_qr.monotonic()

    while True:
        elapsed = _time_qr.monotonic() - start
        if elapsed > timeout_s:
            logger.warning("[QR-detect] Timeout after %.0fs -- QR scan not detected", elapsed)
            break

        _poll_num += 1
        try:
            # --- Gather all selector states for comprehensive logging (Fix 1) ---
            _url_now = page.url
            chat_list = await page.query_selector('[data-testid="chat-list"]')
            qr_canvas = await page.query_selector('canvas[aria-label]')
            _side_el = await page.query_selector('[data-testid="side"]')
            _intro_el = await page.query_selector('[data-testid="intro-md-beta-logo-dark"]')

            logger.info(
                "[QR-detect] Poll #%d (%.0fs) url=%s chat-list=%s qr-canvas=%s "
                "side=%s intro=%s canvas_was_seen=%s canvas_age=%.0fs",
                _poll_num, elapsed, _url_now,
                "YES" if chat_list else "no",
                "YES" if qr_canvas else "no",
                "YES" if _side_el else "no",
                "YES" if _intro_el else "no",
                qr_canvas_was_visible,
                elapsed - qr_canvas_first_seen if qr_canvas_was_visible else 0,
            )

            # Method 1: chat-list selector (primary indicator of logged-in state)
            if chat_list is not None:
                result["detected"] = True
                result["method"] = "chat-list"
                logger.info("[QR-detect] DETECTED via chat-list (elapsed=%.0fs) — "
                            "waiting 5s for DOM to settle before save", elapsed)
                await asyncio.sleep(5.0)  # Fix 2: 5-second settle delay
                break

            # Method 2: QR canvas disappearance (canvas visible -> gone = QR scanned)
            # Guard: canvas must have been visible for >15s before triggering.
            # WhatsApp QR codes expire and refresh every ~30s; the canvas briefly
            # disappears/reappears during refresh. Real scans take the user >=5s.
            # Without this guard, QR expiry fires a false save at elapsed~6-13s.
            if qr_canvas is not None:
                if not qr_canvas_was_visible:
                    qr_canvas_first_seen = elapsed
                    logger.info("[QR-detect] QR canvas FIRST SEEN (elapsed=%.0fs)", elapsed)
                qr_canvas_was_visible = True
            elif qr_canvas_was_visible:
                canvas_age = elapsed - qr_canvas_first_seen
                if canvas_age >= 15.0:
                    result["detected"] = True
                    result["method"] = "qr-canvas-disappeared"
                    logger.info(
                        "[QR-detect] DETECTED via canvas disappearance "
                        "(canvas_age=%.0fs, elapsed=%.0fs) — waiting 5s for DOM settle",
                        canvas_age, elapsed,
                    )
                    await asyncio.sleep(5.0)  # Fix 2: 5-second settle delay
                    break
                else:
                    # Canvas disappeared too quickly — likely a QR expiry refresh
                    logger.info(
                        "[QR-detect] Canvas disappeared after %.0fs — "
                        "likely QR expiry/refresh (need >=15s); resetting", canvas_age,
                    )
                    qr_canvas_was_visible = False
                    qr_canvas_first_seen = 0.0

            # Method 3: URL change (WhatsApp navigates from /qr to /chat after scan)
            try:
                if "web.whatsapp.com" in _url_now and "qr" not in _url_now.lower():
                    _chat_el_url = await page.query_selector('[data-testid="chat-list"]')
                    if _chat_el_url:
                        result["detected"] = True
                        result["method"] = "url-change-to-chat"
                        logger.info(
                            "[QR-detect] DETECTED via URL change + chat-list "
                            "(url=%s, elapsed=%.0fs) — waiting 5s for DOM settle",
                            _url_now, elapsed,
                        )
                        await asyncio.sleep(5.0)  # Fix 2: 5-second settle delay
                        break
                    logger.info(
                        "[QR-detect] URL no longer has 'qr' (%s) but chat-list not yet visible",
                        _url_now,
                    )
            except Exception as _exc_url:
                logger.debug("[QR-detect] URL check error: %s", _exc_url)

            # Method 4: WhatsApp side/profile element present + no QR canvas (Fix 2: new method)
            # [data-testid="side"] is the left sidebar that appears only after login.
            # Combined with absence of QR canvas it reliably indicates completed login.
            if _side_el is not None and qr_canvas is None:
                # Verify by also checking the intro screen is gone
                if _intro_el is None:
                    result["detected"] = True
                    result["method"] = "side-element-no-canvas"
                    logger.info(
                        "[QR-detect] DETECTED via side-element+no-canvas "
                        "(elapsed=%.0fs) — waiting 5s for DOM settle", elapsed,
                    )
                    await asyncio.sleep(5.0)  # Fix 2: 5-second settle delay
                    break
                logger.info(
                    "[QR-detect] side-element present but intro still visible — "
                    "may still be loading (elapsed=%.0fs)", elapsed,
                )

        except Exception as exc:
            logger.info("[QR-detect] Poll #%d error at %.0fs: %s", _poll_num, elapsed, exc)

        await asyncio.sleep(poll_interval)

    if not result["detected"]:
        return result

    # Announce detection with visual confirmation
    logger.info("[QR-detect] QR SCAN DETECTED -- saving session... (method=%s)", result["method"])
    log_action("WHATSAPP", "Session", "QR_SCAN_DETECTED", f"method:{result['method']}")
    print(
        "\n[WhatsApp] QR SCAN DETECTED -- saving session...\n"
        f"[WhatsApp]    Detection method: {result['method']}\n"
        f"[WhatsApp]    Target: {SESSION_STATE_FILE}\n"
        "[WhatsApp]    Waiting 3s for cookies to settle...",
        file=sys.stderr,
    )

    # Fix 4: Log profile dir state after QR scan (before save) to verify persistence
    try:
        _pd_post = Path(SESSION_PATH)
        _pd_entries = [
            (p.name, p.stat().st_size if p.is_file() else "(dir)")
            for p in sorted(_pd_post.iterdir())
        ] if _pd_post.exists() else []
        logger.info("[QR-detect] Profile dir after QR scan (%d entries): %s",
                    len(_pd_entries), _pd_entries[:15])
        _ck1 = _pd_post / "Default" / "Cookies"
        _ck2 = _pd_post / "Default" / "Network" / "Cookies"
        if _ck1.exists():
            logger.info("[QR-detect] Chromium Cookies file present: %d bytes", _ck1.stat().st_size)
            log_action("WHATSAPP", "Session", "POST_QR_COOKIES_FILE",
                       f"size:{_ck1.stat().st_size}")
        elif _ck2.exists():
            logger.info("[QR-detect] Chromium Network/Cookies present: %d bytes",
                        _ck2.stat().st_size)
            log_action("WHATSAPP", "Session", "POST_QR_COOKIES_FILE",
                       f"size:{_ck2.stat().st_size}")
        else:
            logger.warning(
                "[QR-detect] Chromium Cookies file NOT FOUND post-QR — "
                "profile may not be persisting to disk (user_data_dir=%s)", SESSION_PATH,
            )
            log_action("WHATSAPP", "Session", "POST_QR_NO_COOKIES_FILE",
                       f"session_path:{SESSION_PATH}")
    except Exception as _exc_pd_post:
        logger.debug("[QR-detect] Post-QR profile dir check failed: %s", _exc_pd_post)

    # Save with verification (5 attempts, 3s initial settle, min 3 cookies)
    verify = await _save_and_verify_session(
        wait_before_save=3.0,
        max_attempts=5,
        min_cookies=3,
        label="post-QR",
    )

    result["cookies_count"] = verify.get("cookies_count", 0)
    result["file_size"] = verify.get("file_size", 0)
    result["verified"] = verify.get("verified", False)
    result["attempts_used"] = verify.get("attempts_used", 0)

    if result["verified"]:
        logger.info(
            "[QR-detect] Session saved: %d cookies, %d bytes, path=%s",
            result["cookies_count"], result["file_size"], SESSION_STATE_FILE,
        )
        log_action("WHATSAPP", "Session", "QR_SAVE_VERIFIED",
                   f"cookies:{result['cookies_count']},size:{result['file_size']}")
        print(
            f"\n[WhatsApp] Session saved with {result['cookies_count']} cookies\n"
            f"[WhatsApp] session_state.json created (size: {result['file_size']} bytes)\n"
            f"[WhatsApp]    Cookies saved: {result['cookies_count']}"
            f" @ {datetime.now().strftime('%H:%M:%S')}",
            file=sys.stderr,
        )
        # Warn if cookie count is below the ideal threshold for a stable session
        _cookie_count = result["cookies_count"]
        if _cookie_count < 10:
            logger.warning(
                "[QR-detect] Cookie count %d < 10 (ideal). Session may be incomplete. "
                "Waiting 5s and retrying save to collect remaining cookies...",
                _cookie_count,
            )
            log_action("WHATSAPP", "Session", "LOW_COOKIE_COUNT_RETRY",
                       f"cookies:{_cookie_count},threshold:10")
            print(
                f"\n[WhatsApp] WARNING: only {_cookie_count}/10+ cookies captured.\n"
                "[WhatsApp] Waiting 5s for WhatsApp to finish setting session cookies...",
                file=sys.stderr,
            )
            retry_verify = await _save_and_verify_session(
                wait_before_save=5.0, max_attempts=5, min_cookies=10, label="post-QR-cookie-retry"
            )
            retry_count = retry_verify.get("cookies_count", _cookie_count)
            if retry_count >= 10:
                result["cookies_count"] = retry_count
                result["verified"] = retry_verify.get("verified", True)
                logger.info("[QR-detect] Cookie retry succeeded: %d cookies", retry_count)
                log_action("WHATSAPP", "Session", "COOKIE_RETRY_OK", f"cookies:{retry_count}")
                print(
                    f"[WhatsApp] Cookie retry: now {retry_count} cookies captured.",
                    file=sys.stderr,
                )
            else:
                logger.warning(
                    "[QR-detect] Cookie retry: still only %d cookies after retry. "
                    "Tips: 1) Call save_session_now in 30s, 2) Re-scan QR code if session seems lost.",
                    retry_count,
                )
                log_action("WHATSAPP", "Session", "COOKIE_RETRY_LOW",
                           f"cookies:{retry_count},threshold:10")
                print(
                    f"[WhatsApp] WARNING: still only {retry_count} cookies after retry.\n"
                    "[WhatsApp] Call save_session_now() in 30s, or re-scan QR code.",
                    file=sys.stderr,
                )
    else:
        logger.warning(
            "[QR-detect] Auto-save incomplete: %d cookies (need>=3), %d bytes",
            result["cookies_count"], result["file_size"],
        )
        log_action("WHATSAPP", "Session", "QR_SAVE_INCOMPLETE",
                   f"cookies:{result['cookies_count']},size:{result['file_size']}")
        print(
            f"\n[WhatsApp] WARNING: Auto-save done but only {result['cookies_count']} cookies"
            f" (need >= 3, file: {result['file_size']} bytes)\n"
            "[WhatsApp] Auto-save failed after 5 attempts. Run manually:\n"
            '    python -c "import asyncio; from mcp import Client;'
            " async def s(): async with Client('python .claude/whatsapp_fastmcp.py') as c:"
            ' print(await c.call_tool(\'save_session_now\', {})); asyncio.run(s())"',
            file=sys.stderr,
        )

        # Fix 6: Attempt backup session save to .bak file when primary fails
        if _page is not None:
            _bak_path = SESSION_STATE_FILE + ".bak"
            try:
                _bak_storage = await _page.context.storage_state()
                _bak_json = json.dumps(_bak_storage, indent=2)
                with open(_bak_path, "w", encoding="utf-8") as _bak_f:
                    _bak_f.write(_bak_json)
                _bak_wa = [c for c in _bak_storage.get("cookies", [])
                           if "whatsapp" in c.get("domain", "")]
                logger.info(
                    "[QR-detect] Backup session saved to %s (%d bytes, %d WA cookies)",
                    _bak_path, len(_bak_json), len(_bak_wa),
                )
                log_action("WHATSAPP", "Session", "BACKUP_SAVE_BAK",
                           f"path:{_bak_path},cookies:{len(_bak_wa)}")
                print(
                    f"\n[WhatsApp] Backup session saved: {_bak_path}\n"
                    f"[WhatsApp] To restore: copy {_bak_path} to {SESSION_STATE_FILE}\n"
                    f"[WhatsApp] Backup WA cookies: {len(_bak_wa)}",
                    file=sys.stderr,
                )
            except Exception as _exc_bak:
                logger.warning("[QR-detect] Backup save also failed: %s", _exc_bak)
                log_action("WHATSAPP", "Session", "BACKUP_SAVE_BAK_FAIL", str(_exc_bak))

    return result


async def _periodic_session_save():
    """Background task: save session every SESSION_SAVE_INTERVAL seconds.

    Only saves if:
      - A browser and page are active
      - More than SESSION_SAVE_INTERVAL seconds have passed since last save
    Logs every save attempt with file size and timestamp.
    """
    import time as _time

    logger.info("Periodic session save started (interval=%ds)", SESSION_SAVE_INTERVAL)
    log_action("WHATSAPP", "PeriodicSave", "STARTED", f"interval:{SESSION_SAVE_INTERVAL}s")

    while True:
        try:
            await asyncio.sleep(SESSION_SAVE_INTERVAL)
        except asyncio.CancelledError:
            logger.info("Periodic session save task cancelled")
            log_action("WHATSAPP", "PeriodicSave", "CANCELLED")
            return

        # Only save if browser is active
        if _browser is None or _page is None:
            logger.debug("Periodic save skipped: no active browser")
            continue

        # Only save if enough time has passed
        elapsed = _time.time() - _last_session_save
        if elapsed < SESSION_SAVE_INTERVAL:
            logger.debug("Periodic save skipped: last save was %ds ago (threshold=%ds)",
                        int(elapsed), SESSION_SAVE_INTERVAL)
            continue

        try:
            # Verify page is still alive before saving
            await _page.title()
        except Exception:
            logger.debug("Periodic save skipped: page is not responsive")
            continue

        try:
            logger.info("Periodic session save triggered (last save %ds ago)", int(elapsed))
            save_result = await _save_session()
            status = save_result.get("backup", "unknown")
            size = save_result.get("backup_size", 0)
            logger.info("Periodic session save complete: status=%s, size=%d bytes, time=%s",
                        status, size, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            log_action("WHATSAPP", "PeriodicSave", "SAVED",
                       f"status:{status},size:{size}")
        except Exception as exc:
            logger.error("Periodic session save failed: %s", exc)
            log_action("WHATSAPP", "PeriodicSave", "FAIL", str(exc))


def _start_periodic_save():
    """Start the periodic session save background task."""
    global _periodic_save_task
    if _periodic_save_task is not None and not _periodic_save_task.done():
        logger.debug("Periodic save task already running")
        return
    try:
        loop = asyncio.get_event_loop()
        _periodic_save_task = loop.create_task(_periodic_session_save())
        logger.info("Periodic session save task created")
    except RuntimeError:
        logger.warning("Cannot start periodic save: no event loop")


def _on_context_closed():
    """Synchronous handler for BrowserContext 'close' event.

    Called by Playwright when the browser context closes unexpectedly.
    Resets state and schedules async auto-reconnect.
    """
    global _browser, _page
    logger.warning("Browser context 'close' event fired — session interrupted")
    log_action("WHATSAPP", "Browser", "CONTEXT_CLOSE_EVENT")
    _browser = None
    _page = None
    # Schedule async reconnect on the running event loop
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            loop.create_task(_auto_reconnect())
            logger.info("Auto-reconnect task scheduled after context close")
        else:
            logger.warning("Event loop not running — cannot schedule auto-reconnect")
    except Exception as exc:
        logger.warning("Could not schedule auto-reconnect: %s", exc)


async def _auto_reconnect():
    """Auto-reconnect with exponential backoff (up to RECONNECT_MAX_ATTEMPTS tries).

    Backoff formula: min(RECONNECT_BASE_DELAY * 2^(attempt-1), RECONNECT_MAX_DELAY)
    Default sequence (5 attempts): 2s, 4s, 8s, 16s, 32s
    Override via RECONNECT_MAX_ATTEMPTS env var.

    Resets attempt counter to 0 on success. Logs every attempt outcome.
    """
    global _reconnecting, _reconnect_attempt
    if _reconnecting:
        logger.debug("Auto-reconnect already in progress — skipping duplicate")
        return
    _reconnecting = True

    try:
        for attempt in range(1, RECONNECT_MAX_ATTEMPTS + 1):
            _reconnect_attempt = attempt
            delay = min(RECONNECT_BASE_DELAY * (2 ** (attempt - 1)), RECONNECT_MAX_DELAY)

            logger.info("Auto-reconnect attempt %d/%d: waiting %ds (backoff)...",
                        attempt, RECONNECT_MAX_ATTEMPTS, delay)
            log_action("WHATSAPP", "Browser", "RECONNECT_WAITING",
                       f"attempt:{attempt},delay:{delay}s")

            await asyncio.sleep(delay)

            # If another call already restored the browser, bail out
            if _browser is not None:
                logger.info("Auto-reconnect: browser restored by concurrent call (attempt %d)", attempt)
                _reconnect_attempt = 0
                return

            try:
                logger.info("Auto-reconnect attempt %d: calling _get_page()...", attempt)
                log_action("WHATSAPP", "Browser", "RECONNECT_ATTEMPTING", f"attempt:{attempt}")
                await _get_page()
                _reconnect_attempt = 0
                logger.info("Auto-reconnect: session restored on attempt %d", attempt)
                log_action("WHATSAPP", "Browser", "RECONNECT_SUCCESS", f"attempt:{attempt}")
                return  # Success

            except Exception as exc:
                logger.error("Auto-reconnect attempt %d failed: %s", attempt, exc)
                log_action("WHATSAPP", "Browser", "RECONNECT_FAIL",
                           f"attempt:{attempt},error:{exc}")

        # All attempts exhausted
        logger.error("Auto-reconnect: all %d attempts failed — session lost. "
                     "Call check_unread_messages or monitor_connection_status to retry manually.",
                     RECONNECT_MAX_ATTEMPTS)
        log_action("WHATSAPP", "Browser", "RECONNECT_EXHAUSTED",
                   f"max_attempts:{RECONNECT_MAX_ATTEMPTS}")
        _reconnect_attempt = 0

    finally:
        _reconnecting = False


async def _refresh_whatsapp_page() -> bool:
    """Refresh the WhatsApp Web page and wait for chat-list to reappear.

    Returns True if chat-list loaded successfully after refresh, False otherwise.
    """
    global _page, _chat_list_missing_since
    if _page is None:
        logger.warning("_refresh_whatsapp_page: no active page to refresh")
        return False

    try:
        logger.info("Refreshing WhatsApp Web page to recover chat-list...")
        log_action("WHATSAPP", "ConnectionMonitor", "PAGE_REFRESH_STARTED")
        await _page.reload(wait_until="domcontentloaded")
        logger.info("Page reloaded -- waiting up to 30s for chat-list...")

        # Wait up to 30s for chat-list after refresh (6 x 5s polls)
        for wait_attempt in range(1, 7):
            await asyncio.sleep(5)
            chat_list = await _page.query_selector('[data-testid="chat-list"]')
            if chat_list is not None:
                logger.info("Connection recovered via refresh (attempt %d/6)", wait_attempt)
                log_action("WHATSAPP", "ConnectionMonitor", "CHAT_LIST_RECOVERED_VIA_REFRESH",
                           f"attempt:{wait_attempt}")
                _chat_list_missing_since = 0.0
                return True
            logger.debug("Post-refresh wait %d/6: chat-list not yet visible", wait_attempt)

        logger.warning("Page refresh did not restore chat-list within 30s")
        log_action("WHATSAPP", "ConnectionMonitor", "REFRESH_DID_NOT_RECOVER")
        return False
    except Exception as exc:
        logger.error("Page refresh failed: %s", exc)
        log_action("WHATSAPP", "ConnectionMonitor", "REFRESH_ERROR", str(exc))
        return False


async def _connection_monitor_loop():
    """Background task: check connection health every CONNECTION_MONITOR_INTERVAL seconds.

    Two-level check:
      1. Browser-level: _page.title() -- detects Playwright/Chromium crashes
      2. WhatsApp-level: chat-list selector -- detects silent WA session drops

    Recovery strategy:
      - Retries chat-list detection 3 times (10s apart) before escalating
      - Logs actual page state: QR_SHOWN / loading / unknown/error
      - Auto-refreshes page if chat-list missing for > 5 minutes
      - Triggers full reconnect if 3 consecutive refresh attempts fail

    Triggers auto-reconnect (with exponential backoff) on any failure.
    """
    import time as _time_monitor

    global _chat_list_missing_since

    logger.info("Connection monitor started (interval=%ds)", CONNECTION_MONITOR_INTERVAL)
    log_action("WHATSAPP", "ConnectionMonitor", "STARTED",
               f"interval:{CONNECTION_MONITOR_INTERVAL}s")

    refresh_fail_count = 0  # consecutive page refresh failures

    while True:
        try:
            await asyncio.sleep(CONNECTION_MONITOR_INTERVAL)
        except asyncio.CancelledError:
            logger.info("Connection monitor cancelled")
            log_action("WHATSAPP", "ConnectionMonitor", "CANCELLED")
            return

        if _browser is None or _page is None:
            logger.debug("Connection monitor: no active session to check")
            continue

        # Level 1: browser alive?
        try:
            page_title = await _page.title()
            logger.debug("Connection monitor: page responsive (title=%r)", page_title)
        except Exception as exc:
            logger.warning("Connection monitor: page unresponsive (%s) -- triggering reconnect", exc)
            log_action("WHATSAPP", "ConnectionMonitor", "BROWSER_LOST", str(exc))
            if not _reconnecting:
                asyncio.ensure_future(_auto_reconnect())
            continue

        # Level 2: WhatsApp chat-list present? (session may have silently dropped)
        try:
            # Determine actual page state for richer diagnostics
            chat_list = await _page.query_selector('[data-testid="chat-list"]')
            qr_canvas = await _page.query_selector('canvas[aria-label="Scan this QR code"]')
            loading_spinner = await _page.query_selector('[data-testid="intro-md-beta-logo-dark"]')
            chat_aria = await _page.query_selector('[aria-label="Chat list"]')

            if chat_list is not None or chat_aria is not None:
                # Chat-list found -- session is healthy
                logger.debug("Connection monitor: WhatsApp session active at %s",
                             datetime.now().strftime("%H:%M:%S"))
                if _chat_list_missing_since > 0:
                    missing_for = _time_monitor.time() - _chat_list_missing_since
                    logger.info("Connection monitor: chat-list RECOVERED after %.0fs missing",
                                missing_for)
                    log_action("WHATSAPP", "ConnectionMonitor", "CHAT_LIST_RECOVERED",
                               f"was_missing_for:{missing_for:.0f}s")
                _chat_list_missing_since = 0.0
                refresh_fail_count = 0

            elif qr_canvas is not None:
                # QR code showing -- session expired
                logger.warning(
                    "Connection monitor: QR code visible -- session expired! "
                    "Page state: QR_SHOWN. Scan QR code to restore session.")
                log_action("WHATSAPP", "ConnectionMonitor", "SESSION_EXPIRED_QR")
                _chat_list_missing_since = 0.0  # reset -- different state from loading

            else:
                # Chat-list missing -- could be loading or disconnected
                now = _time_monitor.time()
                if _chat_list_missing_since == 0.0:
                    _chat_list_missing_since = now

                missing_for = now - _chat_list_missing_since
                page_state = "loading" if loading_spinner else "unknown/error"
                page_url = _page.url

                logger.warning(
                    "Connection monitor: chat-list not found "
                    "(page_state=%s, url=%s, missing_for=%.0fs) -- "
                    "retrying with 3 attempts (10s apart)...",
                    page_state, page_url, missing_for
                )
                log_action("WHATSAPP", "ConnectionMonitor", "CHAT_LIST_MISSING",
                           f"state:{page_state},missing_for:{missing_for:.0f}s")

                # Retry 3 times with 10s delays before escalating
                chat_found_on_retry = False
                for retry_attempt in range(1, 4):
                    logger.info(
                        "Connection monitor: retry %d/3 -- waiting 10s for chat-list...",
                        retry_attempt)
                    await asyncio.sleep(10)
                    retry_chat = await _page.query_selector('[data-testid="chat-list"]')
                    retry_aria = await _page.query_selector('[aria-label="Chat list"]')
                    if retry_chat is not None or retry_aria is not None:
                        logger.info(
                            "Connection monitor: chat-list appeared on retry %d/3 -- session OK",
                            retry_attempt)
                        log_action("WHATSAPP", "ConnectionMonitor", "CHAT_LIST_FOUND_ON_RETRY",
                                   f"retry:{retry_attempt}")
                        _chat_list_missing_since = 0.0
                        refresh_fail_count = 0
                        chat_found_on_retry = True
                        break
                    logger.debug("Connection monitor: retry %d/3 -- still no chat-list",
                                 retry_attempt)

                if not chat_found_on_retry:
                    if missing_for > 300:  # 5 minutes
                        logger.warning(
                            "Connection monitor: chat-list missing for %.0fs (>5min) -- "
                            "auto-refreshing page...", missing_for)
                        log_action("WHATSAPP", "ConnectionMonitor", "REFRESH_TRIGGERED",
                                   f"missing_for:{missing_for:.0f}s")
                        recovered = await _refresh_whatsapp_page()
                        if recovered:
                            refresh_fail_count = 0
                        else:
                            refresh_fail_count += 1
                            logger.warning(
                                "Connection monitor: refresh attempt %d failed",
                                refresh_fail_count)
                            if refresh_fail_count >= 3:
                                logger.error(
                                    "Connection monitor: %d consecutive refresh failures -- "
                                    "triggering full reconnect. "
                                    "ALERT: session may need QR re-scan.",
                                    refresh_fail_count)
                                log_action("WHATSAPP", "ConnectionMonitor",
                                           "REFRESH_EXHAUSTED_RECONNECTING",
                                           f"failures:{refresh_fail_count}")
                                refresh_fail_count = 0
                                if not _reconnecting:
                                    asyncio.ensure_future(_auto_reconnect())
                    else:
                        logger.warning(
                            "Connection monitor: chat-list missing %.0fs -- "
                            "waiting for natural load (refresh triggers after 5min)", missing_for)

        except Exception as exc:
            logger.debug("Connection monitor: WhatsApp selector check failed: %s", exc)


def _start_connection_monitor():
    """Start the connection monitoring background task."""
    global _connection_monitor_task
    if _connection_monitor_task is not None and not _connection_monitor_task.done():
        logger.debug("Connection monitor already running")
        return
    try:
        loop = asyncio.get_event_loop()
        _connection_monitor_task = loop.create_task(_connection_monitor_loop())
        logger.info("Connection monitor task created (interval=%ds)", CONNECTION_MONITOR_INTERVAL)
    except RuntimeError:
        logger.warning("Cannot start connection monitor: no event loop")


# ---------------------------------------------------------------------------
# JavaScript keepalive heartbeat — prevents WhatsApp Web WebSocket timeout
# ---------------------------------------------------------------------------
_KEEPALIVE_JS = """
(function() {
    try {
        // Override visibility API so WhatsApp thinks tab is always foreground
        if (!document._waKeepalivePatched) {
            Object.defineProperty(document, 'hidden', {
                get: function() { return false; },
                configurable: true
            });
            Object.defineProperty(document, 'visibilityState', {
                get: function() { return 'visible'; },
                configurable: true
            });
            document._waKeepalivePatched = true;
        }
        // Dispatch visibility event to reset any pending timeout handlers
        document.dispatchEvent(new Event('visibilitychange'));
        // Simulate minimal user activity (mousemove) to reset inactivity timers
        document.dispatchEvent(new MouseEvent('mousemove', {bubbles: true, clientX: 1, clientY: 1}));
        return {ok: true, ts: Date.now()};
    } catch(e) {
        return {ok: false, error: String(e)};
    }
})()
"""

# Injected at page load via add_init_script() — runs before any page JS, survives navigation.
# Ensures WhatsApp Web never sees the tab as hidden, preventing WebSocket closure.
_INIT_SCRIPT_VISIBILITY = """
(function() {
    // Override document visibility API permanently at page init time
    Object.defineProperty(document, 'hidden', {
        get: function() { return false; },
        configurable: true, enumerable: true
    });
    Object.defineProperty(document, 'visibilityState', {
        get: function() { return 'visible'; },
        configurable: true, enumerable: true
    });
    // Intercept and suppress native visibilitychange events before WhatsApp handles them
    window.addEventListener('visibilitychange', function(e) {
        e.stopImmediatePropagation();
    }, true);
    // Mark as patched to avoid duplicate defineProperty calls
    document._waInitPatched = true;
})()
"""


async def _keepalive_heartbeat_loop():
    """Background task: inject JS heartbeat every KEEPALIVE_INTERVAL seconds.

    Prevents Chromium from throttling the WhatsApp Web tab and keeps the
    WebSocket alive when the browser window is minimized or occluded.

    Strategy:
      - Override document.hidden / visibilityState so WhatsApp always sees the
        tab as visible (prevents WA from closing the WebSocket on tab-hide)
      - Dispatch visibilitychange + mousemove events to reset inactivity timers
      - Run every KEEPALIVE_INTERVAL seconds (default 10s)
    """
    logger.info("Keepalive heartbeat started (interval=%ds)", KEEPALIVE_INTERVAL)
    log_action("WHATSAPP", "Keepalive", "STARTED", f"interval:{KEEPALIVE_INTERVAL}s")

    while True:
        try:
            await asyncio.sleep(KEEPALIVE_INTERVAL)
        except asyncio.CancelledError:
            logger.info("Keepalive heartbeat cancelled")
            log_action("WHATSAPP", "Keepalive", "CANCELLED")
            return

        if _page is None:
            logger.debug("Keepalive skipped: no active page")
            continue

        try:
            result = await _page.evaluate(_KEEPALIVE_JS)
            if result and result.get("ok"):
                logger.debug("Keepalive heartbeat sent (ts=%s)", result.get("ts"))
            else:
                logger.warning("Keepalive JS returned error: %s", result)
                log_action("WHATSAPP", "Keepalive", "JS_ERROR", str(result))
        except Exception as exc:
            logger.warning("Keepalive heartbeat evaluate failed: %s", exc)
            log_action("WHATSAPP", "Keepalive", "FAIL", str(exc))


def _start_keyword_polling():
    """Start the background keyword polling task."""
    global _keyword_polling_task
    if _keyword_polling_task is not None and not _keyword_polling_task.done():
        logger.debug("Keyword polling task already running")
        return
    try:
        loop = asyncio.get_event_loop()
        _keyword_polling_task = loop.create_task(_keyword_polling_loop())
        logger.info("Keyword polling task created (interval=%ds)", KEYWORD_POLL_INTERVAL)
        log_action("WHATSAPP", "KeywordPolling", "STARTED", f"interval:{KEYWORD_POLL_INTERVAL}s")
    except RuntimeError:
        logger.warning("Cannot start keyword polling: no event loop")


async def _keyword_polling_loop():
    """Background task: poll for WhatsApp keyword matches every KEYWORD_POLL_INTERVAL seconds.

    Runs automatically after browser connects. For each keyword match found:
      - Creates a task file in Needs_Action/ directory
      - Logs detection to actions.log

    This makes the MCP server self-contained for message detection -- watcher.ps1 only
    needs to watch the Needs_Action/ filesystem, not call MCP tools directly.
    """
    import time as _time_kw_poll

    logger.info("Keyword polling loop started (interval=%ds, keywords=%s)",
                KEYWORD_POLL_INTERVAL, KEYWORDS)
    log_action("WHATSAPP", "KeywordPolling", "LOOP_STARTED",
               f"interval:{KEYWORD_POLL_INTERVAL}s,keywords:{','.join(KEYWORDS)}")

    # Initial delay to let WhatsApp fully load before first poll
    await asyncio.sleep(15)

    while True:
        try:
            await asyncio.sleep(KEYWORD_POLL_INTERVAL)
        except asyncio.CancelledError:
            logger.info("Keyword polling loop cancelled")
            log_action("WHATSAPP", "KeywordPolling", "CANCELLED")
            return

        if _browser is None or _page is None:
            logger.debug("Keyword poll skipped: no active browser")
            continue

        # Skip if chat-list is missing (avoid false negatives)
        try:
            chat_list = await _page.query_selector('[data-testid="chat-list"]')
            chat_aria = await _page.query_selector('[aria-label="Chat list"]')
            if chat_list is None and chat_aria is None:
                # Log WHY the chat-list is missing: page state + DOM sample
                try:
                    _skip_url = _page.url
                    _skip_ready = await _page.evaluate("() => document.readyState")
                    _skip_dom = await _page.evaluate(
                        "() => document.body ? document.body.innerHTML.slice(0, 300) : 'no-body'"
                    )
                    logger.info(
                        "Keyword poll skipped: chat-list not visible "
                        "(url=%s, readyState=%s, dom_sample=%s...)",
                        _skip_url, _skip_ready, _skip_dom[:120]
                    )
                except Exception as _diag_exc:
                    logger.debug("Keyword poll: could not collect DOM diagnostics: %s", _diag_exc)
                log_action("WHATSAPP", "KeywordPolling", "SKIPPED_NO_CHAT_LIST",
                           f"url:{_page.url[:80]}")
                continue
        except Exception as exc:
            logger.debug("Keyword poll: page check failed: %s", exc)
            continue

        # Force reconnect if session file is older than 2 hours (periodic save may have stalled)
        import os as _os_age_chk
        if _os_age_chk.path.exists(SESSION_STATE_FILE):
            _session_mtime = _os_age_chk.path.getmtime(SESSION_STATE_FILE)
            _session_age_s = _time_kw_poll.time() - _session_mtime
            if _session_age_s > 7200:
                logger.warning(
                    "Keyword poll: session file age=%.1fh (>2h) -- "
                    "periodic save may have stalled. Triggering reconnect.",
                    _session_age_s / 3600
                )
                log_action("WHATSAPP", "KeywordPolling", "FORCE_RECONNECT_STALE_SESSION",
                           f"session_age_h:{_session_age_s/3600:.1f}")
                if not _reconnecting:
                    asyncio.ensure_future(_auto_reconnect())

        poll_start = _time_kw_poll.time()
        logger.info("Keyword poll: checking for unread messages with keywords: %s", KEYWORDS)
        log_action("WHATSAPP", "KeywordPolling", "POLL_STARTED",
                   f"keywords:{','.join(KEYWORDS)}")

        try:
            result = await monitor_keywords()
            matches = result.get("matches", [])
            scanned = result.get("scanned_count", 0)
            poll_elapsed = _time_kw_poll.time() - poll_start
            files_created = [m.get("file_created") for m in matches if m.get("file_created")]

            if matches:
                logger.info(
                    "Keyword poll complete: scanned=%d, matches=%d, files_created=%d "
                    "(elapsed=%.1fs)",
                    scanned, len(matches), len(files_created), poll_elapsed)
                for match in matches:
                    logger.info("  -> %s | keyword=%s | file=%s",
                                match.get("contact", "?"),
                                match.get("keyword", "?"),
                                match.get("file_created", "none"))
            else:
                logger.info(
                    "Keyword poll complete: scanned=%d messages, no keyword matches "
                    "(elapsed=%.1fs)",
                    scanned, poll_elapsed)

            log_action("WHATSAPP", "KeywordPolling", "POLL_COMPLETE",
                       f"scanned:{scanned},matches:{len(matches)},files:{len(files_created)}")

            # ── Retry once after 30s if scanned == 0 (no unread found) ──────────
            # Rationale: badges sometimes fail to render on first load. A short wait
            # and re-check reduces false-negative "no messages" reports.
            if scanned == 0:
                _needs_action_dir = os.path.normpath(os.path.join(
                    os.path.dirname(os.path.abspath(__file__)), "..", "Needs_Action"
                ))
                _existing_wa = [
                    f for f in os.listdir(_needs_action_dir)
                    if f.startswith("whatsapp_") and f.endswith(".md")
                ] if os.path.isdir(_needs_action_dir) else []

                if _existing_wa:
                    logger.info(
                        "Keyword poll: scanned=0 unread BUT %d existing WhatsApp task file(s) "
                        "already in Needs_Action/ -- no unread messages, skipping retry",
                        len(_existing_wa)
                    )
                    log_action("WHATSAPP", "KeywordPolling", "NO_UNREAD_SKIPPING",
                               f"existing_files:{len(_existing_wa)}")
                else:
                    # No existing files + 0 scanned -- worth retrying
                    try:
                        _retry_url = _page.url
                        _retry_ready = await _page.evaluate("() => document.readyState")
                        _retry_dom = await _page.evaluate(
                            "() => document.body ? document.body.innerHTML.slice(0, 300) : 'no-body'"
                        )
                        logger.info(
                            "Keyword poll: scanned=0 and no existing files -- retrying in 30s. "
                            "Page state: url=%s, readyState=%s",
                            _retry_url, _retry_ready
                        )
                        logger.debug("Keyword poll: DOM sample before retry: %s", _retry_dom[:200])
                        log_action("WHATSAPP", "KeywordPolling", "ZERO_UNREAD_RETRY",
                                   f"url:{_retry_url[:80]},readyState:{_retry_ready}")
                    except Exception as _diag_exc:
                        logger.debug("Keyword poll: could not collect diagnostics for retry: %s",
                                     _diag_exc)

                    await asyncio.sleep(30)
                    try:
                        _retry_result = await monitor_keywords()
                        _retry_scanned = _retry_result.get("scanned_count", 0)
                        _retry_matches = _retry_result.get("matches", [])
                        logger.info(
                            "Keyword poll retry: scanned=%d, matches=%d",
                            _retry_scanned, len(_retry_matches)
                        )
                        log_action("WHATSAPP", "KeywordPolling", "RETRY_COMPLETE",
                                   f"scanned:{_retry_scanned},matches:{len(_retry_matches)}")
                    except Exception as _retry_exc:
                        logger.warning("Keyword poll retry failed: %s", _retry_exc)
                        log_action("WHATSAPP", "KeywordPolling", "RETRY_FAILED", str(_retry_exc))

        except Exception as exc:
            logger.error("Keyword polling error: %s", exc)
            log_action("WHATSAPP", "KeywordPolling", "POLL_ERROR", str(exc))


def _start_keepalive():
    """Start the JS keepalive heartbeat background task."""
    global _keepalive_task
    if _keepalive_task is not None and not _keepalive_task.done():
        logger.debug("Keepalive heartbeat already running")
        return
    try:
        loop = asyncio.get_event_loop()
        _keepalive_task = loop.create_task(_keepalive_heartbeat_loop())
        logger.info("Keepalive heartbeat task created (interval=%ds)", KEEPALIVE_INTERVAL)
    except RuntimeError:
        logger.warning("Cannot start keepalive: no event loop")


_auto_init_in_progress = False  # guard: prevent concurrent auto-init attempts


async def _auto_init_browser_task():
    """Background task: auto-initialize browser with retry logic.

    Attempts to launch Chromium up to 3 times (1s initial delay, 5s between retries).
    On all-attempts failure, prints actionable instructions to stderr.
    Skips if browser is already running (safe to call multiple times).
    """
    global _auto_init_in_progress
    if _auto_init_in_progress:
        logger.debug("Auto-init already in progress — skipping duplicate call")
        return
    _auto_init_in_progress = True

    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    logger.info("=" * 60)
    logger.info("AUTO_INIT_BROWSER=true @ %s", ts)
    logger.info("  Launching Chromium (3 attempts max, 5s between retries)")
    logger.info("  Session dir : %s", SESSION_PATH)
    logger.info("  State file  : %s", SESSION_STATE_FILE)
    logger.info("=" * 60)
    log_action("WHATSAPP", "Browser", "AUTO_INIT_TASK_STARTED", f"ts:{ts}")

    max_attempts = 3
    try:
        for attempt in range(1, max_attempts + 1):
            wait = 1 if attempt == 1 else 5
            logger.info("[Auto-init %d/%d] Waiting %ds before launch...", attempt, max_attempts, wait)
            log_action("WHATSAPP", "Browser", "AUTO_INIT_ATTEMPT",
                       f"attempt:{attempt},wait:{wait}s")
            await asyncio.sleep(wait)

            # Skip if browser already running (e.g., restored by another code path)
            if _browser is not None:
                logger.info("[Auto-init %d/%d] Browser already running — done", attempt, max_attempts)
                log_action("WHATSAPP", "Browser", "AUTO_INIT_SKIPPED_ALREADY_RUNNING",
                           f"attempt:{attempt}")
                return

            attempt_ts = datetime.now().strftime("%H:%M:%S")
            logger.info("[Auto-init %d/%d] Calling _get_page() @ %s", attempt, max_attempts, attempt_ts)
            log_action("WHATSAPP", "Browser", "AUTO_INIT_LAUNCHING", f"attempt:{attempt},ts:{attempt_ts}")
            try:
                await _get_page()
                logger.info("[Auto-init %d/%d] Browser launched OK @ %s",
                            attempt, max_attempts, datetime.now().strftime("%H:%M:%S"))
                log_action("WHATSAPP", "Browser", "AUTO_INIT_OK", f"attempt:{attempt}")
                return  # Success
            except Exception as exc:
                logger.error("[Auto-init %d/%d] Launch failed: %s", attempt, max_attempts, exc)
                log_action("WHATSAPP", "Browser", "AUTO_INIT_FAIL",
                           f"attempt:{attempt},error:{exc}")
                if attempt < max_attempts:
                    logger.info("[Auto-init %d/%d] Will retry in 5s...", attempt, max_attempts)

        # All attempts exhausted — print visible fallback to stderr
        fallback_msg = (
            "\n" + "=" * 60 + "\n"
            "  WARNING: Browser auto-init FAILED after 3 attempts\n"
            "  " + "=" * 56 + "\n"
            "  Chromium did not open automatically.\n\n"
            "  To launch manually, call the MCP tool:\n"
            "    Tool name : initialize_browser\n"
            "    Arguments : (none)\n\n"
            "  Or check Logs/whatsapp_debug.log for error details.\n"
            "  Session dir: " + SESSION_PATH + "\n"
            "=" * 60
        )
        print(fallback_msg, file=sys.stderr)
        logger.error("Auto-init: all %d attempts failed — browser not launched", max_attempts)
        log_action("WHATSAPP", "Browser", "AUTO_INIT_ALL_FAILED", f"attempts:{max_attempts}")

    finally:
        _auto_init_in_progress = False


def _check_session_recovery() -> dict:
    """Check if a saved session can be recovered on startup.

    Returns a dict with recovery status details. This is called before
    browser launch to inform the user whether QR scan will be needed.
    """
    result = {
        "session_state_file": SESSION_STATE_FILE,
        "recoverable": False,
        "reason": "unknown",
    }

    if not os.path.exists(SESSION_STATE_FILE):
        result["reason"] = "no session_state.json file"
        logger.info("Session recovery: no state file found — QR scan will be needed")
        log_action("WHATSAPP", "SessionRecovery", "NO_STATE_FILE")
        return result

    try:
        with open(SESSION_STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as exc:
        result["reason"] = f"invalid JSON: {exc}"
        logger.warning("Session recovery: state file exists but invalid — %s", exc)
        log_action("WHATSAPP", "SessionRecovery", "INVALID_JSON", str(exc))
        return result

    cookies = data.get("cookies", [])
    origins = data.get("origins", [])
    wa_cookies = [c for c in cookies if "whatsapp" in c.get("domain", "")]

    result["cookies_total"] = len(cookies)
    result["cookies_whatsapp"] = len(wa_cookies)
    result["origins_count"] = len(origins)

    file_size = os.path.getsize(SESSION_STATE_FILE)
    file_mtime = os.path.getmtime(SESSION_STATE_FILE)
    file_age_hours = (datetime.now().timestamp() - file_mtime) / 3600
    result["file_size"] = file_size
    result["file_age_hours"] = round(file_age_hours, 1)
    result["last_saved"] = datetime.fromtimestamp(file_mtime).strftime("%Y-%m-%d %H:%M:%S")

    if len(wa_cookies) > 0:
        result["recoverable"] = True
        result["reason"] = "valid session with WhatsApp cookies"
        logger.info(
            "Session recovery: RECOVERABLE — %d cookies (%d WhatsApp), %d origins, "
            "saved %s (%.1f hours ago), %d bytes",
            len(cookies), len(wa_cookies), len(origins),
            result["last_saved"], file_age_hours, file_size,
        )
        log_action("WHATSAPP", "SessionRecovery", "RECOVERABLE",
                   f"cookies:{len(wa_cookies)},age_h:{file_age_hours:.1f},size:{file_size}")
    else:
        result["reason"] = "no WhatsApp cookies in state file"
        logger.warning("Session recovery: state file exists but no WhatsApp cookies")
        log_action("WHATSAPP", "SessionRecovery", "NO_WA_COOKIES")

    return result


# ---------------------------------------------------------------------------
# FastMCP server — with lifespan for auto-init and graceful shutdown
# ---------------------------------------------------------------------------
from contextlib import asynccontextmanager


@asynccontextmanager
async def _server_lifespan(server):
    """FastMCP lifespan: schedule auto-init browser on startup; save session on shutdown.

    On startup: if AUTO_INIT_BROWSER=true, schedules _auto_init_browser_task() so
    the browser launches without needing an explicit tool call from the MCP client.

    On shutdown: saves session before exiting (handles the SIGINT session-loss bug).
    """
    # ── Startup diagnostics ───────────────────────────────────────────────────
    import platform as _platform
    logger.info("=== WhatsApp MCP Server Startup ===")
    logger.info("Python: %s | OS: %s %s (%s)",
                _platform.python_version(),
                _platform.system(), _platform.release(), _platform.machine())
    logger.info("Windows detail: %s", _platform.platform())

    # Playwright version
    try:
        import playwright as _pw_pkg
        _pw_ver = getattr(_pw_pkg, "__version__", "unknown")
        logger.info("Playwright package version: %s", _pw_ver)
    except ImportError:
        logger.warning("Playwright package not importable — run: pip install playwright")
        _pw_ver = "NOT_INSTALLED"

    # Chromium executable check — run sync_playwright in a thread to avoid
    # "Sync API inside asyncio loop" error (sync_playwright blocks the event loop).
    def _get_cr_exe_path() -> str:
        from playwright.sync_api import sync_playwright as _sp
        with _sp() as _spw:
            return _spw.chromium.executable_path

    try:
        _cr_exe = await asyncio.to_thread(_get_cr_exe_path)
        _cr_exists = os.path.exists(_cr_exe)
        logger.info("Chromium executable: %s (exists=%s)", _cr_exe, _cr_exists)
        if not _cr_exists:
            logger.warning("Chromium binary missing — run: playwright install chromium")
            print("\n[WhatsApp] STARTUP WARNING: Chromium binary not found.\n"
                  "  Run: playwright install chromium\n", file=sys.stderr)
    except Exception as _exc_cr:
        logger.warning("Could not query Chromium path at startup (thread): %s", _exc_cr)

    # Environment variables
    logger.info("ENV: AUTO_INIT_BROWSER=%s HEADLESS=%s KEYWORD_POLL_INTERVAL=%ss "
                "SESSION_SAVE_INTERVAL=%ss CONNECTION_MONITOR_INTERVAL=%ss "
                "RECONNECT_MAX_ATTEMPTS=%s",
                AUTO_INIT_BROWSER, HEADLESS, KEYWORD_POLL_INTERVAL,
                SESSION_SAVE_INTERVAL, CONNECTION_MONITOR_INTERVAL, RECONNECT_MAX_ATTEMPTS)
    logger.info("ENV: SESSION_PATH=%s KEYWORDS=%s", SESSION_PATH, KEYWORDS)
    # Proxy settings (can affect WhatsApp Web connectivity)
    for _proxy_var in ("HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "http_proxy", "https_proxy"):
        _pval = os.environ.get(_proxy_var)
        if _pval:
            logger.info("ENV proxy: %s=%s", _proxy_var, _pval)

    # Session directory status
    _sess_dir = Path(SESSION_PATH)
    logger.info("Session dir: %s (exists=%s)", _sess_dir, _sess_dir.exists())
    if _sess_dir.exists():
        try:
            _test_f = _sess_dir / ".startup_write_test"
            _test_f.write_text("ok")
            _test_f.unlink()
            logger.info("Session dir writable: YES")
        except OSError as _exc_w:
            logger.warning("Session dir NOT writable: %s", _exc_w)
        # Lock files
        _lock_names = ("lockfile", "SingletonLock", "SingletonCookie",
                       "SingletonSocket", "LOCK")
        _locks_found = [lk for lk in _lock_names if (_sess_dir / lk).exists()]
        if _locks_found:
            logger.warning("Stale lock files in session dir: %s", _locks_found)
        else:
            logger.info("Session dir: no stale lock files found")

    # Running Chrome/Chromium processes (Windows)
    try:
        import subprocess as _sp
        _proc_out = _sp.check_output(
            ["tasklist", "/fi", "imagename eq chrome.exe", "/fo", "csv", "/nh"],
            stderr=_sp.DEVNULL, text=True, timeout=5
        )
        _chrome_procs = [ln for ln in _proc_out.strip().splitlines() if "chrome" in ln.lower()]
        if _chrome_procs:
            logger.warning("Running Chrome processes detected (%d) — may conflict with Playwright: %s",
                           len(_chrome_procs), _chrome_procs[:3])
        else:
            logger.info("No running chrome.exe processes found")
    except Exception as _exc_proc:
        logger.debug("Could not check Chrome processes: %s", _exc_proc)

    logger.info("Debug log: %s", _DEBUG_LOG)
    logger.info("=== Startup diagnostics complete ===")

    # Print startup status to stderr so user sees it in the terminal
    has_session = _has_existing_session()
    recovery = _check_session_recovery()
    if has_session:
        print(
            "\n[WhatsApp] WhatsApp session active -- using Playwright browser\n"
            f"[WhatsApp]    Session: {recovery.get('cookies_whatsapp', '?')} cookies,"
            f" {recovery.get('file_age_hours', '?')}h old\n"
            "[WhatsApp]    Session restored from previous login -- no QR scan needed",
            file=sys.stderr,
        )
        logger.info("Startup: existing session found (%d cookies) -- will restore automatically",
                    recovery.get("cookies_whatsapp", 0))
    else:
        print(
            "\n[WhatsApp] No session -- launching Playwright browser for QR scan\n"
            "[WhatsApp]    IMPORTANT: Scan QR in the Playwright window that opens\n"
            "[WhatsApp]    Do NOT use 'start chrome' -- Playwright manages its own browser\n"
            f"[WhatsApp]    Session will save to: {SESSION_STATE_FILE}",
            file=sys.stderr,
        )
        logger.info("Startup: no existing session -- browser will open for QR scan")

    if AUTO_INIT_BROWSER:
        logger.info("Server lifespan startup: scheduling auto-init browser task...")
        log_action("WHATSAPP", "Server", "LIFESPAN_AUTO_INIT_SCHEDULED")
        asyncio.ensure_future(_auto_init_browser_task())
    else:
        logger.info("Server lifespan startup: AUTO_INIT_BROWSER=false -- browser lazy (tool call required)")
        log_action("WHATSAPP", "Server", "LIFESPAN_LAZY_INIT")

    yield  # Server runs here

    # Graceful shutdown: save session before event loop stops
    logger.info("Server lifespan shutdown: saving session before exit...")
    log_action("WHATSAPP", "Server", "LIFESPAN_SHUTDOWN_SAVING")
    try:
        await _safe_close()
        logger.info("Server lifespan shutdown: session saved and browser closed")
        log_action("WHATSAPP", "Server", "LIFESPAN_SHUTDOWN_OK")
    except Exception as exc:
        logger.warning("Server lifespan shutdown: save error: %s", exc)
        log_action("WHATSAPP", "Server", "LIFESPAN_SHUTDOWN_FAIL", str(exc))


try:
    mcp = FastMCP("whatsapp", lifespan=_server_lifespan)
    logger.debug("FastMCP initialized with lifespan support")
except TypeError:
    # Older FastMCP version without lifespan parameter support
    mcp = FastMCP("whatsapp")
    logger.warning(
        "FastMCP lifespan not supported by installed version — "
        "AUTO_INIT_BROWSER and graceful session save on shutdown are unavailable. "
        "Upgrade mcp package: pip install 'mcp[cli]>=1.0'"
    )


@mcp.tool()
async def health_check() -> dict:
    """
    Check WhatsApp MCP server health and Playwright status.

    Returns:
      - status: "ok" (server running)
      - playwright_installed: whether playwright package is available
      - browser_connected: whether a browser session is active
      - session_path: path to session storage
      - timestamp: current server time
    """
    pw_installed = _check_playwright()
    browser_active = _browser is not None and _page is not None

    import time as _time
    periodic_running = _periodic_save_task is not None and not _periodic_save_task.done()
    last_save_ago = int(_time.time() - _last_session_save) if _last_session_save > 0 else None

    result = {
        "status": "ok",
        "server": "whatsapp-mcp",
        "playwright_installed": pw_installed,
        "browser_connected": browser_active,
        "session_path": str(SESSION_PATH),
        "session_recoverable": _has_existing_session(),
        "periodic_save_active": periodic_running,
        "periodic_save_interval_s": SESSION_SAVE_INTERVAL,
        "last_session_save_seconds_ago": last_save_ago,
        "connection_monitor_active": (
            _connection_monitor_task is not None and not _connection_monitor_task.done()
        ),
        "connection_monitor_interval_s": CONNECTION_MONITOR_INTERVAL,
        "keepalive_active": _keepalive_task is not None and not _keepalive_task.done(),
        "keepalive_interval_s": KEEPALIVE_INTERVAL,
        "auto_reconnecting": _reconnecting,
        "reconnect_attempt": _reconnect_attempt,
        "reconnect_max_attempts": RECONNECT_MAX_ATTEMPTS,
        "headless": HEADLESS,
        "timestamp": datetime.now().isoformat(),
    }
    # Belt-and-suspenders auto-init: trigger browser launch on first health_check
    # if AUTO_INIT_BROWSER=true but browser isn't running yet (handles lifespan not supported).
    if AUTO_INIT_BROWSER and not browser_active and not _reconnecting and not _auto_init_in_progress:
        logger.info("health_check: AUTO_INIT_BROWSER=true, browser inactive — scheduling init task")
        log_action("WHATSAPP", "Browser", "AUTO_INIT_TRIGGERED_BY_HEALTH_CHECK")
        result["auto_init_triggered"] = True
        asyncio.ensure_future(_auto_init_browser_task())
    else:
        result["auto_init_triggered"] = False

    log_action("WHATSAPP", "HealthCheck", "OK", f"playwright:{pw_installed},browser:{browser_active}")
    return result


@mcp.tool()
async def mcp_status() -> dict:
    """
    Get quick status summary for all configured MCP servers.

    Checks Gmail, LinkedIn, WhatsApp, and Filesystem integrations without
    launching a browser or making external calls.

    Returns a dict with one key per server and a human-readable status string:
      - "connected"           : credentials configured and/or session active
      - "partial (N cookies)" : WhatsApp session exists but has few cookies
      - "not configured"      : credentials missing or placeholder in .env
      - "no session"          : WhatsApp session file absent or invalid
      - "ok"                  : filesystem folders accessible
      - "issues: <detail>"    : filesystem folder(s) missing or inaccessible
    """
    import os as _os_status

    status: dict = {}

    # ── Gmail ────────────────────────────────────────────────────────────────
    _gmail_id     = _os_status.environ.get("GMAIL_CLIENT_ID", "")
    _gmail_secret = _os_status.environ.get("GMAIL_CLIENT_SECRET", "")
    _gmail_token  = _os_status.environ.get("GMAIL_REFRESH_TOKEN", "")

    def _is_real_cred(val: str) -> bool:
        return bool(val) and not val.startswith("your") and not val.startswith("<") and len(val) > 8

    gmail_ok = _is_real_cred(_gmail_id) and _is_real_cred(_gmail_secret) and _is_real_cred(_gmail_token)
    status["gmail"] = "connected" if gmail_ok else "not configured"

    # ── LinkedIn ─────────────────────────────────────────────────────────────
    _li_id     = _os_status.environ.get("LINKEDIN_CLIENT_ID", "")
    _li_secret = _os_status.environ.get("LINKEDIN_CLIENT_SECRET", "")
    _li_token  = _os_status.environ.get("LINKEDIN_ACCESS_TOKEN", "")

    li_ok = _is_real_cred(_li_id) and _is_real_cred(_li_secret) and _is_real_cred(_li_token)
    status["linkedin"] = "connected" if li_ok else "not configured"

    # ── WhatsApp (session_state.json) ─────────────────────────────────────────
    if not _os_status.path.exists(SESSION_STATE_FILE):
        status["whatsapp"] = "no session"
    else:
        _wa_size = _os_status.path.getsize(SESSION_STATE_FILE)
        if _wa_size < 100:
            status["whatsapp"] = "no session (file too small)"
        else:
            try:
                with open(SESSION_STATE_FILE, "r", encoding="utf-8") as _sf:
                    _sd = json.load(_sf)
                _wa_cookies = [c for c in _sd.get("cookies", []) if "whatsapp" in c.get("domain", "")]
                _wa_count = len(_wa_cookies)
                if _wa_count >= 3:
                    # Also indicate if browser is currently active
                    if _browser is not None and _page is not None:
                        status["whatsapp"] = f"connected ({_wa_count} cookies, browser active)"
                    else:
                        status["whatsapp"] = f"connected ({_wa_count} cookies)"
                elif _wa_count >= 1:
                    status["whatsapp"] = f"partial ({_wa_count} cookies)"
                else:
                    status["whatsapp"] = "no session (0 WhatsApp cookies)"
            except Exception as _exc_wa:
                status["whatsapp"] = f"error reading session: {_exc_wa}"

    # ── Filesystem ────────────────────────────────────────────────────────────
    _vault_root = _os_status.path.normpath(
        _os_status.path.join(_os_status.path.dirname(_os_status.path.abspath(__file__)), "..")
    )
    _required_folders = ["Needs_Action", "Plans", "Done", "Logs", "Pending_Approval"]
    _missing = [f for f in _required_folders if not _os_status.path.isdir(_os_status.path.join(_vault_root, f))]
    if _missing:
        status["filesystem"] = f"issues: missing {', '.join(_missing)}"
    else:
        status["filesystem"] = "ok"

    log_action("WHATSAPP", "MCPStatus", "CALLED",
               f"gmail:{status['gmail'][:20]},wa:{status['whatsapp'][:30]},fs:{status['filesystem'][:20]}")
    logger.info("mcp_status: %s", status)
    return status


@mcp.tool()
async def verify_mcp_config() -> dict:
    """
    Read .mcp.json and report which servers are configured vs actually loaded.

    Reads the .mcp.json file from the project root, lists all configured
    servers, and checks each one for loaded/credential status.

    Returns:
      - config_path: absolute path to .mcp.json
      - config_exists: whether the file was found
      - servers: dict of server_name -> {command, status, detail}
      - summary: human-readable overall status
    """
    import json as _json_mcp

    _vault_root = os.path.normpath(
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    )
    _mcp_path = os.path.join(_vault_root, ".mcp.json")

    result: dict = {
        "config_path": _mcp_path,
        "config_exists": os.path.exists(_mcp_path),
        "servers": {},
        "summary": "",
    }

    if not result["config_exists"]:
        result["summary"] = "ERROR: .mcp.json not found at " + _mcp_path
        logger.warning("verify_mcp_config: .mcp.json not found at %s", _mcp_path)
        return result

    try:
        with open(_mcp_path, "r", encoding="utf-8") as _f:
            _cfg = _json_mcp.load(_f)
    except Exception as _exc:
        result["summary"] = f"ERROR: could not parse .mcp.json -- {_exc}"
        logger.error("verify_mcp_config: parse error: %s", _exc)
        return result

    _servers_cfg = _cfg.get("mcpServers", {})
    _loaded = []
    _missing = []

    for _name, _srv in _servers_cfg.items():
        _cmd = _srv.get("command", "(none)")
        _args = " ".join(_srv.get("args", []))
        _entry: dict = {"command": f"{_cmd} {_args}".strip(), "status": "unknown", "detail": ""}

        if _name == "gmail":
            _id     = os.environ.get("GMAIL_CLIENT_ID", "")
            _secret = os.environ.get("GMAIL_CLIENT_SECRET", "")
            _token  = os.environ.get("GMAIL_REFRESH_TOKEN", "")

            def _real(v: str) -> bool:
                return bool(v) and not v.startswith("your") and not v.startswith("${") and len(v) > 8

            if _real(_id) and _real(_secret) and _real(_token):
                _entry["status"] = "loaded"
                _entry["detail"] = "credentials present in environment"
                _loaded.append(_name)
            else:
                _missing_vars = [v for v, val in [
                    ("GMAIL_CLIENT_ID", _id),
                    ("GMAIL_CLIENT_SECRET", _secret),
                    ("GMAIL_REFRESH_TOKEN", _token),
                ] if not _real(val)]
                _entry["status"] = "missing"
                _entry["detail"] = f"credentials not set: {', '.join(_missing_vars)}"
                _missing.append(_name)

        elif _name == "whatsapp":
            _sf = SESSION_STATE_FILE
            if os.path.exists(_sf) and os.path.getsize(_sf) > 100:
                _entry["status"] = "loaded"
                _entry["detail"] = f"session file present ({os.path.getsize(_sf)} bytes)"
                _loaded.append(_name)
            else:
                _entry["status"] = "missing"
                _entry["detail"] = "no valid session_state.json -- scan QR to authenticate"
                _missing.append(_name)

        elif _name == "linkedin":
            _li_id    = os.environ.get("LINKEDIN_CLIENT_ID", "")
            _li_token = os.environ.get("LINKEDIN_ACCESS_TOKEN", "")

            def _real_li(v: str) -> bool:
                return bool(v) and not v.startswith("your") and not v.startswith("${") and len(v) > 8

            if _real_li(_li_id) and _real_li(_li_token):
                _entry["status"] = "loaded"
                _entry["detail"] = "credentials present in environment"
                _loaded.append(_name)
            else:
                _entry["status"] = "missing"
                _entry["detail"] = "LINKEDIN_CLIENT_ID or LINKEDIN_ACCESS_TOKEN not set"
                _missing.append(_name)

        else:
            # Generic: just confirm the entry exists in config
            _entry["status"] = "configured"
            _entry["detail"] = "present in .mcp.json (no credential check available)"
            _loaded.append(_name)

        result["servers"][_name] = _entry

    total = len(_servers_cfg)
    result["summary"] = (
        f"{len(_loaded)}/{total} servers ready. "
        + (f"Missing credentials: {', '.join(_missing)}." if _missing else "All servers loaded.")
    )

    logger.info("verify_mcp_config: %s", result["summary"])
    log_action("WHATSAPP", "VerifyMcpConfig", "CALLED", result["summary"][:80])
    return result


@mcp.tool()
async def debug_session() -> dict:
    """
    Debug WhatsApp session status. Returns comprehensive session diagnostics.

    Shows:
      - Browser state (connected, page URL, title)
      - Session directory contents and sizes
      - Session state file validity
      - Cookie and origin counts
      - Any errors encountered
    """
    logger.info("debug_session tool called")
    log_action("WHATSAPP", "DebugSession", "CALLED")

    result = {
        "timestamp": datetime.now().isoformat(),
        "browser_active": _browser is not None,
        "page_active": _page is not None,
    }

    # Browser state
    if _page is not None:
        try:
            result["page_url"] = _page.url
            result["page_title"] = await _page.title()
        except Exception as exc:
            result["page_error"] = str(exc)

    # Session file verification
    result["session"] = _verify_session()

    # Try saving session if browser is active
    if _browser is not None and _page is not None:
        try:
            save_result = await _save_session()
            result["save_attempt"] = save_result
        except Exception as exc:
            result["save_error"] = str(exc)

    log_action("WHATSAPP", "DebugSession", "COMPLETE", f"browser:{result['browser_active']}")
    logger.info("debug_session result: %s", json.dumps(result, indent=2, default=str))
    return result


@mcp.tool()
async def save_session_now() -> dict:
    """
    Force-save the current WhatsApp session to disk.

    Call this after scanning the QR code to ensure the session persists.
    Returns save status and verification details.
    """
    logger.info("save_session_now tool called")
    log_action("WHATSAPP", "ForceSave", "CALLED")

    if _browser is None or _page is None:
        return {
            "status": "error",
            "message": "No active browser session. Call check_unread_messages first to launch browser.",
        }

    save_result = await _save_session()
    verify = _verify_session()

    return {
        "status": "ok",
        "save": save_result,
        "verification": verify,
        "timestamp": datetime.now().isoformat(),
    }


@mcp.tool()
async def trigger_save_after_scan() -> dict:
    """
    Manually trigger session save after QR scan — call this if auto-detection missed it.

    Forces session save regardless of auto-detection state. Use this tool immediately
    after scanning the QR code on your phone if session_state.json was not created
    automatically.

    Steps performed:
      1. Logs current page URL and selector states for diagnostics
      2. Waits 5 seconds for WhatsApp to finish setting session cookies
      3. Calls _save_and_verify_session() with 5 retries (3s settle wait each)
      4. If <10 cookies captured, waits 5s and retries once more for full cookie set
      5. Returns full diagnostics including cookie count, file size, and verification status

    Returns:
      - status: "ok" | "error" | "no_browser"
      - cookies_count: number of WhatsApp cookies in saved session
      - file_size: size of session_state.json in bytes
      - verified: whether min cookie threshold (3) was met
      - page_url: current page URL (should NOT contain 'qr' if scan succeeded)
      - selectors: dict of selector states checked before save
      - message: human-readable outcome description
    """
    logger.info("trigger_save_after_scan tool called")
    log_action("WHATSAPP", "ManualSave", "CALLED")

    if _browser is None or _page is None:
        return {
            "status": "no_browser",
            "message": (
                "No active browser session. Call initialize_browser first, "
                "then scan the QR code, then call this tool."
            ),
        }

    # Snapshot current page state for diagnostics
    diag = {}
    try:
        diag["page_url"] = _page.url
        diag["page_title"] = await _page.title()
        diag["chat_list"] = (await _page.query_selector('[data-testid="chat-list"]')) is not None
        diag["qr_canvas"] = (await _page.query_selector('canvas[aria-label]')) is not None
        diag["side_element"] = (await _page.query_selector('[data-testid="side"]')) is not None
        logger.info(
            "trigger_save_after_scan diagnostics: url=%s chat-list=%s qr-canvas=%s side=%s",
            diag["page_url"], diag["chat_list"], diag["qr_canvas"], diag["side_element"],
        )
        log_action(
            "WHATSAPP", "ManualSave", "PRE_SAVE_STATE",
            f"url:{diag['page_url'][:60]},chat:{diag['chat_list']},"
            f"qr:{diag['qr_canvas']},side:{diag['side_element']}",
        )
    except Exception as exc:
        logger.warning("trigger_save_after_scan: page state check failed: %s", exc)
        diag["state_error"] = str(exc)

    print(
        "\n[WhatsApp] trigger_save_after_scan: forcing session save...\n"
        f"[WhatsApp] Current URL: {diag.get('page_url', 'unknown')}\n"
        "[WhatsApp] Waiting 5s for cookies to settle before save...",
        file=sys.stderr,
    )

    # Save with verification (5 attempts, 5s initial settle, min 3 cookies)
    verify = await _save_and_verify_session(
        wait_before_save=5.0,
        max_attempts=5,
        min_cookies=3,
        label="manual-trigger",
    )

    cookie_count = verify.get("cookies_count", 0)
    file_size = verify.get("file_size", 0)
    verified = verify.get("verified", False)

    # If <10 cookies, wait and retry once to capture remaining WhatsApp cookies
    if cookie_count < 10:
        logger.warning(
            "trigger_save_after_scan: only %d cookies (ideal 10+) — "
            "retrying in 5s for full cookie set", cookie_count,
        )
        log_action("WHATSAPP", "ManualSave", "LOW_COOKIE_RETRY", f"cookies:{cookie_count}")
        print(
            f"\n[WhatsApp] trigger_save_after_scan: {cookie_count}/10+ cookies captured.\n"
            "[WhatsApp] Retrying in 5s for full cookie set...",
            file=sys.stderr,
        )
        retry = await _save_and_verify_session(
            wait_before_save=5.0,
            max_attempts=5,
            min_cookies=10,
            label="manual-trigger-retry",
        )
        if retry.get("cookies_count", 0) > cookie_count:
            cookie_count = retry.get("cookies_count", 0)
            file_size = retry.get("file_size", file_size)
            verified = retry.get("verified", verified)
            log_action("WHATSAPP", "ManualSave", "RETRY_IMPROVED",
                       f"cookies:{cookie_count},size:{file_size}")

    log_action(
        "WHATSAPP", "ManualSave", "COMPLETE",
        f"cookies:{cookie_count},size:{file_size},verified:{verified}",
    )

    if verified:
        msg = (
            f"Session saved successfully: {cookie_count} cookies, {file_size} bytes. "
            f"session_state.json is at: {SESSION_STATE_FILE}"
        )
        if cookie_count < 10:
            msg += (
                f" WARNING: only {cookie_count}/10 ideal cookies captured. "
                "The session may be unstable. Try calling this tool again in 30 seconds."
            )
    else:
        msg = (
            f"Save attempted but verification failed: {cookie_count} cookies (need >= 3), "
            f"{file_size} bytes. Check that you scanned the QR code successfully. "
            "Try calling this tool again in 30 seconds."
        )

    print(f"\n[WhatsApp] trigger_save_after_scan: {msg}", file=sys.stderr)
    logger.info("trigger_save_after_scan complete: %s", msg)

    return {
        "status": "ok" if verified else "error",
        "cookies_count": cookie_count,
        "file_size": file_size,
        "verified": verified,
        "page_url": diag.get("page_url", "unknown"),
        "selectors": {
            "chat_list": diag.get("chat_list", False),
            "qr_canvas": diag.get("qr_canvas", False),
            "side_element": diag.get("side_element", False),
        },
        "message": msg,
        "session_file": SESSION_STATE_FILE,
        "timestamp": datetime.now().isoformat(),
    }


@mcp.tool()
async def diagnose_browser_launch() -> dict:
    """
    Diagnose Chromium browser launch issues without launching a browser.

    Checks common causes of exitCode=21 ("Target page, context or browser has been closed"):
      - Playwright package version
      - Chromium executable path and existence
      - Session directory permissions (writable?)
      - Stale lock files (lockfile, SingletonLock, etc.)
      - Existing Chrome/Chromium processes
      - Session state file status

    Returns dict with diagnostic results and recommended fixes.
    """
    import shutil
    import subprocess

    logger.info("diagnose_browser_launch tool called")
    log_action("WHATSAPP", "Diagnose", "CALLED")

    result = {
        "timestamp": datetime.now().isoformat(),
        "session_path": SESSION_PATH,
        "session_state_file": SESSION_STATE_FILE,
    }

    # 1. Playwright version
    try:
        import playwright
        result["playwright_version"] = getattr(playwright, "__version__", "unknown")
        result["playwright_installed"] = True
    except ImportError:
        result["playwright_installed"] = False
        result["playwright_version"] = None
        result["fix_playwright"] = "Run: pip install playwright && playwright install chromium"

    # 2. Chromium executable — use thread to avoid "Sync API inside asyncio loop" error
    def _diag_get_chromium_path() -> str:
        from playwright.sync_api import sync_playwright as _sp_diag
        with _sp_diag() as _p:
            return _p.chromium.executable_path

    try:
        chromium_path = await asyncio.to_thread(_diag_get_chromium_path)
        result["chromium_path"] = chromium_path
        result["chromium_exists"] = os.path.exists(chromium_path)
        if not result["chromium_exists"]:
            result["fix_chromium"] = "Run: playwright install chromium"
    except Exception as exc:
        result["chromium_check_error"] = str(exc)
        result["fix_chromium"] = "Run: playwright install chromium"

    # 3. Session directory
    session_dir = Path(SESSION_PATH)
    result["session_dir_exists"] = session_dir.exists()
    result["session_dir_writable"] = False
    if session_dir.exists():
        try:
            test_file = session_dir / ".diag_write_test"
            test_file.write_text("ok")
            test_file.unlink()
            result["session_dir_writable"] = True
        except OSError as exc:
            result["session_dir_write_error"] = str(exc)
            result["fix_permissions"] = f"Fix write permissions on: {session_dir}"

    # 4. Stale lock files
    lock_candidates = [
        session_dir / "lockfile",
        session_dir / "Default" / "lockfile",
        session_dir / "SingletonLock",
        session_dir / "SingletonCookie",
        session_dir / "SingletonSocket",
    ]
    found_locks = [str(p) for p in lock_candidates if p.exists()]
    result["stale_locks_found"] = found_locks
    result["stale_locks_count"] = len(found_locks)
    if found_locks:
        result["fix_locks"] = (
            "Stale locks detected (primary cause of exitCode=21). "
            "Clear them by calling initialize_browser — it runs _clear_stale_locks() automatically. "
            f"Or delete manually: {found_locks}"
        )

    # 5. Existing Chrome/Chromium processes (Windows)
    try:
        result_proc = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq chrome.exe", "/NH", "/FO", "CSV"],
            capture_output=True, text=True, timeout=5,
        )
        chrome_procs = [line for line in result_proc.stdout.splitlines() if "chrome.exe" in line.lower()]
        result["chrome_processes_running"] = len(chrome_procs)
        if len(chrome_procs) > 0:
            result["fix_chrome_conflict"] = (
                f"{len(chrome_procs)} Chrome process(es) running. "
                "They may lock the profile directory. Close Chrome or use a different SESSION_PATH."
            )
    except Exception as exc:
        result["chrome_process_check_error"] = str(exc)

    # 6. Session state file
    result["session_state_exists"] = os.path.exists(SESSION_STATE_FILE)
    if result["session_state_exists"]:
        result["session_state_size"] = os.path.getsize(SESSION_STATE_FILE)
        result["session_valid"] = _has_existing_session()
    else:
        result["session_valid"] = False

    # 7. Browser current state
    result["browser_active"] = _browser is not None
    result["page_active"] = _page is not None

    # 8. Summary recommendation
    issues = []
    if not result.get("playwright_installed"):
        issues.append("Playwright not installed")
    if not result.get("chromium_exists", True):
        issues.append("Chromium binary missing")
    if not result.get("session_dir_writable", True):
        issues.append("Session dir not writable")
    if found_locks:
        issues.append(f"{len(found_locks)} stale lock file(s) found (exitCode=21 cause)")
    if result.get("chrome_processes_running", 0) > 0:
        issues.append(f"{result['chrome_processes_running']} Chrome process(es) may conflict")

    result["issues_found"] = issues
    result["recommendation"] = (
        "Run initialize_browser to clear locks and retry launch." if issues else
        "No obvious issues found. Try calling initialize_browser."
    )

    log_action("WHATSAPP", "Diagnose", "COMPLETE",
               f"issues:{len(issues)},locks:{len(found_locks)}")
    logger.info("diagnose_browser_launch: %d issues found: %s", len(issues), issues)
    return result


@mcp.tool()
async def verify_session_saved() -> dict:
    """
    Verify the WhatsApp session file was saved correctly after QR scan.

    Use this tool immediately after scanning the QR code to confirm the session
    was persisted. Returns comprehensive diagnostics to debug save failures.

    Returns:
      - file_exists: whether session_state.json exists at the expected path
      - file_path: absolute path where the file should be (for manual check)
      - file_size: file size in bytes (must be >100 to be valid)
      - file_valid: whether the file is valid JSON
      - cookies_total: total number of cookies in the file
      - cookies_whatsapp: number of WhatsApp-domain cookies (need >= 3 for valid session)
      - origins_count: number of localStorage origins captured
      - session_dir_exists: whether the session directory exists
      - session_dir_files: number of files in the Chromium profile dir
      - is_valid: overall validity (file exists + size>100 + wa_cookies>=3)
      - recommendation: human-readable next step
    """
    logger.info("verify_session_saved tool called")
    log_action("WHATSAPP", "VerifySession", "CALLED")

    result = {
        "file_path": SESSION_STATE_FILE,
        "session_dir": SESSION_PATH,
        "file_exists": False,
        "file_size": 0,
        "file_valid": False,
        "cookies_total": 0,
        "cookies_whatsapp": 0,
        "origins_count": 0,
        "session_dir_exists": os.path.exists(SESSION_PATH),
        "session_dir_files": 0,
        "is_valid": False,
        "browser_active": _browser is not None,
        "page_active": _page is not None,
        "recommendation": "",
        "timestamp": datetime.now().isoformat(),
    }

    # Count files in session dir (Chromium profile)
    try:
        if os.path.exists(SESSION_PATH):
            files = list(Path(SESSION_PATH).iterdir())
            result["session_dir_files"] = len(files)
    except OSError:
        pass

    # Check the session_state.json file
    if not os.path.exists(SESSION_STATE_FILE):
        result["recommendation"] = (
            "session_state.json not found. "
            "1) Ensure QR code was scanned and WhatsApp chat list loaded. "
            "2) Call check_unread_messages to trigger browser launch. "
            f"3) Expected path: {SESSION_STATE_FILE}"
        )
        log_action("WHATSAPP", "VerifySession", "FILE_MISSING", SESSION_STATE_FILE)
        return result

    result["file_exists"] = True
    result["file_size"] = os.path.getsize(SESSION_STATE_FILE)

    if result["file_size"] < 100:
        result["recommendation"] = (
            f"session_state.json is only {result['file_size']} bytes — likely corrupt or empty. "
            "Call save_session_now() to overwrite with fresh data."
        )
        log_action("WHATSAPP", "VerifySession", "FILE_TOO_SMALL",
                   f"size:{result['file_size']}")
        return result

    # Parse the JSON
    try:
        with open(SESSION_STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        result["file_valid"] = True
        cookies = data.get("cookies", [])
        origins = data.get("origins", [])
        wa_cookies = [c for c in cookies if "whatsapp" in c.get("domain", "")]
        result["cookies_total"] = len(cookies)
        result["cookies_whatsapp"] = len(wa_cookies)
        result["origins_count"] = len(origins)
    except Exception as exc:
        result["recommendation"] = (
            f"session_state.json exists but contains invalid JSON: {exc}. "
            "Call save_session_now() to recreate it."
        )
        log_action("WHATSAPP", "VerifySession", "INVALID_JSON", str(exc))
        return result

    # Overall validity check
    result["is_valid"] = result["cookies_whatsapp"] >= 3

    if result["is_valid"]:
        result["recommendation"] = (
            f"Session is valid: {result['cookies_whatsapp']} WhatsApp cookies, "
            f"{result['file_size']} bytes. Server restart will load this automatically."
        )
        log_action("WHATSAPP", "VerifySession", "VALID",
                   f"wa_cookies:{result['cookies_whatsapp']},size:{result['file_size']}")
    else:
        result["recommendation"] = (
            f"Session has only {result['cookies_whatsapp']} WhatsApp cookies (need >= 3). "
            "Call save_session_now() or wait 30s and call verify_session_saved() again — "
            "WhatsApp may still be setting cookies."
        )
        log_action("WHATSAPP", "VerifySession", "LOW_COOKIES",
                   f"wa_cookies:{result['cookies_whatsapp']},total:{result['cookies_total']}")

    logger.info("verify_session_saved: valid=%s, wa_cookies=%d, size=%d, path=%s",
                result["is_valid"], result["cookies_whatsapp"], result["file_size"],
                SESSION_STATE_FILE)
    return result


@mcp.tool()
async def get_session_status() -> dict:
    """
    Get WhatsApp session status summary.

    Returns:
      - active: whether a browser session is currently connected
      - last_saved: ISO timestamp of last session save (or null)
      - file_size: size of session_state.json in bytes (0 if missing)
      - session_age_hours: how old the saved session is
      - periodic_save_running: whether background saves are active
    """
    import time as _time

    active = _browser is not None and _page is not None
    result = {
        "active": active,
        "last_saved": None,
        "file_size": 0,
        "session_age_hours": None,
        "periodic_save_running": _periodic_save_task is not None and not _periodic_save_task.done(),
    }

    if os.path.exists(SESSION_STATE_FILE):
        result["file_size"] = os.path.getsize(SESSION_STATE_FILE)
        mtime = os.path.getmtime(SESSION_STATE_FILE)
        result["last_saved"] = datetime.fromtimestamp(mtime).isoformat()
        result["session_age_hours"] = round((_time.time() - mtime) / 3600, 2)

    if _last_session_save > 0:
        result["last_memory_save_seconds_ago"] = int(_time.time() - _last_session_save)

    log_action("WHATSAPP", "SessionStatus", "QUERIED", f"active:{active}")
    return result


@mcp.tool()
async def monitor_connection_status() -> dict:
    """
    Check WhatsApp connection health and auto-reconnect if the session dropped.

    Polls every call to verify the browser page is responsive and WhatsApp
    is loaded. If the session is lost it triggers an immediate auto-reconnect
    attempt and returns the outcome.

    Returns:
      - browser_active: whether a browser context exists
      - page_responsive: whether the page answers title() without error
      - whatsapp_loaded: whether the chat-list selector is present
      - reconnect_triggered: whether a reconnect was started this call
      - monitor_running: whether the 30s background health-check is active
      - status: "ok" | "reconnecting" | "disconnected"
    """
    import time as _time

    logger.info("monitor_connection_status tool called")
    log_action("WHATSAPP", "ConnectionMonitor", "MANUAL_CHECK")

    result = {
        "browser_active": _browser is not None,
        "page_responsive": False,
        "whatsapp_loaded": False,
        "reconnect_triggered": False,
        "monitor_running": (
            _connection_monitor_task is not None and not _connection_monitor_task.done()
        ),
        "reconnecting_in_progress": _reconnecting,
        "timestamp": datetime.now().isoformat(),
    }

    if _page is not None:
        try:
            await _page.title()
            result["page_responsive"] = True

            # Check if WhatsApp chat list is visible (session active)
            chat_list = await _page.query_selector('[data-testid="chat-list"]')
            result["whatsapp_loaded"] = chat_list is not None
        except Exception as exc:
            logger.warning("Connection status: page unresponsive: %s", exc)
            result["page_error"] = str(exc)

    # Determine overall status and trigger reconnect if needed
    if result["browser_active"] and result["page_responsive"] and result["whatsapp_loaded"]:
        result["status"] = "ok"
        log_action("WHATSAPP", "ConnectionMonitor", "STATUS_OK")
    elif _reconnecting:
        result["status"] = "reconnecting"
        log_action("WHATSAPP", "ConnectionMonitor", "STATUS_RECONNECTING")
    elif not result["page_responsive"] and not _reconnecting:
        # Trigger immediate reconnect
        result["reconnect_triggered"] = True
        result["status"] = "reconnecting"
        logger.info("monitor_connection_status: triggering auto-reconnect")
        log_action("WHATSAPP", "ConnectionMonitor", "RECONNECT_TRIGGERED_BY_TOOL")
        asyncio.ensure_future(_auto_reconnect())
    else:
        result["status"] = "disconnected"
        log_action("WHATSAPP", "ConnectionMonitor", "STATUS_DISCONNECTED")

    logger.info("monitor_connection_status result: %s", result)
    return result


@mcp.tool()
async def get_browser_status() -> dict:
    """
    Get current browser and WhatsApp session status at a glance.

    Lighter than debug_session — no side effects, no save attempts.
    Use this to quickly check if the browser launched and if WhatsApp is ready.

    Returns:
      - browser_launched: whether Chromium is running
      - qr_shown: whether QR code canvas is visible (session needed)
      - session_active: whether WhatsApp chat list is loaded (session valid)
      - auto_init_enabled: whether AUTO_INIT_BROWSER=true is configured
      - auto_init_in_progress: whether init task is currently running
      - session_file_exists: whether session_state.json is on disk
      - session_file_valid: whether it has valid WhatsApp cookies
      - recommendation: what to do next
    """
    logger.info("get_browser_status tool called")
    log_action("WHATSAPP", "BrowserStatus", "CALLED")

    browser_launched = _browser is not None
    qr_shown = False
    session_active = False

    if _page is not None:
        try:
            await _page.title()  # confirm page responsive
            chat_list = await _page.query_selector('[data-testid="chat-list"]')
            session_active = chat_list is not None
            if not session_active:
                qr_canvas = await _page.query_selector('canvas[aria-label="Scan this QR code"]')
                qr_shown = qr_canvas is not None
        except Exception as exc:
            logger.debug("get_browser_status: page check failed: %s", exc)

    session_file_exists = os.path.exists(SESSION_STATE_FILE)
    session_file_valid = _has_existing_session()

    if session_active:
        recommendation = "Session active — WhatsApp is ready. All tools functional."
    elif qr_shown:
        recommendation = "QR code visible — scan it with your phone now, then call verify_session_saved()."
    elif browser_launched:
        recommendation = "Browser running but WhatsApp not loaded — wait a few seconds and retry."
    elif _auto_init_in_progress:
        recommendation = "Auto-init in progress — browser launching. Check again in 10 seconds."
    elif AUTO_INIT_BROWSER:
        recommendation = "Browser not launched yet. Call initialize_browser() or wait for auto-init."
    else:
        recommendation = "Browser not launched. Call initialize_browser() to start."

    result = {
        "browser_launched": browser_launched,
        "qr_shown": qr_shown,
        "session_active": session_active,
        "auto_init_enabled": AUTO_INIT_BROWSER,
        "auto_init_in_progress": _auto_init_in_progress,
        "session_file_exists": session_file_exists,
        "session_file_valid": session_file_valid,
        "session_file_path": SESSION_STATE_FILE,
        "recommendation": recommendation,
        "timestamp": datetime.now().isoformat(),
    }
    log_action("WHATSAPP", "BrowserStatus", "OK",
               f"launched:{browser_launched},qr:{qr_shown},active:{session_active}")
    logger.info("get_browser_status: launched=%s, qr=%s, active=%s",
                browser_launched, qr_shown, session_active)
    return result


@mcp.tool()
async def initialize_browser() -> dict:
    """
    Launch the Chromium browser and open WhatsApp Web.

    Call this immediately after server start to trigger browser initialization.
    If a saved session exists, WhatsApp loads automatically (no QR needed).
    If no session exists, a QR code appears in the browser window — scan it
    with your phone to establish the session.

    After scanning, call verify_session_saved() to confirm the session was saved.

    Returns:
      - status: "ok" | "error"
      - browser_active: whether Chromium is running
      - page_responsive: whether the page responds to JavaScript
      - whatsapp_loaded: whether the chat list is visible (session active)
      - session_recoverable: whether a saved session file exists on disk
      - message: human-readable status description
    """
    logger.info("initialize_browser tool called")
    log_action("WHATSAPP", "Browser", "INITIALIZE_TOOL_CALLED")

    try:
        page = await _get_page()
    except Exception as exc:
        logger.error("initialize_browser: _get_page() failed: %s", exc)
        log_action("WHATSAPP", "Browser", "INITIALIZE_FAIL", str(exc))
        return {
            "status": "error",
            "browser_active": _browser is not None,
            "page_responsive": False,
            "whatsapp_loaded": False,
            "session_recoverable": _has_existing_session(),
            "error": str(exc),
            "timestamp": datetime.now().isoformat(),
        }

    browser_active = _browser is not None
    page_responsive = False
    whatsapp_loaded = False

    if page is not None:
        try:
            await page.title()
            page_responsive = True
        except Exception as exc:
            logger.warning("initialize_browser: page title() failed: %s", exc)

        try:
            chat_list = await page.query_selector('[data-testid="chat-list"]')
            whatsapp_loaded = chat_list is not None
        except Exception as exc:
            logger.warning("initialize_browser: chat-list check failed: %s", exc)

    session_recoverable = _has_existing_session()

    if whatsapp_loaded:
        message = "WhatsApp loaded — session active. Ready to use."
    elif browser_active and page_responsive:
        if session_recoverable:
            message = "Browser launched with saved session — WhatsApp loading, retry in a few seconds."
        else:
            message = "Browser launched — scan the QR code in the browser window, then call verify_session_saved()."
    else:
        message = "Browser launched but page not responding — check Chromium window."

    log_action("WHATSAPP", "Browser", "INITIALIZE_OK",
               f"active:{browser_active},responsive:{page_responsive},wa:{whatsapp_loaded}")
    logger.info("initialize_browser: active=%s, responsive=%s, whatsapp=%s",
                browser_active, page_responsive, whatsapp_loaded)

    return {
        "status": "ok",
        "browser_active": browser_active,
        "page_responsive": page_responsive,
        "whatsapp_loaded": whatsapp_loaded,
        "session_recoverable": session_recoverable,
        "message": message,
        "timestamp": datetime.now().isoformat(),
    }


@mcp.tool()
async def check_unread_messages() -> list[dict]:
    """
    Check WhatsApp Web for unread messages.

    Returns a list of dicts with keys:
      - contact: sender name
      - preview: message preview text
      - unread_count: number of unread messages
      - timestamp: time string shown in WhatsApp
    """
    logger.info("Checking for unread messages in WhatsApp Web...")
    log_action("POLL", "WhatsApp", "Checking unread messages")

    try:
        page = await _get_page()
    except Exception as exc:
        error_msg = f"Browser launch failed: {exc}"
        logger.error("check_unread_messages: browser launch failed: %s", error_msg)
        log_action("POLL", "WhatsApp", "FAIL", f"error:{error_msg}")
        return [{"error": error_msg}]

    results: list[dict] = []

    # ── Selectors tried in order for chat-list container ──────────────────────
    # Updated to match current WhatsApp Web DOM (tag-specific selectors are more reliable).
    _CHAT_LIST_SELECTORS = [
        'div[data-testid="chat-list"]',           # primary container (explicit div)
        'div[aria-label="Chat list"]',             # aria label (explicit div)
        'div[role="grid"]',                        # WhatsApp renders chat list as grid role
        'div[role="region"] > div',                # role-based container child
        'div[aria-label*="Chat"]',                 # partial aria-label match
        'div[class*="chat-list"]',                 # class name match
        '#pane-side > div',                        # legacy sidebar pane child
        'div[data-testid="cell-frame-container"]', # individual cell direct fallback
    ]
    # ── Selectors for unread badge inside a chat cell ─────────────────────────
    # Ordered from most-stable (data-testid / aria) to least-stable (obfuscated classes).
    # Obfuscated class names (e.g. 'span.aumms1qt') break on every WhatsApp Web deploy
    # and are intentionally excluded here.
    _BADGE_SELECTORS = [
        'span[data-testid="icon-unread-count"]',  # primary: unread count badge (2024+)
        '[data-testid="icon-unread-count"]',       # same, without tag constraint
        'div[data-testid="icon-unread"]',          # alternate data-testid variant
        'span[data-icon="status-unread"]',         # icon-based unread status indicator
        'span[aria-label*="unread message"]',      # aria-label: "N unread messages"
        'span[aria-label*="unread"]',              # aria-label: any unread reference
        '[aria-label*="unread"]',                  # any element with unread aria-label
        'span[class*="unread"]',                   # span with class containing "unread"
        'div[class*="unread"]',                    # div with class containing "unread"
    ]

    try:
        # ── DEBUG: log page title and URL ─────────────────────────────────────
        page_title = await page.title()
        page_url = page.url
        logger.info("check_unread_messages: page title=%r url=%s", page_title, page_url)

        # ── Find chat-list container with multiple selectors ──────────────────
        chat_list_el = None
        matched_chat_selector = None
        for sel in _CHAT_LIST_SELECTORS:
            chat_list_el = await page.query_selector(sel)
            if chat_list_el is not None:
                matched_chat_selector = sel
                logger.info("check_unread_messages: chat-list found via selector %r", sel)
                break

        if chat_list_el is None:
            # Log a sample of the DOM to aid selector debugging
            try:
                body_html = await page.evaluate("() => document.body.innerHTML.slice(0, 500)")
                logger.warning("check_unread_messages: chat-list selector not found -- DOM sample: %s",
                               body_html)
            except Exception:
                logger.warning("check_unread_messages: chat-list selector not found -- could not read DOM")
            log_action("POLL", "WhatsApp", "CHAT_LIST_NOT_READY")
            return [{"warning": "WhatsApp chat list not visible -- browser may be loading or session expired"}]

        # ── DEBUG: count and sample chat list items ───────────────────────────
        # If the matched selector IS cell-frame-container, treat it as the cell directly.
        if 'cell-frame-container' in matched_chat_selector:
            all_cells = await page.query_selector_all(matched_chat_selector)
        else:
            all_cells = await page.query_selector_all(
                f'{matched_chat_selector} [data-testid="cell-frame-container"]'
            )
        if not all_cells:
            # Fall back to generic li/div rows if data-testid cells not found
            all_cells = await page.query_selector_all(
                f'{matched_chat_selector} > div > div'
            )
        logger.info("check_unread_messages: chat-list item count=%d (selector=%r)",
                    len(all_cells), matched_chat_selector)
        # ── Log first 3 cell HTML snippets for selector debugging ────────────
        for _ci, _cell in enumerate(all_cells[:3]):
            try:
                _cell_html = await _cell.inner_html()
                logger.debug("check_unread_messages: cell[%d] HTML (%.0f chars): %s",
                             _ci, len(_cell_html), _cell_html[:300])
            except Exception:
                pass

        # ── Strategy 1: scan cells for unread badge ───────────────────────────
        for chat in all_cells:
            badge = None
            matched_badge_sel = None
            for badge_sel in _BADGE_SELECTORS:
                logger.debug("check_unread_messages: trying badge selector %r", badge_sel)
                badge = await chat.query_selector(badge_sel)
                if badge:
                    matched_badge_sel = badge_sel
                    logger.debug("check_unread_messages: badge found via %r", badge_sel)
                    break
            if not badge:
                continue

            badge_text = await badge.inner_text() if badge else "0"
            # aria-label may be "3 unread messages" — extract leading number
            if not badge_text.strip().isdigit():
                import re as _re_badge
                _m = _re_badge.match(r"(\d+)", badge_text.strip())
                badge_text = _m.group(1) if _m else "1"
            unread_count = int(badge_text) if badge_text.isdigit() else 1

            # Get contact name
            name_el = await chat.query_selector("span[title]")
            contact = await name_el.get_attribute("title") if name_el else "Unknown"

            # Get message preview (try several selectors)
            preview = ""
            for prev_sel in ['span[title].last-msg', '[data-testid="last-msg-status"]',
                             'span.lhggkp7q', 'div[class*="message"] span']:
                preview_el = await chat.query_selector(prev_sel)
                if preview_el:
                    preview = await preview_el.inner_text()
                    break

            # Get timestamp
            timestamp = ""
            for ts_sel in ['div._ak8i', 'div[class*="time"]', 'span[class*="time"]']:
                time_el = await chat.query_selector(ts_sel)
                if time_el:
                    timestamp = await time_el.inner_text()
                    break

            logger.info("check_unread_messages: unread chat detected contact=%r "
                        "count=%d via selector %r", contact, unread_count, matched_badge_sel)
            results.append(
                {
                    "contact": contact,
                    "preview": preview[:200],
                    "unread_count": unread_count,
                    "timestamp": timestamp,
                    "detected_via": matched_badge_sel,
                }
            )

        # ── Strategy 2: direct aria-label query if Strategy 1 found nothing ───
        if not results:
            logger.info("check_unread_messages: badge scan found 0 -- trying aria-label fallback")
            for aria_sel in [
                '[data-testid="chat-list"] [aria-label*="unread"]',
                'span[aria-label*="unread"]',
                'div[class*="unread"]',
            ]:
                aria_els = await page.query_selector_all(aria_sel)
                if aria_els:
                    logger.info("check_unread_messages: aria fallback %r matched %d elements",
                                aria_sel, len(aria_els))
                    for el in aria_els:
                        aria_label = await el.get_attribute("aria-label") or ""
                        # Walk up to find parent cell for contact name
                        parent = await el.evaluate_handle(
                            "n => n.closest('[data-testid=\"cell-frame-container\"]') || n.parentElement"
                        )
                        contact = "Unknown"
                        if parent:
                            try:
                                name_el = await parent.query_selector("span[title]")
                                if name_el:
                                    contact = await name_el.get_attribute("title") or "Unknown"
                            except Exception:
                                pass
                        import re as _re_aria
                        _m2 = _re_aria.match(r"(\d+)", aria_label.strip())
                        unread_count = int(_m2.group(1)) if _m2 else 1
                        results.append({
                            "contact": contact,
                            "preview": aria_label[:200],
                            "unread_count": unread_count,
                            "timestamp": "",
                        })
                    break  # stop after first matching aria selector

        # ── Strategy 3: timestamp-based fallback ─────────────────────────────
        if not results:
            import time as _time_ts
            logger.info("check_unread_messages: no unread badges found -- "
                        "trying timestamp fallback (last_poll=%.0f)", _last_message_check_time)
            # Query all visible timestamp elements; if a chat was updated since last poll
            # it may be new even without a visible badge (e.g. muted chats)
            ts_candidates = await page.query_selector_all(
                f'{matched_chat_selector} div[aria-label*=":"]'
            )
            now = _time_ts.time()
            poll_age = now - _last_message_check_time if _last_message_check_time else 3600
            # We can't parse WhatsApp's "HH:MM" timestamps to epoch without TZ context,
            # so just report the count of chats with "today" timestamps as a heuristic.
            if ts_candidates:
                logger.info("check_unread_messages: timestamp fallback found %d time-labelled cells "
                            "(poll_age=%.0fs) -- cannot determine recency without TZ; "
                            "returning empty to avoid false positives", len(ts_candidates), poll_age)

        # ── Strategy 4: JS-based evaluation (most resilient to DOM changes) ──
        # If all CSS-selector strategies returned 0, use JS to query directly.
        # Looks for numeric badges associated with chat list items — works even
        # when WhatsApp changes its CSS class names (which happens frequently).
        if not results:
            try:
                js_result = await page.evaluate("""() => {
                    const chats = [];
                    // Target chat list items via multiple fallback selectors
                    const cells = document.querySelectorAll(
                        '[data-testid="cell-frame-container"], [role="listitem"], ' +
                        '[data-testid="chat-list"] > div > div > div'
                    );
                    cells.forEach(cell => {
                        // Look for any child that contains only a number (unread count badge)
                        const allSpans = cell.querySelectorAll('span, div');
                        for (const el of allSpans) {
                            const txt = (el.innerText || el.textContent || '').trim();
                            if (/^\\d+$/.test(txt) && parseInt(txt) > 0 && parseInt(txt) < 1000) {
                                const nameEl = cell.querySelector('span[title]');
                                chats.push({
                                    contact: nameEl ? nameEl.getAttribute('title') : 'Unknown',
                                    count: parseInt(txt),
                                    detected_via: 'js-numeric-badge'
                                });
                                break;  // one badge per cell
                            }
                        }
                    });
                    return chats;
                }""")
                if js_result:
                    logger.info("check_unread_messages: JS Strategy 4 found %d unread chats",
                                len(js_result))
                    for js_chat in js_result:
                        results.append({
                            "contact": js_chat.get("contact", "Unknown"),
                            "preview": "",
                            "unread_count": js_chat.get("count", 1),
                            "timestamp": "",
                            "detected_via": "js-numeric-badge",
                        })
                else:
                    logger.info("check_unread_messages: JS Strategy 4 also returned 0 -- "
                                "page url=%s, readyState=%s, cells_found=%d",
                                page_url,
                                await page.evaluate("() => document.readyState"),
                                len(all_cells))
                    log_action("POLL", "WhatsApp", "ZERO_UNREAD_ALL_STRATEGIES",
                               f"cells:{len(all_cells)},url:{page_url[:80]}")
            except Exception as _js_exc:
                logger.warning("check_unread_messages: JS Strategy 4 failed: %s", _js_exc)

        # ── Log WHY zero unread if all strategies failed ──────────────────────
        if not results and all_cells:
            logger.info(
                "check_unread_messages: scanned %d chat cells but all strategies returned 0 unread. "
                "Reasons may include: (1) all messages were read, (2) badge selectors don't match "
                "current WhatsApp DOM, (3) chat list loaded but badges not rendered yet. "
                "Page: url=%s title=%r cells=%d badge_selectors_tried=%d",
                len(all_cells), page_url, page_title, len(all_cells), len(_BADGE_SELECTORS)
            )
            log_action("POLL", "WhatsApp", "ZERO_UNREAD_FOUND",
                       f"cells:{len(all_cells)},url:{page_url[:80]},strategies:4")

        log_action(
            "POLL",
            "WhatsApp",
            "SUCCESS",
            f"unread_chats:{len(results)}",
        )
        logger.info("Found %d chats with unread messages", len(results))

    except Exception as exc:
        error_msg = f"Error scanning chats: {exc}"
        logger.error("%s\n%s", error_msg, traceback.format_exc())
        log_action("POLL", "WhatsApp", "FAIL", f"error:{error_msg}")
        return [{"error": error_msg}]

    return results


@mcp.tool()
async def monitor_keywords(keywords: list[str] | None = None) -> dict:
    """
    Scan recent WhatsApp messages for keyword matches.

    Args:
        keywords: List of keywords to watch for. Defaults to env KEYWORDS
                  (invoice, payment, urgent, help, pricing).

    Returns dict with:
      - matches: list of {contact, message, keyword, timestamp}
      - scanned_count: number of messages scanned
      - keywords_used: list of keywords checked
    """
    kw_list = keywords or KEYWORDS
    kw_lower = [k.lower() for k in kw_list]

    import time as _time_kw
    global _last_message_check_time
    _last_message_check_time = _time_kw.time()

    logger.info("Checking for unread messages with keywords: %s", kw_list)
    log_action("POLL", "WhatsApp", f"Monitoring keywords: {','.join(kw_list)}")

    try:
        page = await _get_page()
    except Exception as exc:
        error_msg = f"Browser launch failed: {exc}"
        log_action("POLL", "WhatsApp", "FAIL", f"error:{error_msg}")
        return {"error": error_msg, "matches": [], "scanned_count": 0, "keywords_used": kw_list}

    matches: list[dict] = []
    scanned = 0

    try:
        # Get unread chats first
        unread = await check_unread_messages()

        for chat_info in unread:
            if "error" in chat_info:
                continue

            contact = chat_info.get("contact", "Unknown")
            preview = chat_info.get("preview", "")

            # Check preview for keyword matches
            for kw in kw_lower:
                if kw in preview.lower():
                    matches.append(
                        {
                            "contact": contact,
                            "message": preview[:200],
                            "keyword": kw,
                            "timestamp": chat_info.get("timestamp", ""),
                        }
                    )
                    log_action(
                        "DETECT",
                        f"WhatsApp:{contact}",
                        f"Keyword match: {kw}",
                        f"preview:{preview[:80]}",
                    )
            scanned += 1

    except Exception as exc:
        logger.error("Error during keyword monitoring: %s\n%s", exc, traceback.format_exc())
        log_action("POLL", "WhatsApp", "FAIL", f"error:{exc}")

    # Detailed post-check logging
    if matches:
        logger.info("Found %d unread messages, %d matched keywords: %s",
                    scanned, len(matches),
                    [m["keyword"] for m in matches])
    else:
        logger.info("No keyword matches in %d unread messages (keywords: %s)",
                    scanned, kw_list)

    # Create task files in Needs_Action/ for each keyword match
    needs_action_dir = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "Needs_Action"
    ))
    os.makedirs(needs_action_dir, exist_ok=True)

    for match in matches:
        contact = match.get("contact", "Unknown")
        keyword = match.get("keyword", "unknown")
        message_text = match.get("message", "")
        timestamp = match.get("timestamp", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

        # Create a slug from contact name (alphanumeric + underscore)
        import re as _re
        slug = _re.sub(r"[^a-z0-9]", "_", contact.lower())[:30].strip("_") or "unknown"
        filename = f"whatsapp_{slug}.md"
        filepath_task = os.path.join(needs_action_dir, filename)

        # Avoid duplicates: append timestamp if file exists
        if os.path.exists(filepath_task):
            ts_suffix = datetime.now().strftime("%H%M%S")
            filename = f"whatsapp_{slug}_{ts_suffix}.md"
            filepath_task = os.path.join(needs_action_dir, filename)

        file_content = f"""# Incoming WhatsApp Message

## Message Metadata
- **From**: {contact}
- **Keyword Match**: {keyword}
- **Timestamp**: {timestamp}
- **Received by MCP**: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

## Message
{message_text}

## Suggested Action
Use whatsapp_message_handler skill to draft a response. Any reply must go through approval_processor before sending.
"""
        try:
            with open(filepath_task, "w", encoding="utf-8") as _f:
                _f.write(file_content)
            logger.info("Created %s in Needs_Action/ (contact=%s, keyword=%s)",
                        filename, contact, keyword)
            log_action("DETECT", filename, f"WhatsApp keyword match: {keyword}",
                       f"contact:{contact}")
            match["file_created"] = filename
        except OSError as exc:
            logger.warning("Could not create task file %s: %s", filepath_task, exc)
            match["file_error"] = str(exc)

    result = {
        "matches": matches,
        "scanned_count": scanned,
        "keywords_used": kw_list,
    }

    log_action(
        "POLL",
        "WhatsApp",
        "COMPLETE",
        f"scanned:{scanned},matches:{len(matches)}",
    )
    return result



@mcp.tool()
async def diagnose_whatsapp_status() -> dict:
    """
    Comprehensive WhatsApp integration status diagnostic.

    Returns full status including:
      - session_valid: whether session file has >= 3 WhatsApp cookies
      - cookie_count: number of WhatsApp cookies in session file
      - chat_list_loaded: whether WhatsApp chat-list is currently visible
      - last_message_check_time: when monitor_keywords was last called
      - keywords_monitoring_active: whether keywords are configured
      - browser_visible: whether browser window is open
      - chat_list_missing_since: how long chat-list has been missing (0 if OK)
      - recommendation: what to do next
    """
    import time as _time_diag

    logger.info("diagnose_whatsapp_status tool called")
    log_action("WHATSAPP", "Diagnose", "STATUS_CALLED")

    # Session file check
    session_valid = _has_existing_session()
    cookie_count = 0
    if os.path.exists(SESSION_STATE_FILE):
        try:
            with open(SESSION_STATE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            wa_cookies = [c for c in data.get("cookies", [])
                          if "whatsapp" in c.get("domain", "")]
            cookie_count = len(wa_cookies)
        except Exception:
            pass

    # Browser/page status
    browser_active = _browser is not None
    page_active = _page is not None
    chat_list_loaded = False
    browser_visible = browser_active and not HEADLESS

    if _page is not None:
        try:
            await _page.title()
            chat_list_el = await _page.query_selector('[data-testid="chat-list"]')
            if chat_list_el is None:
                chat_list_el = await _page.query_selector('[aria-label="Chat list"]')
            chat_list_loaded = chat_list_el is not None
        except Exception:
            pass

    # Message check timing
    last_check_ago = None
    if _last_message_check_time > 0:
        last_check_ago = int(_time_diag.time() - _last_message_check_time)

    # Chat-list missing duration
    chat_list_missing_secs = 0
    if _chat_list_missing_since > 0:
        chat_list_missing_secs = int(_time_diag.time() - _chat_list_missing_since)

    # Build recommendation
    issues = []
    if not session_valid:
        issues.append("No valid session (QR scan needed)")
    if cookie_count < 5:
        issues.append(f"Low cookie count: {cookie_count} (ideal: 10+)")
    if not browser_active:
        issues.append("Browser not running (call initialize_browser)")
    if browser_active and not chat_list_loaded:
        issues.append(f"Chat-list not visible (missing {chat_list_missing_secs}s)")
    if not KEYWORDS:
        issues.append("No keywords configured")

    if not issues:
        recommendation = "All systems OK. WhatsApp monitoring is active."
    else:
        recommendation = "Issues: " + "; ".join(issues)

    result = {
        "session_valid": session_valid,
        "cookie_count": cookie_count,
        "cookie_count_ok": cookie_count >= 10,
        "cookie_count_minimal": session_valid,
        "chat_list_loaded": chat_list_loaded,
        "chat_list_missing_seconds": chat_list_missing_secs,
        "last_message_check_seconds_ago": last_check_ago,
        "keywords_monitoring_active": len(KEYWORDS) > 0,
        "keywords_configured": KEYWORDS,
        "browser_active": browser_active,
        "browser_visible": browser_visible,
        "headless": HEADLESS,
        "connection_monitor_running": (
            _connection_monitor_task is not None and not _connection_monitor_task.done()
        ),
        "periodic_save_running": (
            _periodic_save_task is not None and not _periodic_save_task.done()
        ),
        "reconnecting": _reconnecting,
        "issues": issues,
        "recommendation": recommendation,
        "timestamp": datetime.now().isoformat(),
    }

    log_action("WHATSAPP", "Diagnose", "STATUS_COMPLETE",
               f"session:{session_valid},cookies:{cookie_count},chat_list:{chat_list_loaded}")
    logger.info("diagnose_whatsapp_status: %s", recommendation)
    return result


@mcp.tool()
async def force_message_check() -> dict:
    """
    Manually trigger keyword message polling and file creation.

    Immediately runs monitor_keywords with configured keywords.
    Creates task files in Needs_Action/ for any matches found.
    Use this to test message detection without waiting for the watcher.

    Returns:
      - matches: list of keyword matches found
      - scanned_count: number of messages scanned
      - files_created: list of files created in Needs_Action/
      - keywords_used: keywords searched for
    """
    logger.info("force_message_check tool called")
    log_action("WHATSAPP", "ForceCheck", "CALLED")

    result = await monitor_keywords()

    files_created = [m.get("file_created") for m in result.get("matches", [])
                     if m.get("file_created")]

    logger.info("force_message_check: scanned=%d, matches=%d, files_created=%d",
                result.get("scanned_count", 0), len(result.get("matches", [])),
                len(files_created))
    log_action("WHATSAPP", "ForceCheck", "COMPLETE",
               f"scanned:{result.get('scanned_count',0)},matches:{len(result.get('matches',[]))}")

    return {
        "matches": result.get("matches", []),
        "scanned_count": result.get("scanned_count", 0),
        "files_created": files_created,
        "keywords_used": result.get("keywords_used", KEYWORDS),
        "timestamp": datetime.now().isoformat(),
    }


@mcp.tool()
async def reset_whatsapp_connection() -> dict:
    """
    Refresh the WhatsApp Web page to unstick a broken session.

    Use when chat-list is not loading or connection seems stale.
    Reloads the page and waits up to 30s for chat-list to appear.

    Returns:
      - status: "ok" | "error" | "timeout"
      - chat_list_loaded: whether chat-list appeared after refresh
      - message: description of outcome
    """
    logger.info("reset_whatsapp_connection tool called")
    log_action("WHATSAPP", "Reset", "CALLED")

    if _page is None:
        return {
            "status": "error",
            "chat_list_loaded": False,
            "message": "No active browser session. Call initialize_browser first.",
            "timestamp": datetime.now().isoformat(),
        }

    recovered = await _refresh_whatsapp_page()

    if recovered:
        status = "ok"
        message = "Page refreshed successfully. WhatsApp chat-list loaded."
    else:
        status = "timeout"
        message = ("Page refreshed but chat-list did not appear within 30s. "
                   "Session may have expired -- call initialize_browser for full reconnect.")

    log_action("WHATSAPP", "Reset", status.upper(), f"recovered:{recovered}")
    logger.info("reset_whatsapp_connection: status=%s, recovered=%s", status, recovered)

    return {
        "status": status,
        "chat_list_loaded": recovered,
        "message": message,
        "timestamp": datetime.now().isoformat(),
    }


@mcp.tool()
async def test_message_detection() -> dict:
    """
    Simulate a WhatsApp keyword match to test file creation pipeline.

    Creates a test task file in Needs_Action/ simulating an incoming WhatsApp
    message with keyword 'urgent'. Use to verify the Needs_Action/ workflow
    without needing a real WhatsApp message.

    Returns:
      - file_created: path of the test file created
      - status: "ok" | "error"
    """
    logger.info("test_message_detection tool called")
    log_action("WHATSAPP", "TestDetection", "CALLED")

    needs_action_dir = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "Needs_Action"
    ))
    os.makedirs(needs_action_dir, exist_ok=True)

    ts_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ts_suffix = datetime.now().strftime("%H%M%S")
    filename = f"whatsapp_test_{ts_suffix}.md"
    filepath_test = os.path.join(needs_action_dir, filename)

    file_content = f"""# Incoming WhatsApp Message (TEST)

## Message Metadata
- **From**: Test Contact
- **Keyword Match**: urgent
- **Timestamp**: {ts_str}
- **Received by MCP**: {ts_str}
- **Note**: This is a synthetic test message created by test_message_detection()

## Message
URGENT: This is a test message to verify the WhatsApp keyword detection pipeline.
Please ensure the watcher picks this up from Needs_Action/.

## Suggested Action
Verify this file appears in Needs_Action/ and the watcher processes it correctly.
"""

    try:
        with open(filepath_test, "w", encoding="utf-8") as f:
            f.write(file_content)
        logger.info("Test file created: %s", filepath_test)
        log_action("DETECT", filename, "WhatsApp keyword match: urgent (TEST)",
                   "contact:Test Contact")
        return {
            "status": "ok",
            "file_created": filepath_test,
            "filename": filename,
            "message": f"Test file created at {filepath_test}. Check Needs_Action/ folder.",
            "timestamp": ts_str,
        }
    except OSError as exc:
        logger.error("test_message_detection: could not create file: %s", exc)
        return {
            "status": "error",
            "error": str(exc),
            "timestamp": ts_str,
        }


@mcp.tool()
async def create_test_message() -> dict:
    """
    Create a test WhatsApp task file in Needs_Action/ to verify the detection pipeline.

    Alias for test_message_detection(). Works regardless of cookie count or browser
    session status — purely filesystem-based. Use this to verify:
      - The Needs_Action/ folder is writable
      - The watcher picks up new files
      - keyword matching pipeline is functioning

    Returns:
      - file_created: path of the test file created
      - status: "ok" | "error"
    """
    return await test_message_detection()


@mcp.tool()
async def force_session_reset() -> dict:
    """
    Force a complete session reset: kill browser, delete all session files, restart fresh.

    Use this when cookies are stuck at a low count and re-scanning the QR code in the
    existing browser window has not helped.  After calling this tool:
      1. A fresh browser window will open with a new QR code
      2. Scan the QR code with your phone
      3. Call verify_session_saved() to confirm the session was captured

    Returns:
      - status: "ok" | "error"
      - files_deleted: number of session files removed
      - browser_restarted: whether browser launched successfully
    """
    global _browser, _page
    result: dict = {
        "status": "error",
        "files_deleted": 0,
        "browser_restarted": False,
        "message": "",
    }
    logger.info("force_session_reset called — killing browser and clearing session files")
    log_action("WHATSAPP", "Session", "FORCE_RESET_CALLED")

    # Step 1: Close the browser gracefully (saves session tasks)
    try:
        await _safe_close()
        logger.info("force_session_reset: browser closed")
    except Exception as _exc_close:
        logger.warning("force_session_reset: error closing browser: %s", _exc_close)

    # Step 2: Kill any lingering Playwright Chromium processes for this session dir
    try:
        _session_dir_path = Path(SESSION_PATH)
        killed = _kill_conflicting_processes(_session_dir_path)
        logger.info("force_session_reset: killed %d conflicting processes", killed)
    except Exception as _exc_kill:
        logger.warning("force_session_reset: process kill error: %s", _exc_kill)

    # Step 3: Delete all session files except .gitkeep
    _session_dir_path = Path(SESSION_PATH)
    if _session_dir_path.exists():
        for _item in list(_session_dir_path.iterdir()):
            if _item.name == ".gitkeep":
                continue
            try:
                if _item.is_file() or _item.is_symlink():
                    _item.unlink()
                    result["files_deleted"] += 1
                    logger.info("force_session_reset: deleted file %s", _item)
                elif _item.is_dir():
                    import shutil as _shutil
                    _shutil.rmtree(str(_item), ignore_errors=True)
                    result["files_deleted"] += 1
                    logger.info("force_session_reset: deleted dir %s", _item)
            except Exception as _exc_del:
                logger.warning("force_session_reset: could not delete %s: %s", _item, _exc_del)
    log_action("WHATSAPP", "Session", "FORCE_RESET_FILES_DELETED",
               f"count:{result['files_deleted']}")
    logger.info("force_session_reset: deleted %d session items", result["files_deleted"])

    # Step 4: Restart browser fresh (will show QR code)
    try:
        _page = await _launch_browser()
        result["browser_restarted"] = True
        result["status"] = "ok"
        result["message"] = (
            f"Session reset complete. {result['files_deleted']} files deleted. "
            "Fresh browser open — scan the QR code now, then call verify_session_saved()."
        )
        log_action("WHATSAPP", "Session", "FORCE_RESET_COMPLETE",
                   f"files_deleted:{result['files_deleted']}")
        logger.info("force_session_reset: complete — browser restarted, awaiting QR scan")
    except Exception as _exc_launch:
        result["message"] = f"Files cleared but browser restart failed: {_exc_launch}"
        log_action("WHATSAPP", "Session", "FORCE_RESET_BROWSER_FAIL", str(_exc_launch))
        logger.error("force_session_reset: browser restart failed: %s", _exc_launch)

    return result


@mcp.tool()
async def inspect_cookies() -> dict:
    """
    Inspect all current WhatsApp session cookies.

    Returns the full list of cookies from the active browser session, highlighting
    which ones are WhatsApp-domain cookies.  Use this to diagnose why session_state.json
    has fewer than 10 cookies.

    Returns:
      - status: "ok" | "no_browser" | "error"
      - total_cookies: total number of cookies
      - whatsapp_cookies: list of WhatsApp-domain cookies (name, domain, value snippet)
      - other_cookies: count of non-WhatsApp cookies
      - session_file_cookies: cookies in session_state.json (if file exists)
      - recommendation: diagnostic hint
    """
    logger.info("inspect_cookies called")
    log_action("WHATSAPP", "Session", "INSPECT_COOKIES_CALLED")

    if _browser is None or _page is None:
        # Try to read from session file even without browser
        _result: dict = {
            "status": "no_browser",
            "total_cookies": 0,
            "whatsapp_cookies": [],
            "other_cookies": 0,
            "session_file_cookies": [],
            "recommendation": "Browser not active. Showing session file cookies only.",
        }
        if os.path.exists(SESSION_STATE_FILE):
            try:
                with open(SESSION_STATE_FILE, "r", encoding="utf-8") as _f:
                    _data = json.load(_f)
                _all = _data.get("cookies", [])
                _wa = [c for c in _all if "whatsapp" in c.get("domain", "")]
                _result["session_file_cookies"] = [
                    {"name": c.get("name"), "domain": c.get("domain"),
                     "value_snippet": str(c.get("value", ""))[:20]}
                    for c in _wa
                ]
                _result["total_cookies"] = len(_all)
                _result["whatsapp_cookies_count"] = len(_wa)
                _result["recommendation"] = (
                    f"Session file has {len(_wa)} WhatsApp cookies. "
                    "Call initialize_browser() then inspect_cookies() for live data."
                )
            except Exception as _exc_file:
                _result["recommendation"] = f"Session file parse error: {_exc_file}"
        return _result

    try:
        storage = await _page.context.storage_state()
        all_cookies = storage.get("cookies", [])
        wa_cookies = [c for c in all_cookies if "whatsapp" in c.get("domain", "")]
        other_count = len(all_cookies) - len(wa_cookies)

        wa_list = [
            {
                "name": c.get("name"),
                "domain": c.get("domain"),
                "value_snippet": str(c.get("value", ""))[:30],
                "expires": c.get("expires", -1),
            }
            for c in wa_cookies
        ]

        if len(wa_cookies) >= 10:
            rec = f"Cookie count OK ({len(wa_cookies)} >= 10). Session should be stable."
        elif len(wa_cookies) >= 3:
            rec = (
                f"Cookie count low ({len(wa_cookies)}/10). "
                "Wait 30s then call save_session_now(). WhatsApp sets cookies gradually."
            )
        else:
            rec = (
                f"Very few cookies ({len(wa_cookies)}). "
                "QR scan may not have completed. "
                "Call force_session_reset() to start fresh."
            )

        log_action("WHATSAPP", "Session", "INSPECT_COOKIES_OK",
                   f"total:{len(all_cookies)},wa:{len(wa_cookies)}")
        return {
            "status": "ok",
            "total_cookies": len(all_cookies),
            "whatsapp_cookies": wa_list,
            "whatsapp_cookie_count": len(wa_cookies),
            "other_cookies": other_count,
            "recommendation": rec,
        }
    except Exception as _exc_insp:
        logger.error("inspect_cookies error: %s", _exc_insp)
        return {
            "status": "error",
            "error": str(_exc_insp),
            "total_cookies": 0,
            "whatsapp_cookies": [],
        }


@mcp.tool()
async def inject_test_message() -> dict:
    """
    Inject a fake unread badge into the WhatsApp Web DOM for selector testing.

    Creates a synthetic chat row with an unread badge and aria-label attributes
    so that check_unread_messages() / monitor_keywords() can be tested without
    a real incoming WhatsApp message.  The injected element is removed on the
    next page reload.

    Returns:
      - status: "ok" | "error" | "no_page"
      - injected: whether the DOM element was created
      - message: description of outcome
    """
    logger.info("inject_test_message tool called")
    log_action("WHATSAPP", "InjectTest", "CALLED")

    if _page is None:
        return {
            "status": "no_page",
            "injected": False,
            "message": "No active browser page. Call initialize_browser first.",
            "timestamp": datetime.now().isoformat(),
        }

    js_inject = """
() => {
    // Build a minimal fake chat row that matches WhatsApp Web selectors
    var chatList = document.querySelector('[data-testid="chat-list"]')
                || document.querySelector('[aria-label="Chat list"]')
                || document.getElementById('pane-side');
    if (!chatList) return {injected: false, reason: 'chat-list not found'};

    var row = document.createElement('div');
    row.setAttribute('data-testid', 'cell-frame-container');
    row.setAttribute('id', '__inject_test_row__');
    row.style.cssText = 'display:none';

    // Contact name span
    var nameSpan = document.createElement('span');
    nameSpan.setAttribute('title', 'Test Contact (injected)');
    nameSpan.textContent = 'Test Contact (injected)';
    row.appendChild(nameSpan);

    // Unread badge span (aria-label style used by recent WhatsApp Web builds)
    var badge = document.createElement('span');
    badge.setAttribute('aria-label', '1 unread message');
    badge.setAttribute('data-testid', 'icon-unread-count');
    badge.textContent = '1';
    row.appendChild(badge);

    // Remove any previous injection
    var old = document.getElementById('__inject_test_row__');
    if (old) old.parentNode.removeChild(old);

    chatList.appendChild(row);
    return {injected: true, reason: 'ok'};
}
"""
    try:
        result_js = await _page.evaluate(js_inject)
        injected = result_js.get("injected", False)
        reason = result_js.get("reason", "")
        if injected:
            logger.info("inject_test_message: DOM badge injected successfully")
            log_action("WHATSAPP", "InjectTest", "INJECTED")
            return {
                "status": "ok",
                "injected": True,
                "message": ("Fake unread badge injected into DOM. "
                            "Now call check_unread_messages() to verify selector detection. "
                            "The element is removed on next page reload."),
                "timestamp": datetime.now().isoformat(),
            }
        else:
            logger.warning("inject_test_message: injection skipped -- %s", reason)
            log_action("WHATSAPP", "InjectTest", "SKIPPED", reason)
            return {
                "status": "error",
                "injected": False,
                "message": f"Could not inject: {reason}. Is WhatsApp Web loaded?",
                "timestamp": datetime.now().isoformat(),
            }
    except Exception as exc:
        logger.error("inject_test_message: JS error: %s", exc)
        log_action("WHATSAPP", "InjectTest", "ERROR", str(exc))
        return {
            "status": "error",
            "injected": False,
            "message": str(exc),
            "timestamp": datetime.now().isoformat(),
        }


@mcp.tool()
async def send_message(contact: str, message: str) -> dict:
    """
    Send a WhatsApp message to a contact.

    IMPORTANT: This tool should ONLY be called after human approval
    via the approval_processor. The watcher/skill layer enforces this.

    Args:
        contact: The contact name or phone number to send to.
        message: The message text to send.

    Returns dict with:
      - status: "sent" | "failed"
      - contact: recipient
      - timestamp: when sent
      - error: error message if failed
    """
    log_action("SEND", f"WhatsApp:{contact}", "ATTEMPTING", f"msg_len:{len(message)}")

    if not contact or not message:
        error = "Contact and message are required"
        log_action("SEND", f"WhatsApp:{contact}", "FAIL", f"error:{error}")
        return {"status": "failed", "contact": contact, "error": error}

    try:
        page = await _get_page()
    except Exception as exc:
        error_msg = f"Browser launch failed: {exc}"
        log_action("SEND", f"WhatsApp:{contact}", "FAIL", f"error:{error_msg}")
        return {"status": "failed", "contact": contact, "error": error_msg}

    try:
        # Click on search box
        search_box = await page.wait_for_selector(
            '[data-testid="chat-list-search"]', timeout=10000
        )
        await search_box.click()

        # Search for contact
        search_input = await page.wait_for_selector(
            '[data-testid="search-input"]', timeout=5000
        )
        await search_input.fill("")
        await search_input.type(contact, delay=50)
        await asyncio.sleep(1)

        # Click on the first matching contact
        contact_result = await page.wait_for_selector(
            f'span[title*="{contact}"]', timeout=10000
        )
        await contact_result.click()
        await asyncio.sleep(0.5)

        # Type message in the compose box
        compose_box = await page.wait_for_selector(
            '[data-testid="conversation-compose-box-input"]', timeout=10000
        )
        await compose_box.click()
        await compose_box.type(message, delay=20)

        # Press Enter to send
        await page.keyboard.press("Enter")
        await asyncio.sleep(1)

        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_action(
            "SEND",
            f"WhatsApp:{contact}",
            "SUCCESS",
            f"msg_len:{len(message)}",
        )
        logger.info("Message sent to %s (%d chars)", contact, len(message))

        return {
            "status": "sent",
            "contact": contact,
            "timestamp": ts,
            "message_length": len(message),
        }

    except Exception as exc:
        error_msg = f"Send failed: {exc}"
        logger.error("%s\n%s", error_msg, traceback.format_exc())
        log_action("SEND", f"WhatsApp:{contact}", "FAIL", f"error:{error_msg}")
        return {"status": "failed", "contact": contact, "error": error_msg}


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import signal

    def _handle_shutdown(signum, frame):
        """Handle Ctrl+C / SIGINT: schedule session save and exit cleanly.

        When mcp.run() is active, the asyncio event loop is running. We cannot
        call run_until_complete() in that state (raises RuntimeError). Instead,
        we schedule _safe_close() as a future so the running loop executes it,
        then exit. The FastMCP lifespan (if supported) also saves on shutdown.
        The Chromium persistent context auto-saves profile data to user_data_dir
        regardless — session_state.json backup is saved by the periodic save task.
        """
        logger.info("Shutdown signal received (signal %s)", signum)
        log_action("WHATSAPP", "Server", "SHUTDOWN", f"signal:{signum}")
        if _browser is not None:
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    # Schedule graceful close on the running event loop.
                    # The lifespan shutdown handler will also run on loop stop.
                    asyncio.ensure_future(_safe_close())
                    logger.info("Session save scheduled (event loop running) — Chromium profile auto-saved")
                    log_action("WHATSAPP", "Session", "SHUTDOWN_SAVE_SCHEDULED")
                else:
                    loop.run_until_complete(_safe_close())
                    logger.info("Session saved on shutdown")
            except Exception as exc:
                logger.warning("Shutdown save error: %s", exc)
        sys.exit(0)

    # Register signal handlers for clean shutdown
    signal.signal(signal.SIGINT, _handle_shutdown)
    signal.signal(signal.SIGTERM, _handle_shutdown)

    logger.info("Starting WhatsApp MCP server...")
    log_action("WHATSAPP", "Server", "STARTING")

    # Ensure session directory exists before server starts
    try:
        Path(SESSION_PATH).mkdir(parents=True, exist_ok=True)
        logger.info(
            "=== SESSION PATHS (absolute, normalized) ===\n"
            "  Session dir : %s\n"
            "  State file  : %s\n"
            "  Dir exists  : %s",
            SESSION_PATH, SESSION_STATE_FILE, os.path.exists(SESSION_PATH)
        )
        log_action("WHATSAPP", "Server", "SESSION_PATHS",
                   f"dir:{SESSION_PATH},file:{SESSION_STATE_FILE}")
    except OSError as exc:
        logger.error("Cannot create session directory: %s", exc)
        log_action("WHATSAPP", "Server", "SESSION_DIR_FAIL", str(exc))

    # Check playwright availability (non-blocking — tools still register)
    _check_playwright()

    # Check session recovery on startup
    recovery = _check_session_recovery()
    if recovery["recoverable"]:
        logger.info("Saved session found — will restore on first tool call (no QR scan needed)")
        logger.info("  Last saved: %s (%s hours ago)",
                    recovery.get("last_saved", "?"), recovery.get("file_age_hours", "?"))
        logger.info("  WhatsApp cookies: %d, File size: %d bytes",
                    recovery.get("cookies_whatsapp", 0), recovery.get("file_size", 0))
    else:
        logger.info("No saved session — QR code scan will be required on first tool call")
        logger.info("  Reason: %s", recovery.get("reason", "unknown"))

    log_action("WHATSAPP", "Server", "READY")
    logger.info("WhatsApp MCP server ready — listening on stdio")

    try:
        mcp.run()
    except KeyboardInterrupt:
        logger.info("Server stopped by user (Ctrl+C)")
        log_action("WHATSAPP", "Server", "STOPPED", "user_interrupt")
    except asyncio.CancelledError:
        logger.info("Server tasks cancelled — shutting down cleanly")
        log_action("WHATSAPP", "Server", "STOPPED", "cancelled")
    except Exception as exc:
        logger.error("Server crashed: %s\n%s", exc, traceback.format_exc())
        log_action("WHATSAPP", "Server", "CRASH", str(exc))
        sys.exit(1)
    finally:
        # Ensure browser is closed on any exit path
        if _browser is not None:
            try:
                asyncio.get_event_loop().run_until_complete(_safe_close())
            except Exception:
                pass
        logger.info("WhatsApp MCP server shut down")
        log_action("WHATSAPP", "Server", "SHUTDOWN_COMPLETE")
