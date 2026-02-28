# Contract: dashboard_updater

**Skill Name**: dashboard_updater
**Version**: 1.0.0
**Date**: 2026-02-14
**Status**: Active (Bronze Tier)

## Purpose

Update Dashboard.md with current activity, metrics, and workflow state by scanning folders and parsing logs.

## Input Contract

### Type
Multi-source data collection (no explicit input file)

### Sources
1. **Done/** folder - Completed tasks (count and list)
2. **Plans/** folder - In-progress tasks (count and list)
3. **Needs_Action/** folder - Pending tasks (count)
4. **Logs/actions.log** - Activity timeline (today's entries)

### No Explicit Input File
This skill reads from multiple sources automatically. User invokes skill with no file argument.

### Validation Rules
- All source folders must exist (create if missing)
- Logs/actions.log must exist and be readable
- Dashboard.md will be created if missing

## Output Contract

### Type
Updated dashboard file

### Location
`Dashboard.md` (root of vault)

### Structure
```markdown
# Dashboard

**Last Updated**: YYYY-MM-DD HH:MM

## Today's Summary
✅ [N] tasks completed
🚧 [N] tasks in progress
📥 [N] tasks pending

## Recent Activity
- HH:MM [action description]
[Last 10 actions from today]

## Completed Today
- ✅ **[Task name]** - [Description]

## In Progress
- 🚧 **[Task name]** - [Status]

## Pending
- 📥 [Filename]

## Metrics
- Total completed (all time): [N]
- Total in progress: [N]
- Total pending: [N]
- Success rate: [%]
- Avg completion time: [hours]

## System Status
[Bronze Tier checkmarks]

## History
[Past days preserved]
```

### Guarantees
1. Counts will match actual folder contents (verified by file count)
2. Activity timeline will reflect today's log entries
3. History section will preserve past days (append-only)
4. Empty states will be handled gracefully ("No activity today")
5. Timestamp will be current (not stale)

### Example Output
```markdown
# Dashboard

**Last Updated**: 2026-02-14 17:00

## Today's Summary
✅ 3 tasks completed
🚧 1 task in progress
📥 2 tasks pending

## Recent Activity
- 16:45 Completed social media post plan
- 14:20 Completed README update plan
- 10:30 Completed client pricing email draft
- 09:15 Generated email reply draft
- 09:00 Started processing client inquiry

## Completed Today
- ✅ **Client pricing email** - Professional reply with pricing breakdown
- ✅ **README update plan** - 8-step plan for documenting new API endpoints
- ✅ **Social media post plan** - LinkedIn post draft for Q1 achievements

## In Progress
- 🚧 **Database research** - Comparing 5 options for scalability

## Pending
- 📥 task_deploy_staging.md
- 📥 email_vendor_inquiry.md

## Metrics
- Total completed (all time): 81
- Total in progress: 1
- Total pending: 2
- Success rate: 95%
- Avg completion time: 2.1 hours

## System Status
✅ Constitution loaded (v1.0.0)
✅ Agent Skills created (4/4)
✅ Vault structure initialized
✅ Watcher configured
✅ Company Handbook complete

## History

### 2026-02-14
✅ 3 tasks completed
- Client pricing email
- README update plan
- Social media post plan

### 2026-02-13
✅ 2 tasks completed
- Email reply to John
- Updated README documentation
```

## Data Collection Process

### Step 1: Scan Done/ Folder
```
1. List all .md files in Done/
2. Filter by modification date (today)
3. Count files → "Completed Today" metric
4. Read first line of each file → Task name
5. Extract brief description (first paragraph or summary section)
```

### Step 2: Scan Plans/ Folder
```
1. List all .md files in Plans/
2. Count files → "In Progress" metric
3. Read first line of each file → Task name
4. Extract current status (last modified time or status note)
```

### Step 3: Scan Needs_Action/ Folder
```
1. List all .md files in Needs_Action/
2. Exclude: .gitkeep, tests/ subdirectory
3. Count files → "Pending" metric
4. Extract filenames for pending list
```

### Step 4: Parse Logs/actions.log
```
1. Read Logs/actions.log
2. Filter entries by today's date (YYYY-MM-DD matches current date)
3. Take last 10 entries → "Recent Activity" timeline
4. Format as: "HH:MM [action description]"
5. Calculate metrics:
   - Success rate = (MOVE to Done count) / (Total tasks attempted)
   - Avg completion time = (timestamp of first action) to (timestamp of MOVE to Done)
```

### Step 5: Update Dashboard.md
```
1. Read current Dashboard.md (if exists)
2. Replace "Last Updated" timestamp
3. Update Today's Summary counts
4. Update Recent Activity (new entries)
5. Update Completed Today (from Done/ scan)
6. Update In Progress (from Plans/ scan)
7. Update Pending (from Needs_Action/ scan)
8. Update Metrics (calculated values)
9. Append today's summary to History section
10. Write updated Dashboard.md
```

## Error Handling

### Scenario 1: Dashboard.md Missing
**Condition**: File doesn't exist at root
**Action**:
- Create new Dashboard.md with current data
- Log: "Dashboard created from scratch"
- Use default template structure

### Scenario 2: Folder Missing
**Condition**: Done/, Plans/, or Needs_Action/ doesn't exist
**Action**:
- Count as 0 for that folder
- Log warning
- Continue with other folders

### Scenario 3: Log Parsing Error
**Condition**: Cannot read or parse Logs/actions.log
**Action**:
- Use folder counts only (skip activity timeline)
- Add note in dashboard: "Activity timeline unavailable (log parsing error)"
- Continue with dashboard update

## Performance Requirements

**Response Time**: < 5 seconds to update
**Accuracy**: Counts must match actual folder contents ± 0

## Metrics Calculations

### Completed Count
```
Count .md files in Done/ where modification date = today
Exclude: .gitkeep, README files
```

### In Progress Count
```
Count .md files in Plans/
Exclude: .gitkeep
```

### Pending Count
```
Count .md files in Needs_Action/
Exclude: .gitkeep, tests/ subdirectory
```

### Success Rate
```
Success Rate = (Total in Done/) / (Total in Done/ + Total with FAIL in logs) * 100
```

### Average Completion Time
```
For each task in Done/ today:
    1. Find first log entry mentioning task (READ or CREATE)
    2. Find last log entry (MOVE to Done/)
    3. Calculate duration = last timestamp - first timestamp
Average = Sum of all durations / Count of completed tasks
```

## Security Requirements

- MUST NOT log sensitive data to Dashboard
- MUST handle missing files gracefully
- MUST log dashboard update action (FR-003)

## Dependencies

### Required Files
- Dashboard.md (will create if missing)
- Logs/actions.log (required for activity timeline)

### Required Folders
- Done/ (read)
- Plans/ (read)
- Needs_Action/ (read)
- Logs/ (read and append)

### Skills Invoked
None (leaf skill)

## Bronze Tier Constraints

- ✅ Read-only operations on vault (except Dashboard.md write)
- ✅ No external API calls
- ✅ All actions logged
- ✅ Human invocation required

## Update Frequency

**Bronze Tier**: On-demand (user invokes skill)
**Silver Tier**: Could be scheduled (e.g., every hour)
**Gold Tier**: Could be real-time (after each task completion)

## Version History

| Version | Date | Changes |
| ------- | ---- | ------- |
| 1.0.0 | 2026-02-14 | Initial contract for Bronze Tier |

## Related Contracts

- completion_verifier (moves files to Done/, triggering dashboard update)
- All skills (log actions that appear in activity timeline)
- Future: metrics_analyzer (Silver Tier - advanced analytics)

---

**Contract Owner**: Bronze Tier AI Employee System
**Last Reviewed**: 2026-02-14
**Status**: ✅ Active and Operational
