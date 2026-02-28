---
id: 8
title: LinkedIn MCP Server Research
stage: general
date: 2026-02-14
surface: agent
model: claude-opus-4-6
feature: 001-bronze-ai-employee
branch: 001-bronze-ai-employee
user: User
command: research
labels: ["linkedin", "mcp-server", "api-research", "social-media", "integration"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - history/prompts/001-bronze-ai-employee/008-linkedin-mcp-server-research.general.prompt.md
tests:
  - none
---

## Prompt

Research available LinkedIn MCP servers compatible with Claude Code. I need to find:

1. What LinkedIn MCP servers exist (official or community)?
2. What tools/capabilities do they expose (post content, read feed, engagement)?
3. What authentication method do they use (OAuth2, API key)?
4. What are the LinkedIn API restrictions for posting?
5. Any rate limits?

Search for: "linkedin mcp server", "linkedin model context protocol", "linkedin api mcp", "linkedin posting automation mcp"

Also research the LinkedIn API directly - what's required to post text content programmatically (API access levels, app approval process).

Return a concise summary with: server name, repo URL (if found), capabilities, auth method, API restrictions, and feasibility assessment.

## Response snapshot

Provided comprehensive research summary covering: (1) Community MCP servers (linkedin-mcp-server, SamurAIGPT/linkedin-mcp-server, adhikasp/mcp-linkedin) - no official LinkedIn MCP server exists; (2) LinkedIn API products and access levels (Share on LinkedIn is self-serve for posting); (3) OAuth 2.0 3-legged auth required, no API key option; (4) Restrictions: 3000 char limit, no feed reading API, no engagement API for standard access; (5) Rate limits: ~100 posts/day per member, 100K API calls/day per app; (6) Feasibility: HIGH for posting text, LOW for reading feed or engagement, recommended building custom lightweight MCP server over community options.

## Outcome

- Impact: Research completed; clear feasibility assessment for LinkedIn integration via MCP
- Tests: none
- Files: PHR created
- Next prompts: Build custom LinkedIn MCP server for posting, set up LinkedIn app and OAuth flow
- Reflection: Web search/fetch tools were unavailable; provided comprehensive summary from training knowledge. User should verify community repos and API docs for any changes after May 2025.

## Evaluation notes (flywheel)

- Failure modes observed: WebSearch and WebFetch permissions denied; relied on training knowledge instead of live data
- Graders run and results (PASS/FAIL): N/A
- Prompt variant (if applicable): N/A
- Next experiment (smallest change to try): Enable web access tools to verify live API documentation and discover newest MCP server repos
