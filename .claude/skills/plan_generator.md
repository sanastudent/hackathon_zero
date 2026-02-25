# Plan Generator

## PURPOSE
Read any task file from Needs_Action/ and create a step-by-step actionable plan with checkboxes, acceptance criteria, and resource links.

## INPUT
- **Task file** located in `Needs_Action/` folder
- File format: Markdown with task description
- May include:
  - Goal/objective
  - Context/background
  - Constraints
  - Resources
  - Deadline

## OUTPUT
- **Plan file** saved to `Plans/` folder
- Filename: `[YYYYMMDD]_plan_[task-slug].md`
- Contains:
  - Task summary
  - Step-by-step plan with checkboxes
  - Acceptance criteria
  - Resources needed
  - Estimated effort
  - Risk assessment
  - Next actions

## INSTRUCTIONS

1. **Read the task file** from `Needs_Action/`
2. **Parse task details**:
   - Extract goal/objective
   - Identify constraints
   - Note any deadlines
   - List provided resources
3. **Analyze complexity**:
   - Simple (< 3 steps)
   - Medium (3-7 steps)
   - Complex (> 7 steps, may need breakdown)
4. **Generate step-by-step plan**:
   - Break down into atomic, testable steps
   - Order by dependencies
   - Add checkboxes for tracking
   - Include verification steps
5. **Add acceptance criteria**:
   - Clear, measurable outcomes
   - Quality checks
   - Documentation requirements
6. **Assess risks**:
   - Potential blockers
   - Unknown dependencies
   - Mitigation strategies
7. **Create plan file** in `Plans/` with structure:
   ```markdown
   # Plan: [Task Name]

   ## Task Summary
   [Brief description]

   ## Context
   [Background and constraints]

   ## Step-by-Step Plan
   - [ ] Step 1: [action]
   - [ ] Step 2: [action]
   - [ ] Step 3: [action]
   ...

   ## Acceptance Criteria
   - [ ] Criterion 1
   - [ ] Criterion 2

   ## Resources Needed
   - [Resource 1]
   - [Resource 2]

   ## Risks & Mitigation
   - Risk: [description]
     - Mitigation: [strategy]

   ## Estimated Effort
   [Time estimate]

   ## Next Actions
   1. [First action to take]
   2. [Second action]
   ```
8. **Log action** to `Logs/actions.log`

## EXAMPLES

### Example 1: Simple Task
**Input** (`Needs_Action/task_update_readme.md`):
```
# Update README Documentation

Need to update the README.md file to reflect the new API endpoints we added last week. Should include examples and link to the API docs.

Deadline: End of day
```

**Output** (`Plans/20260214_plan_update_readme.md`):
```markdown
# Plan: Update README Documentation

## Task Summary
Update README.md to document new API endpoints with examples and links to full API documentation.

## Context
- New API endpoints added last week
- Need examples for clarity
- Must link to comprehensive API docs
- Deadline: End of day (today)

## Step-by-Step Plan
- [ ] Review new API endpoints from recent commits
- [ ] Draft endpoint descriptions (method, path, purpose)
- [ ] Create example requests/responses for each endpoint
- [ ] Add links to full API documentation
- [ ] Update table of contents if needed
- [ ] Run markdown linter to check formatting
- [ ] Commit changes with descriptive message
- [ ] Verify README renders correctly on GitHub

## Acceptance Criteria
- [ ] All new endpoints documented
- [ ] Each endpoint has at least one example
- [ ] Links to API docs are working
- [ ] Markdown formatting is valid
- [ ] No broken links
- [ ] README renders correctly on GitHub

## Resources Needed
- Git commit history (last week)
- API documentation URL
- Markdown linter tool
- Access to GitHub repository

## Risks & Mitigation
- **Risk**: Missing endpoint details
  - **Mitigation**: Review git commits and check with development team
- **Risk**: Broken links to API docs
  - **Mitigation**: Verify all links before committing

## Estimated Effort
1-2 hours

## Next Actions
1. Run: `git log --since="1 week ago" --oneline` to find recent changes
2. Open README.md in editor
3. Start with endpoint list
```

### Example 2: Complex Task
**Input** (`Needs_Action/task_integrate_payment_system.md`):
```
# Integrate Payment System

We need to integrate Stripe payment processing into the checkout flow. Must support credit cards and handle webhooks for payment confirmations.

Requirements:
- Secure payment processing
- Webhook handling for async confirmations
- Error handling and retry logic
- Test mode for development

No hard deadline but priority is high.
```

