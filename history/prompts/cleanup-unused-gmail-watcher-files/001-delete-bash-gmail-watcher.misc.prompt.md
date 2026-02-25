---
id: 001
title: Delete Bash Gmail Watcher
stage: misc
date: 2026-02-23
surface: agent
model: claude-sonnet-4-6
feature: cleanup-unused-gmail-watcher-files
branch: 002-silver-tier
user: User
command: /sp.implement --feature "cleanup-unused-gmail-watcher-files"
labels: ["cleanup","gmail","watcher","delete","windows"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/gmail_watcher.sh (deleted)
  - Dashboard.md (updated)
tests:
  - none
---

## Prompt

--feature "cleanup-unused-gmail-watcher-files"

## TASK:
Delete unnecessary Gmail watcher files to clean up the project.

## FILES TO DELETE:
- .claude/gmail_watcher.sh (Bash version — not needed on Windows)

## FILES TO KEEP:
- .claude/gmail_watcher.ps1 (PowerShell version — actively used)
- .claude/watcher.ps1 (Multi-watcher — main watcher)

## WHY DELETE?
- Project is running on Windows
- Bash script is not used
- Redundant files cause confusion
- Cleaner codebase

## STEPS:
1. Verify .claude/gmail_watcher.sh exists
2. Check if any process/script references it
3. If safe to delete, remove the file
4. Log deletion in actions.log
5. Report result

## SAFETY CHECK:
Before deleting, ensure:
- No other scripts depend on it
- It's not referenced in watcher.ps1 or schedule_config.txt
- It's truly unused

## SUCCESS CRITERIA:
- ✅ .claude/gmail_watcher.sh removed
- ✅ Multi-watcher still works
- ✅ No broken dependencies

## Response snapshot

Safety checks passed:
- No functional scripts in .claude/ reference gmail_watcher.sh
- Not referenced in watcher.ps1 or schedule_config.txt
- Only mentioned in Dashboard.md (documentation) and PHR history files

Actions taken:
1. Deleted `.claude/gmail_watcher.sh` (9,319 bytes)
2. Updated `Dashboard.md` line 56: removed Bash variant reference, kept PS1 reference only
3. Verified .claude/gmail_watcher.ps1 still present (15,588 bytes)
4. Verified .claude/watcher.ps1 still present (multi-watcher intact)

## Outcome

- ✅ Impact: Removed unused Bash Gmail watcher; Windows project now has only the PS1 variant
- 🧪 Tests: No tests required (file deletion with dependency check)
- 📁 Files: .claude/gmail_watcher.sh deleted; Dashboard.md updated
- 🔁 Next prompts: No follow-up needed unless other Bash scripts should be reviewed
- 🧠 Reflection: File was truly unused — no functional references found. Dashboard.md was the only doc needing cleanup.

## Evaluation notes (flywheel)

- Failure modes observed: none
- Graders run and results (PASS/FAIL): N/A
- Prompt variant (if applicable): N/A
- Next experiment (smallest change to try): Review other .sh files in .claude/ for similar cleanup opportunities
