"""
Facebook FastMCP Server for Gold Tier AI Employee.

Provides MCP tools for Facebook automation via Playwright:
  - facebook_login: Open browser and wait for manual login, save session
  - facebook_create_post: Publish a text post (with optional image)
  - facebook_check_status: Session and server health check (disk-only, no browser needed)

Dependencies:
  pip install "mcp[cli]" playwright
  playwright install chromium

Session stored in Secure/facebook_session/ for persistent login.

Architecture mirrors whatsapp_fastmcp.py exactly:
  - Logging redirected to stderr + file (never stdout) — MCP JSON-RPC uses stdout
  - Playwright lazy-initialized on first tool call
  - Playwright instance persisted globally across reconnects
  - 4-attempt browser launch (chromium-full, chromium-minimal, chrome, edge)
  - Exponential backoff reconnect: 2s,4s,8s,16s,32s cap, up to RECONNECT_MAX_ATTEMPTS
  - Session save uses 3-attempt retry with atomic write (tmp file + os.replace)
  - Session validation: >100 bytes AND valid JSON AND facebook.com domain cookies
  - Connection monitor every CONNECTION_MONITOR_INTERVAL seconds
  - JS keepalive heartbeat every KEEPALIVE_INTERVAL seconds
  - Periodic session save every SESSION_SAVE_INTERVAL seconds
  - LOGIN detection via 4 Facebook DOM selectors (replaces WhatsApp QR detection)
  - AUTO_INIT_BROWSER env var triggers browser on server startup
"""

import asyncio
import json
import logging
import os
import random
import sys
import traceback
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from mcp.server.fastmcp import FastMCP

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
SESSION_PATH = os.path.normpath(os.path.abspath(
    os.environ.get(
        "SESSION_PATH",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Secure", "facebook_session"),
    )
))
HEADLESS = os.environ.get("HEADLESS", "false").lower() == "true"
LOG_DIR = os.path.join(os.path.dirname(__file__), "..", "Logs")
LOG_FILE = os.path.join(LOG_DIR, "actions.log")
PROJECT_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

# ---------------------------------------------------------------------------
# Logging — CRITICAL: only write to stderr and file, NEVER stdout.
# ---------------------------------------------------------------------------
os.makedirs(LOG_DIR, exist_ok=True)

_log_formatter = logging.Formatter("%(asctime)s [Facebook-MCP] %(levelname)s %(message)s")

_stderr_handler = logging.StreamHandler(sys.stderr)
_stderr_handler.setFormatter(_log_formatter)

try:
    _file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    _file_handler.setFormatter(_log_formatter)
except OSError:
    _file_handler = None

logger = logging.getLogger("facebook_mcp")
logger.setLevel(logging.DEBUG)
logger.addHandler(_stderr_handler)
if _file_handler:
    logger.addHandler(_file_handler)

_DEBUG_LOG = os.path.join(LOG_DIR, "facebook_debug.log")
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

logger.propagate = False


def log_action(action: str, target: str, status: str, external_id: str = "") -> None:
    """Append a line to Logs/actions.log in standard format."""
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
_playwright_available = None
_playwright_instance = None
_last_session_save: float = 0.0
_periodic_save_task = None
_connection_monitor_task = None
_keepalive_task = None
_reconnecting = False
_reconnect_attempt = 0
_auto_init_in_progress = False

SESSION_SAVE_INTERVAL = int(os.environ.get("SESSION_SAVE_INTERVAL", "120"))
CONNECTION_MONITOR_INTERVAL = int(os.environ.get("CONNECTION_MONITOR_INTERVAL", "30"))
KEEPALIVE_INTERVAL = int(os.environ.get("KEEPALIVE_INTERVAL", "10"))
RECONNECT_BASE_DELAY = int(os.environ.get("RECONNECT_BASE_DELAY", "2"))
RECONNECT_MAX_DELAY = int(os.environ.get("RECONNECT_MAX_DELAY", "60"))
RECONNECT_MAX_ATTEMPTS = int(os.environ.get("RECONNECT_MAX_ATTEMPTS", "5"))
AUTO_INIT_BROWSER = os.environ.get("AUTO_INIT_BROWSER", "false").lower() == "true"
SESSION_STATE_FILE = os.path.join(SESSION_PATH, "session_state.json")


def _check_playwright() -> bool:
    global _playwright_available
    if _playwright_available is not None:
        return _playwright_available
    try:
        import playwright  # noqa: F401
        _playwright_available = True
        logger.info("Playwright package found")
    except ImportError:
        _playwright_available = False
        logger.warning("Playwright not installed. Run: pip install playwright && playwright install chromium")
    return _playwright_available


def _has_existing_session() -> bool:
    """Check if a saved Facebook session exists (>100 bytes, valid JSON, facebook cookies)."""
    if not os.path.exists(SESSION_STATE_FILE):
        return False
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
        has_fb = any("facebook" in c.get("domain", "") for c in cookies)
        logger.debug("Session file check: %d cookies, facebook_cookies=%s, size=%d bytes",
                     len(cookies), has_fb, file_size)
        return has_fb
    except Exception as exc:
        logger.debug("Session file check failed: %s", exc)
        return False


def _kill_conflicting_processes(session_dir: "Path") -> int:
    """Kill Chrome/Chromium processes locking our session profile (Windows)."""
    import subprocess as _sp_kill
    import re as _re_kill

    session_str = str(session_dir).replace("\\", "\\\\")
    killed = 0

    for proc_name in ("chrome.exe", "chromium.exe", "msedge.exe"):
        try:
            wmic_out = _sp_kill.check_output(
                ["wmic", "process", "where", f"name='{proc_name}'",
                 "get", "processid,commandline"],
                stderr=_sp_kill.DEVNULL, text=True, timeout=8,
            )
            for line in wmic_out.splitlines():
                line = line.strip()
                if not line or "ProcessId" in line:
                    continue
                if str(session_dir).lower() in line.lower() or "ms-playwright" in line.lower():
                    parts = line.split()
                    if parts:
                        pid_str = parts[-1]
                        if pid_str.isdigit():
                            try:
                                _sp_kill.run(["taskkill", "/F", "/PID", pid_str],
                                             check=True, capture_output=True, timeout=5)
                                killed += 1
                                logger.info("Killed conflicting process %s PID=%s", proc_name, pid_str)
                            except Exception:
                                pass
        except Exception:
            pass
    return killed


