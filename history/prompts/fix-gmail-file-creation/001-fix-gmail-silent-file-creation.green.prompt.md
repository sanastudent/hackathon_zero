---
id: 001
title: Fix Gmail Silent File Creation
stage: green
date: 2026-02-24
surface: agent
model: claude-sonnet-4-6
feature: fix-gmail-file-creation
branch: 002-silver-tier
user: User
command: /sp.implement --feature "fix-gmail-file-creation"
labels: ["gmail","watcher","bug-fix","file-creation","deduplication"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/gmail_watcher.py
tests:
  - python -m py_compile .claude/gmail_watcher.py
---

## Prompt

--feature "fix-gmail-file-creation"

## PROBLEM:
Gmail watcher detects 10 unread emails but no files created. Silent failure in create_action_file().

## FIX:
1. Add try/except around file creation with full error logging
2. Log filename being attempted
3. Check if Needs_Action/ folder is writable
4. Add fallback filename if sender name has invalid chars
5. Log success/failure for each email

## DEBUG:
After fix, run with DEBUG=true to see each step.

## Response snapshot

Applied 5 targeted fixes to `.claude/gmail_watcher.py`:

1. **Root cause fix — dedupe ordering**: `dedupe.mark_processed()` was called BEFORE `create_action_file()`, so any failed creation permanently silenced that email. Moved mark to AFTER successful file write. Failed emails are now retried on the next poll cycle.

2. **Windows filename sanitization**: Added `_sanitize_filename()` helper using `re.sub(r'[\\/:*?"<>|\x00-\x1f]', '', name)`. Senders with chars like `:`, `*`, `"`, `<>` in display names no longer produce invalid filenames. Falls back to `unknown_sender` if result is empty.

3. **Pre-flight writability check**: Added `os.access(str(self.needs_action), os.W_OK)` check at the top of `create_action_file()` before any file I/O, with explicit ERROR log if not writable.

4. **Explicit filename logging before write**: `logger.info("CREATE attempting: %s | sender=... | subject=...")` fires before `file_path.write_text()`, so failures at write time show the intended filename.

5. **Split exception handling with traceback**: Separated `OSError` from generic `Exception`; both paths call `traceback.format_exc()` for full stack traces in the log.

6. **Per-email run loop logging**: `run()` now checks `create_action_file()` return value, logs `Email OK` or `Email FAIL` per message, and summarises the poll cycle count.

7. **Bonus**: Removed redundant inline `import re as _re` (now top-level `import re`). Escaped `"` in YAML scalar fields (`sender`, `subject`) to prevent YAML parse errors.

## Outcome

- ✅ Impact: Gmail watcher will now retry failed emails, surface exact failure reason in logs, and not silently drop emails with special characters in sender names
- 🧪 Tests: `python -m py_compile .claude/gmail_watcher.py` → Syntax OK
- 📁 Files: .claude/gmail_watcher.py (modified)
- 🔁 Next prompts: Run watcher with DEBUG=true to observe per-email CREATE lines; check Logs/actions.log for any FAIL entries
- 🧠 Reflection: Critical ordering bug (dedupe before write) was the likely root cause of "10 detected, 0 created" — once an email failed to create its file the first time, it was permanently excluded from retries

## Evaluation notes (flywheel)

- Failure modes observed: Silent dedupe pre-marking; missing filename sanitization for Windows-invalid chars; missing traceback on exception
- Graders run and results (PASS/FAIL): syntax check PASS
- Prompt variant (if applicable): null
- Next experiment: Add a unit test that mocks `write_text` to raise OSError and verifies the email is NOT marked in dedupe, allowing retry
