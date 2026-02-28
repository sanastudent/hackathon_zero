---
id: 001
title: Gmail scan all folders fix
stage: green
date: 2026-02-23
surface: agent
model: claude-sonnet-4-6
feature: gmail-scan-all-folders
branch: 002-silver-tier
user: User
command: /sp.implement --feature "gmail-scan-all-folders"
labels: ["gmail","watcher","fix","all-folders"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/gmail_fastmcp.py
  - .claude/watcher.ps1
tests:
  - Manual: verify unread emails in Promotions/Social/Updates are detected on next poll
---

## Prompt

--feature "gmail-scan-all-folders"

## PROBLEM:
Gmail watcher only scans INBOX, but emails may be in Promotions/Social/Updates folders.

## FIX:
Update watcher.ps1 Gmail query to include all folders:
- Add query: "in:anywhere is:unread" instead of just "unread"
- Or use: "label:^CATEGORY_PROMOTIONS OR label:^CATEGORY_SOCIAL OR label:^CATEGORY_UPDATES OR in:inbox is:unread"

## Response snapshot

Two targeted changes made:

1. **`gmail_fastmcp.py` line 282–286**: Changed Gmail API call from `labelIds=["INBOX", "UNREAD"]` to `q="in:anywhere is:unread"`. This removes the INBOX restriction so the query now scans all folders (Inbox, Promotions, Social, Updates, Spam, etc.) for unread messages.

2. **`watcher.ps1` line 293**: Updated the "0 messages" debug hint from "ensure email is UNREAD and in INBOX" to "scans all folders: Inbox, Promotions, Social, Updates" to match the new behaviour.

## Outcome

- ✅ Impact: Gmail polling now finds unread messages in Promotions, Social, Updates, and any other label — not just INBOX
- 🧪 Tests: Manual — send a test email that lands in Promotions/Social; confirm it appears in next poll cycle
- 📁 Files: .claude/gmail_fastmcp.py, .claude/watcher.ps1
- 🔁 Next prompts: Test with a real email in Promotions tab; optionally add a `q` filter to exclude Spam/Trash if too noisy
- 🧠 Reflection: Root cause was `labelIds=["INBOX","UNREAD"]` — Gmail API label filter is AND-based, so INBOX+UNREAD = INBOX only. Using `q="in:anywhere is:unread"` is the correct Gmail search syntax for all-folder unread scanning.

## Evaluation notes (flywheel)

- Failure modes observed: none — straightforward 1-line fix in gmail_fastmcp.py
- Graders run and results (PASS/FAIL): manual testing pending
- Prompt variant (if applicable): none
- Next experiment: if Spam/Trash noise is an issue, use `q="in:anywhere is:unread -in:spam -in:trash"`
