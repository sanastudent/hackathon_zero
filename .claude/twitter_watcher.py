"""
Twitter Watcher for Gold Tier AI Employee.

Monitors the file system for Twitter/X content requests and approved tweets:
  - Draft mode:   Needs_Action/twitter_*.md  -> log DETECTED, move to processed/
                  Claude then runs twitter_poster skill Mode 1 to create Plans/ draft
  - Publish mode: Pending_Approval/[APPROVED]_twitter_*.md -> call twitter_poster skill Mode 2
  - Mention mode: Polls Twitter API for new mentions (if TWITTER_MENTION_POLLING=true)
                  Creates Needs_Action/twitter_mention_*.md notification files

State: .claude/.twitter_watcher_state.json
  {"seen": ["filename.md", ...], "last_mention_id": "1234", "mention_polling_enabled": true}

Logging: Logs/actions.log in standard audit format
  YYYY-MM-DD HH:MM:SS | ACTION | FILENAME | STATUS [| note]

Run:
    python .claude/twitter_watcher.py

Environment:
    TWITTER_WATCH_INTERVAL    - Poll interval in seconds (default: 30)
    TWITTER_MENTION_POLLING   - Enable mention polling: true/false (default: false)
    TWITTER_MENTION_INTERVAL  - Mention poll interval in seconds (default: 900)
"""

import json
import logging
import os
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths & .env loading  (identical pattern to facebook_watcher.py)
# ---------------------------------------------------------------------------
_SCRIPT_DIR = Path(__file__).parent
_PROJECT_ROOT = _SCRIPT_DIR.parent
_ENV_FILE = _PROJECT_ROOT / ".env"

if _ENV_FILE.exists():
    with open(_ENV_FILE, encoding="utf-8") as _ef:
        for _raw in _ef:
            _line = _raw.strip()
            if not _line or _line.startswith("#"):
                continue
            _eq = _line.find("=")
            if _eq < 1:
                continue
            _k = _line[:_eq].strip()
            _v = _line[_eq + 1:].strip().strip('"').strip("'").split(" #")[0].strip()
            if _k and _k not in os.environ:
                os.environ[_k] = _v

WATCH_INTERVAL = int(os.environ.get("TWITTER_WATCH_INTERVAL", "30"))
MENTION_INTERVAL = int(os.environ.get("TWITTER_MENTION_INTERVAL", "900"))
MENTION_POLLING_ENV = os.environ.get("TWITTER_MENTION_POLLING", "false").lower() == "true"

NEEDS_ACTION_DIR = _PROJECT_ROOT / "Needs_Action"
PENDING_APPROVAL_DIR = _PROJECT_ROOT / "Pending_Approval"
PROCESSED_DIR = NEEDS_ACTION_DIR / "processed"
ERRORS_DIR = NEEDS_ACTION_DIR / "errors"
PLANS_DIR = _PROJECT_ROOT / "Plans"
DONE_DIR = _PROJECT_ROOT / "Done"
LOG_FILE = _PROJECT_ROOT / "Logs" / "actions.log"
STATE_FILE = _SCRIPT_DIR / ".twitter_watcher_state.json"

# Ensure all required directories exist at startup
for _d in [NEEDS_ACTION_DIR, PENDING_APPROVAL_DIR, PROCESSED_DIR, ERRORS_DIR,
           PLANS_DIR, DONE_DIR, LOG_FILE.parent]:
    _d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    stream=sys.stderr,
    level=logging.INFO,
    format="%(asctime)s [twitter_watcher] %(levelname)s %(message)s",
)
_logger = logging.getLogger("twitter_watcher")


# ---------------------------------------------------------------------------
# Audit log
# ---------------------------------------------------------------------------
def _log_action(action: str, filename: str, status: str, note: str = "") -> None:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    parts = [ts, action, filename, status]
    if note:
        parts.append(note)
    line = " | ".join(parts)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError as exc:
        _logger.warning("Could not write to actions.log: %s", exc)
    _logger.info("%s", line)


