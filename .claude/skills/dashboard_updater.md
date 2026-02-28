# Dashboard Updater

## PURPOSE
Update Dashboard.md with today's completed tasks, recent activity, and current status by reading from Done/ folder and Logs/ files.

## INPUT
- **Done/ folder**: Completed task files
- **Logs/actions.log**: Activity log entries
- **Plans/ folder**: In-progress plans
- **Needs_Action/ folder**: Pending tasks
- **Pending_Approval/ folder**: Items awaiting human approval (Silver Tier)
- **Dashboard.md**: Current dashboard file
- **.claude/mcp_config.json**: MCP server configuration (Silver Tier)

## OUTPUT
- **Updated Dashboard.md** with:
  - Today's date and summary
  - Completed tasks (from Done/)
  - In-progress work (from Plans/)
  - Pending tasks (from Needs_Action/)
  - Recent activity timeline
  - Key metrics
  - **Approval Queue** (from Pending_Approval/) — Silver Tier
  - **External Actions Today** (emails sent, LinkedIn posts) — Silver Tier
  - **Service Status** (Gmail, LinkedIn, watchers) — Silver Tier
  - **Silver Tier Requirements** checklist — Silver Tier

## INSTRUCTIONS

1. **Read current Dashboard.md**
2. **Scan folders**:
   - `Done/` - completed tasks (check modification date for today)
   - `Plans/` - in-progress plans
   - `Needs_Action/` - pending tasks
   - `Pending_Approval/` - items awaiting approval (Silver Tier)
   - `Logs/actions.log` - recent activity entries
3. **Extract today's data**:
   - Files moved to Done/ today
   - Log entries from today
   - Current plan statuses
   - Approval queue contents and ages (Silver Tier)
   - External actions from today's logs: SEND, POST entries (Silver Tier)
4. **Calculate metrics**:
   - Tasks completed today
   - Tasks in progress
   - Tasks pending
   - Activity count
   - Approval queue size and overdue count (Silver Tier)
   - Emails sent today and LinkedIn posts today (Silver Tier)
5. **Check approval timeouts** (Silver Tier):
   - For each `[AWAITING]_*` file in `Pending_Approval/`, read the "Submitted" timestamp
   - If age > 24 hours, flag as overdue with warning indicator
   - Log: `YYYY-MM-DD HH:MM:SS | TIMEOUT | [filename] | OVERDUE_[N]h`
6. **Update Dashboard.md** with structure:
   ```markdown
   # Dashboard

   **Last Updated**: [YYYY-MM-DD HH:MM]

   ## Today's Summary
   ✅ [N] tasks completed
   🚧 [N] tasks in progress
   📥 [N] tasks pending
   ⏳ [N] items awaiting approval

   ## Approval Queue
   ⏳ [N] items awaiting approval
   - [filename] - [type] - submitted [age] ago [WARNING: OVERDUE if >24h]

   ## External Actions Today
   - Emails sent: [N]
     - [HH:MM] TO: [recipient] - [subject]
   - LinkedIn posts: [N]
     - [HH:MM] [topic] - [post URL]

   ## Service Status
   - Gmail: [Connected/Disconnected] (based on MCP config and recent errors)
   - LinkedIn: [Connected/Disconnected]
   - Filesystem Watcher: [Running/Stopped]
   - Gmail Watcher: [Running/Stopped]

   ## Recent Activity
   - [HH:MM] [action description]
   - [HH:MM] [action description]

   ## Completed Today
   - ✅ [task name] - [brief description]

   ## In Progress
   - 🚧 [task name] - [status]

   ## Pending
   - 📥 [task name]

   ## Metrics
   - Total completed (all time): [N]
   - Avg completion time: [time]
   - Success rate: [%]

   ## Silver Tier Requirements
   - [x/  ] Approval workflow operational
   - [x/  ] Gmail integration connected
   - [x/  ] LinkedIn integration connected
   - [x/  ] 2+ concurrent watchers running
   - [x/  ] Scheduled briefings configured
   - [x/  ] All Bronze Tier features preserved
   ```
7. **Keep history**: Append today's summary to history section
8. **Log update** to `Logs/actions.log`

## EXAMPLES

### Example 1: Daily Update
**Before** (`Dashboard.md`):
```markdown
# Dashboard

**Last Updated**: 2026-02-13 18:00

## Today's Summary
✅ 2 tasks completed
🚧 1 task in progress
📥 3 tasks pending

## Recent Activity
- 17:45 Completed email draft for client inquiry
- 16:30 Generated plan for API integration

## Completed Today
- ✅ Email reply to John (client pricing)
- ✅ Updated README documentation

## In Progress
- 🚧 Stripe integration planning

## Pending
- 📥 Research database options
- 📥 Review Q1 subscriptions
- 📥 Social media post draft
```

**Action**: User completed "Stripe integration planning" and added new task "Deploy staging environment"

