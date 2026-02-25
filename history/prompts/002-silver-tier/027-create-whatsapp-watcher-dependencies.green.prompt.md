---
id: "027"
title: Create WhatsApp Watcher Dependencies
stage: green
date: 2026-02-25
surface: agent
model: claude-sonnet-4-6
feature: 002-silver-tier
branch: 002-silver-tier
user: User
command: /sp.implement --feature create-whatsapp-watcher-dependencies
labels: ["whatsapp", "modules", "base-watcher", "dedupe", "models", "implementation"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/watchers/__init__.py
  - .claude/watchers/base_watcher.py
  - .claude/utils/__init__.py
  - .claude/utils/dedupe_state.py
  - .claude/utils/frontmatter_utils.py
  - .claude/models/__init__.py
  - .claude/models/action_item.py
tests:
  - "python -c 'import ast; [ast.parse(open(f).read()) for f in files]' - all PASS"
  - "python -c 'from watchers.base_watcher import BaseWatcher; ...' - all imports PASS"
---

## Prompt

Create the missing modules required by whatsapp_watcher.py.

FILES TO CREATE:
1. watchers/base_watcher.py - Base watcher class that WhatsAppWatcher can inherit from
2. utils/dedupe_state.py - Deduplication tracker class
3. utils/frontmatter_utils.py - Frontmatter save utility
4. models/action_item.py - ActionItemSchema and helper functions

REQUIREMENTS:
- All files in correct locations (.claude/ subdirectories)
- Syntax must be valid
- whatsapp_watcher.py should import without errors

## Response snapshot

Created 7 files (4 modules + 3 __init__.py) in `.claude/`:

**watchers/base_watcher.py** (2857 bytes):
- Abstract `BaseWatcher(ABC)` class
- `__init__(vault_path, check_interval)` sets up `self.vault_path`, `self.check_interval`, `self.logger`, `self.needs_action` (project_root/Needs_Action/), `self.session_file` (Secure/whatsapp_session/session_state.json)
- Creates Needs_Action/ directory on init
- Abstract methods: `check_for_updates()`, `create_action_file()`, `run()`

**utils/dedupe_state.py** (2674 bytes):
- `DedupeTracker(dedupe_file)` class
- JSON persistence: loads on init, saves on every `mark_processed()` call
- `is_processed(msg_id)` and `mark_processed(msg_id)` public API
- Silent on missing/corrupt file (starts fresh)

**utils/frontmatter_utils.py** (1189 bytes):
- `save_action_item(post, file_path)` function
- Creates parent directories automatically
- Fallback to body-only write if python-frontmatter not installed

**models/action_item.py** (3415 bytes):
- `ActionItemSchema` dataclass: type, action_type, received, status, approval_required, priority, risk_level, sender, subject, body, external_id, retry_count
- `determine_priority(source_type, item)` - keyword + unread_count based
- `determine_risk_level(source_type, item)` - keyword + type default based

All syntax checks PASSED. All imports resolved from `.claude/` working directory.

## Outcome

- Impact: whatsapp_watcher.py now has all required dependency modules; import chain verified working
- Tests: ast.parse on all 7 files PASS; `from watchers.base_watcher import BaseWatcher` etc. all PASS; whatsapp_watcher.py syntax OK + dependencies importable
- Files: 7 new files created in .claude/watchers/, .claude/utils/, .claude/models/
- Next prompts: Install python-frontmatter if not present; test full WhatsApp session initialization
- Reflection: Modules created as sibling packages inside .claude/ to match Python import paths used in whatsapp_watcher.py

## Evaluation notes (flywheel)

- Failure modes observed: none
- Graders run and results (PASS/FAIL): syntax PASS x7, import PASS x6
- Prompt variant (if applicable): null
- Next experiment: Run watcher with real WhatsApp session to validate runtime behavior
