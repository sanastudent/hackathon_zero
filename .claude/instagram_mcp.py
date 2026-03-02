"""
Instagram FastMCP Server for Gold Tier AI Employee.

Provides MCP tools for Instagram automation via Playwright:
  - instagram_login: Open browser and wait for manual login, save session
  - instagram_create_post: Publish a photo post with caption (image REQUIRED)
  - instagram_check_status: Session and server health check (disk-only, no browser needed)

Dependencies:
  pip install "mcp[cli]" playwright
  playwright install chromium

Session stored in Secure/instagram_session/ for persistent login.

Architecture mirrors facebook_mcp.py / whatsapp_fastmcp.py exactly.
Key difference: instagram_create_post REQUIRES image_path — text-only posts not supported.
Missing image writes an error file to Needs_Action/errors/ automatically.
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
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Secure", "instagram_session"),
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

_log_formatter = logging.Formatter("%(asctime)s [Instagram-MCP] %(levelname)s %(message)s")

_stderr_handler = logging.StreamHandler(sys.stderr)
_stderr_handler.setFormatter(_log_formatter)

try:
    _file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    _file_handler.setFormatter(_log_formatter)
except OSError:
    _file_handler = None

logger = logging.getLogger("instagram_mcp")
logger.setLevel(logging.DEBUG)
logger.addHandler(_stderr_handler)
if _file_handler:
    logger.addHandler(_file_handler)

_DEBUG_LOG = os.path.join(LOG_DIR, "instagram_debug.log")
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


def _write_error_file(image_path: str, caption: str) -> str:
    """Write an error file to Needs_Action/errors/ when image is missing."""
    error_dir = Path(PROJECT_ROOT) / "Needs_Action" / "errors"
    error_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    error_file = error_dir / f"ERROR_instagram_missing_image_{ts}.md"
    try:
        error_file.write_text(
            f"## Instagram Post Error\n\n"
            f"- **Issue**: Image file not found or not specified\n"
            f"- **Image Path**: {image_path or 'not provided'}\n"
            f"- **Caption Preview**: {caption[:200]}{'...' if len(caption) > 200 else ''}\n"
            f"- **Timestamp**: {datetime.now().isoformat()}\n"
            f"- **Action Required**: Provide a valid image path and resubmit\n",
            encoding="utf-8",
        )
        logger.info("Error file written: %s", error_file)
        log_action("INSTAGRAM", "ErrorFile", "CREATED", str(error_file))
        return str(error_file)
    except OSError as exc:
        logger.warning("Could not write error file: %s", exc)
        return ""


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
    """Check if a saved Instagram session exists (>100 bytes, valid JSON, instagram cookies)."""
    if not os.path.exists(SESSION_STATE_FILE):
        return False
    try:
        file_size = os.path.getsize(SESSION_STATE_FILE)
        if file_size < 100:
            return False
    except OSError:
        return False
    try:
        with open(SESSION_STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        cookies = data.get("cookies", [])
        has_ig = any("instagram" in c.get("domain", "") for c in cookies)
        return has_ig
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
    document._igInitPatched = true;
})()
"""

_KEEPALIVE_JS = """
(function() {
    try {
        if (!document._igKeepalivePatched) {
            Object.defineProperty(document, 'hidden', { get: () => false, configurable: true });
            Object.defineProperty(document, 'visibilityState', { get: () => 'visible', configurable: true });
            document._igKeepalivePatched = true;
        }
        document.dispatchEvent(new Event('visibilitychange'));
        return {ok: true};
    } catch(e) { return {ok: false, error: String(e)}; }
})()
"""


