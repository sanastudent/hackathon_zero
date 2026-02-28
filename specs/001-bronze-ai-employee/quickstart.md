# Quickstart Guide: Bronze Tier AI Employee

**Version**: 1.0.0
**Date**: 2026-02-14
**Estimated Time**: 15-30 minutes

## Overview

This guide will help you set up and start using your Bronze Tier AI Employee system. By the end, you'll have a fully operational skill-based AI assistant for email drafting, task planning, completion verification, and activity monitoring.

**What You'll Learn**:
- How to set up your Obsidian vault
- How to customize the Company Handbook
- How to invoke Agent Skills
- How to test the complete workflow
- How to start the filesystem watcher (optional)

---

## Prerequisites

### Required
- ✅ **Claude Code installed** - AI agent execution engine
- ✅ **Git Bash OR PowerShell** - For running watcher scripts
- ✅ **Text editor** - Any markdown-capable editor (VSCode, Sublime, Notepad++)

### Optional
- 💡 **Obsidian** - Rich markdown GUI for browsing vault
- 💡 **Git** - Version control for vault and skills

### System Requirements
- **OS**: Windows 10+, macOS 10.15+, or Linux
- **Disk**: ~100MB free space
- **Memory**: 4GB RAM minimum

---

## Step 1: Verify Vault Structure

Your vault should already have this structure (created during setup):

```
hackathon_zero/
├── Needs_Action/          ✅ Incoming tasks
├── Plans/                 ✅ Work in progress
├── Done/                  ✅ Completed tasks
├── Logs/                  ✅ Audit trail
│   └── actions.log
├── Skills/                ✅ Reference materials
├── .claude/
│   ├── skills/            ✅ Agent Skills (4 Bronze skills)
│   ├── watcher.sh
│   ├── watcher.ps1
│   └── README_WATCHER.md
├── Dashboard.md           ✅ Activity overview
├── Company_Handbook.md    ✅ Guidelines
└── CLAUDE.md              ✅ Constitution
```

**Verify** by running:
```bash
ls -la Needs_Action/ Plans/ Done/ Logs/ .claude/skills/
```

**Expected output**: All folders exist, .claude/skills/ contains 4 .md files.

---

## Step 2: Customize Company Handbook

The Company Handbook guides how your AI assistant communicates and behaves. **Customization is critical** for professional email drafts.

### Open Company_Handbook.md

Find these sections and fill in YOUR information:

#### Section 6: Business Context (REQUIRED)
```markdown
## 6. Business Context

### Business Type
[REPLACE] Freelance software consultant

### Key Priorities
1. [REPLACE] Client satisfaction
2. [REPLACE] Revenue growth
3. [REPLACE] Operational efficiency

### Clients/Customers
- **Type**: [REPLACE] B2B/B2C/Enterprise
- **Industry**: [REPLACE] Technology/Finance/Healthcare/etc.
- **Communication Preference**: [REPLACE] Email/Slack/WhatsApp

### Services/Products
- [REPLACE] Service 1: Web development consulting
- [REPLACE] Service 2: Technical architecture reviews
```

#### Section 9: Useful Context (REQUIRED)
```markdown
## 9. Useful Context

### Time Preferences
- **Work Hours**: [REPLACE] 9am-6pm EST
- **Response Time**: [REPLACE] 24 hours for clients
- **Timezone**: [REPLACE] US/Eastern

### Tools & Platforms
- **Email**: [REPLACE] Gmail
- **Project Management**: [REPLACE] Asana
- **Communication**: [REPLACE] Slack

### Personal Preferences
- **Communication Style**: [REPLACE] Direct and data-driven
- **Decision Making**: [REPLACE] Data-driven with gut check
```

#### Section 1: Communication Templates (OPTIONAL)
You can customize email templates here, but the defaults work well. Only change if you have specific templates.

**Save the file** when done.

---

## Step 3: Test the Email Draft Skill

Let's test the complete workflow with a real email scenario.

### 3.1 Create Test Email File

Create: `Needs_Action/email_test_client_inquiry.md`

```markdown
FROM: sarah.jones@techcorp.com
SUBJECT: Partnership discussion
DATE: 2026-02-14

Hi,

I'm the CTO at TechCorp and came across your profile. We're looking for consulting help on our API architecture.

Quick questions:
1. What's your availability for a 3-month engagement?
2. What are your rates?
3. Can you provide references from similar projects?

Looking forward to connecting.

Best,
Sarah Jones
CTO, TechCorp
```

### 3.2 Invoke the Skill

In your Claude Code session, say:

