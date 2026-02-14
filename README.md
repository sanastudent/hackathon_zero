# Bronze Tier AI Employee

A skill-based AI assistant powered by Claude Code that handles email drafting, task planning, completion verification, and activity monitoring through an Obsidian-compatible markdown vault.

## Quick Start

1. **Prerequisites**: Claude Code installed, Git Bash or PowerShell available
2. **Customize**: Edit `Company_Handbook.md` sections 6 and 9 with your business details
3. **Add a task**: Place an email or task file in `Needs_Action/`
4. **Invoke a skill**: Tell Claude Code to process the file using the appropriate skill
5. **Review output**: Check `Plans/` for the generated draft or plan

See [specs/001-bronze-ai-employee/quickstart.md](specs/001-bronze-ai-employee/quickstart.md) for the full setup guide.

## Vault Structure

```
Needs_Action/          Incoming tasks and emails
Plans/                 Work in progress (drafts, plans)
Done/                  Completed and verified work
Logs/actions.log       Audit trail
.claude/skills/        4 Agent Skills (Bronze Tier)
.claude/watcher.sh     Filesystem watcher (Bash)
.claude/watcher.ps1    Filesystem watcher (PowerShell)
Dashboard.md           Activity overview and metrics
Company_Handbook.md    Communication guidelines and business context
```

## Agent Skills

| Skill | Purpose | Invoke With |
|-------|---------|-------------|
| email_draft_responder | Draft professional email replies | `Use the email_draft_responder skill to process [filename]` |
| plan_generator | Create step-by-step actionable plans | `Use the plan_generator skill to process [filename]` |
| completion_verifier | Verify task completion before archiving | `Use the completion_verifier skill to verify [filename]` |
| dashboard_updater | Update activity dashboard and metrics | `Update the Dashboard` |

## Workflow

```
Add file to Needs_Action/ -> Invoke skill -> Review in Plans/ -> Complete work -> Verify -> Done/
```

## Security (Bronze Tier)

- No external API calls
- No credential access
- No automatic sending (email, social media, payments)
- Human approval required for all actions
- All actions logged to `Logs/actions.log`

## File Watcher (Optional)

Start in a separate terminal to auto-detect new files:

```bash
# Bash (Git Bash on Windows, native on macOS/Linux)
bash .claude/watcher.sh

# PowerShell (Windows)
.\.claude\watcher.ps1
```

## Documentation

- [Full Specification](specs/001-bronze-ai-employee/spec.md)
- [Architecture Plan](specs/001-bronze-ai-employee/plan.md)
- [Quickstart Guide](specs/001-bronze-ai-employee/quickstart.md)
- [Data Model](specs/001-bronze-ai-employee/data-model.md)
- [Architecture Research](specs/001-bronze-ai-employee/research.md)

## Tier Progression

**Bronze** (current) -> **Silver** (MCP servers, approval workflows) -> **Gold** (full automation)
