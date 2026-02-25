"""
Minimal Gmail API test script — diagnoses invalid_scope and invalid_grant errors.

Usage:
    python .claude/test_gmail_minimal.py

Requires: google-api-python-client google-auth
"""

import os
import sys
from pathlib import Path

# Load .env from project root
_PROJECT_ROOT = Path(__file__).parent.parent
_ENV_FILE = _PROJECT_ROOT / ".env"

if _ENV_FILE.exists():
    with open(_ENV_FILE, encoding="utf-8") as ef:
        for raw in ef:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            eq = line.find("=")
            if eq < 1:
                continue
            k = line[:eq].strip()
            v = line[eq + 1:].strip().strip('"').strip("'")
            if k and k not in os.environ:
                os.environ[k] = v

CLIENT_ID     = os.environ.get("GMAIL_CLIENT_ID", "")
CLIENT_SECRET = os.environ.get("GMAIL_CLIENT_SECRET", "")
REFRESH_TOKEN = os.environ.get("GMAIL_REFRESH_TOKEN", "")


def ok(msg): print(f"[OK] {msg}")
def fail(msg): print(f"[FAIL] {msg}"); sys.exit(1)
def info(msg): print(f"[INFO] {msg}")


def main():
    print("=" * 60)
    print("Gmail Minimal API Test")
    print("=" * 60)

    # Step 1: Check credentials are present
    if not CLIENT_ID or CLIENT_ID.startswith("your"):
        fail("GMAIL_CLIENT_ID not set in .env")
    if not CLIENT_SECRET or CLIENT_SECRET.startswith("your"):
        fail("GMAIL_CLIENT_SECRET not set in .env")
    if not REFRESH_TOKEN or REFRESH_TOKEN.startswith("your"):
        fail("GMAIL_REFRESH_TOKEN not set in .env")

    info(f"Client ID  : {CLIENT_ID[:20]}...")
    info(f"Refresh token length: {len(REFRESH_TOKEN)}")
    ok("Credentials present in .env")

    # Step 2: Import google libraries
    try:
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request
        ok("google-auth library imported")
    except ImportError as e:
        fail(f"Missing library: {e}\nRun: pip install google-auth google-api-python-client")

    # Step 3: Test with the ORIGINAL scopes (likely causing invalid_scope)
    print()
    info("--- Test 1: Scopes currently in gmail_watcher.py ---")
    scopes_watcher = [
        "https://www.googleapis.com/auth/gmail.modify",
        "https://www.googleapis.com/auth/gmail.readonly",
    ]
    _test_credentials(Credentials, Request, scopes_watcher, "gmail_watcher.py scopes")

    # Step 4: Test with gmail_fastmcp.py scopes
    print()
    info("--- Test 2: Scopes currently in gmail_fastmcp.py ---")
    scopes_fastmcp = [
        "https://www.googleapis.com/auth/gmail.modify",
        "https://www.googleapis.com/auth/gmail.readonly",
        "https://www.googleapis.com/auth/gmail.send",
    ]
    _test_credentials(Credentials, Request, scopes_fastmcp, "gmail_fastmcp.py scopes")

    # Step 5: Test with the recommended fix scope
    print()
    info("--- Test 3: Recommended fix — https://mail.google.com/ ---")
    scopes_fix = ["https://mail.google.com/"]
    success = _test_credentials(Credentials, Request, scopes_fix, "full access scope (fix)")

    print()
    print("=" * 60)
    if success:
        ok("FIX CONFIRMED: Use scopes=['https://mail.google.com/'] in both files")
    else:
        print("[INFO] All scope variants failed — refresh token may be revoked.")
        print("[INFO] Run the OAuth flow again to generate a new GMAIL_REFRESH_TOKEN.")
        print("[INFO] See Logs/gmail_diagnosis_report.md Fix C for instructions.")
    print("=" * 60)


def _test_credentials(Credentials, Request, scopes, label):
    """Try to refresh a credential set and make a test API call. Returns True on success."""
    from google.auth.exceptions import RefreshError
    try:
        creds = Credentials(
            token=None,
            refresh_token=REFRESH_TOKEN,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=CLIENT_ID,
            client_secret=CLIENT_SECRET,
            scopes=scopes,
        )
        ok(f"Credentials object built ({label})")

        request = Request()
        creds.refresh(request)
        ok(f"Token refresh succeeded ({label})")
        info(f"  Access token (first 20 chars): {(creds.token or '')[:20]}...")
        info(f"  Scopes granted: {creds.scopes}")

        # Make a simple API call
        from googleapiclient.discovery import build
        svc = build("gmail", "v1", credentials=creds, cache_discovery=False)
        result = svc.users().messages().list(
            userId="me", q="in:inbox is:unread", maxResults=1
        ).execute()
        count = result.get("resultSizeEstimate", 0)
        ok(f"API call succeeded — approximately {count} unread messages ({label})")
        return True

    except Exception as e:
        err = str(e)
        if "invalid_scope" in err:
            print(f"[FAIL] invalid_scope with '{label}' — scope mismatch with refresh token")
        elif "invalid_grant" in err:
            print(f"[FAIL] invalid_grant with '{label}' — refresh token expired/revoked")
        elif "invalid_client" in err:
            print(f"[FAIL] invalid_client — CLIENT_ID/SECRET mismatch with token issuer")
        else:
            print(f"[FAIL] Unexpected error with '{label}': {err[:120]}")
        return False


if __name__ == "__main__":
    main()
