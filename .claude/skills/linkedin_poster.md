# LinkedIn Poster

## PURPOSE
Create professional LinkedIn post drafts from content requests AND publish approved posts to the user's LinkedIn profile via the LinkedIn MCP server. Operates in two modes:
- **Mode 1 (Draft)**: Generate post content from a content request file
- **Mode 2 (Publish)**: Send an approved post to LinkedIn via MCP

**Constitution Compliance**: Principle I (Human-in-the-Loop) — NEVER publish without `[APPROVED]` status. Principle II (MCP-First) — ALL posts via `linkedin_create_post` MCP tool.

## MODE 1: DRAFT (Content Creation)

### Input
- **Content request file** from `Needs_Action/linkedin_*.md`
- File should contain: topic, key points, target audience (optional)

### Output
- **Draft post** saved to `Plans/[linkedin-topic-slug].md`

### Instructions

1. **Read the content request** from `Needs_Action/linkedin_*.md`
2. **Extract key information**:
   - Topic or theme
   - Key points or messages
   - Target audience (if specified, default: professional network)
   - Desired tone (if specified, default: professional and engaging)
3. **Check for clarity**:
   - If the topic is unclear or missing → move file to `Needs_Action/errors/` with:
     ```markdown
     ## Clarification Needed
     - **Issue**: Content request lacks clear topic
     - **Questions**:
       1. What specific topic should the post cover?
       2. Who is the target audience?
       3. What is the main goal (thought leadership, engagement, lead generation)?
     ```
   - Log: `DRAFT | [filename] | FAIL | error:unclear_topic`
4. **Generate professional post**:
   - Opening hook (attention-grabbing first line)
   - Main content with key points
   - Call-to-action (question, invitation, or next step)
   - 3-5 relevant hashtags
   - Professional, authentic tone
5. **Validate post**:
   - Character count MUST be ≤ 3000
   - MUST include 3-5 hashtags
   - MUST include a call-to-action
   - MUST NOT contain credentials, PII, or sensitive information
6. **Save draft** to `Plans/` with filename: `linkedin_[topic-slug].md`
7. **Structure**:
   ```markdown
   # LinkedIn Post Draft

   ## Post Content
   [The actual post text to be published]

   ## Metadata
   - **Topic**: [topic]
   - **Character Count**: [count]/3000
   - **Hashtags**: [count]
   - **CTA**: [yes/no]
   - **Target Audience**: [audience]
   - **Tone**: Professional

   ## Review Checklist
   - [ ] Content is accurate and professional
   - [ ] Hashtags are relevant to the industry
   - [ ] CTA is clear and engaging
   - [ ] No sensitive information included
   - [ ] Character count under 3000
   ```
8. **Log**: `DRAFT | [filename] | SUCCESS`
9. **Inform user**: "LinkedIn post draft created in Plans/. Review and submit for approval when ready."

## MODE 2: PUBLISH (Post Execution)

### Input
- **Approved post** from `Pending_Approval/[APPROVED]_*.md` with type=linkedin

### Output
- **On success**: File moved to `Done/[POSTED]_*.md` with post URL
- **On failure**: File moved to `Needs_Action/errors/` or `Pending_Approval/[RETRY_FAILED]_*.md`

### Instructions

#### Step 1: Validate Approval Status
1. **Verify** filename starts with `[APPROVED]_`
2. **Verify** Approval Metadata shows Status=APPROVED and Type=linkedin
3. **If not approved**: STOP. Log: `SECURITY | [filename] | REJECTED - Not approved`

#### Step 2: Validate Content
1. **Extract** the post text from the "Post Content" section
2. **Validate**:
   - Content is non-empty
   - Character count ≤ 3000
   - No credentials or PII detected
3. **If validation fails**: Move to `Needs_Action/errors/ERROR_[filename].md`

#### Step 3: Publish via LinkedIn MCP
1. **Call** the `linkedin_create_post` MCP tool with:
   - `content`: the post text
   - `visibility`: "PUBLIC" (default)
2. **On success**:
   - Capture the returned `post_url`
   - Log: `YYYY-MM-DD HH:MM:SS | POST | [filename] | SUCCESS | url:[post_url]`
   - Proceed to Step 4 (Success)
3. **On failure**:
   - Log: `YYYY-MM-DD HH:MM:SS | POST | [filename] | FAIL | error:[error_description]`
   - Proceed to Step 5 (Retry)

