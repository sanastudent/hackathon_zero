---
id: "033"
title: Facebook Instagram Playwright Integration Spec
stage: spec
date: 2026-02-26
surface: agent
model: claude-sonnet-4-6
feature: 004-fb-ig-playwright
branch: 004-fb-ig-playwright
user: User
command: /sp.specify
labels: ["social-media","playwright","facebook","instagram","gold-tier","spec"]
links:
  spec: specs/004-fb-ig-playwright/spec.md
  ticket: null
  adr: null
  pr: null
files:
  - specs/004-fb-ig-playwright/spec.md
  - specs/004-fb-ig-playwright/checklists/requirements.md
  - history/prompts/004-fb-ig-playwright/033-facebook-instagram-playwright-spec.spec.prompt.md
tests:
  - "SC-001: Setup completes in under 5 minutes per platform"
  - "SC-002: Draft appears in Plans/ within 60 seconds of content request"
  - "SC-003: Approved post published within 60 seconds"
  - "SC-004: Cross-platform planner produces 3 drafts within 90 seconds"
---

## Prompt

Implement Facebook and Instagram integration for Gold Tier Phase 2 using Playwright (exactly like WhatsApp automation).

**Context:** Silver Tier complete with LinkedIn (API), WhatsApp (Playwright), and 3 watchers. Gold Phase 1 (Odoo) complete. Now add Facebook + Instagram using same Playwright pattern as WhatsApp.

**Requirements:**

1. **Facebook MCP Server (Playwright-based):**
   - Create `.claude/facebook_mcp.py` (exact same pattern as `whatsapp_fastmcp.py`)
   - Session storage: `Secure/facebook_session/` (like WhatsApp)
   - Tools: `facebook_login()`, `facebook_create_post(text, image_path)`, `facebook_check_status()`
   - Setup script: `.claude/setup_facebook.ps1` (copy from WhatsApp setup)

2. **Instagram MCP Server (Playwright-based):**
   - Create `.claude/instagram_mcp.py` (exact same pattern as `whatsapp_fastmcp.py`)
   - Session storage: `Secure/instagram_session/`
   - Tools: `instagram_login()`, `instagram_create_post(image_path, caption)`, `instagram_check_status()`
   - Setup script: `.claude/setup_instagram.ps1`

3. **Watchers (like WhatsApp):**
   - `.claude/facebook_watcher.py` - monitor for post requests
   - `.claude/instagram_watcher.py` - monitor for post requests with images

4. **Agent Skills (following LinkedIn poster pattern):**
   - `.claude/skills/facebook_poster.md` - Mode 1 (Draft) and Mode 2 (Publish)
   - `.claude/skills/instagram_poster.md` - Mode 1 (Draft) and Mode 2 (Publish)
   - `.claude/skills/social_content_planner.md` - generate posts for all platforms

5. **Platform Limits:**
   - Facebook: 63,206 chars, 2-3 hashtags, casual tone
   - Instagram: 2,200 chars, 5-10 hashtags, emojis, requires image
   - LinkedIn: already working (3,000 chars, 3-5 hashtags)

6. **Approval Workflow:**
   - Same `Pending_Approval/` → `Approved/` → `Done/` pattern
   - Filename prefixes: `[APPROVED]_`, `[POSTED]_`, `[RETRY_FAILED]_`
   - Retry logic: once, then escalate (like WhatsApp)

7. **Dashboard Updates:**
   - Add to MCP Health: facebook, instagram servers
   - Add Social Media Status section
   - Update Gold Tier Progress to show Phase 2 in progress

8. **Edge Cases (like WhatsApp):**
   - Session expired → show "login pending" in dashboard
   - Image missing (IG) → error file in `Needs_Action/errors/`
   - Post failed → retry once, then `[RETRY_FAILED]_`

9. **Logging:**
   - Same format: `YYYY-MM-DD HH:MM:SS | ACTION | filename | STATUS | url:post_url`
   - Log to `Logs/actions.log`

**Success Criteria:**
- Setup scripts launch browser for one-time login
- Session saves in Secure/ folder
- Content request → draft in Plans/ within 60s
- Approved post → published within 60s
- Cross-platform planner creates 3 drafts (LinkedIn+FB+IG)
- All actions logged

**Technical Decisions:**
- Exact same Playwright pattern as WhatsApp
- Session persistence using persistent context
- No API keys needed - normal accounts work
- Twitter/X will be Phase 3

## Response snapshot

Created feature branch `004-fb-ig-playwright` and wrote the full specification at `specs/004-fb-ig-playwright/spec.md`.

**Spec covers:**
- 5 user stories (P1-P3) with acceptance scenarios and independent test descriptions
- 26 functional requirements across: Facebook MCP, Instagram MCP, setup scripts, watchers, skills, approval workflow, logging, dashboard
- 8 measurable, technology-agnostic success criteria
- Edge cases: character limit violation, missing image, browser launch failure, file collision, cross-platform session independence
- Key entities: Content Request, Post Draft, Approved Post, Session State, Action Log Entry
- Assumptions: no OAuth API keys, image required for Instagram, Twitter/X is Phase 3

**Quality checklist**: all 12 items pass — no NEEDS CLARIFICATION markers, no implementation details, scope bounded.

## Outcome

- Impact: Gold Tier Phase 2 spec complete — Facebook and Instagram Playwright automation fully defined, ready for planning
- Tests: 8 success criteria defined (SC-001 to SC-008)
- Files: specs/004-fb-ig-playwright/spec.md, specs/004-fb-ig-playwright/checklists/requirements.md
- Next prompts: `/sp.plan` to generate architecture plan, then `/sp.tasks` for implementation tasks
- Reflection: Existing WhatsApp pattern provides a very clean template — minimal architectural unknowns; main complexity is Instagram's image-required constraint

## Evaluation notes (flywheel)

- Failure modes observed: none — spec is clean with no unresolved markers
- Graders run and results (PASS/FAIL): requirements checklist PASS (12/12)
- Prompt variant (if applicable): sp.specify v1
- Next experiment: run /sp.plan to validate that the WhatsApp-mirrored architecture holds for both new platforms
