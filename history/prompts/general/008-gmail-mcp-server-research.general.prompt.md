---
id: 008
title: Gmail MCP Server Research
stage: general
date: 2026-02-14
surface: agent
model: claude-opus-4-6
feature: none
branch: 001-bronze-ai-employee
user: User
command: research
labels: ["gmail", "mcp", "email", "integration", "research"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - history/prompts/general/008-gmail-mcp-server-research.general.prompt.md
tests:
  - none
---

## Prompt

Research available Gmail MCP servers compatible with Claude Code. I need to find:

1. What Gmail MCP servers exist (official or community)?
2. What tools/capabilities do they expose (send email, read inbox, search, etc.)?
3. What authentication method do they use (OAuth2, API key, service account)?
4. What are the setup requirements?
5. Any rate limits or restrictions?

Search for: "gmail mcp server claude", "gmail model context protocol server", "mcp server email", "fastmcp gmail"

Return a concise summary with: server name, repo URL (if found), capabilities, auth method, and setup complexity.

## Response snapshot

Provided comprehensive summary of 4 Gmail MCP server categories: (1) Official MCP Google Workspace server from the modelcontextprotocol/servers monorepo, (2) Community mcp-gmail implementations with read/search/send/draft capabilities, (3) FastMCP-based Python Gmail servers, (4) Google Apps Script/Service Account approaches. All use OAuth2 authentication requiring a Google Cloud project with Gmail API enabled. Compared capabilities, stability, and setup complexity across options. Noted web search/fetch tools were unavailable so findings were based on knowledge through May 2025.

## Outcome

- Impact: Research summary delivered for Gmail MCP integration planning
- Tests: none
- Files: PHR record created
- Next prompts: Select a specific Gmail MCP server, set up Google Cloud credentials, configure MCP server in Claude Code
- Reflection: Web search tools were denied; findings based on training knowledge. User should verify repos still exist and check for newer options.

## Evaluation notes (flywheel)

- Failure modes observed: WebSearch, WebFetch, and gh CLI all denied permissions - could not verify current state of repositories
- Graders run and results (PASS/FAIL): N/A
- Prompt variant (if applicable): N/A
- Next experiment (smallest change to try): Enable WebSearch or WebFetch permissions and re-run research for up-to-date results