```
Use the email_draft_responder skill to process Needs_Action/email_test_client_inquiry.md
```

### 3.3 Review the Draft

Check `Plans/` folder - you should see a new file like:
`Plans/20260214_reply_partnership_discussion.md`

**Expected content**:
- ✅ Quoted original email
- ✅ Professional drafted response
- ✅ All 3 questions answered
- ✅ Review checklist
- ✅ [CRITICAL] items flagged for customization

**Action**: Open the file, review the draft. This is what your AI assistant can do!

---

## Step 4: Test the Plan Generator Skill

Now let's test task planning.

### 4.1 Create Test Task File

Create: `Needs_Action/task_improve_onboarding.md`

```markdown
# Improve User Onboarding

## Goal
Reduce new user onboarding time from 30 minutes to under 10 minutes.

## Context
- Current onboarding has 8 screens
- Users report confusion on steps 3-5
- Drop-off rate is 35% at step 4

## Constraints
- Must maintain data quality
- Cannot skip KYC requirements
- Need to support mobile and desktop

Deadline: End of month
```

### 4.2 Invoke the Skill

In Claude Code, say:

```
Use the plan_generator skill to process Needs_Action/task_improve_onboarding.md
```

### 4.3 Review the Plan

Check `Plans/` folder for new plan file.

**Expected content**:
- ✅ Task summary
- ✅ 10-15 step-by-step actions with checkboxes
- ✅ Acceptance criteria (measurable)
- ✅ Risk assessment
- ✅ Estimated effort
- ✅ Next actions

**Action**: Review the plan. Notice how it breaks down a complex goal into actionable steps.

---

## Step 5: Test Completion Verification

Let's test the workflow completion verification.

### 5.1 Mark Plan as Complete

Open the plan you just generated: `Plans/20260214_plan_improve_onboarding.md`

**Manually mark all checkboxes** as complete:
- Change `- [ ]` to `- [x]` for ALL steps
- Change `- [ ]` to `- [x]` for ALL acceptance criteria

Save the file.

### 5.2 Invoke Verification

In Claude Code, say:

```
I've completed the onboarding plan. Use the completion_verifier skill to verify and move it to Done/.
```

### 5.3 Check Result

**Expected**: Plan moves from `Plans/` to `Done/` folder.

Check `Logs/actions.log` - you should see:
```
YYYY-MM-DD HH:MM:SS | VERIFY | Plans/20260214_plan_improve_onboarding.md | PASS
YYYY-MM-DD HH:MM:SS | MOVE | Plans/20260214_plan_improve_onboarding.md -> Done/ | SUCCESS
```

**Action**: Verify the file is now in `Done/` folder.

---

## Step 6: Update Dashboard

Let's see your activity metrics.

### 6.1 Invoke Dashboard Update

In Claude Code, say:

```
Update the Dashboard
```

### 6.2 Review Dashboard

Open `Dashboard.md` at the vault root.

**Expected content**:
- ✅ Today's summary: 1 completed, 1 in progress, 0 pending
- ✅ Recent activity timeline (from logs)
- ✅ Completed today: Onboarding plan
- ✅ In progress: Email draft
- ✅ Metrics updated

**Action**: Bookmark Dashboard.md - this is your daily productivity overview.

---

## Step 7: Start the Filesystem Watcher (Optional)

The watcher automatically detects new files in `Needs_Action/` and notifies you.

### 7.1 Choose Your Script

**Option A: Bash (Git Bash on Windows, native on macOS/Linux)**
```bash
cd C:\Users\User\Desktop\hackathon_zero
bash .claude/watcher.sh
```

**Option B: PowerShell (Native Windows)**
```powershell
cd C:\Users\User\Desktop\hackathon_zero
.\.claude\watcher.ps1
```

### 7.2 Test the Watcher

With watcher running, create a new test file:

```bash
echo "Test task" > Needs_Action/task_test_watcher.md
```

**Expected**: Within 30 seconds, watcher displays:
```
▶ New task detected: task_test_watcher.md
  → Type: Task planning request
  → Action: Use plan_generator skill to process task_test_watcher.md
```

**Action**: Leave watcher running in a separate terminal during work sessions.

---

## Step 8: Your First Real Task

Now let's use the system for a real task.

### 8.1 Choose Your Task Type

**Email Scenario**: Respond to a real client/vendor email
1. Copy email to `Needs_Action/email_[description].md`
2. Invoke: `Use email_draft_responder skill to process [filename]`
3. Review draft in `Plans/`
4. Customize [CRITICAL] items
5. Copy and send via your email client
6. Manually move to `Done/`