**After** (`Dashboard.md`):
```markdown
# Dashboard

**Last Updated**: 2026-02-14 09:15

## Today's Summary
✅ 1 task completed
🚧 0 tasks in progress
📥 4 tasks pending

## Recent Activity
- 09:15 Dashboard updated
- 09:10 Moved "Stripe integration planning" to Done/
- 09:05 New task added: "Deploy staging environment"

## Completed Today
- ✅ Stripe integration planning - Full implementation plan created with 6 phases

## In Progress
(none)

## Pending
- 📥 Research database options
- 📥 Review Q1 subscriptions
- 📥 Social media post draft
- 📥 Deploy staging environment

## Metrics
- Total completed (all time): 78
- Avg completion time: 2.3 hours
- Success rate: 94%

---

## History

### 2026-02-13
✅ 2 tasks completed
- Email reply to John (client pricing)
- Updated README documentation
```

### Example 2: Multiple Completions
**Scenario**: End of busy day with 5 completions

**Logs/actions.log** (today's entries):
```
2026-02-14 09:00:00 | READ | Needs_Action/email_client_pricing.md | SUCCESS
2026-02-14 09:15:00 | WRITE | Plans/20260214_reply_pricing.md | SUCCESS
2026-02-14 10:30:00 | MOVE | Plans/20260214_reply_pricing.md -> Done/ | SUCCESS
2026-02-14 11:00:00 | READ | Needs_Action/task_update_readme.md | SUCCESS
2026-02-14 11:05:00 | WRITE | Plans/20260214_plan_update_readme.md | SUCCESS
2026-02-14 14:20:00 | MOVE | Plans/20260214_plan_update_readme.md -> Done/ | SUCCESS
2026-02-14 15:00:00 | READ | Needs_Action/task_social_media_post.md | SUCCESS
2026-02-14 15:30:00 | WRITE | Plans/20260214_plan_social_media.md | SUCCESS
2026-02-14 16:45:00 | MOVE | Plans/20260214_plan_social_media.md -> Done/ | SUCCESS
```

**Updated Dashboard.md**:
```markdown
# Dashboard

**Last Updated**: 2026-02-14 17:00

## Today's Summary
✅ 3 tasks completed
🚧 0 tasks in progress
📥  2 tasks pending

## Recent Activity
- 16:45 Completed social media post plan
- 14:20 Completed README update plan
- 10:30 Completed client pricing email draft
- 09:15 Generated email reply draft
- 09:00 Started processing client inquiry

## Completed Today
- ✅ Client pricing email draft - Professional reply with pricing breakdown
- ✅ README update plan - 8-step plan for documenting new API endpoints
- ✅ Social media post plan - LinkedIn post draft for Q1 achievements

## In Progress
(none)

## Pending
- 📥 Research database options
- 📥 Review Q1 subscriptions

## Metrics
- Total completed (all time): 81
- Avg completion time: 2.1 hours
- Success rate: 95%

---

## History

### 2026-02-14
✅ 3 tasks completed
- Client pricing email draft
- README update plan
- Social media post plan

### 2026-02-13
✅ 2 tasks completed
- Email reply to John
- Updated README documentation
```

### Example 3: No Activity Today
**Scenario**: Dashboard update with no new completions

**Updated Dashboard.md**:
```markdown
# Dashboard

**Last Updated**: 2026-02-14 09:00

## Today's Summary
✅ 0 tasks completed
🚧 1 task in progress
📥 4 tasks pending

## Recent Activity
- 09:00 Dashboard updated
- (No new activity today)

## Completed Today
(none yet)

## In Progress
- 🚧 Database research - Comparing 5 options for scalability

## Pending
- 📥 Review Q1 subscriptions
- 📥 Social media post draft
- 📥 Deploy staging environment
- 📥 Update Company Handbook

## Metrics
- Total completed (all time): 81
- Avg completion time: 2.1 hours
- Success rate: 95%

---

## History

### 2026-02-13
✅ 3 tasks completed
- Client pricing email draft
- README update plan
- Social media post plan
```

## NOTES
- **Run daily**: Ideally first thing in morning or end of day
- **Use file timestamps**: Check modification dates to determine "today"
- **Parse log format**: `YYYY-MM-DD HH:MM:SS | ACTION | FILE | STATUS [| EXTERNAL_ID]` (Silver Tier adds optional 5th column)
- **Keep concise**: Dashboard should be scannable at a glance
- **Preserve history**: Don't delete past summaries, append to history section
- **Handle empty states**: If no activity, still update timestamp and note "no activity"
- **Calculate metrics**: Track totals across all Done/ files for lifetime stats
- **Time-based filtering**: Only show today's items in "Completed Today", but keep history
- **Status indicators**: Use emojis consistently (✅ done, 🚧 in progress, 📥 pending, ⏳ awaiting approval)
- **Auto-detect timezone**: Use local system time for timestamps
- **Silver Tier log actions**: SUBMIT, APPROVE, REJECT, SEND, POST, RETRY, ESCALATE, FILTER, POLL, BRIEFING, TIMEOUT
- **Approval Queue**: Show items sorted by age (oldest first). Flag items >24h as overdue.
- **Service Status**: Check `.claude/mcp_config.json` for configured services. Check recent log entries for AUTH_EXPIRED or CONNECTION_ERROR to determine disconnected status.
- **External Actions**: Filter today's log for SEND and POST actions to count emails sent and LinkedIn posts published.
- **Approval queue backlog**: If >20 items in Pending_Approval/, display warning: "Approval queue backlog: [N] items. Consider batch processing."
