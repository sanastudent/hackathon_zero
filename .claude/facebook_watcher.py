"""
Facebook Watcher for Gold Tier AI Employee.

Monitors the file system for Facebook content requests and approved posts:
  - Draft mode:   Needs_Action/facebook_*.md  -> log DETECTED, move to processed/
                  Claude then runs facebook_poster skill Mode 1 to create Plans/ draft
  - Publish mode: Pending_Approval/[APPROVED]_facebook_*.md -> log PUBLISH_DETECTED
                  Claude then runs facebook_poster skill Mode 2 to call facebook_create_post

Deduplication: tracks seen file names in .claude/.facebook_watcher_dedupe.json
Logging: appends to Logs/actions.log in standard audit format

Run:
    python .claude/facebook_watcher.py

Environment:
    FACEBOOK_WATCH_INTERVAL  - Poll interval in seconds (default: 30)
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
# Paths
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
            _v = _line[_eq + 1:].strip().strip('"').strip("'")
            if _k and _k not in os.environ:
                os.environ[_k] = _v

WATCH_INTERVAL = int(os.environ.get("FACEBOOK_WATCH_INTERVAL", "30"))

NEEDS_ACTION_DIR = _PROJECT_ROOT / "Needs_Action"
PENDING_APPROVAL_DIR = _PROJECT_ROOT / "Pending_Approval"
PROCESSED_DIR = NEEDS_ACTION_DIR / "processed"
ERRORS_DIR = NEEDS_ACTION_DIR / "errors"
LOG_FILE = _PROJECT_ROOT / "Logs" / "actions.log"
DEDUPE_FILE = _SCRIPT_DIR / ".facebook_watcher_dedupe.json"

for _d in [NEEDS_ACTION_DIR, PENDING_APPROVAL_DIR, PROCESSED_DIR, ERRORS_DIR, LOG_FILE.parent]:
    _d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    stream=sys.stderr,
    level=logging.INFO,
    format="%(asctime)s [facebook_watcher] %(levelname)s %(message)s",
)
_logger = logging.getLogger("facebook_watcher")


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
# Deduplication
# ---------------------------------------------------------------------------
def _load_seen() -> set:
    try:
        if DEDUPE_FILE.exists():
            data = json.loads(DEDUPE_FILE.read_text(encoding="utf-8"))
            return set(data.get("seen", []))
    except Exception:
        pass
    return set()


def _save_seen(seen: set) -> None:
    try:
        DEDUPE_FILE.parent.mkdir(parents=True, exist_ok=True)
        DEDUPE_FILE.write_text(
            json.dumps({"seen": sorted(seen)}, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    except Exception as exc:
        _logger.warning("Could not save dedupe state: %s", exc)


# ---------------------------------------------------------------------------
# Draft mode: Needs_Action/facebook_*.md
# ---------------------------------------------------------------------------
def _scan_draft_requests(seen: set) -> list:
    """Scan Needs_Action/ for new facebook_*.md draft request files."""
    found = []
    for path in sorted(NEEDS_ACTION_DIR.glob("facebook_*.md")):
        if path.name in seen:
            continue
        # Skip if already in processed/errors subdirectories
        if path.parent != NEEDS_ACTION_DIR:
            continue
        found.append(path)
    return found


def _handle_draft_request(path: Path, seen: set) -> None:
    """
    Log draft request detected. Move to processed/ so it isn't double-processed.
    Claude reads the skill file (facebook_poster.md Mode 1) and creates the Plans/ draft.
    """
    filename = path.name
    _log_action("DRAFT", filename, "DETECTED", "note:skill=facebook_poster_mode1")
    _logger.info("Draft request detected: %s", filename)

    # Move to processed/ to prevent double-detection on next poll
    dest = PROCESSED_DIR / filename
    try:
        shutil.move(str(path), str(dest))
        _logger.info("Moved to processed/: %s", filename)
    except OSError as exc:
        _logger.warning("Could not move %s to processed/: %s", filename, exc)

    seen.add(filename)
    _save_seen(seen)


# ---------------------------------------------------------------------------
# Publish mode: Pending_Approval/[APPROVED]_facebook_*.md
# ---------------------------------------------------------------------------
def _scan_approved_posts(seen: set) -> list:
    """Scan Pending_Approval/ for new [APPROVED]_facebook_*.md files."""
    found = []
    for path in sorted(PENDING_APPROVAL_DIR.glob("[APPROVED]_facebook_*.md")):
        if path.name in seen:
            continue
        found.append(path)

    # Also detect files with literal filename pattern on Windows
    for path in sorted(PENDING_APPROVAL_DIR.iterdir()):
        if path.name.startswith("[APPROVED]_facebook") and path.name.endswith(".md"):
            if path.name not in seen and path not in found:
                found.append(path)

    return list({p.name: p for p in found}.values())  # deduplicate by name


def _validate_approval_prefix(path: Path) -> bool:
    """Security gate: reject files without proper [APPROVED]_ prefix."""
    if not path.name.startswith("[APPROVED]_"):
        _log_action("SECURITY", path.name, "REJECTED", "error:missing_APPROVED_prefix")
        _logger.warning("Security gate: rejected %s (no [APPROVED]_ prefix)", path.name)
        return False
    return True


def _handle_approved_post(path: Path, seen: set) -> None:
    """
    Log approved post detected for publication.
    Claude reads the skill file (facebook_poster.md Mode 2) and calls facebook_create_post.
    """
    filename = path.name
    if not _validate_approval_prefix(path):
        seen.add(filename)
        _save_seen(seen)
        return

    _log_action("PUBLISH", filename, "DETECTED", "note:skill=facebook_poster_mode2")
    _logger.info(
        "Approved post detected: %s — Claude should run facebook_poster.md Mode 2",
        filename,
    )

    seen.add(filename)
    _save_seen(seen)


# ---------------------------------------------------------------------------
# Main polling loop
# ---------------------------------------------------------------------------
def main() -> None:
    _logger.info(
        "Facebook Watcher started | Poll: %ds | Watching: %s + %s",
        WATCH_INTERVAL, NEEDS_ACTION_DIR, PENDING_APPROVAL_DIR,
    )
    seen = _load_seen()

    while True:
        try:
            # -- Mode 1: Draft requests --
            draft_files = _scan_draft_requests(seen)
            for path in draft_files:
                _handle_draft_request(path, seen)

            # -- Mode 2: Approved posts --
            approved_files = _scan_approved_posts(seen)
            for path in approved_files:
                _handle_approved_post(path, seen)

        except KeyboardInterrupt:
            _logger.info("Facebook Watcher stopped by user")
            break
        except Exception as exc:
            _logger.error("Unexpected error in polling loop: %s", exc, exc_info=True)

        time.sleep(WATCH_INTERVAL)


if __name__ == "__main__":
    main()
