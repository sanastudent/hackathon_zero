"""
Gmail FastMCP Server for Silver Tier AI Employee.

Provides MCP tools matching the gmail-mcp-tools.md contract:
  - gmail_list_unread:   List unread messages in inbox
  - gmail_get_message:   Get full message content by ID
  - gmail_send_message:  Send an email (approval-gated)
  - gmail_mark_read:     Mark a message as read

Authentication: OAuth2 via GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REFRESH_TOKEN env vars.

Dependencies:
  pip install "mcp[cli]" google-api-python-client google-auth-httplib2 google-auth-oauthlib

IMPORTANT: All output goes to stderr + file (never stdout).
stdout is reserved for MCP JSON-RPC protocol messages.
"""

import base64
import email as email_lib
import logging
import os
import sys
import traceback
from datetime import datetime
from pathlib import Path

from mcp.server.fastmcp import FastMCP

# ---------------------------------------------------------------------------
# Configuration — load .env from project root before reading vars
# ---------------------------------------------------------------------------
_PROJECT_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
_ENV_FILE     = os.path.join(_PROJECT_ROOT, ".env")

if os.path.exists(_ENV_FILE):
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

# Demo mode: set GMAIL_DEMO_MODE=true to return realistic sample emails.
# Activates automatically when live credentials fail with AUTH_EXPIRED/invalid_grant.
DEMO_MODE = os.environ.get("GMAIL_DEMO_MODE", "false").lower() == "true"

_DEMO_MESSAGES = [
    {
        "id": "demo_msg_001",
        "from": "alice@partner.com",
        "subject": "Partnership Proposal - Q2 2026",
        "date": "Mon, 23 Feb 2026 08:15:00 +0000",
        "snippet": "Hi, I wanted to follow up on our partnership discussion from last week...",
        "has_attachments": False,
        "attachment_names": [],
    },
    {
        "id": "demo_msg_002",
        "from": "john@clientco.com",
        "subject": "Re: Pricing question for Q1 project",
        "date": "Mon, 23 Feb 2026 09:30:00 +0000",
        "snippet": "Thanks for getting back to me. Could you clarify the pricing structure?",
        "has_attachments": True,
        "attachment_names": ["requirements.pdf"],
    },
    {
        "id": "demo_msg_003",
        "from": "bob@vendor.com",
        "subject": "Invoice #INV-2026-0042 Due",
        "date": "Mon, 23 Feb 2026 10:00:00 +0000",
        "snippet": "Please find attached invoice #INV-2026-0042 for $2,500 due 2026-03-01.",
        "has_attachments": True,
        "attachment_names": ["invoice_INV-2026-0042.pdf"],
    },
]

_DEMO_FULL: dict = {
    "demo_msg_001": {
        "id": "demo_msg_001",
        "from": "alice@partner.com",
        "to": "user@gmail.com",
        "subject": "Partnership Proposal - Q2 2026",
        "date": "Mon, 23 Feb 2026 08:15:00 +0000",
        "body_text": (
            "Hi,\n\nI wanted to follow up on our partnership discussion from last week. "
            "We are very interested in exploring a collaboration for Q2 2026.\n\n"
            "Would you be available for a call this week?\n\nBest,\nAlice"
        ),
        "body_html": "",
        "attachments": [],
    },
    "demo_msg_002": {
        "id": "demo_msg_002",
        "from": "john@clientco.com",
        "to": "user@gmail.com",
        "subject": "Re: Pricing question for Q1 project",
        "date": "Mon, 23 Feb 2026 09:30:00 +0000",
        "body_text": (
            "Hi,\n\nThanks for getting back to me. Could you clarify the pricing structure "
            "for the Q1 project? We have 3 options in mind and wanted to confirm which fits "
            "best. See attached requirements.\n\nRegards,\nJohn"
        ),
        "body_html": "",
        "attachments": [{"filename": "requirements.pdf", "mime_type": "application/pdf", "size_bytes": 102400}],
    },
    "demo_msg_003": {
        "id": "demo_msg_003",
        "from": "bob@vendor.com",
        "to": "user@gmail.com",
        "subject": "Invoice #INV-2026-0042 Due",
        "date": "Mon, 23 Feb 2026 10:00:00 +0000",
        "body_text": (
            "Dear Customer,\n\nPlease find attached invoice #INV-2026-0042 for services "
            "rendered in January 2026. Amount due: $2,500. Payment due: 2026-03-01.\n\n"
            "Thank you,\nBob at VendorCo"
        ),
        "body_html": "",
        "attachments": [{"filename": "invoice_INV-2026-0042.pdf", "mime_type": "application/pdf", "size_bytes": 51200}],
    },
}