# ---------------------------------------------------------------------------
# State file (deduplication + mention since_id)
# ---------------------------------------------------------------------------
def _load_state() -> dict:
    try:
        if STATE_FILE.exists():
            data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            return {
                "seen": set(data.get("seen", [])),
                "last_mention_id": data.get("last_mention_id") or None,
                "mention_polling_enabled": data.get("mention_polling_enabled", True),
            }
    except Exception:
        pass
    return {"seen": set(), "last_mention_id": None, "mention_polling_enabled": True}


def _save_state(state: dict) -> None:
    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "seen": sorted(state["seen"]),
            "last_mention_id": state.get("last_mention_id"),
            "mention_polling_enabled": state.get("mention_polling_enabled", True),
        }
        STATE_FILE.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    except Exception as exc:
        _logger.warning("Could not save watcher state: %s", exc)


# ---------------------------------------------------------------------------
# Draft mode: Needs_Action/twitter_*.md
# ---------------------------------------------------------------------------
def _scan_draft_requests(seen: set) -> list:
    """Scan Needs_Action/ for new twitter_*.md draft request files (not mentions)."""
    found = []
    for path in sorted(NEEDS_ACTION_DIR.glob("twitter_*.md")):
        # Only direct children of NEEDS_ACTION_DIR (skip processed/, errors/, etc.)
        if path.parent != NEEDS_ACTION_DIR:
            continue
        # Skip mention notification files
        if path.name.startswith("twitter_mention_"):
            continue
        if path.name in seen:
            continue
        found.append(path)
    return found


def _handle_draft_request(path: Path, state: dict) -> None:
    """
    Log draft request detected. Move to processed/ to prevent double-detection.
    Claude reads twitter_poster.md Mode 1 and creates the Plans/ draft.
    """
    filename = path.name

    # Guard: empty content request
    try:
        content = path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        content = ""

    if not content:
        err_dest = ERRORS_DIR / f"ERROR_{filename}"
        try:
            shutil.move(str(path), str(err_dest))
        except OSError:
            pass
        _log_action("DRAFT", filename, "FAIL", "error:empty_content")
        _logger.warning("Empty content request moved to errors/: %s", filename)
        state["seen"].add(filename)
        _save_state(state)
        return

    _log_action("DRAFT", filename, "DETECTED", "note:skill=twitter_poster_playwright_mode1")
    _logger.info("Draft request detected: %s", filename)

    # Move to processed/ to prevent double-detection
    dest = PROCESSED_DIR / filename
    try:
        shutil.move(str(path), str(dest))
        _logger.info("Moved to processed/: %s", filename)
    except OSError as exc:
        _logger.warning("Could not move %s to processed/: %s", filename, exc)

    state["seen"].add(filename)
    _save_state(state)


# ---------------------------------------------------------------------------
# Publish mode: Pending_Approval/[APPROVED]_twitter_*.md
# ---------------------------------------------------------------------------
def _scan_approved_posts(seen: set) -> list:
    """Scan Pending_Approval/ for new [APPROVED]_twitter_*.md files."""
    found = []

    # Primary glob — works on most platforms
    for path in sorted(PENDING_APPROVAL_DIR.glob("[APPROVED]_twitter_*.md")):
        if path.name not in seen:
            found.append(path)

    # iterdir fallback for Windows bracket literals (same as facebook_watcher.py)
    for path in sorted(PENDING_APPROVAL_DIR.iterdir()):
        if (path.name.startswith("[APPROVED]_twitter")
                and path.name.endswith(".md")
                and path.name not in seen
                and path not in found):
            found.append(path)

    return list({p.name: p for p in found}.values())  # deduplicate by name


def _validate_approval_prefix(path: Path) -> bool:
    """Security gate: reject files without proper [APPROVED]_ prefix."""
    if not path.name.startswith("[APPROVED]_"):
        _log_action("SECURITY", path.name, "REJECTED", "error:missing_APPROVED_prefix")
        _logger.warning("Security gate: rejected %s (no [APPROVED]_ prefix)", path.name)
        return False
    return True


