"""
Instagram Watcher for Gold Tier AI Employee.

Monitors the file system for Instagram content requests and approved posts:
  - Draft mode:   Needs_Action/instagram_*.md  -> validate image path, log DETECTED,
                  move to processed/. Claude runs instagram_poster skill Mode 1.
  - Publish mode: Pending_Approval/[APPROVED]_instagram_*.md -> validate, log PUBLISH_DETECTED.
                  Claude runs instagram_poster skill Mode 2 to call instagram_create_post.

Image validation: Instagram REQUIRES an image. Draft requests without Image Path field
  are routed to Needs_Action/errors/ immediately (not passed to the skill).

Deduplication: tracks seen file names in .claude/.instagram_watcher_dedupe.json
Logging: appends to Logs/actions.log in standard audit format

Run:
    python .claude/instagram_watcher.py

Environment:
    INSTAGRAM_WATCH_INTERVAL  - Poll interval in seconds (default: 30)
"""

import json
import logging
import os
import re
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

WATCH_INTERVAL = int(os.environ.get("INSTAGRAM_WATCH_INTERVAL", "30"))

NEEDS_ACTION_DIR = _PROJECT_ROOT / "Needs_Action"
PENDING_APPROVAL_DIR = _PROJECT_ROOT / "Pending_Approval"
PROCESSED_DIR = NEEDS_ACTION_DIR / "processed"
ERRORS_DIR = NEEDS_ACTION_DIR / "errors"
LOG_FILE = _PROJECT_ROOT / "Logs" / "actions.log"
DEDUPE_FILE = _SCRIPT_DIR / ".instagram_watcher_dedupe.json"

for _d in [NEEDS_ACTION_DIR, PENDING_APPROVAL_DIR, PROCESSED_DIR, ERRORS_DIR, LOG_FILE.parent]:
    _d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    stream=sys.stderr,
    level=logging.INFO,
    format="%(asctime)s [instagram_watcher] %(levelname)s %(message)s",
)
_logger = logging.getLogger("instagram_watcher")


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
# Image path validation
# ---------------------------------------------------------------------------
_IMAGE_PATH_RE = re.compile(r"^\s*[Ii]mage\s+[Pp]ath\s*:\s*(.+)$", re.MULTILINE)
_PLACEHOLDER_VALUES = {"", "none", "n/a", "[image required]", "[required]", "tbd", "placeholder"}


def _extract_image_path(text: str) -> str:
    """Extract Image Path value from request file text. Returns '' if missing/placeholder."""
    match = _IMAGE_PATH_RE.search(text)
    if not match:
        return ""
    value = match.group(1).strip()
    if value.lower() in _PLACEHOLDER_VALUES:
        return ""
    return value


def _write_image_error(source_filename: str, reason: str) -> Path:
    """Create error file in Needs_Action/errors/ for missing image path."""
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    slug = source_filename.replace("[", "").replace("]", "").replace(".md", "")
    error_filename = f"ERROR_instagram_missing_image_{ts}_{slug[:40]}.md"
    error_path = ERRORS_DIR / error_filename
    content = f"""# Instagram Image Required

## Status
- **Status**: ERROR
- **Error Type**: missing_image_path
- **Original Request**: {source_filename}
- **Detected At**: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

## Issue
{reason}

## Action Required
Add a valid `Image Path:` field to your request file and resubmit it to `Needs_Action/`:

```
Image Path: /absolute/path/to/your/image.jpg
```

Supported formats: .jpg, .jpeg, .png, .gif, .webp
"""
    error_path.write_text(content, encoding="utf-8")
    return error_path


# ---------------------------------------------------------------------------
# Draft mode: Needs_Action/instagram_*.md
# ---------------------------------------------------------------------------
def _scan_draft_requests(seen: set) -> list:
    """Scan Needs_Action/ for new instagram_*.md draft request files."""
    found = []
    for path in sorted(NEEDS_ACTION_DIR.glob("instagram_*.md")):
        if path.name in seen:
            continue
        if path.parent != NEEDS_ACTION_DIR:
            continue
        found.append(path)
    return found


