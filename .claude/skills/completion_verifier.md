# Completion Verifier

## PURPOSE
Verify task is fully complete before moving to Done/ folder by checking acceptance criteria, output files, and quality standards.

## INPUT
- **Plan file** in `Plans/` folder (contains acceptance criteria)
- **Output files/artifacts** created during task execution
- **Logs/actions.log** entries related to the task
- **Company_Handbook.md** for quality standards

## OUTPUT
- **Verified task moved to Done/** if all criteria met
- **Task returned to Plans/** with feedback if incomplete
- **Error report** in `Needs_Action/errors/` if critical issues found

## INSTRUCTIONS

1. **Read the plan file** from `Plans/`
2. **Extract acceptance criteria**:
   - Look for "## Acceptance Criteria" section
   - Parse all checkbox items
   - Note any additional quality requirements
3. **Verify each criterion**:
   - Check if expected output files exist
   - Validate file contents match requirements
   - Verify no errors in logs
   - Check against quality standards in Company_Handbook.md
4. **Run checks**:
   - All checkboxes in plan marked as done
   - Expected files exist and are not empty
   - No ERROR entries in logs for this task
   - Output matches expected format/structure
   - Documentation updated if required
   - Tests passed if applicable
5. **Make decision**:
   - **PASS**: All criteria met → Move to `Done/`
   - **FAIL**: Missing criteria → Add feedback, return to `Plans/`
   - **ERROR**: Critical issues → Move to `Needs_Action/errors/` with report
6. **Take action**:
   - If PASS: Move file to `Done/`, log completion
   - If FAIL: Add `## Verification Feedback` section to plan, log issue
   - If ERROR: Create error report, alert human
7. **Update Dashboard** (call dashboard_updater skill)

## EXAMPLES

### Example 1: Complete Task - PASS
**Input** (`Plans/20260214_plan_update_readme.md`):
```markdown
# Plan: Update README Documentation

## Step-by-Step Plan
- [x] Review new API endpoints
- [x] Draft endpoint descriptions
- [x] Create example requests/responses
- [x] Add links to API documentation
- [x] Update table of contents
- [x] Run markdown linter
- [x] Commit changes
- [x] Verify README renders correctly

## Acceptance Criteria
- [x] All new endpoints documented
- [x] Each endpoint has at least one example
- [x] Links to API docs are working
- [x] Markdown formatting is valid
- [x] No broken links
- [x] README renders correctly on GitHub
```

**Verification Process**:
1. ✅ All checkboxes marked complete
2. ✅ README.md file exists and modified today
3. ✅ No ERROR entries in logs
4. ✅ README.md contains new endpoint sections (verified by reading file)
5. ✅ Markdown linter passed (per logs)
6. ✅ Git commit found in logs

**Action**:
```
PASS - Move to Done/
Log: 2026-02-14 14:30:00 | VERIFY | Plans/20260214_plan_update_readme.md | PASS
Log: 2026-02-14 14:30:00 | MOVE | Plans/20260214_plan_update_readme.md -> Done/ | SUCCESS
```

### Example 2: Incomplete Task - FAIL
**Input** (`Plans/20260214_plan_database_research.md`):
```markdown
# Plan: Research Database Options

## Step-by-Step Plan
- [x] Document current database specs
- [x] Define traffic growth metrics
- [x] Research PostgreSQL
- [x] Research MySQL
- [ ] Research MongoDB
- [ ] Research DynamoDB
- [ ] Research CockroachDB
- [ ] Create comparison matrix
- [ ] Identify top 2 recommendations

## Acceptance Criteria
- [ ] At least 5 database options researched
- [x] Comparison matrix created (partial)
- [ ] Cost projections based on 10x traffic
- [ ] Top 2 recommendations identified
- [ ] Pros/cons documented
```

**Verification Process**:
1. ❌ Only 2 of 9 steps complete
2. ❌ Only 1 of 5 acceptance criteria met
3. ❌ Missing research on 3 databases
4. ❌ No cost projections found
5. ❌ No recommendations documented

**Action**:
```
FAIL - Return to Plans/ with feedback

Add to file:
---
## Verification Feedback
**Status**: INCOMPLETE
**Verified**: 2026-02-14 14:45

### Missing Items:
- [ ] Research MongoDB (required)
- [ ] Research DynamoDB (required)
- [ ] Research CockroachDB (required)
- [ ] Complete comparison matrix with all 5 options
- [ ] Add cost projections for 10x traffic
- [ ] Document top 2 recommendations with rationale
- [ ] Document pros/cons for each option

### Next Steps:
1. Continue research on remaining 3 database options
2. Populate comparison matrix with cost data
3. Complete recommendation section
4. Re-run verification when complete

**Estimated Remaining Effort**: 1-2 days
---

Log: 2026-02-14 14:45:00 | VERIFY | Plans/20260214_plan_database_research.md | FAIL - incomplete
```

### Example 3: Critical Error - ERROR
**Input** (`Plans/20260214_plan_stripe_integration.md`):
```markdown
# Plan: Integrate Payment System

## Step-by-Step Plan
- [x] Create Stripe test account
- [x] Set up Stripe SDK
- [x] Add credentials to .env
- [x] Create payment intent endpoint
- [x] Add Stripe Elements to UI
- [x] Test payment flow

## Acceptance Criteria
- [x] Payment intent creation works
- [x] Stripe Elements loads
- [x] Successful payments trigger confirmation
- [x] Test mode works
```

**Logs/actions.log**:
```
2026-02-14 10:30:00 | WRITE | src/payment.js | SUCCESS
2026-02-14 10:35:00 | WRITE | .env | SUCCESS
2026-02-14 10:40:00 | TEST | payment_flow | ERROR - credentials exposed in logs
2026-02-14 10:45:00 | TEST | payment_flow | SUCCESS
```

**Verification Process**:
1. ✅ All checkboxes marked complete
2. ✅ Expected files exist
3. ❌ **CRITICAL**: ERROR found - "credentials exposed in logs"
4. ❌ Security violation detected
5. ❌ Must not move to Done/ - needs human review

**Action**:
```
ERROR - Move to Needs_Action/errors/ with report

Create: Needs_Action/errors/20260214_ERROR_stripe_integration.md

---
# ERROR REPORT: Stripe Integration

**Task**: Stripe Integration
**Original Plan**: Plans/20260214_plan_stripe_integration.md
**Date**: 2026-02-14 14:50
**Severity**: CRITICAL

## Issue
Security violation detected during verification: credentials exposed in logs

## Evidence
From Logs/actions.log:
```
2026-02-14 10:40:00 | TEST | payment_flow | ERROR - credentials exposed in logs
```

## Impact
- Stripe API keys may be visible in log files
- Potential security breach if logs are stored/transmitted insecurely
- Violates Bronze Tier security principles

## Required Actions
1. [ ] Review log files for exposed credentials
2. [ ] Remove any hardcoded credentials from code
3. [ ] Verify .env file is properly .gitignored
4. [ ] Implement log sanitization to redact sensitive data
5. [ ] Run security scan
6. [ ] Re-test payment flow with sanitized logging
7. [ ] Review Company_Handbook.md security section

## Files to Review
- src/payment.js
- .env
- Logs/actions.log
- .gitignore

## Human Decision Required
This task requires human review before proceeding. Do not move to Done/ until security issues are resolved and verified.

**Next Steps**: Assign to developer for immediate security review.
---

Log: 2026-02-14 14:50:00 | VERIFY | Plans/20260214_plan_stripe_integration.md | ERROR - security violation
Log: 2026-02-14 14:50:00 | MOVE | Plans/20260214_plan_stripe_integration.md -> Needs_Action/errors/20260214_ERROR_stripe_integration.md | SUCCESS
Log: 2026-02-14 14:50:00 | ALERT | HUMAN_REVIEW_REQUIRED | Security issue in Stripe integration
```

### Example 4: All Checks Pass with Tests
**Input** (`Plans/20260214_plan_api_endpoint.md`):
```markdown
# Plan: Create User Profile API Endpoint

## Step-by-Step Plan
- [x] Design endpoint schema
- [x] Implement GET /api/user/:id
- [x] Add input validation
- [x] Add error handling
- [x] Write unit tests
- [x] Write integration tests
- [x] Update API documentation

## Acceptance Criteria
- [x] Endpoint returns user profile data
- [x] Input validation rejects invalid IDs
- [x] Returns 404 for non-existent users
- [x] Unit tests pass (coverage > 80%)
- [x] Integration tests pass
- [x] API docs updated

## Test Results
- Unit tests: 12/12 passed ✅
- Integration tests: 5/5 passed ✅
- Coverage: 92% ✅
```

**Verification Process**:
1. ✅ All checkboxes marked complete
2. ✅ All acceptance criteria met
3. ✅ Test results section shows all passing
4. ✅ Coverage above 80% threshold
5. ✅ No errors in logs
6. ✅ API documentation file updated (verified timestamp)

**Action**:
```
PASS - Move to Done/

Log: 2026-02-14 16:15:00 | VERIFY | Plans/20260214_plan_api_endpoint.md | PASS - all tests passed, coverage 92%
Log: 2026-02-14 16:15:00 | MOVE | Plans/20260214_plan_api_endpoint.md -> Done/ | SUCCESS
```

## NOTES
- **Be strict**: Better to return for more work than approve incomplete task
- **Check logs**: Always scan logs for ERROR entries related to the task
- **Security first**: Any security violations → immediate ERROR state
- **Test results**: If plan mentions tests, verify they passed
- **Documentation**: If plan includes docs, verify they exist and are current
- **Quality standards**: Reference Company_Handbook.md for non-negotiable standards
- **Human escalation**: When in doubt, escalate to human via error report
- **Clear feedback**: If returning to Plans/, be specific about what's missing
- **No assumptions**: Don't assume something is done if not explicitly verified
- **Trace files**: Use timestamps to verify files were created/modified during task execution
- **Rollback safety**: Ensure no partial/broken state before marking complete
- **Bronze rules**: Follow Bronze Tier security and verification constraints strictly