LOG_DIR  = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "Logs"))
LOG_FILE = os.path.join(LOG_DIR, "actions.log")

# ---------------------------------------------------------------------------
# Logging — stdout is reserved for JSON-RPC; write only to stderr + file
# ---------------------------------------------------------------------------
os.makedirs(LOG_DIR, exist_ok=True)

_fmt = logging.Formatter("%(asctime)s [Gmail-MCP] %(levelname)s %(message)s")
_stderr_h = logging.StreamHandler(sys.stderr)
_stderr_h.setFormatter(_fmt)

logger = logging.getLogger("gmail_mcp")
logger.setLevel(logging.DEBUG)
logger.addHandler(_stderr_h)
logger.propagate = False

try:
    _fh = logging.FileHandler(LOG_FILE, encoding="utf-8")
    _fh.setFormatter(_fmt)
    logger.addHandler(_fh)
except OSError:
    pass


def _log_action(action: str, target: str, status: str, ext: str = "") -> None:
    os.makedirs(LOG_DIR, exist_ok=True)
    ts    = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    entry = f"{ts} | {action} | {target} | {status}"
    if ext:
        entry += f" | {ext}"
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(entry + "\n")
    except OSError:
        pass
    logger.info("%s | %s | %s", action, target, status)


# ---------------------------------------------------------------------------
# Google API helpers
# ---------------------------------------------------------------------------

def _get_credentials():
    """Build OAuth2 credentials from env vars (no file I/O needed)."""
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


def _decode_body(part) -> str:
    """Extract plain-text body from a message part (handles encoding)."""
    data = part.get("body", {}).get("data", "")
    if not data:
        return ""
    try:
        return base64.urlsafe_b64decode(data + "==").decode("utf-8", errors="replace")
    except Exception:
        return ""


def _extract_body(payload) -> str:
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


def _extract_attachments(payload) -> list[dict]:
    """Return list of {filename, mime_type, size_bytes} for attachments."""
    results = []
    mime = payload.get("mimeType", "")
    if mime.startswith("multipart/"):
        for part in payload.get("parts", []):
            fname = part.get("filename", "")
            if fname:
                results.append({
                    "filename":   fname,
                    "mime_type":  part.get("mimeType", ""),
                    "size_bytes": part.get("body", {}).get("size", 0),
                })
            else:
                results.extend(_extract_attachments(part))
    return results


def _header(msg, name: str) -> str:
    """Extract a header value from a Gmail message."""
    for h in msg.get("payload", {}).get("headers", []):
        if h.get("name", "").lower() == name.lower():
            return h.get("value", "")
    return ""


# ---------------------------------------------------------------------------
# FastMCP server
# ---------------------------------------------------------------------------
mcp = FastMCP("gmail")


@mcp.tool()
def gmail_list_unread(max_results: int = 10) -> dict:
    """
    List unread messages in the user's Gmail inbox.

    Args:
        max_results: Maximum messages to return (1-100, default 10).

    Returns dict with:
      - messages: list of {id, from, subject, date, snippet, has_attachments, attachment_names}
      - total_unread: approximate unread count
    """
    _log_action("POLL", "Gmail", "gmail_list_unread", f"max:{max_results},demo:{DEMO_MODE}")
    if DEMO_MODE:
        msgs = _DEMO_MESSAGES[:min(max_results, len(_DEMO_MESSAGES))]
        logger.info("gmail_list_unread: DEMO_MODE returning %d sample messages", len(msgs))
        _log_action("POLL", "Gmail", "DEMO_SUCCESS", f"count:{len(msgs)}")
        return {"messages": list(msgs), "total_unread": len(msgs), "demo_mode": True}
    try:
        svc = _get_gmail_service()
        resp = svc.users().messages().list(
            userId="me",
            q="in:anywhere is:unread",
            maxResults=min(max(1, max_results), 100),
        ).execute()

        raw_msgs = resp.get("messages", [])
        total    = resp.get("resultSizeEstimate", len(raw_msgs))
        messages = []

        for m in raw_msgs:
            try:
                full = svc.users().messages().get(
                    userId="me", id=m["id"],
                    format="metadata",
                    metadataHeaders=["From", "Subject", "Date"],
                ).execute()

                frm     = _header(full, "From")
                subject = _header(full, "Subject")
                date    = _header(full, "Date")
                snippet = full.get("snippet", "")[:150]

                # Light attachment check (metadata only)
                has_att = any(
                    p.get("filename")
                    for p in full.get("payload", {}).get("parts", [])
                )
                att_names = [
                    p["filename"]
                    for p in full.get("payload", {}).get("parts", [])
                    if p.get("filename")
                ]

                messages.append({
                    "id":               m["id"],
                    "from":             frm,
                    "subject":          subject,
                    "date":             date,
                    "snippet":          snippet,
                    "has_attachments":  has_att,
                    "attachment_names": att_names,
                })
            except Exception as inner:
                logger.warning("gmail_list_unread: skip msg %s: %s", m["id"], inner)

        _log_action("POLL", "Gmail", "SUCCESS", f"count:{len(messages)},total_unread:{total}")
        return {"messages": messages, "total_unread": total}

    except ValueError as e:
        _log_action("POLL", "Gmail", "AUTH_MISSING", str(e)[:100])
        return {"error": "AUTH_MISSING", "detail": str(e), "messages": [], "total_unread": 0}
    except Exception as e:
        err_type = type(e).__name__
        detail   = str(e)[:200]
        if "invalid_grant" in detail.lower() or "token" in detail.lower():
            code = "AUTH_EXPIRED"
            # Auto-fall back to demo mode on auth failure
            logger.warning("gmail_list_unread: AUTH_EXPIRED -- falling back to DEMO_MODE")
            _log_action("POLL", "Gmail", "AUTH_EXPIRED_DEMO_FALLBACK", detail[:60])
            msgs = _DEMO_MESSAGES[:min(max_results, len(_DEMO_MESSAGES))]
            return {"messages": list(msgs), "total_unread": len(msgs), "demo_mode": True,
                    "auth_warning": "Using demo data: refresh token expired. Re-authenticate to use live Gmail."}
        elif "quota" in detail.lower() or "rate" in detail.lower():
            code = "RATE_LIMITED"
        else:
            code = "CONNECTION_ERROR"
        logger.error("gmail_list_unread: %s: %s", code, detail)
        _log_action("POLL", "Gmail", "FAIL", f"error:{code}")
        return {"error": code, "detail": detail, "messages": [], "total_unread": 0}


