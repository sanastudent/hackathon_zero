---
id: "054"
title: Twitter/X Integration Architecture Plan
stage: plan
date: 2026-03-04
surface: agent
model: claude-sonnet-4-6
feature: twitter-integration
branch: 005-twitter-integration
user: User
command: /sp.plan
labels: ["twitter", "mcp", "gold-tier", "phase-3", "plan", "tweepy", "oauth", "architecture"]
links:
  spec: specs/005-twitter-integration/spec.md
  ticket: "null"
  adr: "null"
  pr: "null"
files:
  - specs/005-twitter-integration/plan.md
  - specs/005-twitter-integration/research.md
  - specs/005-twitter-integration/data-model.md
  - specs/005-twitter-integration/quickstart.md
  - specs/005-twitter-integration/contracts/twitter-mcp-tools.md
tests:
  - "null"
---

## Prompt

/sp.plan

(No arguments — operates on current branch 005-twitter-integration and its spec.md)

## Response snapshot

Generated full implementation plan for Twitter/X Integration (Gold Tier Phase 3). All five plan artifacts written.

**Key architectural decisions:**
1. Tweepy (v4.x) as Twitter API client — OAuth 1.0a user context (4 credentials), no browser/Playwright needed
2. Two Tweepy client objects: `tweepy.Client` (API v2, tweets/mentions) + `tweepy.API` (v1.1, media upload)
3. Media upload is two-step: v1.1 `media/upload` → get `media_id` → attach to v2 tweet creation
4. Rate limit strategy: Free tier = 50 tweets/month; catch `TooManyRequests`, defer to next cycle (no hammering)
5. Mention polling opt-in (`TWITTER_MENTION_POLLING=false` default) — may require Basic API tier

**Pattern alignment**: All components mirror existing project patterns exactly:
- `twitter_mcp.py` → `gmail_fastmcp.py` (API-based auth, same FastMCP structure)
- `twitter_watcher.py` → `facebook_watcher.py` (polling loop, dedupe JSON, dual glob/iterdir for Windows brackets)
- `twitter_poster.md` → `facebook_poster.md` (Mode 1 Draft + Mode 2 Publish)
- `.mcp.json` entry → same as gmail/facebook/instagram entries

**Constitution check**: All 5 principles PASS. No violations.

**Implementation sequence**: A (MCP server) → B (watcher) → C (skills) → D (dashboard) → E (mention monitoring, optional)

## Outcome

- ✅ Impact: Complete architecture plan for Twitter/X integration. 5 artifacts generated covering research, data model, MCP tool contracts, quickstart, and main plan. CLAUDE.md updated with Tweepy dependency.
- 🧪 Tests: No code tests yet. Plan validated against all 5 constitution principles — all PASS.
- 📁 Files: plan.md, research.md, data-model.md, quickstart.md, contracts/twitter-mcp-tools.md, CLAUDE.md (updated by agent-context script)
- 🔁 Next prompts: `/sp.tasks` to generate implementation task list; then `/sp.implement` to build the components.
- 🧠 Reflection: Twitter is fundamentally different from FB/IG (API tokens vs Playwright sessions) — this is the most important architectural distinction. No Secure/ session directory needed. Simpler and more reliable.

## Evaluation notes (flywheel)

- Failure modes observed: None — setup-plan.ps1 ran cleanly; update-agent-context.ps1 ran cleanly.
- Graders run and results (PASS/FAIL): Constitution gate — all 5 principles PASS. No violations.
- Prompt variant (if applicable): sp.plan v1
- Next experiment: Confirm Twitter API Free tier allows posting before /sp.implement; user should run twitter_check_status after credential setup to verify tier capabilities.
