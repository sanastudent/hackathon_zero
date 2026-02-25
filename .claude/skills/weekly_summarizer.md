# Weekly Summarizer

## PURPOSE
Generate daily briefings and weekly activity summaries by aggregating data from vault folders and action logs. Operates in two modes: Mode 1 (Daily Briefing) and Mode 2 (Weekly Summary).

## INPUT
- **Done/ folder**: Completed task files (by modification date)
- **Plans/ folder**: In-progress plans and drafts
- **Needs_Action/ folder**: Pending tasks
- **Pending_Approval/ folder**: Items awaiting human approval
- **Logs/actions.log**: Activity log entries (all action types)
- **.claude/schedule_config.txt**: Schedule configuration for timing

## OUTPUT
- **Mode 1**: `Plans/briefing_[YYYYMMDD].md` — Daily morning briefing
- **Mode 2**: `Plans/weekly_summary_[YYYYMMDD].md` — Weekly activity summary
- **Log entry**: `BRIEFING | [filename] | GENERATED` in `Logs/actions.log`

---

## MODE 1: Daily Briefing

### INSTRUCTIONS

1. **Determine target date**: Use today's date (YYYY-MM-DD). Yesterday = today minus 1 day.

2. **Gather yesterday's completed tasks**:
   - Scan `Done/` folder for files with modification date matching yesterday
   - Count total completed tasks
   - Extract task names and brief descriptions from filenames
   - **Empty state**: If no files match yesterday, report "No completed tasks yesterday"

3. **Gather today's priorities**:
   - Scan `Needs_Action/` for all `*.md` files — these are pending tasks
   - Scan `Plans/` for all `*.md` files (excluding `briefing_*.md` and `weekly_summary_*.md`) — these are in-progress
   - Categorize by type: email_* = email, linkedin_* = linkedin, task_* = task, other = general
   - **Empty state**: If no pending items, report "No pending tasks"

4. **Check approval queue**:
   - Scan `Pending_Approval/` for all `*.md` files
   - For each item, extract submitted timestamp from the file's `## Metadata` section (`**Submitted**:` field)
   - Calculate age in hours from submitted time to now
   - **Flag overdue items**: If age > 24 hours, mark with `OVERDUE` urgency level
   - Sort by age descending (oldest first)
   - **Empty state**: If no items in queue, report "Approval queue is empty"

5. **Count external actions from yesterday**:
   - Parse `Logs/actions.log` for entries matching yesterday's date
   - Count lines with action `SEND` — these are emails sent
   - Count lines with action `POST` — these are LinkedIn posts published
   - **Empty state**: If no SEND or POST entries, report "No external actions yesterday"

6. **Check for upcoming deadlines** (optional):
   - Scan task files in `Needs_Action/` and `Plans/` for lines containing "deadline", "due", or "by [date]"
   - List any found with their due dates
   - **Empty state**: If none found, report "No upcoming deadlines detected"

7. **Generate briefing file**:
   - Create `Plans/briefing_[YYYYMMDD].md` using the schema below
   - Fill all sections with gathered data
   - Ensure all counts are accurate and match actual folder contents

8. **Log generation**:
   - Append to `Logs/actions.log`: `[timestamp] | BRIEFING | briefing_[YYYYMMDD].md | GENERATED`

### DAILY BRIEFING SCHEMA

```markdown
# Daily Briefing - [YYYY-MM-DD]

**Generated**: [YYYY-MM-DD HH:MM:SS]

## Yesterday's Summary
- [N] tasks completed
- [List each task: filename - brief description]
- [OR: "No completed tasks yesterday"]

## Today's Priorities
- [N] tasks pending in Needs_Action/
  - [filename] - [type: email/task/linkedin/general]
- [N] plans in progress in Plans/
  - [filename] - [status]
- [OR: "No pending tasks"]

## Approval Queue
- [N] items awaiting approval
  - [filename] - [age: X hours] [OVERDUE if >24h]
- [OR: "Approval queue is empty"]

## External Actions Yesterday
- Emails sent: [N]
  - [details from log entries]
- LinkedIn posts: [N]
  - [details from log entries]
- [OR: "No external actions yesterday"]

## Upcoming Deadlines
- [task] - [due date] - [status]
- [OR: "No upcoming deadlines detected"]
```

### OVERDUE HIGHLIGHTING RULES

When items in `Pending_Approval/` have been waiting more than 24 hours:
- Calculate age: `current_time - submitted_timestamp`
- If age > 24h and <= 48h: Flag as `OVERDUE (X hours)`
- If age > 48h: Flag as `CRITICAL OVERDUE (X hours)`
- Overdue items MUST appear first in the Approval Queue section
- Include count of overdue items in the section header: `[N] items awaiting approval ([M] overdue)`