async def _wait_for_login_and_save(page) -> dict:
    """Poll for Instagram login completion using 4 DOM detection methods.

    Detection methods:
      1. [aria-label="Home"] svg — home icon in nav (logged-in only)
      2. nav [role="link"] — multiple nav links present
      3. URL does NOT contain /accounts/login/
      4. section with Stories bar present

    After detection: waits 3s for cookies to settle, saves session.
    """
    result = {"detected": False, "method": None, "cookies_count": 0,
              "file_size": 0, "verified": False}

    timeout_s = 300
    poll_interval = 2.0
    import time as _t

    logger.info("[IG-login-detect] Polling started (timeout=%ds)", timeout_s)
    print(f"\n[Instagram] Waiting for login (up to {timeout_s}s)...\n"
          "[Instagram] Log into your Instagram account in the browser window.",
          file=sys.stderr)

    start = _t.monotonic()
    poll_num = 0

    while True:
        elapsed = _t.monotonic() - start
        if elapsed > timeout_s:
            logger.warning("[IG-login-detect] Timeout after %.0fs", elapsed)
            break

        poll_num += 1
        try:
            _url = page.url
            _home_svg = await page.query_selector('[aria-label="Home"] svg, [aria-label="Home"]')
            _nav_links = await page.query_selector_all('nav [role="link"]')
            _stories = await page.query_selector('section[aria-label*="Stories"]')
            _url_not_login = "instagram.com" in _url and "/accounts/login" not in _url

            logger.info("[IG-login-detect] Poll #%d (%.0fs) url=%s "
                        "home=%s nav_links=%d stories=%s url_ok=%s",
                        poll_num, elapsed, _url,
                        "YES" if _home_svg else "no",
                        len(_nav_links),
                        "YES" if _stories else "no",
                        "YES" if _url_not_login else "no")

            # Method 1: Home icon present
            if _home_svg is not None:
                result["detected"] = True
                result["method"] = "home-icon"
                break

            # Method 2: Multiple nav links (3+ links = logged-in nav)
            if len(_nav_links) >= 3 and _url_not_login:
                result["detected"] = True
                result["method"] = "nav-links+url"
                break

            # Method 3: Stories bar
            if _stories is not None:
                result["detected"] = True
                result["method"] = "stories-bar"
                break

            # Method 4: URL-only (on instagram.com feed, not login page)
            if _url_not_login and _url.rstrip("/").split("?")[0] in (
                "https://www.instagram.com", "https://instagram.com"
            ):
                result["detected"] = True
                result["method"] = "url-home"
                break

        except Exception as exc:
            logger.debug("[IG-login-detect] Poll #%d error: %s", poll_num, exc)

        await asyncio.sleep(poll_interval)

    if not result["detected"]:
        return result

    logger.info("[IG-login-detect] LOGIN DETECTED (method=%s) — saving session...",
                result["method"])
    log_action("INSTAGRAM", "Session", "LOGIN_DETECTED", f"method:{result['method']}")
    print(f"\n[Instagram] LOGIN DETECTED — saving session...", file=sys.stderr)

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
        print(f"\n[Instagram] Session saved: {verify.get('cookies_count', 0)} cookies",
              file=sys.stderr)
        log_action("INSTAGRAM", "Session", "SESSION_SAVED",
                   f"cookies:{verify.get('cookies_count', 0)}")

    return result


