# Contract: completion_verifier

**Skill Name**: completion_verifier
**Version**: 1.0.0
**Date**: 2026-02-14
**Status**: Active (Bronze Tier)

## Purpose

Verify task completion before archiving to Done/ by checking all checkboxes, acceptance criteria, and Bronze Tier security constraints.

## Input Contract

### Type
Plan file with checkboxes

### Location
`Plans/YYYYMMDD_plan_*.md`

### Required Fields
```markdown
## Step-by-Step Plan
- [ ] Step 1
- [ ] Step 2
...

## Acceptance Criteria
- [ ] Criterion 1
- [ ] Criterion 2
...
```

### Validation Rules
- Must have at least one checkbox in Step-by-Step Plan section
- Must have at least one checkbox in Acceptance Criteria section
- File must be in Plans/ folder (not Done/ or Needs_Action/)

### Example Input
```markdown
# Plan: Update README Documentation

## Step-by-Step Plan
- [x] Locate the project's existing README.md file
- [x] Review current README content
- [x] Document installation instructions
- [x] List environment variables
- [x] Create usage examples
- [x] Add documentation link
- [x] Run markdown linter
- [x] Commit changes

## Acceptance Criteria
- [x] Installation section complete
- [x] All environment variables documented
- [x] At least 2 usage examples provided
- [x] Markdown formatting valid
- [x] Changes committed to version control
```

## Output Contract

### Type
Verification decision + action

### Decisions
1. **PASS**: All criteria met → Move to Done/, log success
2. **FAIL**: Missing items → Append feedback, keep in Plans/, log incomplete
3. **ERROR**: Security violation → Quarantine, create error report, log error

### PASS Actions
```markdown
1. Move file from Plans/ to Done/
2. Log: YYYY-MM-DD HH:MM:SS | MOVE | [file] -> Done/ | SUCCESS
3. Return confirmation message
```

### FAIL Actions
```markdown
1. Append "## Verification Feedback" section to plan
2. List specific missing items
3. Keep file in Plans/
4. Log: YYYY-MM-DD HH:MM:SS | VERIFY | [file] | FAIL - [reason]
5. Return feedback message
```

### ERROR Actions
```markdown
1. Create error report in Needs_Action/errors/[date]_ERROR_[task].md
2. Include severity, issue description, required actions
3. Log with CRITICAL severity
4. Flag for human review
5. Return error message
```

### Guarantees
1. All checkboxes will be verified (none skipped)
2. All acceptance criteria will be checked
3. Logs will be scanned for ERROR entries
4. Bronze Tier security checks will run
5. Decision will be one of: PASS, FAIL, or ERROR (never ambiguous)

### Example Output (PASS)
```
Verification: PASS
- All 8 steps marked complete
- All 5 acceptance criteria satisfied
- No ERROR entries in logs
- Security checks passed
- File moved to Done/20260214_plan_update_readme.md

Action: Task successfully completed and archived.
```

### Example Output (FAIL)
```
Verification: FAIL
- 2 checkboxes unchecked in Step-by-Step Plan
- 1 acceptance criterion not satisfied
- Missing items appended to plan file

Feedback added to Plans/20260214_plan_database_research.md:
---
## Verification Feedback
**Status**: INCOMPLETE
**Verified**: 2026-02-14 14:45

### Missing Items:
- [ ] Research MongoDB (required)
- [ ] Complete comparison matrix
- [ ] Add cost projections

### Next Steps:
1. Complete remaining research
2. Re-run verification when done

Action: Plan returned with feedback. Complete missing items and re-verify.
```

### Example Output (ERROR)
```
Verification: ERROR
- Security violation detected: credentials exposed in logs
- Task quarantined to Needs_Action/errors/

Error report created: Needs_Action/errors/20260214_ERROR_stripe_integration.md

Action: HUMAN REVIEW REQUIRED. Do not move to Done/ until security issue resolved.
```

## Verification Checks

### Check 1: Checkbox Completion
- Scan "## Step-by-Step Plan" section
- Count total checkboxes: `- [ ]` or `- [x]`
- Count marked checkboxes: `- [x]`
- PASS if 100% marked, FAIL otherwise

### Check 2: Acceptance Criteria
- Scan "## Acceptance Criteria" section
- Count total criteria checkboxes
- Count marked criteria checkboxes
- PASS if 100% marked, FAIL otherwise

### Check 3: Log Error Check
- Read Logs/actions.log
- Search for ERROR entries mentioning task file name
- PASS if zero ERRORs found, ERROR decision if any found

### Check 4: Bronze Tier Security
- Verify no credentials exposed (grep logs for "password", "token", "key", "secret")
- Verify no external API calls logged
- PASS if clean, ERROR decision if violations found

### Check 5: Output File Existence (Optional)
- If plan mentions specific output files, verify they exist
- FAIL if expected files missing

## Error Handling

### Scenario 1: Plan Has No Checkboxes
**Condition**: File has no `- [ ]` or `- [x]` patterns
**Action**:
- FAIL decision
- Add feedback: "No checkboxes found in plan. Add step-by-step plan with checkboxes."

### Scenario 2: Log File Missing
**Condition**: Cannot read Logs/actions.log
**Action**:
- ERROR decision
- Cannot verify without logs
- Create error report

### Scenario 3: Security Violation Detected
**Condition**: Logs contain credentials or external API calls
**Action**:
- ERROR decision
- Quarantine to Needs_Action/errors/
- Create detailed security report
- Flag for human review

## Performance Requirements

**Response Time**: < 5 seconds for verification
**Accuracy**: 100% (must catch all incomplete tasks)

## Security Requirements

- MUST check for credential exposure (FR-049)
- MUST check for external API calls (FR-045)
- MUST quarantine security violations (FR-050)
- MUST log all verification decisions (FR-003)

## Dependencies

### Required Files
- Plan file in Plans/ (input)
- Logs/actions.log (for error checking)

### Required Folders
- Plans/ (read)
- Done/ (write if PASS)
- Needs_Action/errors/ (write if ERROR)
- Logs/ (read and append)

### Skills Invoked
None (leaf skill)

## Bronze Tier Constraints

- ✅ Strict verification (prefer false negative over false positive)
- ✅ Human escalation for errors
- ✅ All decisions logged
- ✅ Security checks enforced

## Verification Logic Flow

```
Read plan file from Plans/
    ↓
Extract checkboxes and criteria
    ↓
Check 1: All steps marked? → NO → FAIL
    ↓ YES
Check 2: All criteria met? → NO → FAIL
    ↓ YES
Check 3: Any log ERRORs? → YES → ERROR
    ↓ NO
Check 4: Security violations? → YES → ERROR
    ↓ NO
Check 5: Expected outputs exist? → NO → FAIL (optional check)
    ↓ YES
    ↓
PASS → Move to Done/
```

## Version History

| Version | Date | Changes |
| ------- | ---- | ------- |
| 1.0.0 | 2026-02-14 | Initial contract for Bronze Tier |

## Related Contracts

- plan_generator (generates plans verified by this skill)
- dashboard_updater (updates metrics after verification)
- Future: test_runner (Silver Tier - automated test verification)

---

**Contract Owner**: Bronze Tier AI Employee System
**Last Reviewed**: 2026-02-14
**Status**: ✅ Active and Operational
