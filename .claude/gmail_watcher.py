"""
Gmail watcher for Silver Tier AI Employee.
Monitors Gmail inbox for new emails and creates action items in Needs_Action/ folder.

Features:
- OAuth2 authentication with automatic token refresh
- Deduplication to prevent duplicate action items
- Priority and risk level detection
- Silver tier schema with approval workflow

Adapted for standalone use in this project (no external watcher framework).
Credentials: GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REFRESH_TOKEN from .env
"""

import base64
import json
import logging
import os
import re
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

# ---------------------------------------------------------------------------
# Project paths
# ---------------------------------------------------------------------------
_SCRIPT_DIR   = Path(__file__).parent
_PROJECT_ROOT = _SCRIPT_DIR.parent
_ENV_FILE     = _PROJECT_ROOT / ".env"
_NEEDS_ACTION = _PROJECT_ROOT / "Needs_Action"
_LOGS_DIR     = _PROJECT_ROOT / "Logs"
_LOG_FILE     = _LOGS_DIR / "actions.log"
_DEDUPE_FILE   = _SCRIPT_DIR / ".gmail_dedupe.json"
_SCHEDULE_CFG  = _SCRIPT_DIR / "schedule_config.txt"
_REFRESH_LOG   = _LOGS_DIR / "gmail_refresh.log"

# ---------------------------------------------------------------------------
# Load .env (same pattern as gmail_fastmcp.py)
# ---------------------------------------------------------------------------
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

GMAIL_CLIENT_ID     = os.environ.get("GMAIL_CLIENT_ID", "")
GMAIL_CLIENT_SECRET = os.environ.get("GMAIL_CLIENT_SECRET", "")
GMAIL_REFRESH_TOKEN = os.environ.get("GMAIL_REFRESH_TOKEN", "")
VAULT_PATH          = os.environ.get("VAULT_PATH", str(_PROJECT_ROOT))
GMAIL_CHECK_INTERVAL = int(os.environ.get("GMAIL_CHECK_INTERVAL", "60"))

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
_LOGS_DIR.mkdir(parents=True, exist_ok=True)

_fmt = logging.Formatter("%(asctime)s [GmailWatcher] %(levelname)s %(message)s")
_sh  = logging.StreamHandler(sys.stderr)
_sh.setFormatter(_fmt)

logger = logging.getLogger("gmail_watcher")
logger.setLevel(logging.INFO)
logger.addHandler(_sh)
logger.propagate = False

try:
    _fh = logging.FileHandler(_LOG_FILE, encoding="utf-8")
    _fh.setFormatter(_fmt)
    logger.addHandler(_fh)
except OSError:
    pass


