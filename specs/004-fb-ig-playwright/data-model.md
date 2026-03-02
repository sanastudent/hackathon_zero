# Data Model: Facebook & Instagram Playwright Integration

**Phase 1 output** | **Branch**: `004-fb-ig-playwright`

---

## Entities

### 1. ContentRequest

A markdown file dropped in `Needs_Action/` to request a post draft.

**File pattern**: `Needs_Action/<platform>_<topic-slug>.md`

**Fields**:

| Field | Type | Required | Validation |
|-------|------|----------|-----------|
| `topic` | string | Yes | Non-empty |
| `key_points` | string[] | No | Optional bullet list |
| `target_audience` | string | No | Defaults to "general audience" |
| `tone` | enum | No | "casual" (FB) / "visual" (IG) — platform default applied if absent |
| `image_path` | string | **Yes for Instagram** | Must be resolvable absolute or vault-relative path |

**State**: Read-once — watcher moves to `Needs_Action/processed/` after draft created

**Platform detection**: derived from filename prefix (`facebook_*` vs `instagram_*`)

---

### 2. PostDraft

A markdown file in `Plans/` containing the generated post text and metadata.

**File pattern**: `Plans/<platform>_<topic-slug>.md`

**Fields**:

| Field | Type | Platform | Validation |
|-------|------|----------|-----------|
| `post_content` | string | Both | Non-empty; within platform character limit |
| `platform` | enum | Both | `facebook` \| `instagram` |
| `character_count` | int | Both | ≤ 63,206 (FB) \| ≤ 2,200 (IG) |
| `hashtag_count` | int | Both | 2–3 (FB) \| 5–10 (IG) |
| `has_cta` | bool | Both | Must be true |
| `tone` | string | Both | "conversational" (FB) \| "visual/emoji" (IG) |
| `image_path` | string | Instagram only | Path to image file; required for IG |
| `source_request` | string | Both | Original `Needs_Action/` filename |

**Validation rules**:
- Facebook: 0 ≤ character_count ≤ 63,206
- Instagram: 0 ≤ character_count ≤ 2,200; image_path MUST be non-empty
- Both: hashtag_count within platform range; has_cta = true

---

### 3. ApprovedPost

A markdown file in `Pending_Approval/` that the human has reviewed and prefixed with `[APPROVED]_`.

**File pattern**: `Pending_Approval/[APPROVED]_<platform>_<topic-slug>.md`

**State transitions**:
```
Plans/<platform>_<topic>.md
    ↓ (human approval_processor)
Pending_Approval/[APPROVED]_<platform>_<topic>.md
    ↓ (watcher detects [APPROVED] prefix → calls MCP publish tool)
    ├── SUCCESS → Done/[POSTED]_<platform>_<topic>.md
    ├── RETRY_FAIL → Pending_Approval/[RETRY_FAILED]_<platform>_<topic>.md
    └── RATE_LIMITED → Pending_Approval/[RATE_LIMITED]_<platform>_<topic>.md
```

**Additional fields added on publish**:

| Field | Type | Added by |
|-------|------|----------|
| `posted_at` | ISO datetime | MCP server |
| `post_url` | string | MCP server (FB returns URL; IG returns profile URL) |
| `status` | enum | `POSTED` \| `RETRY_FAILED` \| `RATE_LIMITED` |

---

### 4. SessionState

A JSON file persisted to disk by Playwright's `storage_state()` method.

**File path**: `Secure/<platform>_session/session_state.json`

**Schema** (Playwright-native):
```json
{
  "cookies": [
    {
      "name": "c_user",
      "value": "...",
      "domain": ".facebook.com",
      "path": "/",
      "expires": 1800000000,
      "httpOnly": true,
      "secure": true,
      "sameSite": "None"
    }
  ],
  "origins": [
    {
      "origin": "https://www.facebook.com",
      "localStorage": []
    }
  ]
}
```

**Validity rules**:
- File size > 100 bytes
- Valid JSON
- At least 1 cookie with matching platform domain in `domain` field
- `launch_persistent_context(user_data_dir=session_dir)` automatically restores from the Chromium profile directory — `session_state.json` serves as the **backup/verification** copy

---

### 5. ActionLogEntry

