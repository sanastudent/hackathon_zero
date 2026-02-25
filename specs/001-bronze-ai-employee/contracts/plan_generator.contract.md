# Contract: plan_generator

**Skill Name**: plan_generator
**Version**: 1.0.0
**Date**: 2026-02-14
**Status**: Active (Bronze Tier)

## Purpose

Generate step-by-step actionable plans from task descriptions, with appropriate complexity based on task scope.

## Input Contract

### Type
Task file in markdown format

### Location
`Needs_Action/task_*.md` or `Needs_Action/*.md`

### Required Fields
```markdown
# [Task Title]

OR

## Goal/Objective
[What needs to be accomplished]
```

### Optional Fields
```markdown
## Context/Background
[Why needed]

## Constraints
[Limitations]

## Deliverables
[Expected outputs]

Deadline: [date or "none"]
```

### Validation Rules
- Must have either title or goal field (non-empty)
- If present, deadline must be valid date format or "none" or "end of day"

### Example Input
```markdown
# Update Project README

Quick task: Need to update the README.md file for our internal tool.

## What to Add
- Installation instructions for new team members
- List of environment variables needed
- Basic usage examples
- Link to full documentation

Should be straightforward - just documenting what already exists.

Deadline: End of day
```

## Output Contract

### Type
Execution plan

### Location
`Plans/YYYYMMDD_plan_[task-slug].md`

### Structure
```markdown
# Plan: [Task Name]

## Task Summary
[Brief description]

## Context
[Background and constraints]

## Step-by-Step Plan
- [ ] Step 1
- [ ] Step 2
...
[3-7 for simple, 7-15 for medium, 15+ for complex]

## Acceptance Criteria
- [ ] Criterion 1
- [ ] Criterion 2

## Resources Needed
[Tools, access, information]

## Risks & Mitigation
- **Risk**: [issue]
  - **Mitigation**: [solution]

## Estimated Effort
[time estimate]

## Next Actions
1. [first step]
2. [second step]
```

### Guarantees
1. Plan complexity will match task complexity:
   - Simple (< 5 steps): 3-7 steps
   - Medium (5-10 steps): 7-15 steps
   - Complex (> 10 steps): 15-20 steps with phases
2. All steps will be actionable and ordered by dependencies
3. Acceptance criteria will be testable and measurable
4. Assumptions will be documented if requirements unclear
5. All actions logged to Logs/actions.log

### Example Output (Simple Task)
```markdown
# Plan: Update Project README

## Task Summary
Update README.md file for internal tool with installation instructions, environment variables, usage examples, and documentation links.

## Context
- Quick documentation task
- Documenting existing functionality (not creating new features)
- Target audience: New team members
- Deadline: End of day (today, 2026-02-14)

## Step-by-Step Plan
- [ ] Locate the project's existing README.md file
- [ ] Review current README content to understand structure
- [ ] Document installation instructions (step-by-step for new team members)
- [ ] List all required environment variables with descriptions
- [ ] Create 2-3 basic usage examples showing common scenarios
- [ ] Add link to full documentation (if exists, or note if needs creation)
- [ ] Run markdown linter to check formatting
- [ ] Have teammate review for clarity (if available)
- [ ] Commit changes with descriptive message

## Acceptance Criteria
- [ ] Installation section includes all steps from scratch
- [ ] All environment variables documented with purpose
- [ ] At least 2 usage examples provided
- [ ] Documentation link added (or noted as TODO if doesn't exist)
- [ ] Markdown formatting is valid (no broken syntax)
- [ ] README is clear to someone unfamiliar with the project
- [ ] Changes committed to version control

## Resources Needed
- Access to project repository
- Knowledge of current environment variables (.env file or config)
- Example usage patterns from existing code
- Documentation URL (if exists)
- Markdown linter tool (e.g., markdownlint, VSCode extension)
- Git access for committing changes

## Risks & Mitigation
- **Risk**: Missing environment variables in documentation
  - **Mitigation**: Check .env.example, config files, and deployment docs
- **Risk**: Installation steps incomplete or outdated
  - **Mitigation**: Test installation process in fresh environment if possible
- **Risk**: Examples don't reflect actual usage
  - **Mitigation**: Pull examples from existing code or tests

## Estimated Effort
1-2 hours (should complete by end of day)

## Next Actions
1. Open the project repository
2. Locate README.md (usually in root directory)
3. Start with installation instructions section
```

## Error Handling

### Scenario 1: No Clear Goal
**Condition**: Task file has no title, goal, or objective
**Action**:
- Log error to Logs/actions.log
- Create error report in Needs_Action/errors/
- Request clarification from user

### Scenario 2: Extremely Complex Task
**Condition**: Task analysis suggests > 50 steps needed
**Action**:
- Log warning to Logs/actions.log
- Break into multiple phases (Phase 1, Phase 2, etc.)
- Suggest creating multiple sub-tasks

### Scenario 3: Missing Deadline
**Condition**: No deadline specified in task file
**Action**:
- Estimate based on task complexity (simple: same day, medium: 1 week, complex: 2-4 weeks)
- Document assumption in plan
- Proceed with plan generation

## Performance Requirements

**Response Time**:
- Simple tasks: < 30 seconds
- Complex tasks: < 60 seconds

**Plan Quality**:
- Minimum 3 steps for any plan
- All steps must be actionable (start with verb)
- Steps must be ordered by dependencies
- Acceptance criteria must be measurable

## Security Requirements

- MUST log all actions to Logs/actions.log (FR-003)
- MUST NOT access credentials or .env files (FR-044)
- Plans MUST NOT include hardcoded secrets or sensitive data

## Dependencies

### Required Files
None (can generate plan from minimal input)

### Required Folders
- Needs_Action/ (read)
- Plans/ (write)
- Logs/ (append)

### Skills Invoked
None (leaf skill)

## Bronze Tier Constraints

- ✅ Human reviews plan before execution
- ✅ No automatic task execution
- ✅ All actions logged
- ✅ Dry-run mode (planning only, no implementation)

## Complexity Assessment

The plan_generator skill assesses task complexity using these criteria:

| Complexity | Indicators | Steps | Example |
| ---------- | ---------- | ----- | ------- |
| Simple | < 5 requirements, clear goal, single area | 3-7 | Update README, Fix typo, Add config |
| Medium | 5-10 requirements, some dependencies | 7-15 | API integration, Database migration |
| Complex | > 10 requirements, multiple phases | 15-20+ | Website redesign, System architecture |

## Version History

| Version | Date | Changes |
| ------- | ---- | ------- |
| 1.0.0 | 2026-02-14 | Initial contract for Bronze Tier |

## Related Contracts

- completion_verifier (verifies plans generated by this skill)
- Future: task_executor skill (Silver Tier - executes plans)

---

**Contract Owner**: Bronze Tier AI Employee System
**Last Reviewed**: 2026-02-14
**Status**: ✅ Active and Operational