**Output** (`Plans/20260214_plan_integrate_payment_system.md`):
```markdown
# Plan: Integrate Payment System

## Task Summary
Integrate Stripe payment processing into checkout flow with webhook support, error handling, and test mode.

## Context
- Payment provider: Stripe
- Scope: Credit card payments only (for now)
- Must handle async payment confirmations via webhooks
- Need robust error handling
- High priority, no hard deadline

## Step-by-Step Plan

### Phase 1: Setup & Research
- [ ] Create Stripe test account
- [ ] Review Stripe API documentation
- [ ] Set up Stripe SDK in project
- [ ] Add Stripe credentials to .env (test keys)
- [ ] Document security requirements

### Phase 2: Payment Flow Implementation
- [ ] Create payment intent endpoint
- [ ] Add client-side Stripe Elements integration
- [ ] Implement checkout form UI
- [ ] Add payment confirmation screen
- [ ] Handle payment errors on client side

### Phase 3: Webhook Integration
- [ ] Create webhook endpoint
- [ ] Verify webhook signatures
- [ ] Handle payment_intent.succeeded event
- [ ] Handle payment_intent.failed event
- [ ] Add webhook retry logic
- [ ] Test webhook with Stripe CLI

### Phase 4: Error Handling
- [ ] Add retry logic for API failures
- [ ] Implement idempotency keys
- [ ] Create error logging
- [ ] Add user-friendly error messages
- [ ] Handle edge cases (network timeout, etc.)

### Phase 5: Testing & Documentation
- [ ] Write unit tests for payment flow
- [ ] Write integration tests for webhooks
- [ ] Test with various card scenarios (success, decline, etc.)
- [ ] Document setup instructions
- [ ] Create runbook for common issues

### Phase 6: Security Review
- [ ] Verify no credentials in code
- [ ] Check HTTPS enforcement
- [ ] Validate webhook signature verification
- [ ] Review PCI compliance requirements
- [ ] Add rate limiting to payment endpoints

## Acceptance Criteria
- [ ] Can create payment intent from checkout
- [ ] Stripe Elements loads correctly
- [ ] Successful payments trigger confirmation
- [ ] Failed payments show error message
- [ ] Webhooks process payment events correctly
- [ ] Webhook signatures verified
- [ ] All credentials in .env (not hardcoded)
- [ ] Test mode works with Stripe test cards
- [ ] Error handling covers common failures
- [ ] Tests cover success and failure paths
- [ ] Documentation includes setup steps
- [ ] No security vulnerabilities introduced

## Resources Needed
- Stripe test account
- Stripe API documentation
- Stripe SDK/library for [language]
- Stripe CLI for webhook testing
- Test credit card numbers from Stripe
- .env file for credentials
- Access to deployment environment for webhooks

## Risks & Mitigation
- **Risk**: Webhook endpoint not accessible from Stripe
  - **Mitigation**: Use Stripe CLI for local testing, ensure proper deployment URL for production
- **Risk**: Security vulnerabilities (XSS, credential exposure)
  - **Mitigation**: Follow Stripe security best practices, code review, never log sensitive data
- **Risk**: Payment failures not handled gracefully
  - **Mitigation**: Comprehensive error handling, retry logic, user-friendly messages
- **Risk**: Missing idempotency causing duplicate charges
  - **Mitigation**: Implement idempotency keys on all payment requests
- **Risk**: Webhook replay attacks
  - **Mitigation**: Verify webhook signatures, implement timestamp validation

## Estimated Effort
3-5 days (depending on testing thoroughness)

## Next Actions
1. Create Stripe test account at stripe.com/register
2. Read file: `CLAUDE.md` for security principles
3. Install Stripe SDK: `[package manager] add stripe`
4. Create feature branch: `git checkout -b feature/stripe-integration`
```

### Example 3: Research Task
**Input** (`Needs_Action/task_research_database_options.md`):
```
# Research Database Options

We're outgrowing our current setup. Need to research alternative database solutions that can handle 10x traffic growth. Focus on scalability, cost, and migration complexity.
```

**Output** (`Plans/20260214_plan_research_database_options.md`):
```markdown
# Plan: Research Database Options

## Task Summary
Research and compare database solutions that can handle 10x traffic growth, focusing on scalability, cost, and migration complexity.

## Context
- Current database reaching limits
- Expected 10x traffic growth
- Key factors: scalability, cost, migration effort
- Need recommendation with pros/cons

## Step-by-Step Plan
- [ ] Document current database specs and bottlenecks
- [ ] Define traffic growth metrics (QPS, data size, etc.)
- [ ] Research candidate databases:
  - [ ] PostgreSQL (managed)
  - [ ] MySQL (managed)
  - [ ] MongoDB
  - [ ] DynamoDB
  - [ ] CockroachDB
- [ ] For each candidate, research:
  - [ ] Scalability features
  - [ ] Pricing model and cost projection
  - [ ] Migration complexity from current setup
  - [ ] Community support and documentation
  - [ ] Integration with current tech stack
- [ ] Create comparison matrix
- [ ] Identify top 2 recommendations
- [ ] Document pros/cons for each
- [ ] Estimate migration effort for top choices

## Acceptance Criteria
- [ ] At least 5 database options researched
- [ ] Comparison matrix includes: scalability, cost, migration effort, support
- [ ] Cost projections based on 10x traffic
- [ ] Migration complexity rated (simple/medium/complex)
- [ ] Top 2 recommendations identified with rationale
- [ ] Pros/cons documented for each candidate
- [ ] Next steps outlined for decision-making

## Resources Needed
- Current database metrics (QPS, data size, schema)
- Traffic growth projections
- Budget constraints
- Database vendor documentation
- Migration guide resources
- Tech stack compatibility requirements

## Risks & Mitigation
- **Risk**: Incomplete cost analysis (hidden fees)
  - **Mitigation**: Review vendor pricing docs carefully, check for egress/API fees
- **Risk**: Underestimating migration complexity
  - **Mitigation**: Consult migration guides, factor in data transformation and downtime
- **Risk**: Bias toward familiar technology
  - **Mitigation**: Evaluate all options objectively using defined criteria

## Estimated Effort
2-3 days

## Next Actions
1. Document current database metrics
2. Start research with PostgreSQL and MySQL managed options
3. Create comparison spreadsheet
```

## NOTES
- **Break down complex tasks**: If task has > 10 steps, consider breaking into sub-plans
- **Be specific**: Use actionable verbs (Create, Update, Test, Deploy)
- **Include verification**: Each major step should have a way to verify completion
- **Estimate realistically**: Factor in testing, documentation, review time
- **Flag unknowns**: If dependencies unclear, mark as "Need clarification" and move to `Needs_Action/errors/`
- **Reference resources**: Link to docs, APIs, examples where helpful
- **Consider rollback**: For risky changes, include rollback steps