A single line appended to `Logs/actions.log`.

**Format**: `YYYY-MM-DD HH:MM:SS | ACTION | TARGET | STATUS [| EXTRA]`

**ACTION values for this feature**:

| Action | Meaning |
|--------|---------|
| `FACEBOOK` | Facebook MCP server action |
| `INSTAGRAM` | Instagram MCP server action |
| `DRAFT` | Draft created by watcher/skill |
| `POST` | Publish attempt |
| `RETRY` | Retry after first failure |
| `ESCALATE` | Retry exhausted, human needed |
| `SECURITY` | Unapproved publish attempt blocked |
| `SESSION` | Session save/restore/expiry |
| `BROWSER` | Browser lifecycle event |

**Example entries**:
```
2026-02-26 10:00:00 | DRAFT | facebook_ai_post.md | SUCCESS
2026-02-26 10:01:00 | POST | [APPROVED]_facebook_ai_post.md | SUCCESS | url:https://www.facebook.com/posts/xyz
2026-02-26 10:05:00 | POST | [APPROVED]_instagram_launch.md | FAIL | error:network_timeout
2026-02-26 10:06:00 | RETRY | [APPROVED]_instagram_launch.md | FAIL | error:session_expired
2026-02-26 10:06:00 | ESCALATE | [APPROVED]_instagram_launch.md | NEEDS_HUMAN_REVIEW
```

---

## State Machine: Post Lifecycle

```
                    Content Request File
                    (Needs_Action/<platform>_*.md)
                              │
                   [Watcher: draft mode]
                              │
                        PostDraft File
                      (Plans/<platform>_*.md)
                              │
               [Human: approval_processor submit]
                              │
                  Pending_Approval/[AWAITING]_*.md
                              │
                 [Human: approval_processor approve]
                              │
                  Pending_Approval/[APPROVED]_*.md
                              │
            [Watcher: detects [APPROVED] prefix → MCP call]
                              │
               ┌──────────────┼──────────────────┐
               │              │                  │
          SUCCESS          FAIL (1st)       UNAPPROVED
               │              │                  │
          Done/          RETRY (60s)      Security Log
        [POSTED]_*.md         │
                         ┌────┴────┐
                         │         │
                      SUCCESS   FAIL (2nd)
                         │         │
                    Done/     Pending_Approval/
                  [POSTED]_   [RETRY_FAILED]_
                   *.md         *.md
```

---

## File Directory Structure

```
<project_root>/
├── .claude/
│   ├── facebook_mcp.py          # NEW: Facebook MCP server
│   ├── instagram_mcp.py         # NEW: Instagram MCP server
│   ├── facebook_watcher.py      # NEW: Facebook file watcher
│   ├── instagram_watcher.py     # NEW: Instagram file watcher
│   ├── setup_facebook.ps1       # NEW: Facebook one-time setup script
│   ├── setup_instagram.ps1      # NEW: Instagram one-time setup script
│   └── skills/
│       ├── facebook_poster.md   # NEW: Draft+Publish skill
│       ├── instagram_poster.md  # NEW: Draft+Publish skill (image-aware)
│       └── social_content_planner.md  # NEW: Cross-platform planner
├── Secure/
│   ├── facebook_session/        # NEW: Chromium profile + session_state.json
│   └── instagram_session/       # NEW: Chromium profile + session_state.json
├── Needs_Action/
│   ├── facebook_*.md            # Content requests (input)
│   └── instagram_*.md           # Content requests (input, image_path required)
├── Plans/
│   ├── facebook_*.md            # Post drafts
│   └── instagram_*.md           # Post drafts
├── Pending_Approval/
│   ├── [APPROVED]_facebook_*.md
│   └── [APPROVED]_instagram_*.md
├── Done/
│   ├── [POSTED]_facebook_*.md
│   └── [POSTED]_instagram_*.md
├── Logs/
│   ├── actions.log              (existing — append only)
│   ├── facebook_debug.log       # NEW: Facebook browser debug log
│   └── instagram_debug.log      # NEW: Instagram browser debug log
├── Dashboard.md                 # Updated: add FB/IG MCP Health rows + Social Media Status
└── .mcp.json                    # Updated: add facebook and instagram server entries
```