def _log_action(action: str, target: str, status: str, ext: str = "") -> None:
    ts    = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    entry = f"{ts} | {action} | {target} | {status}"
    if ext:
        entry += f" | {ext}"
    try:
        with open(_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(entry + "\n")
    except OSError:
        pass
    logger.info("%s | %s | %s", action, target, status)


def _log_refresh(reason: str, success: bool, time_since_last_s: float) -> None:
    """Write a structured entry to Logs/gmail_refresh.log."""
    _LOGS_DIR.mkdir(parents=True, exist_ok=True)
    ts     = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    status = "SUCCESS" if success else "FAIL"
    if time_since_last_s <= 0:
        since = "first-refresh"
    else:
        mins = time_since_last_s / 60
        since = f"{mins:.1f}m ago"
    entry = f"{ts} | REFRESH | {status} | reason:{reason} | last_refresh:{since}\n"
    try:
        with open(_REFRESH_LOG, "a", encoding="utf-8") as f:
            f.write(entry)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Filename helpers
# ---------------------------------------------------------------------------
def _sanitize_filename(name: str) -> str:
    """Strip Windows-invalid filename characters and return a safe slug."""
    # Windows forbidden: \ / : * ? " < > | and control chars 0-31
    sanitized = re.sub(r'[\\/:*?"<>|\x00-\x1f]', '', name)
    sanitized = sanitized.strip('. ')  # strip leading/trailing dots and spaces
    return sanitized[:30] if sanitized else "unknown_sender"


# ---------------------------------------------------------------------------
# Deduplication tracker (replaces utils.dedupe_state.DedupeTracker)
# ---------------------------------------------------------------------------
class DedupeTracker:
    """Tracks processed Gmail message IDs to prevent duplicate action items."""

    def __init__(self, state_file: Path):
        self._file = state_file
        self._seen: set = set()
        self._load()

    def _load(self) -> None:
        if self._file.exists():
            try:
                data = json.loads(self._file.read_text(encoding="utf-8"))
                self._seen = set(data.get("processed", []))
            except (json.JSONDecodeError, OSError):
                self._seen = set()

    def _save(self) -> None:
        try:
            self._file.write_text(
                json.dumps({"processed": list(self._seen)}, indent=2),
                encoding="utf-8"
            )
        except OSError as e:
            logger.warning("Could not save dedupe state: %s", e)

    def is_processed(self, msg_id: str) -> bool:
        return msg_id in self._seen

    def mark_processed(self, msg_id: str) -> None:
        self._seen.add(msg_id)
        self._save()


# ---------------------------------------------------------------------------
# Google API helpers (same pattern as gmail_fastmcp.py)
# ---------------------------------------------------------------------------
def _get_credentials():
    """Build OAuth2 credentials from env vars."""
    from google.oauth2.credentials import Credentials

    if not GMAIL_CLIENT_ID or not GMAIL_CLIENT_SECRET or not GMAIL_REFRESH_TOKEN:
        raise ValueError(
            "Gmail credentials not set. "
            "Set GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REFRESH_TOKEN in .env"
        )
    return Credentials(
        token=None,
        refresh_token=GMAIL_REFRESH_TOKEN,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=GMAIL_CLIENT_ID,
        client_secret=GMAIL_CLIENT_SECRET,
        scopes=["https://mail.google.com/"],
    )


def _get_gmail_service():
    """Return an authenticated Gmail API service instance."""
    from googleapiclient.discovery import build
    creds = _get_credentials()
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def _decode_body(part: dict) -> str:
    """Extract plain-text body from a message part."""
    data = part.get("body", {}).get("data", "")
    if not data:
        return ""
    try:
        return base64.urlsafe_b64decode(data + "==").decode("utf-8", errors="replace")
    except Exception:
        return ""


def _extract_body(payload: dict) -> str:
    """Walk a Gmail message payload to extract plain-text body."""
    mime = payload.get("mimeType", "")
    if mime == "text/plain":
        return _decode_body(payload)
    if mime.startswith("multipart/"):
        for part in payload.get("parts", []):
            text = _extract_body(part)
            if text:
                return text
    return ""


def _header(msg: dict, name: str) -> str:
    """Extract a header value from a Gmail message."""
    for h in msg.get("payload", {}).get("headers", []):
        if h.get("name", "").lower() == name.lower():
            return h.get("value", "")
    return ""


# ---------------------------------------------------------------------------
# Priority and risk detection (replaces models.action_item helpers)
# ---------------------------------------------------------------------------
_URGENT_KEYWORDS = {"urgent", "asap", "emergency", "critical", "immediate", "action required"}
_HIGH_RISK_KEYWORDS = {"invoice", "payment", "contract", "legal", "confidential", "bank"}


def determine_risk_level(item: Dict[str, Any]) -> str:
    text = f"{item.get('subject', '')} {item.get('body', '')}".lower()
    if any(kw in text for kw in _HIGH_RISK_KEYWORDS):
        return "high"
    return "medium"


def determine_priority(item: Dict[str, Any]) -> str:
    text = f"{item.get('subject', '')} {item.get('body', '')}".lower()
    if any(kw in text for kw in _URGENT_KEYWORDS):
        return "high"
    if determine_risk_level(item) == "high":
        return "medium"
    return "low"


# ---------------------------------------------------------------------------
# Poll interval from schedule_config.txt
# ---------------------------------------------------------------------------
def _load_poll_interval() -> int:
    """Read gmail_poll_interval_minutes from schedule_config.txt."""
    if _SCHEDULE_CFG.exists():
        for line in _SCHEDULE_CFG.read_text(encoding="utf-8").splitlines():
            if line.startswith("gmail_poll_interval_minutes="):
                try:
                    return int(line.split("=", 1)[1].strip()) * 60
                except ValueError:
                    pass
    return GMAIL_CHECK_INTERVAL


# ---------------------------------------------------------------------------
# GmailWatcher
# ---------------------------------------------------------------------------
class GmailWatcher:
    """
    Gmail watcher that monitors inbox for new emails.

    Standalone implementation for the Silver Tier AI Employee project.
    - OAuth2 via GMAIL_CLIENT_ID / GMAIL_CLIENT_SECRET / GMAIL_REFRESH_TOKEN
    - Gmail API for message fetching
    - Deduplication using Gmail message IDs
    - Action item .md files created in Needs_Action/
    """

    # Exponential backoff delays (seconds) for successive refresh failures
    _BACKOFF_DELAYS = [60, 300, 1800]  # 1 min, 5 min, 30 min

    def __init__(self):
        self.needs_action = _NEEDS_ACTION
        self.needs_action.mkdir(parents=True, exist_ok=True)
        self.dedupe = DedupeTracker(_DEDUPE_FILE)
        self.service = None

        # Token refresh rate-limiting state
        self.last_refresh_time: float = 0.0       # epoch seconds of last successful refresh
        self.min_refresh_interval: int = 3600     # 1 hour between refreshes
        self._refresh_fail_count: int = 0         # consecutive refresh failures
        self._refresh_blocked: bool = False       # set True when max failures reached

        self._connect()
        self._log_startup_info()

    def _log_startup_info(self) -> None:
        """Log token / refresh status at startup."""
        now = time.time()
        if self.last_refresh_time > 0:
            since = (now - self.last_refresh_time) / 60
            next_allowed = max(0, (self.min_refresh_interval - (now - self.last_refresh_time)) / 60)
            logger.info(
                "Token status | last refresh: %.1f min ago | next allowed in: %.1f min",
                since, next_allowed,
            )
        else:
            logger.info(
                "Token status | no refresh yet this session | "
                "refresh allowed immediately (first run)"
            )

    def _connect(self) -> None:
        try:
            self.service = _get_gmail_service()
            logger.info("Gmail service initialized successfully")
        except Exception as e:
            logger.error("Failed to initialize Gmail service: %s", e)
            raise

    def _try_refresh(self, reason: str) -> bool:
        """
        Attempt to rebuild the Gmail service (token refresh), subject to:
        - Rate limit: at most once per min_refresh_interval seconds
        - Exponential backoff: after repeated failures, wait longer each time
        - Hard stop: after len(_BACKOFF_DELAYS)+1 failures, alert user and stop trying

        Returns True if refresh succeeded, False otherwise.
        """
        if self._refresh_blocked:
            logger.error(
                "TOKEN REFRESH BLOCKED: too many consecutive failures. "
                "Please update GMAIL_REFRESH_TOKEN in .env and restart."
            )
            return False

        now = time.time()
        time_since_last = now - self.last_refresh_time if self.last_refresh_time > 0 else -1

        # Rate-limit check
        if self.last_refresh_time > 0 and time_since_last < self.min_refresh_interval:
            remaining = (self.min_refresh_interval - time_since_last) / 60
            logger.warning(
                "Token refresh skipped — last refresh was %.1f min ago "
                "(next allowed in %.1f min). Reason: %s",
                time_since_last / 60, remaining, reason,
            )
            _log_refresh(reason, False, time_since_last)
            return False

        logger.info("Attempting token refresh (reason: %s)...", reason)
        try:
            self._connect()
            self.last_refresh_time = time.time()
            self._refresh_fail_count = 0
            _log_refresh(reason, True, time_since_last)
            logger.info("Token refresh succeeded")
            return True
        except Exception as e:
            self._refresh_fail_count += 1
            _log_refresh(reason, False, time_since_last)
            logger.error("Token refresh failed (#%d): %s", self._refresh_fail_count, e)

            # Exponential backoff
            idx = min(self._refresh_fail_count - 1, len(self._BACKOFF_DELAYS) - 1)
            if self._refresh_fail_count > len(self._BACKOFF_DELAYS):
                self._refresh_blocked = True
                logger.error(
                    "TOKEN REFRESH PERMANENTLY BLOCKED after %d failures. "
                    "Update GMAIL_REFRESH_TOKEN in .env and restart the watcher.",
                    self._refresh_fail_count,
                )
                _log_action("REFRESH", "GmailWatcher", "BLOCKED",
                            f"failures:{self._refresh_fail_count}")
            else:
                wait = self._BACKOFF_DELAYS[idx]
                logger.warning("Backoff: waiting %ds before next poll cycle", wait)
                time.sleep(wait)
            return False

    def check_for_updates(self) -> List[Dict[str, Any]]:
        """Fetch new unread messages and filter out already-processed ones.

        NOTE: messages are NOT marked processed here; callers must call
        dedupe.mark_processed() only after a successful file creation so
        that failed emails can be retried on the next poll cycle.
        """
        try:
            messages = self._fetch_new_messages()
            new_messages = []
            for msg in messages:
                msg_id = msg.get("id")
                if msg_id and not self.dedupe.is_processed(msg_id):
                    new_messages.append(msg)
            if new_messages:
                logger.info("Found %d new messages (after deduplication)", len(new_messages))
            else:
                logger.debug("No new messages after deduplication (seen %d total)", len(messages))
            return new_messages
        except Exception as e:
            logger.error("Error checking for Gmail updates: %s", e)
            return []

    def _fetch_new_messages(self) -> List[Dict[str, Any]]:
        """Fetch unread inbox messages from Gmail API."""
        try:
            results = self.service.users().messages().list(
                userId="me",
                labelIds=["INBOX"],
                q="is:unread in:inbox",
                maxResults=10,
            ).execute()

            raw = results.get("messages", [])
            if not raw:
                logger.debug("No unread messages in inbox")
                return []

            logger.info("Found %d unread message(s) to process", len(raw))

            full_messages: List[Dict[str, Any]] = []
            for m in raw:
                try:
                    details = self._get_message_details(m["id"])
                    if details:
                        full_messages.append(details)
                        logger.debug("Fetched: %s", details.get("subject", "")[:50])
                except Exception as e:
                    logger.error("Failed to fetch message %s: %s", m["id"], e)
            return full_messages

        except Exception as e:
            detail = str(e)
            status_code = 0

            # Extract HTTP status code if present (googleapiclient HttpError format)
            _m = re.search(r'"status":\s*"?(\d{3})', detail) or re.search(r'\b([45]\d{2})\b', detail)
            if _m:
                status_code = int(_m.group(1))

            # Also catch invalid_grant strings regardless of HTTP code
            is_auth_error = (
                status_code == 401
                or "invalid_grant" in detail.lower()
                or "token has been expired" in detail.lower()
                or "token has been revoked" in detail.lower()
            )

            if status_code == 400:
                # Bad request — token is permanently invalid, no point refreshing
                logger.error(
                    "Gmail API 400 Bad Request — token may be permanently invalid. "
                    "Update GMAIL_REFRESH_TOKEN in .env: %s", detail[:120]
                )
            elif is_auth_error:
                # 401 / invalid_grant — attempt a rate-limited refresh
                logger.warning("Gmail auth error (401/invalid_grant) — requesting token refresh")
                self._try_refresh("401_or_invalid_grant")
            elif status_code == 403:
                logger.error(
                    "Gmail API 403 Forbidden — check that the Gmail API is enabled "
                    "in Google Cloud Console and scopes are correct: %s", detail[:120]
                )
            elif status_code == 429:
                logger.warning("Gmail API 429 Rate limited — sleeping 60s")
                time.sleep(60)
            elif status_code >= 500:
                logger.warning(
                    "Gmail API %d server error — will retry next cycle: %s",
                    status_code, detail[:80]
                )
            else:
                logger.error("Unexpected error fetching Gmail messages: %s", detail[:120])
            return []

    def _get_message_details(self, message_id: str) -> Optional[Dict[str, Any]]:
        """Get full content for a single message."""
        try:
            msg = self.service.users().messages().get(
                userId="me",
                id=message_id,
                format="full",
            ).execute()

            payload   = msg.get("payload", {})
            sender    = _header(msg, "From")
            subject   = _header(msg, "Subject")
            date      = _header(msg, "Date")
            body      = _extract_body(payload)

            internal_date = msg.get("internalDate")
            timestamp = (
                datetime.fromtimestamp(int(internal_date) / 1000).isoformat() + "Z"
                if internal_date
                else datetime.utcnow().isoformat() + "Z"
            )

            return {
                "id":        message_id,
                "sender":    sender,
                "subject":   subject,
                "body":      body,
                "date":      date,
                "timestamp": timestamp,
                "labels":    msg.get("labelIds", []),
            }
        except Exception as e:
            logger.error("Error getting details for %s: %s", message_id, e)
            return None

    def create_action_file(self, item: Dict[str, Any]) -> Optional[Path]:
        """Create a Needs_Action/ markdown file for the given email.

        Returns the Path on success or None on failure.
        Caller is responsible for calling dedupe.mark_processed() only on success.
        """
        # --- Pre-flight: check directory is writable ---
        if not os.access(str(self.needs_action), os.W_OK):
            logger.error(
                "CREATE FAIL: Needs_Action/ dir is not writable: %s", self.needs_action
            )
            _log_action("CREATE", "email_action", "FAIL", "reason:dir_not_writable")
            return None

        filename = "unknown"
        try:
            ts         = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            sender_raw = item.get("sender", "unknown")

            # Sanitize sender name: strip spaces → _, then strip Windows-invalid chars
            sender_name_raw = sender_raw.split("<")[0].strip().replace(" ", "_")
            sender_name     = _sanitize_filename(sender_name_raw)

            filename  = f"{ts}_email_{sender_name}.md"
            file_path = self.needs_action / filename

            logger.info(
                "CREATE attempting: %s | sender=%s | subject=%s",
                filename,
                sender_raw[:60],
                item.get("subject", "")[:60],
            )

            priority   = determine_priority(item)
            risk_level = determine_risk_level(item)

            body_text  = item.get("body", "").replace("\r\n", "\n").replace("\r", "\n")
            body_front = body_text[:1000]  # Limit frontmatter field length

            # Escape any quotes in YAML scalar fields to avoid YAML parse errors
            sender_yaml  = sender_raw.replace('"', '\\"')
            subject_yaml = item.get("subject", "").replace('"', '\\"')

            content = f"""---
type: email
received: {item.get('timestamp', datetime.utcnow().isoformat() + 'Z')}
status: pending
approval_required: true
priority: {priority}
risk_level: {risk_level}
action_type: send_email
sender: "{sender_yaml}"
subject: "{subject_yaml}"
body: |
  {chr(10).join('  ' + ln for ln in body_front.splitlines())}
---

# Email from {sender_raw}

## Details

**From**: {sender_raw}
**Subject**: {item.get('subject', '')}
**Date**: {item.get('date', 'Unknown')}
**Priority**: {priority}
**Risk Level**: {risk_level}

## Message Body

{body_text}

---

## Next Steps

- [ ] Read Company_Handbook.md for email response guidelines
- [ ] Draft response based on handbook rules
- [ ] Create approval request in Pending_Approval/
- [ ] Wait for human approval
- [ ] Send email via email_mcp server

## Notes

This email was detected by Gmail watcher and requires human approval before responding.

**Email Format Note**: When drafting a reply, use proper email formatting:
- Start with a greeting (e.g., "Hello [Name],")
- Use paragraphs separated by blank lines
- End with a closing (e.g., "Best regards,")
- Include signature if appropriate
"""

            file_path.write_text(content, encoding="utf-8")
            logger.info(
                "CREATE SUCCESS: %s (priority:%s, risk:%s)", filename, priority, risk_level
            )
            _log_action("CREATE", filename, "SUCCESS", f"priority:{priority},risk:{risk_level}")
            return file_path

        except OSError as e:
            logger.error("CREATE FAIL (OSError) for %s: %s", filename, e)
            logger.error("Traceback:\n%s", traceback.format_exc())
            _log_action("CREATE", filename, "FAIL", f"OSError:{str(e)[:80]}")
            return None
        except Exception as e:
            logger.error("CREATE FAIL (unexpected) for %s: %s", filename, e)
            logger.error("Traceback:\n%s", traceback.format_exc())
            _log_action("CREATE", filename, "FAIL", f"{type(e).__name__}:{str(e)[:80]}")
            return None

    def run(self) -> None:
        """Main polling loop."""
        check_interval = _load_poll_interval()
        now = time.time()
        next_refresh_in = max(0, self.min_refresh_interval - (now - self.last_refresh_time)) / 60

        logger.info("=" * 60)
        logger.info("Gmail watcher started")
        logger.info("  Poll interval    : %ds", check_interval)
        logger.info("  Needs_Action dir : %s", self.needs_action)
        logger.info("  Refresh log      : %s", _REFRESH_LOG)
        logger.info(
            "  Last refresh     : %s",
            datetime.fromtimestamp(self.last_refresh_time).strftime("%Y-%m-%d %H:%M:%S")
            if self.last_refresh_time > 0 else "never (first run)",
        )
        logger.info(
            "  Next refresh ok  : %s",
            "now" if next_refresh_in <= 0
            else f"in {next_refresh_in:.1f} min",
        )
        logger.info("=" * 60)
        _log_action("START", "GmailWatcher", "RUNNING", f"interval:{check_interval}s")

        while True:
            try:
                items = self.check_for_updates()
                ok_count   = 0
                fail_count = 0
                for item in items:
                    msg_id = item.get("id", "")
                    result = self.create_action_file(item)
                    if result:
                        # Mark processed only after the file is safely written
                        if msg_id:
                            self.dedupe.mark_processed(msg_id)
                        ok_count += 1
                        logger.info(
                            "Email OK  [%s] sender=%s",
                            msg_id[:12] if msg_id else "?",
                            item.get("sender", "?")[:50],
                        )
                    else:
                        fail_count += 1
                        logger.error(
                            "Email FAIL [%s] sender=%s subject=%s",
                            msg_id[:12] if msg_id else "?",
                            item.get("sender", "?")[:50],
                            item.get("subject", "?")[:50],
                        )
                if items:
                    logger.info(
                        "Poll cycle done: %d processed, %d failed", ok_count, fail_count
                    )
            except Exception as e:
                logger.error("Poll cycle error: %s", e)
                logger.error("Traceback:\n%s", traceback.format_exc())

            time.sleep(check_interval)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [GmailWatcher] %(levelname)s %(message)s",
    )

    watcher = GmailWatcher()
    try:
        watcher.run()
    except KeyboardInterrupt:
        logger.info("Gmail watcher stopped by user")
    except Exception as e:
        logger.error("Gmail watcher crashed: %s", e)
        raise


if __name__ == "__main__":
    main()
