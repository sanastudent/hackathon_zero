---
id: "041"
title: Fix Docker WSL Corruption Script
stage: green
date: 2026-02-27
surface: agent
model: claude-sonnet-4-6
feature: fix-docker-wsl-corruption
branch: 004-fb-ig-playwright
user: User
command: "/sp.implement --feature fix-docker-wsl-corruption"
labels: ["docker","wsl","powershell","fix","infrastructure"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/fix_docker.ps1
tests:
  - Manual: Run as Administrator, verify docker ps succeeds after execution
---

## Prompt

/sp.implement --feature "fix-docker-wsl-corruption"

PROBLEM: Docker Desktop installed but won't open. Clicking icon does nothing. Error when trying docker ps: "request returned 500 Internal Server Error for API route and version"

ROOT CAUSE: WSL 2 docker-desktop and docker-desktop-data distributions are corrupted or stuck.

REQUIRED FIXES: Create .claude/fix_docker.ps1 with 9 steps: kill Docker processes, shutdown WSL, check WSL status, unregister corrupted distributions, clean Docker AppData, restart LxssManager, update WSL, start Docker Desktop, wait and verify.

## Response snapshot

Created `.claude/fix_docker.ps1` (95 lines) with all 9 repair steps:
1. Kill Docker Desktop, com.docker.service, dockerd, docker processes
2. wsl --shutdown with 3s settle wait
3. wsl --list --verbose status display
4. wsl --unregister docker-desktop and docker-desktop-data (graceful skip if not found)
5. Remove $env:LOCALAPPDATA\Docker recursively
6. net stop/start LxssManager with status verification
7. wsl --update --web-download
8. Start-Process Docker Desktop.exe with existence check
9. 30s wait then docker ps verification with diagnostic hints on failure

ASCII-only characters used throughout to avoid PS 5.1 Win10 encoding issues.

## Outcome

- Impact: Provides a repeatable, safe Administrator script to repair Docker Desktop / WSL 2 corruption in one run
- Tests: Manual only - run as Administrator, confirm docker ps exits 0 after 30s wait
- Files: .claude/fix_docker.ps1 (created)
- Next prompts: Run the script as Administrator; if Docker still fails, check WSL Integration settings or reinstall Docker Desktop
- Reflection: No spec/tasks.md existed for this feature - implemented directly from inline spec in command args. ASCII-only PS1 per memory note.

## Evaluation notes (flywheel)

- Failure modes observed: None during creation; script includes graceful error handling for missing distros and missing Docker exe
- Graders run and results (PASS/FAIL): N/A (infrastructure fix script)
- Prompt variant (if applicable): Direct inline spec via /sp.implement args
- Next experiment: If 30s is insufficient wait time, increase to 60s or add polling loop