### VALIDATION

- [ ] All counts match actual folder contents
- [ ] Overdue items (>24h) are flagged with age and urgency
- [ ] Empty states handled gracefully (no blank sections)
- [ ] Briefing date matches today's date
- [ ] Generated timestamp is accurate
- [ ] Log entry written to actions.log

---

## MODE 2: Weekly Summary

### INSTRUCTIONS

1. **Determine reporting period**: Calculate the 7-day window ending yesterday (Monday to Sunday, or last 7 days from today).

2. **Aggregate completed tasks**:
   - Scan `Done/` folder for files with modification dates within the 7-day period
   - Group by date and type (email, task, linkedin, general)
   - Count total tasks completed

3. **Count external actions for the week**:
   - Parse `Logs/actions.log` for entries within the 7-day period
   - Count `SEND` actions — emails sent
   - Count `POST` actions — LinkedIn posts published
   - Extract details: recipient/subject for emails, topic/URL for posts
   - **Zero external actions**: If no SEND and no POST entries found, report "No external actions this week" and still summarize internal task activity

4. **Calculate approval metrics**:
   - From log entries: count `APPROVE` and `REJECT` actions in the period
   - Calculate approval rate: `approved / (approved + rejected) * 100`
   - Calculate average approval time: parse SUBMIT and APPROVE timestamps for same items
   - Count `TIMEOUT` entries — items that exceeded 24h threshold

5. **Load previous weekly summary for trend comparison**:
   - Look for `Plans/weekly_summary_*.md` files
   - Find the most recent one before the current period
   - If found, extract metrics from `## Week Overview` section:
     - Tasks completed, emails sent, posts published, avg approval time
   - Compute deltas: `current - previous` for each metric
   - Display as `[+/-N] vs last week`
   - **No previous summary**: If no prior summary exists, report "No previous week data for comparison"

6. **Handle zero external actions**:
   - If no emails sent AND no LinkedIn posts published during the period:
     - In External Actions section: "No external actions this week"
     - Still include all other sections (tasks completed, approval metrics, etc.)
     - In trends: show `0 [+/-N] vs last week` for email/post metrics

7. **Generate summary file**:
   - Create `Plans/weekly_summary_[YYYYMMDD].md` using the schema below
   - Fill all sections with aggregated data

8. **Log generation**:
   - Append to `Logs/actions.log`: `[timestamp] | BRIEFING | weekly_summary_[YYYYMMDD].md | GENERATED`

### WEEKLY SUMMARY SCHEMA

```markdown
# Weekly Summary - Week of [YYYY-MM-DD]

**Generated**: [YYYY-MM-DD HH:MM:SS]
**Period**: [Start date] to [End date]

## Week Overview
- [N] tasks completed
- [N] emails sent
- [N] LinkedIn posts published
- [N] approval decisions made ([N] approved, [N] rejected)

## Tasks Completed
| Date | Task | Type | Source |
|------|------|------|--------|
| [date] | [filename] | [email/task/linkedin] | [folder] |

## External Actions
### Emails Sent
- [date] - TO: [recipient] - SUBJECT: [subject]
- [OR: "No emails sent this week"]

### LinkedIn Posts Published
- [date] - [topic] - [post URL]
- [OR: "No LinkedIn posts this week"]

[OR if both zero: "No external actions this week"]

## Approval Metrics
- Total decisions: [N]
- Approval rate: [N]%
- Average approval time: [N] hours
- Items expired (>24h): [N]

## Trends (vs Last Week)
- Tasks completed: [N] ([+/-N] vs last week)
- Emails sent: [N] ([+/-N] vs last week)
- Posts published: [N] ([+/-N] vs last week)
- Avg approval time: [N]h ([+/-N]h vs last week)
- [OR: "No previous week data for comparison"]

## Notes
[Any observations: busiest day, approval bottlenecks, recommendations]
```

### TREND CALCULATION RULES

- Delta = current_week_value - previous_week_value
- Format: `+N` for increases, `-N` for decreases, `0 (unchanged)` for no change
- If no previous summary exists, skip delta display and note "No previous week data for comparison"

### VALIDATION

- [ ] Period covers exactly 7 days
- [ ] Counts match aggregated log entries
- [ ] Trends compare to previous week's summary (if exists)
- [ ] Zero external actions handled gracefully
- [ ] Log entry written to actions.log