**Task Scenario**: Plan a real project or task
1. Create `Needs_Action/task_[description].md` with goal, context, constraints
2. Invoke: `Use plan_generator skill to process [filename]`
3. Review plan in `Plans/`
4. Execute the plan (work on tasks)
5. Mark checkboxes as you complete steps
6. When done, invoke: `completion_verifier` to verify and archive
7. Update dashboard to see progress

---

## Troubleshooting

### Issue: Skill doesn't respond or errors
**Solution**:
- Verify file is in correct folder (Needs_Action/)
- Check file has required fields (FROM/SUBJECT/DATE for emails, goal for tasks)
- Check Logs/actions.log for error messages

### Issue: Watcher not detecting files
**Solution**:
- Ensure watcher script is running (check terminal)
- Verify file is `.md` format (not `.txt`)
- Check `.claude/watcher_state.txt` - file may be already processed
- Wait 30 seconds (polling interval)

### Issue: Dashboard not updating
**Solution**:
- Manually invoke: "Update the Dashboard"
- Check folders exist: Done/, Plans/, Needs_Action/
- Verify Logs/actions.log exists and is readable

### Issue: Completion verifier always fails
**Solution**:
- Ensure ALL checkboxes are marked [x] (not [ ])
- Check acceptance criteria section exists
- Review Logs/actions.log for ERROR entries related to task

---

## Bronze Tier Workflow Summary

```
┌─────────────────────────────────────────────────────────┐
│                      Daily Workflow                      │
└─────────────────────────────────────────────────────────┘

1. Morning: Update Dashboard (see yesterday's completions)
   ↓
2. Add tasks to Needs_Action/ (email or task files)
   ↓ [Watcher detects - optional]
   ↓
3. Invoke skill based on file type:
   - email_*.md → email_draft_responder
   - task_*.md → plan_generator
   ↓
4. Review output in Plans/
   ↓
5. Complete work (for plans: mark checkboxes)
   ↓
6. Invoke completion_verifier to archive to Done/
   ↓
7. Evening: Update Dashboard (see today's progress)
   ↓
8. Repeat tomorrow
```

---

## Next Steps After Bronze

Once you're comfortable with Bronze Tier (typically 1-2 weeks), you can advance:

### Silver Tier Upgrade
**Command**: `/promote-to-silver`

**New Capabilities**:
- ✅ MCP servers (email, LinkedIn)
- ✅ Multiple watchers (Gmail + filesystem + LinkedIn)
- ✅ Approval workflows (Pending_Approval/ folder)
- ✅ Scheduled operations
- ✅ LinkedIn posting automation

**Requirements**:
- All Bronze Tier criteria met
- No security incidents
- Comfortable with AI decision quality

### Gold Tier Upgrade
**Command**: `/promote-to-gold`

**New Capabilities**:
- ✅ WhatsApp automation (FastMCP)
- ✅ Full social media management
- ✅ Odoo accounting integration
- ✅ CEO Briefing automation
- ✅ Cross-domain orchestration

---

## Getting Help

### Documentation
- **Skills**: See `.claude/skills/` for each skill's documentation
- **Watcher**: See `.claude/README_WATCHER.md`
- **Constitution**: See `CLAUDE.md` for rules and principles
- **Handbook**: See `Company_Handbook.md` for communication guidelines

### Community
- GitHub Issues: Report bugs or request features
- Discord: Join the Bronze Tier AI Employee community

### Tips
- **Start Small**: Test with low-stakes emails/tasks first
- **Review Everything**: Always review AI drafts before sending
- **Customize Handbook**: Better context = better drafts
- **Check Logs**: Logs/actions.log is your debugging friend
- **Update Dashboard Daily**: Builds momentum and tracks progress

---

## Success Checklist

After completing this quickstart, you should be able to:

- [x] Vault structure verified (folders exist)
- [x] Company Handbook customized (business context filled in)
- [x] Email draft skill tested (draft created in Plans/)
- [x] Plan generator skill tested (plan created with checkboxes)
- [x] Completion verifier tested (file moved to Done/)
- [x] Dashboard updated (metrics displayed)
- [x] Watcher started (optional - file detection working)
- [x] First real task completed (end-to-end workflow)

**Congratulations!** 🎉 You now have a fully operational Bronze Tier AI Employee.

---

**Next**: Use the system daily for 1-2 weeks, then consider upgrading to Silver Tier for more automation.

**Questions?** Check CLAUDE.md for detailed documentation or create an issue on GitHub.

**Version**: 1.0.0 | **Last Updated**: 2026-02-14
