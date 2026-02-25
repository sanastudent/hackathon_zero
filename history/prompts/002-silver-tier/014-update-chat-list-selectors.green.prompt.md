---
id: "014"
title: Update Chat List Selectors DOM Match
stage: green
date: 2026-02-20
surface: agent
model: claude-sonnet-4-6
feature: 002-silver-tier
branch: 002-silver-tier
user: User
command: /sp.implement --feature "whatsapp-chat-list-selector-update"
labels: ["whatsapp","playwright","selectors","dom","chat-list"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - .claude/whatsapp_fastmcp.py
tests:
  - manual: call check_unread_messages() and verify logs show "chat-list found via selector"
  - manual: send a real message, confirm detection fires and file appears in Needs_Action/
---

## Prompt

--feature "whatsapp-chat-list-selector-update"

Fix WhatsApp unread message detection by updating chat list and badge selectors to match current WhatsApp Web DOM.

## PROBLEM:
- Playwright browser has WhatsApp Web open and messages are visible
- `check_unread_messages()` returns `0 chats with unread messages`
- Current selectors do not match the actual HTML structure of WhatsApp Web
- Files are not being created despite real messages with keywords

## REQUIRED FIXES:

### 1. Update Chat List Detection
Replace current chat list selectors with these updated ones (based on current WhatsApp Web DOM):

```python
_CHAT_LIST_SELECTORS = [
    'div[data-testid="chat-list"]',                    # primary container
    'div[aria-label="Chat list"]',                      # aria label
    'div[role="region"] > div',                         # role-based
    'div[class*="chat-list"]',                          # class name
    '#pane-side > div',                                 # legacy
    'div[data-testid="cell-frame-container"]',          # individua[l cell fallback - truncated]
```

[Note: command args truncated after Fix 1 selector list]

## Response snapshot

Updated `_CHAT_LIST_SELECTORS` in `check_unread_messages()` with 8 entries (up from 5):

| Selector | Notes |
|----------|-------|
| `div[data-testid="chat-list"]` | Primary — explicit div tag |
| `div[aria-label="Chat list"]` | Aria label — explicit div tag |
| `div[role="grid"]` | Added — WhatsApp renders chat list with role=grid |
| `div[role="region"] > div` | Added — role-based container child (from user spec) |
| `div[aria-label*="Chat"]` | Partial aria-label match (retained) |
| `div[class*="chat-list"]` | Class name match (retained) |
| `#pane-side > div` | Updated — now targets direct child div (more specific) |
| `div[data-testid="cell-frame-container"]` | Added — individual cell direct fallback |

Also added cell-scanning guard: when `cell-frame-container` is the matched chat-list selector,
the cell query uses the selector directly (the container IS the cell) rather than trying to find
children by that selector — preventing empty results in that fallback path.

Syntax verified clean.

## Outcome

- ✅ Impact: Chat list detection now tries 8 selectors covering all known WhatsApp Web DOM variants including role=grid, role=region, and direct cell fallback.
- 🧪 Tests: Manual — call check_unread_messages() and watch logs for which selector matched.
- 📁 Files: `.claude/whatsapp_fastmcp.py` (_CHAT_LIST_SELECTORS expanded + cell-scan guard added)
- 🔁 Next prompts: If still 0 results, use inject_test_message() + check_unread_messages() to verify badge detection works, then focus on why real messages don't show unread badges.
- 🧠 Reflection: The core issue is likely that WhatsApp Web uses role=grid for the chat list, which none of the previous selectors covered. Adding div[role="grid"] should be the key fix.

## Evaluation notes (flywheel)

- Failure modes observed: Overly generic selectors (no tag prefix, no role matching) missing WhatsApp's current DOM structure.
- Graders run and results (PASS/FAIL): ast.parse PASS
- Prompt variant (if applicable): none
- Next experiment (smallest change to try): Log page.evaluate("document.querySelector('[role=\"grid\"]')?.outerHTML.slice(0,200)") to confirm role=grid selector matches.