#### Step 4: Handle Success
1. **Add post confirmation** to the file:
   ```markdown
   ## Post Confirmation
   - **Posted At**: [YYYY-MM-DD HH:MM:SS]
   - **Post URL**: [linkedin_post_url]
   - **Status**: POSTED
   ```
2. **Rename**: change `[APPROVED]_` prefix to `[POSTED]_`
3. **Move** from `Pending_Approval/` to `Done/`
4. **Confirm**: "LinkedIn post published successfully. Post URL: [url]. File moved to Done/."

#### Step 5: Handle Failure — Retry Once
1. **Wait 60 seconds**
2. **Log**: `RETRY | [filename] | RETRYING`
3. **Call** `linkedin_create_post` again
4. **If retry succeeds**: Proceed to Step 4
5. **If retry fails**:
   - Log: `RETRY | [filename] | FAIL | error:[description]`
   - Log: `ESCALATE | [filename] | NEEDS_HUMAN_REVIEW`
   - **Rate limit error**: Rename to `[RATE_LIMITED]_` prefix, keep in `Pending_Approval/`
   - **Other error**: Rename to `[RETRY_FAILED]_` prefix, keep in `Pending_Approval/`
   - **Alert user** with specific error and retry-after time if available

## EXAMPLES

### Example 1: Draft from Content Request
**Input** (`Needs_Action/linkedin_ai_automation.md`):
```
Topic: AI automation in business operations
Key points:
- Reduces manual work by 60%
- Human approval keeps quality high
- Start with email automation, then expand
Audience: Small business owners and solopreneurs
```

**Output** (`Plans/linkedin_ai_automation.md`):
```markdown
# LinkedIn Post Draft

## Post Content
I automated 60% of my daily email responses last month. Here's what I learned:

The secret isn't removing humans from the loop — it's putting them where they matter most.

Our approach:
1. AI drafts responses based on context and history
2. Human reviews and approves each one
3. System sends automatically after approval

The result? Response time dropped from 4 hours to 30 minutes. Quality actually improved because I had more time to focus on the emails that truly needed my attention.

Start small. Automate email responses first. Once you trust the system, expand to social media, scheduling, and more.

What repetitive task would you automate first?

#AI #BusinessAutomation #Productivity #SmallBusiness #FutureOfWork

## Metadata
- **Topic**: AI automation in business operations
- **Character Count**: 642/3000
- **Hashtags**: 5
- **CTA**: Yes (question)
- **Target Audience**: Small business owners and solopreneurs
- **Tone**: Professional

## Review Checklist
- [ ] Content is accurate and professional
- [ ] Hashtags are relevant to the industry
- [ ] CTA is clear and engaging
- [ ] No sensitive information included
- [ ] Character count under 3000
```

### Example 2: Publish Approved Post
**Input**: `Pending_Approval/[APPROVED]_linkedin_ai_automation.md`

**Process**:
1. Validate: [APPROVED] ✅, type=linkedin ✅, ≤3000 chars ✅
2. Call `linkedin_create_post(content="I automated 60%...", visibility="PUBLIC")`
3. Response: `{ "success": true, "post_url": "https://linkedin.com/posts/xyz" }`
4. Log: `2026-02-14 16:00:00 | POST | linkedin_ai_automation.md | SUCCESS | url:https://linkedin.com/posts/xyz`
5. Move to `Done/[POSTED]_linkedin_ai_automation.md`

### Example 3: Unclear Content Request
**Input** (`Needs_Action/linkedin_unclear.md`):
```
Make a post about something interesting.
```

**Process**:
1. Topic: unclear ❌
2. Move to `Needs_Action/errors/ERROR_linkedin_unclear.md`
3. Add clarification questions (topic, audience, goal)
4. Log: `DRAFT | linkedin_unclear.md | FAIL | error:unclear_topic`

## NOTES
- **NEVER publish without [APPROVED] status** — non-negotiable
- **Text posts only** in Silver Tier (images/videos require Marketing API — OOS)
- **Character limit**: 3000 characters maximum for LinkedIn posts
- **Hashtags**: Always include 3-5 relevant, professional hashtags
- **CTA**: Every post should end with engagement prompt (question or invitation)
- **Token expiry**: LinkedIn access tokens expire after 60 days. If AUTH_EXPIRED, alert user via Dashboard
- **Rate limits**: If rate limited, log the retry-after time and use [RATE_LIMITED] prefix
- **Content sanitization**: NEVER include credentials, internal URLs, or PII in post content
