---
id: "053"
title: Twitter/X Integration Spec
stage: spec
date: 2026-03-04
surface: agent
model: claude-sonnet-4-6
feature: twitter-integration
branch: 005-twitter-integration
user: User
command: /sp.specify
labels: ["twitter", "mcp", "gold-tier", "phase-3", "spec", "approval-workflow"]
links:
  spec: specs/005-twitter-integration/spec.md
  ticket: "null"
  adr: "null"
  pr: "null"
files:
  - specs/005-twitter-integration/spec.md
  - specs/005-twitter-integration/checklists/requirements.md
tests:
  - "null"
---

## Prompt

--tier gold --phase 3 --feature "twitter-integration"

## Twitter/X Integration Requirements:

### 1. Twitter MCP Server
- Create twitter_mcp.py using FastMCP
- Implement tools:
  * `twitter_post(text, media_path=None)` → post tweet with optional image
  * `twitter_timeline(count=10)` → get recent tweets
  * `twitter_search(query, count=5)` → search tweets
  * `twitter_check_status()` → verify credentials

### 2. Twitter Authentication
- OAuth 2.0 with Bearer token
- Store in .env: TWITTER_API_KEY, TWITTER_API_SECRET, TWITTER_ACCESS_TOKEN, TWITTER_ACCESS_SECRET
- Optional: Use Tweepy library

### 3. Twitter Watcher
- twitter_watcher.py monitors for:
  * Needs_Action/twitter_*.md files
  * Approved tweets → auto-publish
  * Mentions detection (optional)

### 4. Agent Skills
- twitter_poster.md — Mode 1 (Draft) + Mode 2 (Publish)
- twitter_summarizer.md — Generate tweet summaries from content

### 5. Approval Workflow
- Draft tweets → Pending_Approval/
- On approval → auto-post
- Log all actions

### 6. Dashboard Integration
- Show last tweet
- Account status
- Pending tweets count

## Response snapshot

Created feature branch `005-twitter-integration` and wrote full specification at `specs/005-twitter-integration/spec.md`.

Spec covers:
- 5 prioritised user stories (P1: publish approved tweet, P2: draft content + dashboard, P3: summarizer + mentions)
- 23 functional requirements across connection, publishing, watcher, skills, approval workflow, and dashboard
- 9 measurable success criteria (all technology-agnostic)
- 7 edge cases (rate limits, missing image, character overflow, auth revocation, etc.)
- Key entities: Content Request, Tweet Draft, Approved Tweet, Published Tweet Record, Mention Notification, Action Log Entry
- Assumptions documented: Twitter API tier, 280-char limit, single-image scope, existing directory scaffold

Spec quality checklist: all items pass. Ready for `/sp.plan`.

## Outcome

- ✅ Impact: Full Twitter/X Integration specification created for Gold Tier Phase 3; branch 005-twitter-integration established; spec and quality checklist written.
- 🧪 Tests: No code tests; spec validated against requirements.md quality checklist — all items pass.
- 📁 Files: specs/005-twitter-integration/spec.md, specs/005-twitter-integration/checklists/requirements.md
- 🔁 Next prompts: `/sp.plan` to generate architecture plan; `/sp.tasks` to generate implementation task list.
- 🧠 Reflection: Twitter/X uses API-based auth (not Playwright browser sessions) — this is a significant architectural difference from Facebook/Instagram that must be highlighted in the plan.

## Evaluation notes (flywheel)

- Failure modes observed: create-new-feature.ps1 had a positional parameter error but the branch and directory were still created correctly; spec was written manually.
- Graders run and results (PASS/FAIL): requirements.md checklist — all items PASS
- Prompt variant (if applicable): sp.specify v1
- Next experiment: Verify that Twitter API v2 free tier supports all required operations before /sp.plan; may need to document API tier dependency as a risk.