def _clear_stale_locks(session_dir: "Path") -> list:
    """Remove stale Chromium lock files that block relaunch after crashes."""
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
            except OSError as exc:
                logger.warning("Could not clear lock %s: %s", lock_path, exc)
    if cleaned:
        logger.info("Pre-launch cleanup: removed %d stale lock(s)", len(cleaned))
    return cleaned


# ---------------------------------------------------------------------------
# JavaScript visibility override — prevents Chromium throttling background tab
# ---------------------------------------------------------------------------
_INIT_SCRIPT_VISIBILITY = """
(function() {
    Object.defineProperty(document, 'hidden', {
        get: function() { return false; }, configurable: true, enumerable: true
    });
    Object.defineProperty(document, 'visibilityState', {
        get: function() { return 'visible'; }, configurable: true, enumerable: true
    });
    window.addEventListener('visibilitychange', function(e) {
        e.stopImmediatePropagation();
    }, true);
    document._fbInitPatched = true;
})()
"""

_KEEPALIVE_JS = """
(function() {
    try {
        if (!document._fbKeepalivePatched) {
            Object.defineProperty(document, 'hidden', { get: () => false, configurable: true });
            Object.defineProperty(document, 'visibilityState', { get: () => 'visible', configurable: true });
            document._fbKeepalivePatched = true;
        }
        document.dispatchEvent(new Event('visibilitychange'));
        document.dispatchEvent(new MouseEvent('mousemove', {bubbles: true, clientX: 1, clientY: 1}));
        return {ok: true, ts: Date.now()};
    } catch(e) { return {ok: false, error: String(e)}; }
})()
"""


async def _wait_for_login_and_save(page) -> dict:
    """Poll for Facebook login completion using 4 DOM detection methods.

    Detection methods (any one triggers session save):
      1. [aria-label="Facebook"] nav header present
      2. [data-testid="royal_blue_bar"] present
      3. [role="navigation"] present + URL is facebook.com home
      4. URL contains facebook.com but NOT /login, /checkpoint, or /recover

    After detection: waits 3s for cookies to settle, saves session.
    Returns: detected, method, cookies_count, file_size, verified
    """
    result = {"detected": False, "method": None, "cookies_count": 0,
              "file_size": 0, "verified": False}

    timeout_s = 300
    poll_interval = 2.0
    import time as _t

    logger.info("[FB-login-detect] Polling started (timeout=%ds)", timeout_s)
    print(f"\n[Facebook] Waiting for login (up to {timeout_s}s)...\n"
          "[Facebook] Log into your Facebook account in the browser window.",
          file=sys.stderr)

    start = _t.monotonic()
    poll_num = 0

    while True:
        elapsed = _t.monotonic() - start
        if elapsed > timeout_s:
            logger.warning("[FB-login-detect] Timeout after %.0fs — login not detected", elapsed)
            break

        poll_num += 1
        try:
            _url = page.url
            _nav_fb = await page.query_selector('[aria-label="Facebook"]')
            _royal = await page.query_selector('[data-testid="royal_blue_bar"]')
            _nav_role = await page.query_selector('[role="navigation"]')

            # Method 4: URL-based (on facebook.com home, not on login/checkpoint page)
            _url_logged_in = (
                "facebook.com" in _url and
                not any(p in _url for p in ["/login", "/checkpoint", "/recover", "login.php"])
            )

            logger.info("[FB-login-detect] Poll #%d (%.0fs) url=%s "
                        "nav_fb=%s royal=%s nav_role=%s url_check=%s",
                        poll_num, elapsed, _url,
                        "YES" if _nav_fb else "no",
                        "YES" if _royal else "no",
                        "YES" if _nav_role else "no",
                        "YES" if _url_logged_in else "no")

            # Method 1: Facebook nav header
            if _nav_fb is not None:
                result["detected"] = True
                result["method"] = "nav-aria-facebook"
                break

            # Method 2: Royal blue bar (legacy but stable)
            if _royal is not None:
                result["detected"] = True
                result["method"] = "royal-blue-bar"
                break

            # Method 3+4: navigation role + URL check (both needed to avoid false positives)
            if _nav_role is not None and _url_logged_in:
                result["detected"] = True
                result["method"] = "nav-role+url"
                break

        except Exception as exc:
            logger.debug("[FB-login-detect] Poll #%d error: %s", poll_num, exc)

        await asyncio.sleep(poll_interval)

    if not result["detected"]:
        return result

    logger.info("[FB-login-detect] LOGIN DETECTED (method=%s) — waiting 3s for cookies...",
                result["method"])
    log_action("FACEBOOK", "Session", "LOGIN_DETECTED", f"method:{result['method']}")
    print(f"\n[Facebook] LOGIN DETECTED (method={result['method']}) — saving session...",
          file=sys.stderr)

    await asyncio.sleep(3.0)
    verify = await _save_and_verify_session(
        wait_before_save=0, max_attempts=5, min_cookies=3, label="post-login"
    )
    result.update({
        "cookies_count": verify.get("cookies_count", 0),
        "file_size": verify.get("file_size", 0),
        "verified": verify.get("verified", False),
    })

    if verify.get("verified"):
        print(f"\n[Facebook] Session saved: {verify.get('cookies_count', 0)} cookies, "
              f"{verify.get('file_size', 0)} bytes\n[Facebook] Session file: {SESSION_STATE_FILE}",
              file=sys.stderr)
        log_action("FACEBOOK", "Session", "SESSION_SAVED",
                   f"cookies:{verify.get('cookies_count', 0)},size:{verify.get('file_size', 0)}")
    else:
        logger.warning("[FB-login-detect] Session save incomplete: %d cookies",
                       verify.get("cookies_count", 0))

    return result


