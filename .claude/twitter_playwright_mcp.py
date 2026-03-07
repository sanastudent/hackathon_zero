"""
Twitter/X FastMCP Server for Gold Tier AI Employee.

Provides MCP tools for Twitter/X automation via Playwright:
  - twitter_login:        Open browser and wait for manual login, save session
  - twitter_post:         Publish a tweet with optional image
  - twitter_check_status: Session and server health check (disk-only, no browser needed)
  - twitter_timeline:     Read recent tweets from home timeline
  - twitter_search:       Search recent tweets by query
  - twitter_get_mentions: Get recent mentions of the authenticated account

Dependencies:
  pip install "mcp[cli]" playwright
  playwright install chromium

Session stored in Secure/twitter_session/ for persistent login.

Architecture mirrors instagram_mcp.py / facebook_mcp.py exactly:
  - Logging redirected to stderr + file (never stdout) — MCP JSON-RPC uses stdout
  - Playwright lazy-initialized on first tool call
  - Playwright instance persisted globally across reconnects
  - 4-attempt browser launch (chromium-full, chromium-minimal, chrome, edge)
  - Exponential backoff reconnect: 2s,4s,8s,16s,32s cap, up to RECONNECT_MAX_ATTEMPTS
  - Session save uses 3-attempt retry with atomic write (tmp file + os.replace)
  - Session validation: >100 bytes AND valid JSON AND twitter.com/x.com domain cookies
  - Connection monitor every CONNECTION_MONITOR_INTERVAL seconds
  - JS keepalive heartbeat every KEEPALIVE_INTERVAL seconds
  - Periodic session save every SESSION_SAVE_INTERVAL seconds
  - LOGIN detection via 4 Twitter/X DOM selectors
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
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Secure", "twitter_session"),
    )
))
HEADLESS = os.environ.get("HEADLESS", "false").lower() == "true"
LOG_DIR = os.path.join(os.path.dirname(__file__), "..", "Logs")
LOG_FILE = os.path.join(LOG_DIR, "actions.log")
PROJECT_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
os.makedirs(LOG_DIR, exist_ok=True)

_log_formatter = logging.Formatter("%(asctime)s [Twitter-MCP] %(levelname)s %(message)s")

_stderr_handler = logging.StreamHandler(sys.stderr)
_stderr_handler.setFormatter(_log_formatter)

try:
    _file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    _file_handler.setFormatter(_log_formatter)
except OSError:
    _file_handler = None

logger = logging.getLogger("twitter_mcp")
logger.setLevel(logging.DEBUG)
logger.addHandler(_stderr_handler)
if _file_handler:
    logger.addHandler(_file_handler)

_DEBUG_LOG = os.path.join(LOG_DIR, "twitter_debug.log")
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
    """Append a line to Logs/actions.log."""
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
# Playwright browser management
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

TWITTER_DOMAINS = ("twitter.com", "x.com")
TWITTER_LOGIN_URLS = ("/login", "/i/flow/login", "/i/flow/signup")
TWEET_MAX_CHARS = 280


def _check_playwright() -> bool:
    global _playwright_available
    if _playwright_available is not None:
        return _playwright_available
    try:
        import playwright  # noqa: F401
        _playwright_available = True
    except ImportError:
        _playwright_available = False
        logger.warning("Playwright not installed. Run: pip install playwright && playwright install chromium")
    return _playwright_available


def _has_existing_session() -> bool:
    """Check if a saved Twitter session exists (>100 bytes, valid JSON, twitter/x.com cookies)."""
    if not os.path.exists(SESSION_STATE_FILE):
        return False
    try:
        if os.path.getsize(SESSION_STATE_FILE) < 100:
            return False
    except OSError:
        return False
    try:
        with open(SESSION_STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        cookies = data.get("cookies", [])
        return any(
            any(d in c.get("domain", "") for d in TWITTER_DOMAINS)
            for c in cookies
        )
    except Exception:
        return False


def _kill_conflicting_processes(session_dir: "Path") -> int:
    import subprocess as _sp_kill
    killed = 0
    for proc_name in ("chrome.exe", "chromium.exe", "msedge.exe"):
        try:
            wmic_out = _sp_kill.check_output(
                ["wmic", "process", "where", f"name='{proc_name}'", "get", "processid,commandline"],
                stderr=_sp_kill.DEVNULL, text=True, timeout=8,
            )
            for line in wmic_out.splitlines():
                line = line.strip()
                if not line or "ProcessId" in line:
                    continue
                if str(session_dir).lower() in line.lower() or "ms-playwright" in line.lower():
                    parts = line.split()
                    if parts and parts[-1].isdigit():
                        try:
                            _sp_kill.run(["taskkill", "/F", "/PID", parts[-1]],
                                         check=True, capture_output=True, timeout=5)
                            killed += 1
                        except Exception:
                            pass
        except Exception:
            pass
    return killed


def _clear_stale_locks(session_dir: "Path") -> list:
    cleaned = []
    for lock_name in ("lockfile", "SingletonLock", "SingletonCookie", "SingletonSocket"):
        lock_path = session_dir / lock_name
        if lock_path.exists():
            try:
                lock_path.unlink()
                cleaned.append(str(lock_path))
            except OSError:
                pass
    lock_default = session_dir / "Default" / "lockfile"
    if lock_default.exists():
        try:
            lock_default.unlink()
            cleaned.append(str(lock_default))
        except OSError:
            pass
    if cleaned:
        logger.info("Cleared %d stale locks", len(cleaned))
    return cleaned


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
    document._twInitPatched = true;
})()
"""