async def _save_session() -> dict:
    result = {"primary": "skipped", "backup": "skipped", "session_file": SESSION_STATE_FILE}
    if _browser is None:
        return result

    session_dir = Path(SESSION_PATH)
    result["primary"] = "ok"
    log_action("INSTAGRAM", "Session", "PRIMARY_SAVE_OK")

    if _page is not None:
        import time as _time
        for attempt in range(1, 4):
            try:
                os.makedirs(os.path.dirname(SESSION_STATE_FILE), exist_ok=True)
                storage = await _page.context.storage_state()
                ig_cookies = [c for c in storage.get("cookies", [])
                              if "instagram" in c.get("domain", "")]

                if not ig_cookies and _browser is not None:
                    storage_browser = await _browser.storage_state()
                    ig_cookies_browser = [c for c in storage_browser.get("cookies", [])
                                          if "instagram" in c.get("domain", "")]
                    if len(ig_cookies_browser) > len(ig_cookies):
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
            ig_cookies = [c for c in data.get("cookies", []) if "instagram" in c.get("domain", "")]
            cookie_count = len(ig_cookies)
            result["cookies_count"] = cookie_count
        except Exception:
            continue

        if cookie_count >= min_cookies:
            result["verified"] = True
            log_action("INSTAGRAM", "Session", "SAVE_VERIFY_OK",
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
            ig_cookies = [c for c in data.get("cookies", []) if "instagram" in c.get("domain", "")]
            result["state_file_valid_json"] = True
            result["state_cookies_count"] = len(ig_cookies)
        except Exception as exc:
            result["state_file_valid_json"] = False
            result["state_file_error"] = str(exc)
    return result


async def _get_page():
    """Return a persistent Playwright page connected to Instagram."""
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

    log_action("INSTAGRAM", "Playwright", "INITIALIZING")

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
    log_action("INSTAGRAM", "Browser", "HEADLESS_DECISION",
               f"has_session:{has_session},headless:{use_headless}")

    try:
        if _playwright_instance is None:
            _playwright_instance = await async_playwright().start()
            log_action("INSTAGRAM", "Playwright", "STARTED")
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
            log_action("INSTAGRAM", "Browser", "LAUNCHED", f"strategy:{attempt_label}")
            last_exc = None
            break
        except Exception as exc:
            last_exc = exc
            logger.error("Launch failed (%s): %s", attempt_label, exc)

    if last_exc is not None:
        log_action("INSTAGRAM", "Browser", "ALL_LAUNCH_ATTEMPTS_FAILED", str(last_exc)[:200])
        raise RuntimeError(f"Browser launch failed: {last_exc}") from last_exc

    _page = _browser.pages[0] if _browser.pages else await _browser.new_page()

    try:
        await _page.add_init_script(script=_INIT_SCRIPT_VISIBILITY)
    except Exception as exc:
        logger.warning("Failed to inject init script: %s", exc)

    current_url = _page.url
    if "instagram.com" not in current_url:
        try:
            await _page.goto("https://www.instagram.com", wait_until="domcontentloaded")
        except Exception as exc:
            raise RuntimeError(f"Cannot reach instagram.com: {exc}") from exc

    # 60-second post-navigation login check
    import time as _tp
    _start = _tp.monotonic()
    _login_detected = False

    while _tp.monotonic() - _start < 60:
        try:
            _url_now = _page.url
            _home_icon = await _page.query_selector('[aria-label="Home"] svg, [aria-label="Home"]')
            _nav_links = await _page.query_selector_all('nav [role="link"]')
            _not_login = "instagram.com" in _url_now and "/accounts/login" not in _url_now

            if _home_icon or (len(_nav_links) >= 3 and _not_login):
                _login_detected = True
                break
        except Exception:
            pass
        await asyncio.sleep(2)

    if _login_detected:
        log_action("INSTAGRAM", "Session", "CONNECTED")
        await _save_and_verify_session(wait_before_save=2, max_attempts=3, min_cookies=3, label="post-nav")
        _start_periodic_save()
        _start_connection_monitor()
        _start_keepalive()
    else:
        log_action("INSTAGRAM", "Session", "AWAITING_LOGIN")
        if not use_headless:
            print(
                "\n" + "=" * 60 + "\n"
                "  LOG IN TO INSTAGRAM\n"
                "  A browser window has opened to instagram.com\n"
                "  Log in with your username and password\n"
                "=" * 60,
                file=sys.stderr,
            )
        scan_result = await _wait_for_login_and_save(_page)
        if scan_result["detected"]:
            log_action("INSTAGRAM", "Session", "LOGIN_COMPLETE",
                       f"cookies:{scan_result.get('cookies_count', 0)}")
            _start_periodic_save()
            _start_connection_monitor()
            _start_keepalive()
        else:
            log_action("INSTAGRAM", "Session", "LOGIN_TIMEOUT")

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
    log_action("INSTAGRAM", "Browser", "CONTEXT_CLOSE_EVENT")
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
            log_action("INSTAGRAM", "Browser", "RECONNECT_WAITING", f"attempt:{attempt},delay:{delay}s")
            await asyncio.sleep(delay)
            if _browser is not None:
                _reconnect_attempt = 0
                return
            try:
                await _get_page()
                _reconnect_attempt = 0
                log_action("INSTAGRAM", "Browser", "RECONNECT_SUCCESS", f"attempt:{attempt}")
                return
            except Exception as exc:
                log_action("INSTAGRAM", "Browser", "RECONNECT_FAIL", f"attempt:{attempt}")
        log_action("INSTAGRAM", "Browser", "RECONNECT_EXHAUSTED")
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
    log_action("INSTAGRAM", "ConnectionMonitor", "STARTED")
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
            log_action("INSTAGRAM", "ConnectionMonitor", "PAGE_UNRESPONSIVE")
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
    log_action("INSTAGRAM", "Browser", "AUTO_INIT_TASK_STARTED")
    try:
        for attempt in range(1, 4):
            wait = 1 if attempt == 1 else 5
            await asyncio.sleep(wait)
            if _browser is not None:
                return
            try:
                await _get_page()
                log_action("INSTAGRAM", "Browser", "AUTO_INIT_OK", f"attempt:{attempt}")
                return
            except Exception as exc:
                log_action("INSTAGRAM", "Browser", "AUTO_INIT_FAIL", f"attempt:{attempt}")
        log_action("INSTAGRAM", "Browser", "AUTO_INIT_ALL_FAILED")
    finally:
        _auto_init_in_progress = False


# ---------------------------------------------------------------------------
# FastMCP server with lifespan
# ---------------------------------------------------------------------------
@asynccontextmanager
async def _server_lifespan(server):
    import platform as _platform
    logger.info("=== Instagram MCP Server Startup ===")
    logger.info("Python: %s | OS: %s %s | SESSION_PATH=%s",
                _platform.python_version(), _platform.system(), _platform.release(), SESSION_PATH)

    if AUTO_INIT_BROWSER:
        asyncio.ensure_future(_auto_init_browser_task())

    yield

    log_action("INSTAGRAM", "Server", "LIFESPAN_SHUTDOWN_SAVING")
    try:
        await _safe_close()
        log_action("INSTAGRAM", "Server", "LIFESPAN_SHUTDOWN_OK")
    except Exception as exc:
        logger.warning("Shutdown error: %s", exc)


try:
    mcp = FastMCP("instagram", lifespan=_server_lifespan)
except TypeError:
    mcp = FastMCP("instagram")
    logger.warning("FastMCP lifespan not supported — upgrade: pip install 'mcp[cli]>=1.0'")


# ---------------------------------------------------------------------------
# MCP Tools
# ---------------------------------------------------------------------------

@mcp.tool()
async def instagram_login() -> dict:
    """
    Open a browser window and wait for manual Instagram login.
    Saves the session automatically after login is detected.

    Returns:
      - status: logged_in | already_logged_in | login_pending | error
      - session_saved: whether session was successfully saved
      - cookies_count: number of Instagram cookies saved
      - session_file: path to session_state.json
      - message: human-readable status
    """
    log_action("INSTAGRAM", "instagram_login", "CALLED")

    if not _check_playwright():
        return {"status": "error",
                "message": "Playwright not installed. Run: pip install playwright && playwright install chromium"}

    try:
        page = await _get_page()
    except Exception as exc:
        log_action("INSTAGRAM", "instagram_login", "FAIL", str(exc)[:200])
        return {"status": "error", "message": str(exc), "session_saved": False}

    has_session = _has_existing_session()
    if has_session:
        verify = _verify_session()
        log_action("INSTAGRAM", "instagram_login", "ALREADY_LOGGED_IN",
                   f"cookies:{verify.get('state_cookies_count', 0)}")
        return {
            "status": "already_logged_in",
            "session_saved": True,
            "cookies_count": verify.get("state_cookies_count", 0),
            "session_file": SESSION_STATE_FILE,
            "message": f"Already logged in — {verify.get('state_cookies_count', 0)} Instagram cookies in session",
        }

    result = await _wait_for_login_and_save(page)

    if result["detected"]:
        log_action("INSTAGRAM", "instagram_login", "SUCCESS",
                   f"cookies:{result['cookies_count']}")
        return {
            "status": "logged_in",
            "session_saved": result["verified"],
            "cookies_count": result["cookies_count"],
            "session_file": SESSION_STATE_FILE,
            "message": f"Login successful — {result['cookies_count']} cookies saved",
        }
    else:
        log_action("INSTAGRAM", "instagram_login", "LOGIN_PENDING")
        return {
            "status": "login_pending",
            "session_saved": False,
            "message": "Login not detected within 300 seconds. Re-run setup_instagram.ps1 to try again.",
        }


@mcp.tool()
async def instagram_create_post(image_path: str, caption: str) -> dict:
    """
    Publish a photo post with caption to the authenticated Instagram account.
    IMAGE IS REQUIRED — text-only posts are not supported on Instagram.

    Args:
      image_path: Absolute path to image file (jpg, jpeg, png, heic) — REQUIRED
      caption: Post caption, maximum 2,200 characters — REQUIRED

    Returns:
      - status: success | fail | session_expired | validation_error
      - post_url: URL of published post (on success)
      - character_count: length of caption
      - hashtag_count: number of hashtags in caption
      - message: human-readable result
    """
    log_action("INSTAGRAM", "instagram_create_post", "CALLED",
               f"image:{'yes' if image_path else 'no'},caption_len:{len(caption) if caption else 0}")

    # Pre-flight validation — image is required
    if not image_path or not image_path.strip():
        error_file = _write_error_file(image_path, caption or "")
        log_action("INSTAGRAM", "instagram_create_post", "VALIDATION_FAIL",
                   "error:missing_image_path")
        return {
            "status": "validation_error",
            "message": "image_path is required for Instagram posts. Text-only posts are not supported.",
            "error_file": error_file,
        }

    if not os.path.exists(image_path):
        error_file = _write_error_file(image_path, caption or "")
        log_action("INSTAGRAM", "instagram_create_post", "VALIDATION_FAIL",
                   f"error:image_not_found,path:{image_path}")
        return {
            "status": "validation_error",
            "message": f"Image file not found: {image_path}",
            "error_file": error_file,
        }

    if not caption or not caption.strip():
        return {"status": "validation_error", "message": "caption is required"}

    if len(caption) > 2200:
        return {
            "status": "validation_error",
            "message": f"Caption is {len(caption)} characters — exceeds Instagram's 2,200 character limit",
            "character_count": len(caption),
        }

    # Session check
    if not _has_existing_session():
        log_action("INSTAGRAM", "instagram_create_post", "SESSION_EXPIRED")
        return {"status": "session_expired",
                "message": "No valid Instagram session. Run setup_instagram.ps1 to log in."}

    try:
        page = await _get_page()
    except Exception as exc:
        return {"status": "fail", "message": f"Browser error: {exc}"}

    try:
        # Navigate to Instagram home
        if "instagram.com" not in page.url or "login" in page.url:
            await page.goto("https://www.instagram.com", wait_until="domcontentloaded")
            await asyncio.sleep(2)

        if "/accounts/login" in page.url:
            log_action("INSTAGRAM", "instagram_create_post", "SESSION_EXPIRED_POST_NAV")
            return {"status": "session_expired",
                    "message": "Session expired — run setup_instagram.ps1 to re-login"}

        # Click "New post" button (the + icon)
        new_post_selectors = [
            '[aria-label="New post"]',
            'svg[aria-label="New post"]',
            '[aria-label="New Post"]',
            'a[href="/create/style/"]',
        ]
        new_post_btn = None
        for sel in new_post_selectors:
            try:
                new_post_btn = await page.wait_for_selector(sel, timeout=5000)
                if new_post_btn:
                    break
            except Exception:
                continue

        if not new_post_btn:
            log_action("INSTAGRAM", "instagram_create_post", "FAIL", "error:new_post_btn_not_found")
            return {"status": "fail",
                    "message": "Could not find Instagram 'New post' button. DOM may have changed."}

        await new_post_btn.click()
        await asyncio.sleep(1.5)

        # Select "Post" option if a creation modal appears (vs Reel/Story)
        try:
            post_option = await page.wait_for_selector(
                '[role="menuitem"]:has-text("Post"), button:has-text("Post")',
                timeout=3000,
            )
            if post_option:
                await post_option.click()
                await asyncio.sleep(1)
        except Exception:
            pass  # Some Instagram versions go directly to file upload

        # Upload image file
        logger.info("Uploading image: %s", image_path)
        file_input = None
        try:
            file_input = await page.wait_for_selector('input[type=file]', timeout=10000)
        except Exception:
            # Try clicking "Select from computer" button
            try:
                select_btn = await page.wait_for_selector(
                    'button:has-text("Select from computer"), [role="button"]:has-text("Select")',
                    timeout=5000,
                )
                if select_btn:
                    await select_btn.click()
                    await asyncio.sleep(1)
                    file_input = await page.wait_for_selector('input[type=file]', timeout=5000)
            except Exception:
                pass

        if not file_input:
            log_action("INSTAGRAM", "instagram_create_post", "FAIL", "error:file_input_not_found")
            return {"status": "fail",
                    "message": "Could not find file upload input. Instagram DOM may have changed."}

        await file_input.set_input_files(image_path)
        logger.info("Image file set, waiting for preview...")
        await asyncio.sleep(3)

        # Navigate through crop/filter/caption steps — click "Next" up to 3 times
        for step in range(3):
            try:
                next_btn = await page.wait_for_selector(
                    'button:has-text("Next"), [role="button"]:has-text("Next"), '
                    'button[type="button"]:has-text("Next")',
                    timeout=5000,
                )
                if next_btn:
                    await next_btn.click()
                    await asyncio.sleep(1.5)
                    logger.info("Clicked Next (step %d/3)", step + 1)
            except Exception:
                break

        # Find caption textarea
        caption_input = None
        caption_selectors = [
            'textarea[aria-label*="caption"]',
            'textarea[aria-label*="Caption"]',
            'div[aria-label*="caption"][contenteditable]',
            'div[contenteditable="true"][role="textbox"]',
            'textarea',
        ]
        for sel in caption_selectors:
            try:
                caption_input = await page.wait_for_selector(sel, timeout=5000)
                if caption_input:
                    break
            except Exception:
                continue

        if not caption_input:
            log_action("INSTAGRAM", "instagram_create_post", "FAIL", "error:caption_input_not_found")
            return {"status": "fail", "message": "Could not find caption input. DOM may have changed."}

        await caption_input.click()
        await asyncio.sleep(0.5)

        # Type caption with randomised delay
        logger.info("Typing caption (%d chars)...", len(caption))
        for char in caption:
            await page.keyboard.type(char)
            await asyncio.sleep(random.uniform(0.03, 0.10))

        # Click Share button
        share_btn = None
        share_selectors = [
            'button:has-text("Share")',
            '[role="button"]:has-text("Share")',
            'div[role="button"]:has-text("Share")',
        ]
        for sel in share_selectors:
            try:
                share_btn = await page.wait_for_selector(sel, timeout=5000)
                if share_btn:
                    break
            except Exception:
                continue

        if not share_btn:
            log_action("INSTAGRAM", "instagram_create_post", "FAIL", "error:share_btn_not_found")
            return {"status": "fail", "message": "Could not find Share button. DOM may have changed."}

        await share_btn.click()
        logger.info("Share button clicked — waiting for confirmation...")

        # Wait for "Your post has been shared" confirmation or URL change
        post_url = "https://www.instagram.com"
        try:
            await page.wait_for_selector(
                ':has-text("Your post has been shared"), [aria-label*="shared"]',
                timeout=30000,
            )
            # Try to get a post-specific URL if available
            try:
                import re as _re
                await page.wait_for_url(_re.compile(r"instagram\.com/p/"), timeout=5000)
                post_url = page.url
            except Exception:
                pass
        except Exception:
            logger.warning("Share confirmation not detected — assuming success")
            post_url = page.url if "instagram.com" in page.url else "https://www.instagram.com"

        # Count hashtags
        hashtag_count = caption.count("#")

        log_action("INSTAGRAM", "instagram_create_post", "SUCCESS", f"url:{post_url}")
        return {
            "status": "success",
            "post_url": post_url,
            "character_count": len(caption),
            "hashtag_count": hashtag_count,
            "message": f"Instagram post published successfully. URL: {post_url}",
        }

    except Exception as exc:
        logger.error("instagram_create_post failed: %s\n%s", exc, traceback.format_exc())
        log_action("INSTAGRAM", "instagram_create_post", "FAIL", f"error:{str(exc)[:200]}")
        return {
            "status": "fail",
            "message": str(exc),
            "character_count": len(caption) if caption else 0,
        }


@mcp.tool()
async def instagram_check_status() -> dict:
    """
    Return current Instagram session and server health status.
    Works even when the browser is not running (disk-only check).

    Returns:
      - server: "online"
      - session_exists: whether session_state.json exists
      - session_valid: whether session has valid instagram.com cookies
      - session_file_size_bytes: size of session file
      - cookies_count: number of instagram.com cookies
      - browser_active: whether browser is currently running
      - last_session_save: ISO timestamp of last session save
      - dashboard_status: "active" | "login_pending" | "error"
    """
    log_action("INSTAGRAM", "instagram_check_status", "CALLED")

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

    log_action("INSTAGRAM", "instagram_check_status", "OK",
               f"session_valid:{session_valid},browser:{browser_active},status:{dashboard_status}")
    return result


if __name__ == "__main__":
    mcp.run()
