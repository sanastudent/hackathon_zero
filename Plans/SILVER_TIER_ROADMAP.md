# Silver Tier Roadmap

**Status**: Planning (not started)
**Prerequisite**: Bronze Tier complete and stable

## Overview

Silver Tier adds external integrations and approval workflows while maintaining human oversight.

## New Capabilities

### MCP Server Integrations
- Gmail MCP server for reading/sending emails (with approval)
- LinkedIn MCP server for posting and engagement
- Calendar MCP server for scheduling

### Approval Workflows
- New folder: `Pending_Approval/` between Plans/ and execution
- Approval queue in Dashboard
- Timeout alerts for unapproved items

### Multiple Watchers
- Gmail inbox watcher (new emails -> Needs_Action/)
- LinkedIn notification watcher
- Filesystem watcher (enhanced from Bronze)

### Scheduled Operations
- Daily morning briefing generation
- Weekly summary reports
- Automated dashboard updates via cron/Task Scheduler

## New Agent Skills (Silver Tier)
- `email_sender` - Send approved drafts via Gmail MCP
- `linkedin_poster` - Post approved content to LinkedIn
- `approval_processor` - Route items through approval workflow
- `weekly_summarizer` - Generate weekly activity reports

## Architecture Changes
- Add MCP server configuration to `.claude/`
- Add `Pending_Approval/` folder to vault
- Enhance logging with external action tracking
- Add rollback capability for failed sends

## Upgrade Command
```
/promote-to-silver
```

## Success Criteria
- [ ] Gmail integration reads and sends emails
- [ ] LinkedIn posting works with approval
- [ ] Approval workflow prevents unauthorized actions
- [ ] 3 concurrent watchers operational
- [ ] Scheduled daily briefing generates automatically
- [ ] All external actions logged with full audit trail