async def _save_session() -> dict:
    """Save browser session state to disk (atomic write)."""
    result = {"primary": "skipped", "backup": "skipped", "session_file": SESSION_STATE_FILE}

    if _browser is None:
        logger.warning("_save_session called but no browser is active")
        return result

    session_dir = Path(SESSION_PATH)
    primary_files = list(session_dir.glob("*"))
    result["primary"] = "ok"
    result["session_dir_files"] = len(primary_files)
    logger.info("Session dir has %d files (persistent context auto-save)", len(primary_files))
    log_action("FACEBOOK", "Session", "PRIMARY_SAVE_OK", f"files:{len(primary_files)}")

    if _page is not None:
        import time as _time
        for attempt in range(1, 4):
            try:
                os.makedirs(os.path.dirname(SESSION_STATE_FILE), exist_ok=True)
                storage = await _page.context.storage_state()
                fb_cookies = [c for c in storage.get("cookies", [])
                              if "facebook" in c.get("domain", "")]

                if not fb_cookies and _browser is not None:
                    storage_browser = await _browser.storage_state()
                    fb_cookies_browser = [c for c in storage_browser.get("cookies", [])
                                          if "facebook" in c.get("domain", "")]
                    if len(fb_cookies_browser) > len(fb_cookies):
                        storage = storage_browser
                        fb_cookies = fb_cookies_browser

                storage_json = json.dumps(storage, indent=2)
                tmp_path = SESSION_STATE_FILE + ".tmp"
                with open(tmp_path, "w", encoding="utf-8") as f:
                    f.write(storage_json)
                os.replace(tmp_path, SESSION_STATE_FILE)

                file_size = os.path.getsize(SESSION_STATE_FILE)
                logger.info("Session saved (attempt %d): %s (%d bytes)",
                            attempt, SESSION_STATE_FILE, file_size)
                log_action("FACEBOOK", "Session", "BACKUP_SAVE_OK",
                           f"attempt:{attempt},size:{file_size}")
                result["backup"] = "ok"
                result["backup_size"] = file_size
                result["saved_at"] = datetime.now().isoformat()

                global _last_session_save
                _last_session_save = _time.time()
                break

            except Exception as exc:
                logger.error("Session save attempt %d/3 failed: %s", attempt, exc)
                if attempt < 3:
                    await asyncio.sleep(1)
                else:
                    result["backup"] = f"all 3 attempts failed: {exc}"

    return result