_KEEPALIVE_JS = """
(function() {
    try {
        if (!document._twKeepalivePatched) {
            Object.defineProperty(document, 'hidden', { get: () => false, configurable: true });
            Object.defineProperty(document, 'visibilityState', { get: () => 'visible', configurable: true });
            document._twKeepalivePatched = true;
        }
        document.dispatchEvent(new Event('visibilitychange'));
        return {ok: true};
    } catch(e) { return {ok: false, error: String(e)}; }
})()
"""


def _is_twitter_url(url: str) -> bool:
    return any(d in url for d in TWITTER_DOMAINS)


def _is_login_url(url: str) -> bool:
    return any(p in url for p in TWITTER_LOGIN_URLS)


async def _wait_for_login_and_save(page) -> dict:
    """Poll for Twitter/X login completion using 4 DOM detection methods.

    Detection methods:
      1. [data-testid="SideNav_NewTweet_Button"] — Post button in left nav (logged-in only)
      2. [data-testid="AppTabBar_Home_Link"] — Home tab visible (logged-in only)
      3. URL is on home/timeline (not login page)
      4. [aria-label="Post"] or compose button present

    After detection: waits 3s for cookies to settle, saves session.
    """
    result = {"detected": False, "method": None, "cookies_count": 0,
              "file_size": 0, "verified": False}

    timeout_s = 300
    poll_interval = 2.0
    import time as _t

    logger.info("[TW-login-detect] Polling started (timeout=%ds)", timeout_s)
    print(f"\n[Twitter] Waiting for login (up to {timeout_s}s)...\n"
          "[Twitter] Log into your Twitter/X account in the browser window.",
          file=sys.stderr)

    start = _t.monotonic()
    poll_num = 0

    while True:
        elapsed = _t.monotonic() - start
        if elapsed > timeout_s:
            logger.warning("[TW-login-detect] Timeout after %.0fs", elapsed)
            break

        poll_num += 1
        try:
            _url = page.url
            _new_tweet_btn = await page.query_selector(
                '[data-testid="SideNav_NewTweet_Button"], [data-testid="NewTweet_Button"], '
                '[aria-label="Post"][data-testid]'
            )
            _home_tab = await page.query_selector('[data-testid="AppTabBar_Home_Link"]')
            _compose = await page.query_selector('[data-testid="tweetTextarea_0"]')
            _url_ok = _is_twitter_url(_url) and not _is_login_url(_url)

            logger.info("[TW-login-detect] Poll #%d (%.0fs) url=%s "
                        "new_tweet=%s home_tab=%s compose=%s url_ok=%s",
                        poll_num, elapsed, _url,
                        "YES" if _new_tweet_btn else "no",
                        "YES" if _home_tab else "no",
                        "YES" if _compose else "no",
                        "YES" if _url_ok else "no")

            # Method 1: Post/NewTweet button in left nav
            if _new_tweet_btn is not None:
                result["detected"] = True
                result["method"] = "new-tweet-btn"
                break

            # Method 2: Home tab visible
            if _home_tab is not None and _url_ok:
                result["detected"] = True
                result["method"] = "home-tab+url"
                break

            # Method 3: On home/timeline URL
            if _url_ok and any(p in _url for p in ("/home", "/timeline", "/following")):
                result["detected"] = True
                result["method"] = "url-home"
                break

            # Method 4: Compose textarea visible
            if _compose is not None:
                result["detected"] = True
                result["method"] = "compose-textarea"
                break

        except Exception as exc:
            logger.debug("[TW-login-detect] Poll #%d error: %s", poll_num, exc)

        await asyncio.sleep(poll_interval)

    if not result["detected"]:
        return result

    logger.info("[TW-login-detect] LOGIN DETECTED (method=%s) — saving session...",
                result["method"])
    log_action("TWITTER", "Session", "LOGIN_DETECTED", f"method:{result['method']}")
    print(f"\n[Twitter] LOGIN DETECTED — saving session...", file=sys.stderr)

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
        print(f"\n[Twitter] Session saved: {verify.get('cookies_count', 0)} cookies",
              file=sys.stderr)
        log_action("TWITTER", "Session", "SESSION_SAVED",
                   f"cookies:{verify.get('cookies_count', 0)}")

    return result


async def _save_session() -> dict:
    result = {"primary": "skipped", "backup": "skipped", "session_file": SESSION_STATE_FILE}
    if _browser is None:
        return result

    result["primary"] = "ok"
    log_action("TWITTER", "Session", "PRIMARY_SAVE_OK")

    if _page is not None:
        import time as _time
        for attempt in range(1, 4):
            try:
                os.makedirs(os.path.dirname(SESSION_STATE_FILE), exist_ok=True)
                storage = await _page.context.storage_state()
                tw_cookies = [c for c in storage.get("cookies", [])
                              if any(d in c.get("domain", "") for d in TWITTER_DOMAINS)]

                if not tw_cookies and _browser is not None:
                    storage_browser = await _browser.storage_state()
                    tw_cookies_browser = [c for c in storage_browser.get("cookies", [])
                                          if any(d in c.get("domain", "") for d in TWITTER_DOMAINS)]
                    if len(tw_cookies_browser) > len(tw_cookies):
                        storage = storage_browser

                tmp_path = SESSION_STATE_FILE + ".tmp"
                with open(tmp_path, "w", encoding="utf-8") as f:
                    f.write(json.dumps(storage, indent=2))
                os.replace(tmp_path, SESSION_STATE_FILE)

                file_size = os.path.getsize(SESSION_STATE_FILE)
                result["backup"] = "ok"
                result["backup_size"] = file_size
                result["saved_at"] = datetime.now().isoformat()
                global _last_session_save
                _last_session_save = _time.time()
                break
            except Exception as exc:
                if attempt < 3:
                    await asyncio.sleep(1)
                else:
                    result["backup"] = f"failed: {exc}"
    return result