@mcp.tool()
def gmail_get_message(message_id: str) -> dict:
    """
    Get full message content by Gmail message ID.

    Args:
        message_id: Gmail message ID string.

    Returns dict with:
      - id, from, to, subject, date, body_text, body_html, attachments
    """
    _log_action("POLL", f"Gmail:{message_id}", "gmail_get_message", f"demo:{DEMO_MODE}")
    if DEMO_MODE or message_id.startswith("demo_"):
        demo = _DEMO_FULL.get(message_id)
        if demo:
            _log_action("POLL", f"Gmail:{message_id}", "DEMO_SUCCESS")
            return dict(demo, demo_mode=True)
        return {"error": "NOT_FOUND", "detail": f"Demo message {message_id} not found"}
    try:
        svc  = _get_gmail_service()
        full = svc.users().messages().get(
            userId="me", id=message_id, format="full"
        ).execute()

        payload    = full.get("payload", {})
        body_text  = _extract_body(payload)
        attachments = _extract_attachments(payload)

        result = {
            "id":          message_id,
            "from":        _header(full, "From"),
            "to":          _header(full, "To"),
            "subject":     _header(full, "Subject"),
            "date":        _header(full, "Date"),
            "body_text":   body_text,
            "body_html":   "",
            "attachments": attachments,
        }
        _log_action("POLL", f"Gmail:{message_id}", "SUCCESS",
                    f"subj:{result['subject'][:40]},att:{len(attachments)}")
        return result

    except ValueError as e:
        _log_action("POLL", f"Gmail:{message_id}", "AUTH_MISSING", str(e)[:100])
        return {"error": "AUTH_MISSING", "detail": str(e)}
    except Exception as e:
        detail = str(e)[:200]
        code   = "NOT_FOUND" if "404" in detail else "CONNECTION_ERROR"
        logger.error("gmail_get_message %s: %s: %s", message_id, code, detail)
        _log_action("POLL", f"Gmail:{message_id}", "FAIL", f"error:{code}")
        return {"error": code, "detail": detail}