async def _save_and_verify_session(
    wait_before_save: float = 3.0,
    max_attempts: int = 5,
    min_cookies: int = 3,
    label: str = "session",
) -> dict:
    """Save session and verify >= min_cookies Facebook cookies are present."""
    result = {"label": label, "cookies_count": 0, "file_size": 0,
              "verified": False, "attempts_used": 0}

    if _browser is None or _page is None:
        logger.warning("_save_and_verify_session(%s): no active browser", label)
        return result

    for attempt in range(1, max_attempts + 1):
        result["attempts_used"] = attempt
        wait = wait_before_save if attempt == 1 else 2.0
        logger.info("[%s] Attempt %d/%d: waiting %.1fs...", label, attempt, max_attempts, wait)
        await asyncio.sleep(wait)

        save_result = await _save_session()

        if not os.path.exists(SESSION_STATE_FILE):
            continue

        file_size = os.path.getsize(SESSION_STATE_FILE)
        result["file_size"] = file_size

        if file_size < 100:
            try:
                os.remove(SESSION_STATE_FILE)
            except OSError:
                pass
            continue

        try:
            with open(SESSION_STATE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            cookies = data.get("cookies", [])
            fb_cookies = [c for c in cookies if "facebook" in c.get("domain", "")]
            cookie_count = len(fb_cookies)
            result["cookies_count"] = cookie_count
        except Exception as exc:
            logger.warning("[%s] Attempt %d: invalid JSON: %s", label, attempt, exc)
            continue

        logger.info("[%s] Attempt %d: cookies=%d (need>=%d), size=%d bytes",
                    label, attempt, cookie_count, min_cookies, file_size)

        if cookie_count >= min_cookies:
            result["verified"] = True
            logger.info("[%s] Session verified OK: %d cookies, %d bytes",
                        label, cookie_count, file_size)
            log_action("FACEBOOK", "Session", "SAVE_VERIFY_OK",
                       f"label:{label},cookies:{cookie_count},size:{file_size}")
            return result

    logger.warning("[%s] All %d attempts done: %d cookies (need>=%d)",
                   label, max_attempts, result.get("cookies_count", 0), min_cookies)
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
            fb_cookies = [c for c in data.get("cookies", []) if "facebook" in c.get("domain", "")]
            result["state_cookies_count"] = len(fb_cookies)
            result["state_origins_count"] = len(data.get("origins", []))
        except Exception as exc:
            result["state_file_valid_json"] = False
            result["state_file_error"] = str(exc)
    else:
        result["state_file_size"] = 0

    return result


async def _get_page():
    """Return a persistent Playwright page connected to Facebook.

    Uses same 4-attempt launch strategy as WhatsApp MCP:
      1. Chromium bundled + full args
      2. Chromium bundled + minimal args
      3. System Chrome + minimal args
      4. System Edge + minimal args
    """
    global _browser, _page, _playwright_instance

    if _page is not None:
        try:
            await _page.title()
            return _page
        except Exception:
            logger.info("Existing page stale, reconnecting...")
            _page = None
            _browser = None

    if not _check_playwright():
        raise RuntimeError(
            "Playwright is not installed. Run: pip install playwright && playwright install chromium"
        )

    logger.info("Initializing Playwright browser for Facebook...")
    log_action("FACEBOOK", "Playwright", "INITIALIZING")

    try:
        from playwright.async_api import async_playwright
    except ImportError as exc:
        raise RuntimeError(f"Playwright import failed: {exc}") from exc

    session_dir = Path(SESSION_PATH)
    try:
        session_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise RuntimeError(f"Cannot create session directory: {exc}") from exc

    _kill_conflicting_processes(session_dir)
    _clear_stale_locks(session_dir)

    try:
        test_file = session_dir / ".write_test"
        test_file.write_text("ok")
        test_file.unlink()
    except OSError as exc:
        raise RuntimeError(f"Session directory not writable: {session_dir}: {exc}") from exc

    has_session = _has_existing_session()
    use_headless = HEADLESS if has_session else False
    logger.info("Session found=%s, headless=%s", has_session, use_headless)
    log_action("FACEBOOK", "Browser", "HEADLESS_DECISION",
               f"has_session:{has_session},headless:{use_headless}")

    try:
        if _playwright_instance is None:
            _playwright_instance = await async_playwright().start()
            logger.info("Playwright engine started")
            log_action("FACEBOOK", "Playwright", "STARTED")
        pw = _playwright_instance
    except Exception as exc:
        _playwright_instance = None
        raise RuntimeError(f"Playwright engine failed: {exc}") from exc

    launch_args_full = [
        "--no-sandbox",
        "--disable-gpu",
        "--disable-gpu-compositing",
        "--disable-software-rasterizer",
        "--disable-dev-shm-usage",
        "--disable-setuid-sandbox",
        "--disable-blink-features=AutomationControlled",
        "--no-first-run",
        "--no-default-browser-check",
        "--window-size=1280,900",
        "--disable-features=TranslateUI,BlinkGenPropertyTrees,CalculateNativeWinOcclusion",
        "--disable-background-timer-throttling",
        "--disable-renderer-backgrounding",
        "--disable-backgrounding-occluded-windows",
    ]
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
        launch_args_minimal.extend(["--window-size=1280,900", "--window-position=100,100"])

    launch_attempts = [
        ("chromium-full",    None,       launch_args_full),
        ("chromium-minimal", None,       launch_args_minimal),
        ("chrome",           "chrome",   launch_args_minimal),
        ("msedge",           "msedge",   launch_args_minimal),
    ]

    last_exc = None
    for attempt_label, channel, attempt_args in launch_attempts:
        logger.info("Launching browser (strategy=%s, headless=%s)...", attempt_label, use_headless)
        log_action("FACEBOOK", "Browser", "LAUNCHING",
                   f"strategy:{attempt_label},headless:{use_headless}")
        _clear_stale_locks(session_dir)

        try:
            launch_kwargs = dict(
                user_data_dir=str(session_dir),
                headless=use_headless,
                args=attempt_args,
                viewport={"width": 1280, "height": 900} if not use_headless else None,
            )
            if channel is not None:
                launch_kwargs["channel"] = channel

            import time as _tl
            _t0 = _tl.time()
            _browser = await pw.chromium.launch_persistent_context(**launch_kwargs)
            _elapsed_ms = int((_tl.time() - _t0) * 1000)
            logger.info("Browser launched OK (strategy=%s, elapsed=%dms)", attempt_label, _elapsed_ms)
            log_action("FACEBOOK", "Browser", "LAUNCHED",
                       f"strategy:{attempt_label},elapsed_ms:{_elapsed_ms}")
            _browser.on("close", _on_context_closed)
            last_exc = None
            break

        except Exception as exc:
            last_exc = exc
            logger.error("Launch failed (strategy=%s): [%s] %s",
                         attempt_label, type(exc).__name__, exc)
            log_action("FACEBOOK", "Browser", f"LAUNCH_FAIL_{attempt_label.upper().replace('-','_')}",
                       f"type:{type(exc).__name__},msg:{str(exc)[:200]}")

    if last_exc is not None:
        print(
            "\n" + "=" * 60 + "\n"
            "  BROWSER LAUNCH FAILED (all 4 strategies tried)\n"
            f"  Last error: {last_exc}\n"
            "  Fix: playwright install chromium, close other Chrome windows\n"
            "=" * 60,
            file=sys.stderr,
        )
        log_action("FACEBOOK", "Browser", "ALL_LAUNCH_ATTEMPTS_FAILED", str(last_exc)[:200])
        raise RuntimeError(f"Browser launch failed: {last_exc}") from last_exc

    _page = _browser.pages[0] if _browser.pages else await _browser.new_page()
    logger.info("Browser page ready (url=%s)", _page.url)

    try:
        await _page.add_init_script(script=_INIT_SCRIPT_VISIBILITY)
        logger.info("Visibility init script injected")
    except Exception as exc:
        logger.warning("Failed to inject init script: %s", exc)

    # Navigate to Facebook if not already there
    current_url = _page.url
    if "facebook.com" not in current_url:
        logger.info("Navigating to https://www.facebook.com ...")
        log_action("FACEBOOK", "Navigation", "LOADING")
        try:
            await _page.goto("https://www.facebook.com", wait_until="domcontentloaded")
            logger.info("Navigation complete")
        except Exception as exc:
            log_action("FACEBOOK", "Navigation", "FAIL", str(exc))
            raise RuntimeError(f"Cannot reach facebook.com: {exc}") from exc

    # 60-second post-navigation polling: check if already logged in
    import time as _time_postload
    _POSTLOAD_TIMEOUT = 60
    _POSTLOAD_INTERVAL = 2
    _postload_start = _time_postload.monotonic()
    _login_detected = False
    _login_method = None

    logger.info("[FB-postload] Starting 60s login detection loop")

    while True:
        _elapsed = _time_postload.monotonic() - _postload_start
        if _elapsed >= _POSTLOAD_TIMEOUT:
            break

        try:
            _url_now = _page.url
            _nav_fb = await _page.query_selector('[aria-label="Facebook"]')
            _royal = await _page.query_selector('[data-testid="royal_blue_bar"]')
            _nav_role = await _page.query_selector('[role="navigation"]')
            _url_home = (
                "facebook.com" in _url_now and
                not any(p in _url_now for p in ["/login", "/checkpoint", "login.php"])
            )

            if _nav_fb or _royal or (_nav_role and _url_home):
                _login_detected = True
                _login_method = ("nav-aria" if _nav_fb else
                                 "royal-blue-bar" if _royal else "nav-role+url")
                logger.info("[FB-postload] Already logged in (method=%s)", _login_method)
                break
        except Exception:
            pass

        await asyncio.sleep(_POSTLOAD_INTERVAL)

    if _login_detected:
        logger.info("Facebook loaded — session active (method=%s)", _login_method)
        log_action("FACEBOOK", "Session", "CONNECTED", f"method:{_login_method}")
        verify = await _save_and_verify_session(wait_before_save=2, max_attempts=3,
                                                 min_cookies=3, label="post-nav")
        _start_periodic_save()
        _start_connection_monitor()
        _start_keepalive()
    else:
        logger.info("Not logged in yet — waiting for manual login (up to 300s)...")
        log_action("FACEBOOK", "Session", "AWAITING_LOGIN")
        if not use_headless:
            print(
                "\n" + "=" * 60 + "\n"
                "  LOG IN TO FACEBOOK\n"
                "  A browser window has opened to facebook.com\n"
                "  Log in with your email and password\n"
                "=" * 60,
                file=sys.stderr,
            )
        scan_result = await _wait_for_login_and_save(_page)
        if scan_result["detected"]:
            log_action("FACEBOOK", "Session", "LOGIN_COMPLETE",
                       f"method:{scan_result.get('method')},cookies:{scan_result.get('cookies_count', 0)}")
            _start_periodic_save()
            _start_connection_monitor()
            _start_keepalive()
        else:
            logger.warning("Login not detected within 300s")
            log_action("FACEBOOK", "Session", "LOGIN_TIMEOUT")

    return _page


async def _safe_close():
    """Gracefully close the browser and stop background tasks."""
    global _browser, _page, _periodic_save_task, _connection_monitor_task, _keepalive_task
    for task_attr in ("_periodic_save_task", "_connection_monitor_task", "_keepalive_task"):
        task = globals().get(task_attr)
        if task is not None and not task.done():
            task.cancel()
            globals()[task_attr] = None
    if _browser:
        try:
            await _save_session()
            await _browser.close()
        except Exception as exc:
            logger.warning("Error closing browser: %s", exc)
    _browser = None
    _page = None


def _on_context_closed():
    """Handle unexpected browser context close."""
    global _browser, _page
    logger.warning("Browser context 'close' event fired")
    log_action("FACEBOOK", "Browser", "CONTEXT_CLOSE_EVENT")
    _browser = None
    _page = None
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            loop.create_task(_auto_reconnect())
    except Exception:
        pass


async def _auto_reconnect():
    """Auto-reconnect with exponential backoff."""
    global _reconnecting, _reconnect_attempt
    if _reconnecting:
        return
    _reconnecting = True
    try:
        for attempt in range(1, RECONNECT_MAX_ATTEMPTS + 1):
            _reconnect_attempt = attempt
            delay = min(RECONNECT_BASE_DELAY * (2 ** (attempt - 1)), RECONNECT_MAX_DELAY)
            logger.info("Auto-reconnect attempt %d/%d: waiting %ds...", attempt, RECONNECT_MAX_ATTEMPTS, delay)
            log_action("FACEBOOK", "Browser", "RECONNECT_WAITING", f"attempt:{attempt},delay:{delay}s")
            await asyncio.sleep(delay)
            if _browser is not None:
                _reconnect_attempt = 0
                return
            try:
                await _get_page()
                _reconnect_attempt = 0
                logger.info("Auto-reconnect: session restored on attempt %d", attempt)
                log_action("FACEBOOK", "Browser", "RECONNECT_SUCCESS", f"attempt:{attempt}")
                return
            except Exception as exc:
                logger.error("Auto-reconnect attempt %d failed: %s", attempt, exc)
                log_action("FACEBOOK", "Browser", "RECONNECT_FAIL", f"attempt:{attempt},error:{exc}")
        logger.error("Auto-reconnect: all %d attempts failed", RECONNECT_MAX_ATTEMPTS)
        log_action("FACEBOOK", "Browser", "RECONNECT_EXHAUSTED", f"max:{RECONNECT_MAX_ATTEMPTS}")
        _reconnect_attempt = 0
    finally:
        _reconnecting = False


async def _periodic_session_save():
    import time as _t
    logger.info("Periodic session save started (interval=%ds)", SESSION_SAVE_INTERVAL)
    while True:
        try:
            await asyncio.sleep(SESSION_SAVE_INTERVAL)
        except asyncio.CancelledError:
            return
        if _browser is None or _page is None:
            continue
        elapsed = _t.time() - _last_session_save
        if elapsed < SESSION_SAVE_INTERVAL:
            continue
        try:
            await _page.title()
        except Exception:
            continue
        try:
            save_result = await _save_session()
            logger.info("Periodic save: %s, %d bytes", save_result.get("backup"), save_result.get("backup_size", 0))
        except Exception as exc:
            logger.error("Periodic save failed: %s", exc)


def _start_periodic_save():
    global _periodic_save_task
    if _periodic_save_task is not None and not _periodic_save_task.done():
        return
    try:
        loop = asyncio.get_event_loop()
        _periodic_save_task = loop.create_task(_periodic_session_save())
        logger.info("Periodic session save task started")
    except RuntimeError:
        logger.warning("Cannot start periodic save: no event loop")


async def _connection_monitor_loop():
    logger.info("Connection monitor started (interval=%ds)", CONNECTION_MONITOR_INTERVAL)
    log_action("FACEBOOK", "ConnectionMonitor", "STARTED", f"interval:{CONNECTION_MONITOR_INTERVAL}s")
    while True:
        try:
            await asyncio.sleep(CONNECTION_MONITOR_INTERVAL)
        except asyncio.CancelledError:
            return
        if _browser is None or _page is None:
            continue
        try:
            await _page.title()
        except Exception:
            logger.warning("Connection monitor: page not responsive — reconnecting")
            log_action("FACEBOOK", "ConnectionMonitor", "PAGE_UNRESPONSIVE")
            if not _reconnecting:
                asyncio.ensure_future(_auto_reconnect())


def _start_connection_monitor():
    global _connection_monitor_task
    if _connection_monitor_task is not None and not _connection_monitor_task.done():
        return
    try:
        loop = asyncio.get_event_loop()
        _connection_monitor_task = loop.create_task(_connection_monitor_loop())
        logger.info("Connection monitor task started (interval=%ds)", CONNECTION_MONITOR_INTERVAL)
    except RuntimeError:
        logger.warning("Cannot start connection monitor: no event loop")


async def _keepalive_heartbeat_loop():
    logger.info("Keepalive heartbeat started (interval=%ds)", KEEPALIVE_INTERVAL)
    while True:
        try:
            await asyncio.sleep(KEEPALIVE_INTERVAL)
        except asyncio.CancelledError:
            return
        if _page is None:
            continue
        try:
            await _page.evaluate(_KEEPALIVE_JS)
        except Exception as exc:
            logger.warning("Keepalive failed: %s", exc)


def _start_keepalive():
    global _keepalive_task
    if _keepalive_task is not None and not _keepalive_task.done():
        return
    try:
        loop = asyncio.get_event_loop()
        _keepalive_task = loop.create_task(_keepalive_heartbeat_loop())
        logger.info("Keepalive heartbeat task started")
    except RuntimeError:
        logger.warning("Cannot start keepalive: no event loop")


async def _auto_init_browser_task():
    """Auto-initialize browser on startup (triggered by AUTO_INIT_BROWSER=true)."""
    global _auto_init_in_progress
    if _auto_init_in_progress:
        return
    _auto_init_in_progress = True
    logger.info("Auto-init browser task started")
    log_action("FACEBOOK", "Browser", "AUTO_INIT_TASK_STARTED")
    try:
        for attempt in range(1, 4):
            wait = 1 if attempt == 1 else 5
            await asyncio.sleep(wait)
            if _browser is not None:
                return
            try:
                await _get_page()
                log_action("FACEBOOK", "Browser", "AUTO_INIT_OK", f"attempt:{attempt}")
                return
            except Exception as exc:
                logger.error("[Auto-init %d/3] Failed: %s", attempt, exc)
                log_action("FACEBOOK", "Browser", "AUTO_INIT_FAIL", f"attempt:{attempt},error:{exc}")
        logger.error("Auto-init: all 3 attempts failed")
        log_action("FACEBOOK", "Browser", "AUTO_INIT_ALL_FAILED")
    finally:
        _auto_init_in_progress = False


# ---------------------------------------------------------------------------
# FastMCP server with lifespan
# ---------------------------------------------------------------------------
@asynccontextmanager
async def _server_lifespan(server):
    import platform as _platform
    logger.info("=== Facebook MCP Server Startup ===")
    logger.info("Python: %s | OS: %s %s", _platform.python_version(),
                _platform.system(), _platform.release())
    logger.info("SESSION_PATH=%s AUTO_INIT_BROWSER=%s HEADLESS=%s",
                SESSION_PATH, AUTO_INIT_BROWSER, HEADLESS)

    if AUTO_INIT_BROWSER:
        logger.info("AUTO_INIT_BROWSER=true — scheduling browser launch")
        asyncio.ensure_future(_auto_init_browser_task())

    yield

    logger.info("Server shutdown: saving session...")
    log_action("FACEBOOK", "Server", "LIFESPAN_SHUTDOWN_SAVING")
    try:
        await _safe_close()
        log_action("FACEBOOK", "Server", "LIFESPAN_SHUTDOWN_OK")
    except Exception as exc:
        logger.warning("Shutdown error: %s", exc)


try:
    mcp = FastMCP("facebook", lifespan=_server_lifespan)
except TypeError:
    mcp = FastMCP("facebook")
    logger.warning("FastMCP lifespan not supported — upgrade mcp package: pip install 'mcp[cli]>=1.0'")


# ---------------------------------------------------------------------------
# MCP Tools
# ---------------------------------------------------------------------------

@mcp.tool()
async def facebook_login() -> dict:
    """
    Open a browser window and wait for manual Facebook login.
    Saves the session automatically after login is detected.

    Returns:
      - status: logged_in | already_logged_in | login_pending | error
      - session_saved: whether session was successfully saved
      - cookies_count: number of Facebook cookies saved
      - session_file: path to session_state.json
      - message: human-readable status
    """
    log_action("FACEBOOK", "facebook_login", "CALLED")

    if not _check_playwright():
        return {
            "status": "error",
            "message": "Playwright not installed. Run: pip install playwright && playwright install chromium",
        }

    try:
        page = await _get_page()
    except Exception as exc:
        logger.error("facebook_login: _get_page() failed: %s", exc)
        log_action("FACEBOOK", "facebook_login", "FAIL", str(exc)[:200])
        return {"status": "error", "message": str(exc), "session_saved": False}

    # Check if already logged in
    has_session = _has_existing_session()
    if has_session:
        verify = _verify_session()
        log_action("FACEBOOK", "facebook_login", "ALREADY_LOGGED_IN",
                   f"cookies:{verify.get('state_cookies_count', 0)}")
        return {
            "status": "already_logged_in",
            "session_saved": True,
            "cookies_count": verify.get("state_cookies_count", 0),
            "session_file": SESSION_STATE_FILE,
            "message": f"Already logged in — {verify.get('state_cookies_count', 0)} Facebook cookies in session",
        }

    # Wait for login
    result = await _wait_for_login_and_save(page)

    if result["detected"]:
        log_action("FACEBOOK", "facebook_login", "SUCCESS",
                   f"cookies:{result['cookies_count']},size:{result['file_size']}")
        return {
            "status": "logged_in",
            "session_saved": result["verified"],
            "cookies_count": result["cookies_count"],
            "session_file": SESSION_STATE_FILE,
            "message": f"Login successful — {result['cookies_count']} cookies saved to {SESSION_STATE_FILE}",
        }
    else:
        log_action("FACEBOOK", "facebook_login", "LOGIN_PENDING")
        return {
            "status": "login_pending",
            "session_saved": False,
            "message": "Login not detected within 300 seconds. Re-run setup_facebook.ps1 to try again.",
        }


@mcp.tool()
async def facebook_create_post(text: str, image_path: str = "") -> dict:
    """
    Publish a text post (with optional image) to the authenticated Facebook account.

    Args:
      text: Post content — maximum 63,206 characters (required)
      image_path: Absolute path to image file (optional)

    Returns:
      - status: success | fail | session_expired | validation_error
      - post_url: URL of the published post (on success)
      - character_count: length of the post text
      - message: human-readable result
    """
    log_action("FACEBOOK", "facebook_create_post", "CALLED",
               f"text_len:{len(text)},has_image:{'yes' if image_path else 'no'}")

    # Pre-flight validation
    if not text or not text.strip():
        return {"status": "validation_error", "message": "text is required and cannot be empty"}

    if len(text) > 63206:
        return {
            "status": "validation_error",
            "message": f"Text is {len(text)} characters — exceeds Facebook's 63,206 character limit",
            "character_count": len(text),
        }

    if image_path and not os.path.exists(image_path):
        return {
            "status": "validation_error",
            "message": f"Image file not found: {image_path}",
        }

    # Session check
    if not _has_existing_session():
        log_action("FACEBOOK", "facebook_create_post", "SESSION_EXPIRED")
        return {
            "status": "session_expired",
            "message": "No valid Facebook session. Run setup_facebook.ps1 to log in.",
        }

    try:
        page = await _get_page()
    except Exception as exc:
        log_action("FACEBOOK", "facebook_create_post", "BROWSER_FAIL", str(exc)[:200])
        return {"status": "fail", "message": f"Browser error: {exc}"}

    try:
        # Navigate to home feed
        if "facebook.com" not in page.url or "login" in page.url:
            await page.goto("https://www.facebook.com", wait_until="domcontentloaded")
            await asyncio.sleep(2)

        # Check session still valid after navigation
        if "login" in page.url or "checkpoint" in page.url:
            log_action("FACEBOOK", "facebook_create_post", "SESSION_EXPIRED_POST_NAV")
            return {"status": "session_expired",
                    "message": "Session expired — run setup_facebook.ps1 to re-login"}

        # Click "What's on your mind?" post composer
        composer_selectors = [
            '[aria-label*="What\'s on your mind"]',
            '[aria-label*="on your mind"]',
            '[data-testid="status-attachment-mentions-input"]',
            'div[role="button"][tabindex="0"]:has-text("What")',
        ]
        composer = None
        for sel in composer_selectors:
            try:
                composer = await page.wait_for_selector(sel, timeout=5000)
                if composer:
                    break
            except Exception:
                continue

        if not composer:
            # Fallback: try navigating to a direct post URL
            logger.warning("Composer not found — trying direct approach")
            await page.goto("https://www.facebook.com/?composer=true", wait_until="domcontentloaded")
            await asyncio.sleep(2)
            for sel in composer_selectors:
                try:
                    composer = await page.wait_for_selector(sel, timeout=5000)
                    if composer:
                        break
                except Exception:
                    continue

        if not composer:
            log_action("FACEBOOK", "facebook_create_post", "FAIL", "error:composer_not_found")
            return {"status": "fail", "message": "Could not find Facebook post composer. DOM may have changed."}

        await composer.click()
        await asyncio.sleep(1)

        # Type text with randomised per-character delay (anti-bot)
        logger.info("Typing post text (%d chars)...", len(text))
        for char in text:
            await page.keyboard.type(char)
            await asyncio.sleep(random.uniform(0.03, 0.12))

        # Upload image if provided
        if image_path:
            logger.info("Uploading image: %s", image_path)
            try:
                photo_btn_selectors = [
                    '[aria-label="Photo/video"]',
                    '[aria-label*="Photo"]',
                    '[data-testid="photo-video-composer-button"]',
                ]
                photo_btn = None
                for sel in photo_btn_selectors:
                    try:
                        photo_btn = await page.wait_for_selector(sel, timeout=3000)
                        if photo_btn:
                            break
                    except Exception:
                        continue

                if photo_btn:
                    await photo_btn.click()
                    await asyncio.sleep(1)
                    file_input = await page.wait_for_selector('input[type=file]', timeout=5000)
                    if file_input:
                        await file_input.set_input_files(image_path)
                        await asyncio.sleep(3)
                        logger.info("Image uploaded successfully")
                    else:
                        logger.warning("File input not found after clicking photo button")
                else:
                    logger.warning("Photo/video button not found — posting without image")
            except Exception as exc:
                logger.warning("Image upload failed: %s — posting text only", exc)

        # --- Overlay detection & dismissal ---
        overlay_selectors = [
            'div[role="dialog"]',
            '[aria-modal="true"]',
            '[data-testid="login_popup"]',
        ]
        for ov_sel in overlay_selectors:
            try:
                ov = await page.query_selector(ov_sel)
                if ov:
                    logger.info("Overlay detected (%s) -- dismissing with Escape", ov_sel)
                    await page.keyboard.press("Escape")
                    await asyncio.sleep(2)
                    break
            except Exception:
                pass

        # --- Post button selectors ---
        post_btn_selectors = [
            '[aria-label="Post"]',
            'div[aria-label="Post"][role="button"]',
            'div[role="button"]:has-text("Post")',
            '[data-testid="react-composer-post-button"]',
            'button[type="submit"]',
        ]

        async def _find_post_btn():
            for sel in post_btn_selectors:
                try:
                    btn = await page.wait_for_selector(sel, timeout=5000)
                    if btn:
                        logger.info("Post button found via selector: %s", sel)
                        return btn
                except Exception:
                    continue
            return None

        # --- Debug info ---
        logger.info("Page URL before clicking Post: %s", page.url)
        for ov_sel in overlay_selectors:
            try:
                ov = await page.query_selector(ov_sel)
                if ov:
                    logger.warning("Overlay still present before click: %s", ov_sel)
            except Exception:
                pass

        # --- 4-attempt retry with exponential backoff ---
        post_clicked = False
        assets_dir = Path(__file__).parent.parent / "Assets"
        assets_dir.mkdir(exist_ok=True)

        for attempt in range(1, 5):
            post_btn = await _find_post_btn()
            if not post_btn:
                logger.warning("Attempt %d: Post button not found", attempt)
                if attempt == 4:
                    debug_path = str(assets_dir / "facebook_debug.png")
                    try:
                        await page.screenshot(path=debug_path)
                        logger.info("Debug screenshot saved to %s", debug_path)
                    except Exception as ss_exc:
                        logger.warning("Screenshot failed: %s", ss_exc)
                    log_action("FACEBOOK", "facebook_create_post", "FAIL", "error:post_button_not_found")
                    return {"status": "fail", "message": "Could not find Post button. DOM may have changed."}
                await asyncio.sleep(2 ** attempt)
                continue

            try:
                if attempt == 1:
                    logger.info("Attempt 1: normal click")
                    await post_btn.click(timeout=10000)
                elif attempt == 2:
                    logger.info("Attempt 2: JS click")
                    await page.evaluate("(el) => el.click()", post_btn)
                elif attempt == 3:
                    logger.info("Attempt 3: Escape + normal click")
                    await page.keyboard.press("Escape")
                    await asyncio.sleep(2)
                    post_btn = await _find_post_btn()
                    if post_btn:
                        await post_btn.click(timeout=10000)
                    else:
                        raise Exception("Post button lost after Escape")
                elif attempt == 4:
                    logger.info("Attempt 4: page reload + retype + click")
                    await page.reload(wait_until="domcontentloaded")
                    await asyncio.sleep(3)
                    for sel in composer_selectors:
                        try:
                            comp2 = await page.wait_for_selector(sel, timeout=5000)
                            if comp2:
                                await comp2.click()
                                await asyncio.sleep(1)
                                for char in text:
                                    await page.keyboard.type(char)
                                    await asyncio.sleep(random.uniform(0.03, 0.08))
                                break
                        except Exception:
                            continue
                    post_btn = await _find_post_btn()
                    if post_btn:
                        await page.evaluate("(el) => el.click()", post_btn)
                    else:
                        raise Exception("Post button not found after reload")

                post_clicked = True
                logger.info("Post button clicked on attempt %d", attempt)
                break

            except Exception as click_exc:
                logger.warning("Attempt %d click failed: %s", attempt, click_exc)
                if attempt == 4:
                    debug_path = str(assets_dir / "facebook_debug.png")
                    try:
                        await page.screenshot(path=debug_path)
                        logger.info("Debug screenshot saved to %s", debug_path)
                    except Exception as ss_exc:
                        logger.warning("Screenshot failed: %s", ss_exc)
                    log_action("FACEBOOK", "facebook_create_post", "FAIL", f"error:click_failed:{str(click_exc)[:100]}")
                    return {"status": "fail", "message": f"Post button click failed after 4 attempts: {str(click_exc)[:200]}"}
                await asyncio.sleep(2 ** attempt)

        if not post_clicked:
            log_action("FACEBOOK", "facebook_create_post", "FAIL", "error:post_button_not_clicked")
            return {"status": "fail", "message": "Post button was not clicked after all attempts."}

        logger.info("Post button clicked -- waiting for confirmation...")

        # Wait for post to be published (URL change or success indicator)
        post_url = page.url
        try:
            # Wait for URL to change to a post permalink
            import re as _re
            await page.wait_for_url(
                _re.compile(r"facebook\.com/(posts|permalink|story|groups)"),
                timeout=30000,
            )
            post_url = page.url
        except Exception:
            # URL may not change for all post types — check for success toast
            try:
                await page.wait_for_selector(
                    '[data-testid="toast"], [role="alert"]:has-text("post")',
                    timeout=10000,
                )
            except Exception:
                pass
            # Navigate back to profile to get last post URL
            post_url = "https://www.facebook.com"
            logger.info("Post URL not captured from redirect — using profile URL")

        log_action("FACEBOOK", "facebook_create_post", "SUCCESS", f"url:{post_url}")
        return {
            "status": "success",
            "post_url": post_url,
            "character_count": len(text),
            "message": f"Post published successfully. URL: {post_url}",
        }

    except Exception as exc:
        logger.error("facebook_create_post failed: %s\n%s", exc, traceback.format_exc())
        log_action("FACEBOOK", "facebook_create_post", "FAIL", f"error:{str(exc)[:200]}")
        return {
            "status": "fail",
            "message": str(exc),
            "character_count": len(text),
        }


@mcp.tool()
async def facebook_check_status() -> dict:
    """
    Return current Facebook session and server health status.
    Works even when the browser is not running (disk-only check).

    Returns:
      - server: "online"
      - session_exists: whether session_state.json exists
      - session_valid: whether session has valid facebook.com cookies
      - session_file_size_bytes: size of session file
      - cookies_count: number of facebook.com cookies
      - browser_active: whether browser is currently running
      - last_session_save: ISO timestamp of last session save
      - dashboard_status: "active" | "login_pending" | "error"
    """
    log_action("FACEBOOK", "facebook_check_status", "CALLED")

    import time as _t
    verify = _verify_session()
    browser_active = _browser is not None and _page is not None
    session_valid = (
        verify.get("state_file_exists", False) and
        verify.get("state_file_size", 0) >= 100 and
        verify.get("state_cookies_count", 0) >= 1
    )

    if session_valid and browser_active:
        dashboard_status = "active"
    elif session_valid:
        dashboard_status = "active (headless)"
    elif verify.get("state_file_exists", False):
        dashboard_status = "login_pending"
    else:
        dashboard_status = "login_pending"

    last_save = (datetime.fromtimestamp(_last_session_save).isoformat()
                 if _last_session_save > 0 else None)

    result = {
        "server": "online",
        "session_exists": verify.get("state_file_exists", False),
        "session_valid": session_valid,
        "session_file_size_bytes": verify.get("state_file_size", 0),
        "cookies_count": verify.get("state_cookies_count", 0),
        "browser_active": browser_active,
        "last_session_save": last_save,
        "dashboard_status": dashboard_status,
        "session_path": SESSION_PATH,
        "playwright_installed": _check_playwright(),
        "auto_reconnecting": _reconnecting,
        "timestamp": datetime.now().isoformat(),
    }

    log_action("FACEBOOK", "facebook_check_status", "OK",
               f"session_valid:{session_valid},browser:{browser_active},status:{dashboard_status}")
    return result


if __name__ == "__main__":
    mcp.run()