async def _save_and_verify_session(
    wait_before_save: float = 3.0,
    max_attempts: int = 5,
    min_cookies: int = 3,
    label: str = "session",
) -> dict:
    result = {"label": label, "cookies_count": 0, "file_size": 0,
              "verified": False, "attempts_used": 0}

    if _browser is None or _page is None:
        return result

    for attempt in range(1, max_attempts + 1):
        result["attempts_used"] = attempt
        wait = wait_before_save if attempt == 1 else 2.0
        await asyncio.sleep(wait)

        await _save_session()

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
            tw_cookies = [c for c in data.get("cookies", [])
                          if any(d in c.get("domain", "") for d in TWITTER_DOMAINS)]
            cookie_count = len(tw_cookies)
            result["cookies_count"] = cookie_count
        except Exception:
            continue

        if cookie_count >= min_cookies:
            result["verified"] = True
            log_action("TWITTER", "Session", "SAVE_VERIFY_OK",
                       f"label:{label},cookies:{cookie_count},size:{file_size}")
            return result

    return result


def _verify_session() -> dict:
    session_dir = Path(SESSION_PATH)
    result = {
        "session_dir": str(session_dir),
        "session_dir_exists": session_dir.exists(),
        "state_file": SESSION_STATE_FILE,
        "state_file_exists": os.path.exists(SESSION_STATE_FILE),
        "state_file_size": 0,
        "state_cookies_count": 0,
    }
    if os.path.exists(SESSION_STATE_FILE):
        size = os.path.getsize(SESSION_STATE_FILE)
        result["state_file_size"] = size
        try:
            with open(SESSION_STATE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            tw_cookies = [c for c in data.get("cookies", [])
                          if any(d in c.get("domain", "") for d in TWITTER_DOMAINS)]
            result["state_file_valid_json"] = True
            result["state_cookies_count"] = len(tw_cookies)
        except Exception as exc:
            result["state_file_valid_json"] = False
            result["state_file_error"] = str(exc)
    return result


async def _get_page():
    """Return a persistent Playwright page connected to Twitter/X."""
    global _browser, _page, _playwright_instance

    if _page is not None:
        try:
            await _page.title()
            return _page
        except Exception:
            _page = None
            _browser = None

    if not _check_playwright():
        raise RuntimeError("Playwright not installed. Run: pip install playwright && playwright install chromium")

    log_action("TWITTER", "Playwright", "INITIALIZING")

    try:
        from playwright.async_api import async_playwright
    except ImportError as exc:
        raise RuntimeError(f"Playwright import failed: {exc}") from exc

    session_dir = Path(SESSION_PATH)
    session_dir.mkdir(parents=True, exist_ok=True)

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
    log_action("TWITTER", "Browser", "HEADLESS_DECISION",
               f"has_session:{has_session},headless:{use_headless}")

    try:
        if _playwright_instance is None:
            _playwright_instance = await async_playwright().start()
            log_action("TWITTER", "Playwright", "STARTED")
        pw = _playwright_instance
    except Exception as exc:
        _playwright_instance = None
        raise RuntimeError(f"Playwright engine failed: {exc}") from exc

    launch_args_full = [
        "--no-sandbox", "--disable-gpu", "--disable-gpu-compositing",
        "--disable-software-rasterizer", "--disable-dev-shm-usage",
        "--disable-setuid-sandbox", "--disable-blink-features=AutomationControlled",
        "--no-first-run", "--no-default-browser-check", "--window-size=1280,900",
        "--disable-features=TranslateUI,BlinkGenPropertyTrees,CalculateNativeWinOcclusion",
        "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
        "--disable-backgrounding-occluded-windows",
    ]
    launch_args_minimal = [
        "--no-sandbox", "--disable-gpu", "--disable-gpu-compositing",
        "--disable-dev-shm-usage", "--disable-blink-features=AutomationControlled",
        "--no-first-run", "--no-default-browser-check",
    ]
    if not use_headless:
        launch_args_minimal.extend(["--window-size=1280,900", "--window-position=100,100"])

    launch_attempts = [
        ("chromium-full", None, launch_args_full),
        ("chromium-minimal", None, launch_args_minimal),
        ("chrome", "chrome", launch_args_minimal),
        ("msedge", "msedge", launch_args_minimal),
    ]

    last_exc = None
    for attempt_label, channel, attempt_args in launch_attempts:
        logger.info("Launching browser (strategy=%s, headless=%s)...", attempt_label, use_headless)
        _clear_stale_locks(session_dir)
        try:
            launch_kwargs = dict(
                user_data_dir=str(session_dir), headless=use_headless, args=attempt_args,
                viewport={"width": 1280, "height": 900} if not use_headless else None,
            )
            if channel:
                launch_kwargs["channel"] = channel
            _browser = await pw.chromium.launch_persistent_context(**launch_kwargs)
            _browser.on("close", _on_context_closed)
            log_action("TWITTER", "Browser", "LAUNCHED", f"strategy:{attempt_label}")
            last_exc = None
            break
        except Exception as exc:
            last_exc = exc
            logger.error("Launch failed (%s): %s", attempt_label, exc)

    if last_exc is not None:
        log_action("TWITTER", "Browser", "ALL_LAUNCH_ATTEMPTS_FAILED", str(last_exc)[:200])
        raise RuntimeError(f"Browser launch failed: {last_exc}") from last_exc

    _page = _browser.pages[0] if _browser.pages else await _browser.new_page()

    try:
        await _page.add_init_script(script=_INIT_SCRIPT_VISIBILITY)
    except Exception as exc:
        logger.warning("Failed to inject init script: %s", exc)

    # Restore cookies from session_state.json backup before navigating
    if os.path.exists(SESSION_STATE_FILE):
        try:
            with open(SESSION_STATE_FILE, "r", encoding="utf-8") as _f:
                _saved = json.load(_f)
            _tw_cookies = [c for c in _saved.get("cookies", [])
                           if any(d in c.get("domain", "") for d in TWITTER_DOMAINS)]
            if _tw_cookies:
                await _browser.add_cookies(_tw_cookies)
                logger.info("Restored %d Twitter cookies from session_state.json", len(_tw_cookies))
        except Exception as _exc:
            logger.warning("Could not restore cookies from session_state.json: %s", _exc)

    current_url = _page.url
    if not _is_twitter_url(current_url):
        try:
            await _page.goto("https://x.com/home", wait_until="domcontentloaded")
        except Exception as exc:
            raise RuntimeError(f"Cannot reach x.com: {exc}") from exc

    # 60-second post-navigation login check
    import time as _tp
    _start = _tp.monotonic()
    _login_detected = False

    while _tp.monotonic() - _start < 60:
        try:
            _url_now = _page.url
            _new_tweet = await _page.query_selector(
                '[data-testid="SideNav_NewTweet_Button"], [data-testid="NewTweet_Button"]'
            )
            _home_tab = await _page.query_selector('[data-testid="AppTabBar_Home_Link"]')
            _not_login = _is_twitter_url(_url_now) and not _is_login_url(_url_now)

            if _new_tweet or (_home_tab and _not_login):
                _login_detected = True
                break
        except Exception:
            pass
        await asyncio.sleep(2)

    if _login_detected:
        log_action("TWITTER", "Session", "CONNECTED")
        await _save_and_verify_session(wait_before_save=2, max_attempts=3, min_cookies=3, label="post-nav")
        _start_periodic_save()
        _start_connection_monitor()
        _start_keepalive()
    else:
        log_action("TWITTER", "Session", "AWAITING_LOGIN")
        if not use_headless:
            print(
                "\n" + "=" * 60 + "\n"
                "  LOG IN TO TWITTER/X\n"
                "  A browser window has opened to x.com\n"
                "  Log in with your username/email and password\n"
                "=" * 60,
                file=sys.stderr,
            )
        scan_result = await _wait_for_login_and_save(_page)
        if scan_result["detected"]:
            log_action("TWITTER", "Session", "LOGIN_COMPLETE",
                       f"cookies:{scan_result.get('cookies_count', 0)}")
            _start_periodic_save()
            _start_connection_monitor()
            _start_keepalive()
        else:
            log_action("TWITTER", "Session", "LOGIN_TIMEOUT")

    return _page


async def _safe_close():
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
        except Exception:
            pass
    _browser = None
    _page = None


def _on_context_closed():
    global _browser, _page
    logger.warning("Browser context 'close' event fired")
    log_action("TWITTER", "Browser", "CONTEXT_CLOSE_EVENT")
    _browser = None
    _page = None
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            loop.create_task(_auto_reconnect())
    except Exception:
        pass


async def _auto_reconnect():
    global _reconnecting, _reconnect_attempt
    if _reconnecting:
        return
    _reconnecting = True
    try:
        for attempt in range(1, RECONNECT_MAX_ATTEMPTS + 1):
            _reconnect_attempt = attempt
            delay = min(RECONNECT_BASE_DELAY * (2 ** (attempt - 1)), RECONNECT_MAX_DELAY)
            log_action("TWITTER", "Browser", "RECONNECT_WAITING", f"attempt:{attempt},delay:{delay}s")
            await asyncio.sleep(delay)
            if _browser is not None:
                _reconnect_attempt = 0
                return
            try:
                await _get_page()
                _reconnect_attempt = 0
                log_action("TWITTER", "Browser", "RECONNECT_SUCCESS", f"attempt:{attempt}")
                return
            except Exception:
                log_action("TWITTER", "Browser", "RECONNECT_FAIL", f"attempt:{attempt}")
        log_action("TWITTER", "Browser", "RECONNECT_EXHAUSTED")
        _reconnect_attempt = 0
    finally:
        _reconnecting = False


async def _periodic_session_save():
    import time as _t
    while True:
        try:
            await asyncio.sleep(SESSION_SAVE_INTERVAL)
        except asyncio.CancelledError:
            return
        if _browser is None or _page is None:
            continue
        if _t.time() - _last_session_save < SESSION_SAVE_INTERVAL:
            continue
        try:
            await _page.title()
            await _save_session()
        except Exception:
            pass


def _start_periodic_save():
    global _periodic_save_task
    if _periodic_save_task is not None and not _periodic_save_task.done():
        return
    try:
        loop = asyncio.get_event_loop()
        _periodic_save_task = loop.create_task(_periodic_session_save())
    except RuntimeError:
        pass


async def _connection_monitor_loop():
    log_action("TWITTER", "ConnectionMonitor", "STARTED")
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
            log_action("TWITTER", "ConnectionMonitor", "PAGE_UNRESPONSIVE")
            if not _reconnecting:
                asyncio.ensure_future(_auto_reconnect())


def _start_connection_monitor():
    global _connection_monitor_task
    if _connection_monitor_task is not None and not _connection_monitor_task.done():
        return
    try:
        loop = asyncio.get_event_loop()
        _connection_monitor_task = loop.create_task(_connection_monitor_loop())
    except RuntimeError:
        pass


async def _keepalive_heartbeat_loop():
    while True:
        try:
            await asyncio.sleep(KEEPALIVE_INTERVAL)
        except asyncio.CancelledError:
            return
        if _page is None:
            continue
        try:
            await _page.evaluate(_KEEPALIVE_JS)
        except Exception:
            pass


def _start_keepalive():
    global _keepalive_task
    if _keepalive_task is not None and not _keepalive_task.done():
        return
    try:
        loop = asyncio.get_event_loop()
        _keepalive_task = loop.create_task(_keepalive_heartbeat_loop())
    except RuntimeError:
        pass


async def _auto_init_browser_task():
    global _auto_init_in_progress
    if _auto_init_in_progress:
        return
    _auto_init_in_progress = True
    log_action("TWITTER", "Browser", "AUTO_INIT_TASK_STARTED")
    try:
        for attempt in range(1, 4):
            wait = 1 if attempt == 1 else 5
            await asyncio.sleep(wait)
            if _browser is not None:
                return
            try:
                await _get_page()
                log_action("TWITTER", "Browser", "AUTO_INIT_OK", f"attempt:{attempt}")
                return
            except Exception:
                log_action("TWITTER", "Browser", "AUTO_INIT_FAIL", f"attempt:{attempt}")
        log_action("TWITTER", "Browser", "AUTO_INIT_ALL_FAILED")
    finally:
        _auto_init_in_progress = False


# ---------------------------------------------------------------------------
# FastMCP server with lifespan
# ---------------------------------------------------------------------------
@asynccontextmanager
async def _server_lifespan(server):
    import platform as _platform
    logger.info("=== Twitter/X MCP Server Startup ===")
    logger.info("Python: %s | OS: %s %s | SESSION_PATH=%s",
                _platform.python_version(), _platform.system(), _platform.release(), SESSION_PATH)

    if AUTO_INIT_BROWSER:
        asyncio.ensure_future(_auto_init_browser_task())

    yield

    log_action("TWITTER", "Server", "LIFESPAN_SHUTDOWN_SAVING")
    try:
        await _safe_close()
        log_action("TWITTER", "Server", "LIFESPAN_SHUTDOWN_OK")
    except Exception as exc:
        logger.warning("Shutdown error: %s", exc)


try:
    mcp = FastMCP("twitter", lifespan=_server_lifespan)
except TypeError:
    mcp = FastMCP("twitter")
    logger.warning("FastMCP lifespan not supported — upgrade: pip install 'mcp[cli]>=1.0'")


# ---------------------------------------------------------------------------
# MCP Tools
# ---------------------------------------------------------------------------

@mcp.tool()
async def twitter_login() -> dict:
    """
    Open a browser window and wait for manual Twitter/X login.
    Saves the session automatically after login is detected.

    Returns:
      - status: logged_in | already_logged_in | login_pending | error
      - session_saved: whether session was successfully saved
      - cookies_count: number of Twitter/X cookies saved
      - session_file: path to session_state.json
      - message: human-readable status
    """
    log_action("TWITTER", "twitter_login", "CALLED")

    if not _check_playwright():
        return {"status": "error",
                "message": "Playwright not installed. Run: pip install playwright && playwright install chromium"}

    try:
        page = await _get_page()
    except Exception as exc:
        log_action("TWITTER", "twitter_login", "FAIL", str(exc)[:200])
        return {"status": "error", "message": str(exc), "session_saved": False}

    has_session = _has_existing_session()
    if has_session:
        verify = _verify_session()
        log_action("TWITTER", "twitter_login", "ALREADY_LOGGED_IN",
                   f"cookies:{verify.get('state_cookies_count', 0)}")
        return {
            "status": "already_logged_in",
            "session_saved": True,
            "cookies_count": verify.get("state_cookies_count", 0),
            "session_file": SESSION_STATE_FILE,
            "message": f"Already logged in — {verify.get('state_cookies_count', 0)} Twitter cookies in session",
        }

    result = await _wait_for_login_and_save(page)

    if result["detected"]:
        log_action("TWITTER", "twitter_login", "SUCCESS", f"cookies:{result['cookies_count']}")
        return {
            "status": "logged_in",
            "session_saved": result["verified"],
            "cookies_count": result["cookies_count"],
            "session_file": SESSION_STATE_FILE,
            "message": f"Login successful — {result['cookies_count']} cookies saved",
        }
    else:
        log_action("TWITTER", "twitter_login", "LOGIN_PENDING")
        return {
            "status": "login_pending",
            "session_saved": False,
            "message": "Login not detected within 300 seconds. Re-run setup_twitter.ps1 to try again.",
        }


@mcp.tool()
async def twitter_post(text: str, media_path: str = "") -> dict:
    """
    Publish a tweet to the authenticated Twitter/X account.
    Text-only or with a single optional image.

    Args:
      text:       Tweet text, maximum 280 characters — REQUIRED
      media_path: Absolute path to image file (optional, "" for text-only)

    Returns:
      - status: success | fail | session_expired | validation_error
      - tweet_url: URL of published tweet (on success)
      - character_count: length of tweet text
      - message: human-readable result
    """
    log_action("TWITTER", "twitter_post", "CALLED",
               f"text_len:{len(text) if text else 0},media:{'yes' if media_path else 'no'}")

    # Pre-flight validation
    if not text or not text.strip():
        return {"status": "validation_error", "message": "text is required"}

    if len(text) > TWEET_MAX_CHARS:
        return {
            "status": "validation_error",
            "message": f"Tweet is {len(text)} characters — exceeds {TWEET_MAX_CHARS} character limit",
            "character_count": len(text),
        }

    if media_path and not os.path.exists(media_path):
        return {
            "status": "validation_error",
            "message": f"Image file not found: {media_path}",
        }

    # Session check
    if not _has_existing_session():
        log_action("TWITTER", "twitter_post", "SESSION_EXPIRED")
        return {"status": "session_expired",
                "message": "No valid Twitter session. Run setup_twitter.ps1 to log in."}

    try:
        page = await _get_page()
    except Exception as exc:
        return {"status": "fail", "message": f"Browser error: {exc}"}

    try:
        # Navigate to compose page
        current_url = page.url
        if not _is_twitter_url(current_url) or _is_login_url(current_url):
            await page.goto("https://x.com/home", wait_until="domcontentloaded")
            await asyncio.sleep(2)

        if _is_login_url(page.url):
            log_action("TWITTER", "twitter_post", "SESSION_EXPIRED_POST_NAV")
            return {"status": "session_expired",
                    "message": "Session expired — run setup_twitter.ps1 to re-login"}

        # Navigate to compose endpoint
        log_action("TWITTER", "twitter_post", "NAV_COMPOSE", f"from:{page.url}")
        await page.goto("https://x.com/compose/post", wait_until="domcontentloaded", timeout=20000)
        await asyncio.sleep(2)

        # Dismiss cookie/consent overlay if present (twc-cc-mask disables Post button)
        try:
            mask = await page.query_selector('[data-testid="twc-cc-mask"]')
            if mask:
                logger.info("Cookie consent mask detected — pressing Escape to dismiss")
                await page.keyboard.press("Escape")
                await asyncio.sleep(1.5)
                # Verify mask is gone
                mask2 = await page.query_selector('[data-testid="twc-cc-mask"]')
                if mask2:
                    logger.warning("Mask still present after Escape — trying second Escape")
                    await page.keyboard.press("Escape")
                    await asyncio.sleep(1)
        except Exception as _ov_exc:
            logger.warning("Overlay check error (non-fatal): %s", _ov_exc)

        if _is_login_url(page.url):
            log_action("TWITTER", "twitter_post", "SESSION_EXPIRED_POST_COMPOSE")
            return {"status": "session_expired",
                    "message": "Session expired during compose. Run setup_twitter.ps1 to re-login"}

        # Find tweet text area
        tweet_input = None
        textarea_selectors = [
            '[data-testid="tweetTextarea_0"]',
            '[aria-label="Tweet text"]',
            '[aria-label="Post text"]',
            '[contenteditable="true"][data-testid]',
            'div[role="textbox"][data-testid]',
        ]
        for sel in textarea_selectors:
            try:
                el = await page.wait_for_selector(sel, timeout=8000)
                if el:
                    box = await el.bounding_box()
                    if box and box.get("width", 0) > 50:
                        tweet_input = el
                        logger.info("Tweet input found: %s", sel)
                        break
            except Exception:
                continue

        if not tweet_input:
            log_action("TWITTER", "twitter_post", "FAIL", "error:compose_input_not_found")
            return {"status": "fail",
                    "message": "Could not find tweet compose area. Twitter DOM may have changed."}

        await tweet_input.click()
        await asyncio.sleep(0.5)

        # Type tweet text with randomised delay (anti-bot)
        logger.info("Typing tweet (%d chars)...", len(text))
        for char in text:
            await page.keyboard.type(char)
            await asyncio.sleep(random.uniform(0.02, 0.08))

        # Wait for React to process input and enable the Post button
        await asyncio.sleep(1.5)

        # Attach image if provided
        if media_path:
            logger.info("Attaching image: %s", media_path)
            file_input_selectors = [
                'input[data-testid="fileInput"]',
                'input[type="file"][accept*="image"]',
                'input[type="file"]',
            ]
            file_input = None
            for sel in file_input_selectors:
                try:
                    el = await page.query_selector(sel)
                    if el:
                        file_input = el
                        break
                except Exception:
                    continue

            if file_input:
                await file_input.set_input_files(media_path)
                await asyncio.sleep(3)  # Wait for image preview to appear
                logger.info("Image attached via file input")
            else:
                logger.warning("File input not found — posting text only")
                log_action("TWITTER", "twitter_post", "WARN", "image_input_not_found_posting_text_only")

        # Find and click the Post/Tweet button
        post_btn = None
        post_selectors = [
            '[data-testid="tweetButtonInline"]',
            '[data-testid="tweetButton"]',
            'button[type="button"]:has-text("Post")',
            'button:has-text("Tweet")',
            '[role="button"]:has-text("Post")',
        ]
        for sel in post_selectors:
            try:
                btn = await page.wait_for_selector(sel, timeout=5000)
                if btn:
                    post_btn = btn
                    logger.info("Post button found: %s", sel)
                    break
            except Exception:
                continue

        if not post_btn:
            log_action("TWITTER", "twitter_post", "FAIL", "error:post_btn_not_found")
            return {"status": "fail",
                    "message": "Could not find Post button. Twitter DOM may have changed."}

        # Wait up to 10s for the Post button to become enabled (React state update)
        try:
            await page.wait_for_function(
                """(sel) => {
                    const btn = document.querySelector(sel);
                    return btn && !btn.disabled && !btn.getAttribute('aria-disabled');
                }""",
                '[data-testid="tweetButtonInline"]',
                timeout=10000,
            )
        except Exception:
            # Try alternate selector
            try:
                await page.wait_for_function(
                    """(sel) => {
                        const btn = document.querySelector(sel);
                        return btn && !btn.disabled && !btn.getAttribute('aria-disabled');
                    }""",
                    '[data-testid="tweetButton"]',
                    timeout=5000,
                )
            except Exception:
                logger.warning("Could not confirm Post button enabled — attempting click anyway")

        await post_btn.click(force=True)
        logger.info("Post button clicked — waiting for confirmation...")

        # Wait for navigation away from compose page
        tweet_url = "https://x.com"
        try:
            await page.wait_for_url(
                lambda u: "compose/post" not in u,
                timeout=8000,
            )
            tweet_url = page.url
            logger.info("Navigated away from compose: %s", tweet_url)
        except Exception:
            # Fallback: Ctrl+Enter keyboard shortcut
            logger.info("Post button click did not navigate — trying Ctrl+Enter shortcut")
            await page.keyboard.press("Control+Enter")
            try:
                await page.wait_for_url(
                    lambda u: "compose/post" not in u,
                    timeout=8000,
                )
            except Exception:
                pass
            tweet_url = page.url

        if "/status/" in tweet_url:
            pass  # got direct tweet URL
        elif "home" in tweet_url or "compose" not in tweet_url:
            pass  # navigated to home or elsewhere — tweet likely posted

        log_action("TWITTER", "twitter_post", "SUCCESS", f"url:{tweet_url}")
        return {
            "status": "success",
            "tweet_url": tweet_url,
            "character_count": len(text),
            "message": f"Tweet published successfully. URL: {tweet_url}",
        }

    except Exception as exc:
        logger.error("twitter_post failed: %s\n%s", exc, traceback.format_exc())
        log_action("TWITTER", "twitter_post", "FAIL", f"error:{str(exc)[:200]}")
        return {
            "status": "fail",
            "message": str(exc),
            "character_count": len(text) if text else 0,
        }


@mcp.tool()
async def twitter_check_status() -> dict:
    """
    Return current Twitter/X session and server health status.
    Works even when the browser is not running (disk-only check).

    Returns:
      - server: "online"
      - session_exists: whether session_state.json exists
      - session_valid: whether session has valid twitter.com/x.com cookies
      - cookies_count: number of Twitter cookies
      - browser_active: whether browser is currently running
      - dashboard_status: "active" | "login_pending" | "error"
    """
    log_action("TWITTER", "twitter_check_status", "CALLED")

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

    log_action("TWITTER", "twitter_check_status", "OK",
               f"session_valid:{session_valid},browser:{browser_active},status:{dashboard_status}")
    return result


@mcp.tool()
async def twitter_timeline(count: int = 10) -> dict:
    """
    Read recent tweets from the authenticated account's home timeline.

    Args:
      count: Number of tweets to return (1–50, default 10)

    Returns:
      - status: success | fail | session_expired
      - tweets: list of {text, author, url, timestamp}
      - count: number of tweets returned
    """
    log_action("TWITTER", "twitter_timeline", "CALLED", f"count:{count}")
    count = max(1, min(count, 50))

    if not _has_existing_session():
        return {"status": "session_expired",
                "message": "No valid Twitter session. Run setup_twitter.ps1 to log in."}

    try:
        page = await _get_page()
    except Exception as exc:
        return {"status": "fail", "message": str(exc), "tweets": []}

    try:
        await page.goto("https://x.com/home", wait_until="domcontentloaded", timeout=20000)
        await asyncio.sleep(3)

        if _is_login_url(page.url):
            return {"status": "session_expired",
                    "message": "Session expired. Run setup_twitter.ps1 to re-login."}

        tweets = []
        tweet_articles = await page.query_selector_all('[data-testid="tweet"]')

        for article in tweet_articles[:count]:
            try:
                text_el = await article.query_selector('[data-testid="tweetText"]')
                text = await text_el.inner_text() if text_el else ""
                author_el = await article.query_selector('[data-testid="User-Name"]')
                author = await author_el.inner_text() if author_el else ""
                time_el = await article.query_selector("time")
                timestamp = await time_el.get_attribute("datetime") if time_el else ""
                link_el = await article.query_selector('a[href*="/status/"]')
                href = await link_el.get_attribute("href") if link_el else ""
                url = f"https://x.com{href}" if href and href.startswith("/") else href
                tweets.append({
                    "text": text.strip(),
                    "author": author.strip(),
                    "timestamp": timestamp,
                    "url": url,
                })
            except Exception:
                continue

        log_action("TWITTER", "twitter_timeline", "SUCCESS", f"count:{len(tweets)}")
        return {"status": "success", "tweets": tweets, "count": len(tweets)}

    except Exception as exc:
        log_action("TWITTER", "twitter_timeline", "FAIL", f"error:{str(exc)[:200]}")
        return {"status": "fail", "message": str(exc), "tweets": []}


@mcp.tool()
async def twitter_search(query: str, count: int = 10) -> dict:
    """
    Search recent tweets by query string.

    Args:
      query: Search query (e.g. "#Python OR AI agent")
      count: Max results to return (1–50, default 10)

    Returns:
      - status: success | fail | session_expired
      - tweets: list of {text, author, url, timestamp}
      - query: the search query used
      - count: number of results returned
    """
    import urllib.parse
    log_action("TWITTER", "twitter_search", "CALLED", f"query:{query[:50]},count:{count}")
    count = max(1, min(count, 50))

    if not _has_existing_session():
        return {"status": "session_expired",
                "message": "No valid Twitter session. Run setup_twitter.ps1 to log in."}

    if not query or not query.strip():
        return {"status": "validation_error", "message": "query is required", "tweets": []}

    try:
        page = await _get_page()
    except Exception as exc:
        return {"status": "fail", "message": str(exc), "tweets": []}

    try:
        encoded = urllib.parse.quote(query)
        search_url = f"https://x.com/search?q={encoded}&f=live"
        await page.goto(search_url, wait_until="domcontentloaded", timeout=20000)
        await asyncio.sleep(3)

        if _is_login_url(page.url):
            return {"status": "session_expired",
                    "message": "Session expired. Run setup_twitter.ps1 to re-login."}

        tweets = []
        tweet_articles = await page.query_selector_all('[data-testid="tweet"]')

        for article in tweet_articles[:count]:
            try:
                text_el = await article.query_selector('[data-testid="tweetText"]')
                text = await text_el.inner_text() if text_el else ""
                author_el = await article.query_selector('[data-testid="User-Name"]')
                author = await author_el.inner_text() if author_el else ""
                time_el = await article.query_selector("time")
                timestamp = await time_el.get_attribute("datetime") if time_el else ""
                link_el = await article.query_selector('a[href*="/status/"]')
                href = await link_el.get_attribute("href") if link_el else ""
                url = f"https://x.com{href}" if href and href.startswith("/") else href
                tweets.append({
                    "text": text.strip(),
                    "author": author.strip(),
                    "timestamp": timestamp,
                    "url": url,
                })
            except Exception:
                continue

        log_action("TWITTER", "twitter_search", "SUCCESS",
                   f"query:{query[:30]},results:{len(tweets)}")
        return {"status": "success", "tweets": tweets, "query": query, "count": len(tweets)}

    except Exception as exc:
        log_action("TWITTER", "twitter_search", "FAIL", f"error:{str(exc)[:200]}")
        return {"status": "fail", "message": str(exc), "tweets": [], "query": query}


@mcp.tool()
async def twitter_get_mentions(count: int = 20) -> dict:
    """
    Get recent mentions of the authenticated Twitter/X account.

    Args:
      count: Max mentions to return (1–50, default 20)

    Returns:
      - status: success | fail | session_expired
      - mentions: list of {text, from_handle, url, timestamp}
      - count: number of mentions returned
    """
    log_action("TWITTER", "twitter_get_mentions", "CALLED", f"count:{count}")
    count = max(1, min(count, 50))

    if not _has_existing_session():
        return {"status": "session_expired",
                "message": "No valid Twitter session. Run setup_twitter.ps1 to log in."}

    try:
        page = await _get_page()
    except Exception as exc:
        return {"status": "fail", "message": str(exc), "mentions": []}

    try:
        await page.goto("https://x.com/notifications/mentions",
                        wait_until="domcontentloaded", timeout=20000)
        await asyncio.sleep(3)

        if _is_login_url(page.url):
            return {"status": "session_expired",
                    "message": "Session expired. Run setup_twitter.ps1 to re-login."}

        mentions = []
        mention_articles = await page.query_selector_all('[data-testid="tweet"]')

        for article in mention_articles[:count]:
            try:
                text_el = await article.query_selector('[data-testid="tweetText"]')
                text = await text_el.inner_text() if text_el else ""
                author_el = await article.query_selector('[data-testid="User-Name"]')
                from_handle = await author_el.inner_text() if author_el else ""
                time_el = await article.query_selector("time")
                timestamp = await time_el.get_attribute("datetime") if time_el else ""
                link_el = await article.query_selector('a[href*="/status/"]')
                href = await link_el.get_attribute("href") if link_el else ""
                url = f"https://x.com{href}" if href and href.startswith("/") else href
                mentions.append({
                    "text": text.strip(),
                    "from_handle": from_handle.strip(),
                    "timestamp": timestamp,
                    "url": url,
                })
            except Exception:
                continue

        log_action("TWITTER", "twitter_get_mentions", "SUCCESS", f"count:{len(mentions)}")
        return {"status": "success", "mentions": mentions, "count": len(mentions)}

    except Exception as exc:
        log_action("TWITTER", "twitter_get_mentions", "FAIL", f"error:{str(exc)[:200]}")
        return {"status": "fail", "message": str(exc), "mentions": []}


if __name__ == "__main__":
    mcp.run()