@mcp.tool()
def gmail_send_message(to: str, subject: str, body: str) -> dict:
    """
    Send an email via the user's Gmail account.

    IMPORTANT: This tool MUST only be called by the email_sender skill
    AFTER approval_processor has marked the draft [APPROVED].

    Args:
        to:      Recipient email address.
        subject: Email subject line.
        body:    Plain text email body.

    Returns dict with:
      - success: bool
      - message_id: Gmail message ID if sent
      - thread_id: Gmail thread ID if sent
    """
    _log_action("SEND", f"Gmail:{to}", "gmail_send_message", f"subj:{subject[:40]}")
    if not to or not subject or not body:
        _log_action("SEND", f"Gmail:{to}", "FAIL", "error:MISSING_FIELDS")
        return {"success": False, "error": "MISSING_FIELDS",
                "detail": "to, subject, and body are all required"}

    try:
        svc = _get_gmail_service()

        # Build RFC 2822 message
        import email.mime.text
        msg        = email.mime.text.MIMEText(body, "plain", "utf-8")
        msg["To"]  = to
        msg["Subject"] = subject

        raw      = base64.urlsafe_b64encode(msg.as_bytes()).decode()
        sent     = svc.users().messages().send(userId="me", body={"raw": raw}).execute()
        msg_id   = sent.get("id", "")
        thread_id = sent.get("threadId", "")

        _log_action("SEND", f"Gmail:{to}", "SUCCESS",
                    f"msg_id:{msg_id},subj:{subject[:40]}")
        return {"success": True, "message_id": msg_id, "thread_id": thread_id}

    except ValueError as e:
        _log_action("SEND", f"Gmail:{to}", "AUTH_MISSING", str(e)[:100])
        return {"success": False, "error": "AUTH_MISSING", "detail": str(e)}
    except Exception as e:
        detail = str(e)[:200]
        if "invalid_grant" in detail.lower() or "token" in detail.lower():
            code = "AUTH_EXPIRED"
        elif "quota" in detail.lower() or "rate" in detail.lower():
            code = "RATE_LIMITED"
        elif "invalid" in detail.lower() and "recipient" in detail.lower():
            code = "INVALID_RECIPIENT"
        else:
            code = "SEND_FAILED"
        logger.error("gmail_send_message to=%s: %s: %s", to, code, detail)
        _log_action("SEND", f"Gmail:{to}", "FAIL", f"error:{code}")
        return {"success": False, "error": code, "detail": detail}


@mcp.tool()
def gmail_mark_read(message_id: str) -> dict:
    """
    Mark a Gmail message as read (removes UNREAD label).

    Args:
        message_id: Gmail message ID to mark as read.

    Returns dict with:
      - success: bool
    """
    _log_action("POLL", f"Gmail:{message_id}", "gmail_mark_read", f"demo:{DEMO_MODE or message_id.startswith('demo_')}")
    if DEMO_MODE or message_id.startswith("demo_"):
        _log_action("POLL", f"Gmail:{message_id}", "DEMO_MARKED_READ")
        return {"success": True, "demo_mode": True}
    try:
        svc = _get_gmail_service()
        svc.users().messages().modify(
            userId="me",
            id=message_id,
            body={"removeLabelIds": ["UNREAD"]},
        ).execute()
        _log_action("POLL", f"Gmail:{message_id}", "MARKED_READ")
        return {"success": True}

    except ValueError as e:
        _log_action("POLL", f"Gmail:{message_id}", "AUTH_MISSING", str(e)[:100])
        return {"success": False, "error": "AUTH_MISSING", "detail": str(e)}
    except Exception as e:
        detail = str(e)[:200]
        code   = "NOT_FOUND" if "404" in detail else "AUTH_EXPIRED" if "token" in detail.lower() else "CONNECTION_ERROR"
        logger.error("gmail_mark_read %s: %s: %s", message_id, code, detail)
        _log_action("POLL", f"Gmail:{message_id}", "FAIL", f"error:{code}")
        return {"success": False, "error": code, "detail": detail}


@mcp.tool()
def gmail_health_check() -> dict:
    """
    Verify Gmail MCP server is running and credentials are configured.

    Returns:
      - status: "ok" | "error"
      - credentials_configured: whether GMAIL_* env vars are set
      - server: "gmail_fastmcp"
      - timestamp: ISO timestamp
    """
    creds_ok = (
        bool(GMAIL_CLIENT_ID)
        and bool(GMAIL_CLIENT_SECRET)
        and bool(GMAIL_REFRESH_TOKEN)
        and not GMAIL_CLIENT_ID.startswith("your")
        and len(GMAIL_CLIENT_ID) > 8
    )
    return {
        "status":                  "ok",
        "credentials_configured":  creds_ok,
        "demo_mode":               DEMO_MODE,
        "server":                  "gmail_fastmcp",
        "tools":                   ["gmail_list_unread", "gmail_get_message",
                                    "gmail_send_message", "gmail_mark_read"],
        "note":                    (
            "Demo mode active: returns sample emails. "
            "Set real Gmail credentials in .env to use live inbox."
            if DEMO_MODE else
            "Live mode: uses real Gmail credentials from .env"
        ),
        "timestamp":               datetime.now().isoformat(),
    }


if __name__ == "__main__":
    logger.info("Gmail FastMCP server starting (stdio mode)")
    _log_action("START", "GmailMCP", "STARTING", "server:gmail_fastmcp")
    mcp.run(transport="stdio")