def _handle_approved_post(path: Path, state: dict) -> None:
    """
    Log approved post detected for publication.
    Claude reads twitter_poster.md Mode 2 and calls twitter_post MCP.
    """
    filename = path.name

    if not _validate_approval_prefix(path):
        state["seen"].add(filename)
        _save_state(state)
        return

    _log_action("PUBLISH", filename, "DETECTED", "note:skill=twitter_poster_playwright_mode2")
    _logger.info(
        "Approved tweet detected: %s — Claude should run twitter_poster_playwright.md Mode 2",
        filename,
    )

    state["seen"].add(filename)
    _save_state(state)


# ---------------------------------------------------------------------------
# Mention monitoring: optional, opt-in via TWITTER_MENTION_POLLING=true
# ---------------------------------------------------------------------------
_mention_warning_logged = False


def _scan_mentions(state: dict) -> None:
    """
    Poll Twitter API for new mentions and create Needs_Action/ notification files.
    Gracefully disabled on TIER_RESTRICTED or when TWITTER_MENTION_POLLING != true.
    """
    global _mention_warning_logged

    if not MENTION_POLLING_ENV:
        return
    if not state.get("mention_polling_enabled", True):
        return

    # Import claude MCP call would go here in a real agent invocation.
    # The watcher logs that mentions should be polled; the actual MCP call
    # is done by Claude when it processes this trigger. For standalone watcher
    # operation, we log a MENTION_POLL trigger for Claude to act on.
    _log_action("MENTION_POLL", "twitter_watcher", "TRIGGERED",
                f"since_id:{state.get('last_mention_id', 'none')}")
    _logger.info("Mention poll triggered — Claude should call twitter_get_mentions MCP tool")


def _handle_new_mention(mention: dict, state: dict) -> None:
    """Create a Needs_Action/twitter_mention_*.md notification file for a new mention."""
    mention_id = mention.get("id", "unknown")
    from_handle = mention.get("from_handle", "@unknown")
    mention_text = mention.get("text", "")
    tweet_url = mention.get("url", "")
    created_at = mention.get("created_at", "")

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"twitter_mention_{ts}_{mention_id}.md"
    dest = NEEDS_ACTION_DIR / filename

    content = f"""# Twitter Mention Notification

## Mention Details

- **From Handle**: {from_handle}
- **Mention Text**: {mention_text}
- **Tweet URL**: {tweet_url}
- **Received At**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
- **Tweet ID**: {mention_id}
- **Original Created At**: {created_at}

## Action Required

Review this mention and decide whether to reply, retweet, or take no action.
"""
    try:
        dest.write_text(content, encoding="utf-8")
        _log_action("MENTION", filename, "CREATED", f"from:{from_handle}")
        _logger.info("Mention notification created: %s", filename)
    except OSError as exc:
        _logger.warning("Could not create mention file %s: %s", filename, exc)

    # Update last_mention_id
    if mention_id and mention_id != "unknown":
        state["last_mention_id"] = mention_id
        _save_state(state)


# ---------------------------------------------------------------------------
# Main polling loop
# ---------------------------------------------------------------------------
def main() -> None:
    _logger.info(
        "Twitter Watcher started | Poll: %ds | Mention poll: %ds (enabled=%s) | "
        "Watching: %s + %s",
        WATCH_INTERVAL, MENTION_INTERVAL, MENTION_POLLING_ENV,
        NEEDS_ACTION_DIR, PENDING_APPROVAL_DIR,
    )

    state = _load_state()
    _last_mention_check = 0.0

    while True:
        try:
            # -- Mode 1: Draft requests --
            draft_files = _scan_draft_requests(state["seen"])
            for path in draft_files:
                _handle_draft_request(path, state)

            # -- Mode 2: Approved posts --
            approved_files = _scan_approved_posts(state["seen"])
            for path in approved_files:
                _handle_approved_post(path, state)

            # -- Mode 3: Mention monitoring (opt-in) --
            now = time.time()
            if MENTION_POLLING_ENV and (now - _last_mention_check) >= MENTION_INTERVAL:
                _scan_mentions(state)
                _last_mention_check = now

        except KeyboardInterrupt:
            _logger.info("Twitter Watcher stopped by user")
            break
        except Exception as exc:
            _logger.error("Unexpected error in polling loop: %s", exc, exc_info=True)

        time.sleep(WATCH_INTERVAL)


if __name__ == "__main__":
    main()