def _handle_draft_request(path: Path, seen: set) -> None:
    """
    Validate Image Path field. If missing → route to errors/.
    If present → log DETECTED, move to processed/.
    Claude reads instagram_poster.md Mode 1 skill to create the Plans/ draft.
    """
    filename = path.name

    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        _logger.warning("Cannot read %s: %s", filename, exc)
        return

    image_path = _extract_image_path(text)
    if not image_path:
        # Image is required — route to errors immediately
        error_path = _write_image_error(
            filename,
            "Instagram posts require an image. The request file is missing a valid `Image Path:` field.",
        )
        _log_action("DRAFT", filename, "FAIL", "error:missing_image_path")
        _logger.warning(
            "Draft request REJECTED (missing image): %s -> errors/%s",
            filename, error_path.name,
        )
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
        seen.add(filename)
        _save_seen(seen)
        return

    # Image path present — detect and pass to Claude/skill
    _log_action("DRAFT", filename, "DETECTED", "note:skill=instagram_poster_mode1")
    _logger.info(
        "Draft request detected: %s (image: %s) — Claude should run instagram_poster.md Mode 1",
        filename, image_path,
    )

    # Move to processed/ to prevent double-detection
    dest = PROCESSED_DIR / filename
    try:
        shutil.move(str(path), str(dest))
        _logger.info("Moved to processed/: %s", filename)
    except OSError as exc:
        _logger.warning("Could not move %s to processed/: %s", filename, exc)

    seen.add(filename)
    _save_seen(seen)


# ---------------------------------------------------------------------------
# Publish mode: Pending_Approval/[APPROVED]_instagram_*.md
# ---------------------------------------------------------------------------
def _scan_approved_posts(seen: set) -> list:
    """Scan Pending_Approval/ for new [APPROVED]_instagram_*.md files."""
    found = []
    for path in sorted(PENDING_APPROVAL_DIR.iterdir()):
        if path.name.startswith("[APPROVED]_instagram") and path.name.endswith(".md"):
            if path.name not in seen:
                found.append(path)
    return found


def _validate_approval(path: Path) -> bool:
    """Security gate: reject files without [APPROVED]_ prefix."""
    if not path.name.startswith("[APPROVED]_"):
        _log_action("SECURITY", path.name, "REJECTED", "error:missing_APPROVED_prefix")
        _logger.warning("Security gate: rejected %s (no [APPROVED]_ prefix)", path.name)
        return False
    return True


def _validate_publish_image(path: Path) -> bool:
    """Validate the approved file has a non-placeholder Image Path before signalling publish."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return False

    image_path = _extract_image_path(text)
    if not image_path or image_path.upper() in {"[IMAGE REQUIRED]", "[IMAGE REQUIRED -- ASSIGN BEFORE SUBMITTING FOR APPROVAL]"}:
        _write_image_error(
            path.name,
            "Approved post is missing a valid image path. The image must be assigned before Instagram can publish.",
        )
        _log_action("PUBLISH", path.name, "FAIL", "error:missing_image_path_in_approved_file")
        _logger.warning(
            "Approved post REJECTED (missing image path): %s", path.name
        )
        return False
    return True


def _handle_approved_post(path: Path, seen: set) -> None:
    """
    Validate approved post and log for Claude to execute instagram_poster Mode 2.
    """
    filename = path.name

    if not _validate_approval(path):
        seen.add(filename)
        _save_seen(seen)
        return

    if not _validate_publish_image(path):
        seen.add(filename)
        _save_seen(seen)
        return

    _log_action("PUBLISH", filename, "DETECTED", "note:skill=instagram_poster_mode2")
    _logger.info(
        "Approved post detected: %s — Claude should run instagram_poster.md Mode 2",
        filename,
    )

    seen.add(filename)
    _save_seen(seen)


# ---------------------------------------------------------------------------
# Main polling loop
# ---------------------------------------------------------------------------
def main() -> None:
    _logger.info(
        "Instagram Watcher started | Poll: %ds | Watching: %s + %s",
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
            _logger.info("Instagram Watcher stopped by user")
            break
        except Exception as exc:
            _logger.error("Unexpected error in polling loop: %s", exc, exc_info=True)

        time.sleep(WATCH_INTERVAL)


if __name__ == "__main__":
    main()
