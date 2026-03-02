# Facebook Poster

## PURPOSE
Create Facebook post drafts from content requests AND publish approved posts to the user's Facebook profile via the Facebook MCP server. Operates in two modes:
- **Mode 1 (Draft)**: Generate post content from a content request file
- **Mode 2 (Publish)**: Send an approved post to Facebook via MCP

**Constitution Compliance**: Principle I (Human-in-the-Loop) — NEVER publish without `[APPROVED]` status. Principle II (MCP-First) — ALL posts via `facebook_create_post` MCP tool.

## MODE 1: DRAFT (Content Creation)

### Input
- **Content request file** from `Needs_Action/facebook_*.md`
- File should contain: topic, key points, target audience (optional), image path (optional)

### Output
- **Draft post** saved to `Plans/facebook_[topic-slug].md`

### Instructions

1. **Read the content request** from `Needs_Action/facebook_*.md`
2. **Extract key information**:
   - Topic or theme
   - Key points or messages
   - Target audience (if specified, default: general public / friends and followers)
   - Image Path (if specified, optional for Facebook)
3. **Check for clarity**:
   - If the topic is unclear or missing → move file to `Needs_Action/errors/ERROR_facebook_[slug].md` with:
     ```markdown
     ## Clarification Needed
     - **Issue**: Content request lacks clear topic
     - **Questions**:
       1. What specific topic should the post cover?
       2. Who is the target audience?
       3. What is the main goal (engagement, announcement, community)?
     ```
   - Log: `DRAFT | [filename] | FAIL | error:unclear_topic`
4. **Generate conversational Facebook post**:
   - Opening hook (relatable, curiosity-driving first line)
   - Main content with key points — personal, story-driven tone
   - Call-to-action (question, share prompt, or reaction request)
   - 2–3 relevant hashtags (casual, not corporate)
   - Conversational, first-person tone (never overly formal)
5. **Validate post**:
   - Character count MUST be ≤ 63,206
   - MUST include 2–3 hashtags
   - MUST include a call-to-action
   - MUST NOT contain credentials, PII, or sensitive information
6. **Save draft** to `Plans/` with filename: `facebook_[topic-slug].md`
7. **Structure**:
   ```markdown
   # Facebook Post Draft

   ## Post Content
   [The actual post text to be published]

   ## Metadata
   - **Platform**: facebook
   - **Topic**: [topic]
   - **Character Count**: [count]/63206
   - **Hashtags**: [count]
   - **CTA**: [yes/no]
   - **Tone**: Conversational
   - **Image Path**: [path or none]

   ## Review Checklist
   - [ ] Content is accurate and authentic
   - [ ] Hashtags are relevant and casual (not corporate)
   - [ ] CTA is engaging (question or reaction prompt)
   - [ ] No sensitive information included
   - [ ] Character count under 63,206
   - [ ] Image path assigned (if using image)
   ```
8. **Log**: `DRAFT | [filename] | SUCCESS`
9. **Inform user**: "Facebook post draft created in Plans/. Review and submit for approval when ready."

## MODE 2: PUBLISH (Post Execution)

### Input
- **Approved post** from `Pending_Approval/[APPROVED]_facebook_*.md` with Platform: facebook

### Output
- **On success**: File moved to `Done/[POSTED]_*.md` with post URL
- **On failure**: File moved to `Needs_Action/errors/` or `Pending_Approval/[RETRY_FAILED]_*.md`

### Instructions

#### Step 1: Validate Approval Status
1. **Verify** filename starts with `[APPROVED]_`
2. **Verify** Metadata shows Platform: facebook
3. **If not approved**: STOP. Log: `SECURITY | [filename] | REJECTED - Not approved`

#### Step 2: Validate Content
1. **Extract** the post text from the "Post Content" section
2. **Extract** image_path from Metadata "Image Path" field (empty string if "none")
3. **Validate**:
   - Content is non-empty
   - Character count ≤ 63,206
   - No credentials or PII detected
4. **If validation fails**: Move to `Needs_Action/errors/ERROR_[filename].md`

#### Step 3: Publish via Facebook MCP
1. **Call** the `facebook_create_post` MCP tool with:
   - `text`: the post text
   - `image_path`: image file path (or "" if no image)
2. **On success**:
   - Capture the returned `post_url`
   - Log: `YYYY-MM-DD HH:MM:SS | POST | [filename] | SUCCESS | url:[post_url]`
   - Proceed to Step 4 (Success)
3. **On `session_expired`**:
   - Log: `YYYY-MM-DD HH:MM:SS | POST | [filename] | FAIL | error:session_expired`
   - Alert user: "Facebook session expired. Run setup_facebook.ps1 to re-login."
   - Keep file in `Pending_Approval/` with `[APPROVED]_` prefix unchanged
4. **On other failure**:
   - Log: `YYYY-MM-DD HH:MM:SS | POST | [filename] | FAIL | error:[error_description]`
   - Proceed to Step 5 (Retry)

#### Step 4: Handle Success
1. **Add post confirmation** to the file:
   ```markdown
   ## Post Confirmation
   - **Posted At**: [YYYY-MM-DD HH:MM:SS]
   - **Post URL**: [facebook_post_url]
   - **Status**: POSTED
   ```
2. **Rename**: change `[APPROVED]_` prefix to `[POSTED]_`
3. **Move** from `Pending_Approval/` to `Done/`
4. **Confirm**: "Facebook post published successfully. Post URL: [url]. File moved to Done/."

#### Step 5: Handle Failure — Retry Once
1. **Wait 60 seconds**
2. **Log**: `RETRY | [filename] | RETRYING`
3. **Call** `facebook_create_post` again
4. **If retry succeeds**: Proceed to Step 4
5. **If retry fails**:
   - Log: `RETRY | [filename] | FAIL | error:[description]`
   - Log: `ESCALATE | [filename] | NEEDS_HUMAN_REVIEW`
   - **Rename** to `[RETRY_FAILED]_` prefix, keep in `Pending_Approval/`
   - **Alert user** with specific error and suggested action

## EXAMPLES

### Example 1: Draft from Content Request
**Input** (`Needs_Action/facebook_productivity_tips.md`):
```
Topic: Morning productivity routine
Key points:
- Wake up without checking phone first
- 3 priority tasks before 10am
- 20-minute walk clears the head
Audience: Remote workers and solopreneurs
```

**Output** (`Plans/facebook_productivity_tips.md`):
```markdown
# Facebook Post Draft

## Post Content
I stopped checking my phone for the first 30 minutes every morning, and it changed everything.

Here's my 3-step routine that's made me genuinely more productive:

1. Write down my 3 must-do tasks (before email, before Slack)
2. Quick 20-minute walk — no podcasts, just thinking time
3. Deep work block until 10am, then open the inbox

The difference? I actually finish my most important work instead of spending the morning reacting to everyone else's priorities.

What does your morning routine look like? Would love to swap ideas!

#Productivity #RemoteWork #MorningRoutine

## Metadata
- **Platform**: facebook
- **Topic**: Morning productivity routine
- **Character Count**: 542/63206
- **Hashtags**: 3
- **CTA**: Yes (question)
- **Tone**: Conversational
- **Image Path**: none

## Review Checklist
- [ ] Content is accurate and authentic
- [ ] Hashtags are relevant and casual (not corporate)
- [ ] CTA is engaging (question or reaction prompt)
- [ ] No sensitive information included
- [ ] Character count under 63,206
- [ ] Image path assigned (if using image)
```

### Example 2: Publish Approved Post
**Input**: `Pending_Approval/[APPROVED]_facebook_productivity_tips.md`

**Process**:
1. Validate: [APPROVED] ✅, Platform=facebook ✅, ≤63,206 chars ✅
2. Call `facebook_create_post(text="I stopped checking my phone...", image_path="")`
3. Response: `{ "status": "success", "post_url": "https://www.facebook.com/posts/xyz" }`
4. Log: `2026-02-14 16:00:00 | POST | facebook_productivity_tips.md | SUCCESS | url:https://www.facebook.com/posts/xyz`
5. Move to `Done/[POSTED]_facebook_productivity_tips.md`

### Example 3: Unclear Content Request
**Input** (`Needs_Action/facebook_vague.md`):
```
Post something about my business.
```

**Process**:
1. Topic: unclear ❌
2. Move to `Needs_Action/errors/ERROR_facebook_vague.md`
3. Add clarification questions
4. Log: `DRAFT | facebook_vague.md | FAIL | error:unclear_topic`

## NOTES
- **NEVER publish without [APPROVED] status** — non-negotiable
- **Character limit**: 63,206 characters maximum for Facebook posts
- **Hashtags**: 2–3 casual, conversational hashtags (not LinkedIn-style corporate tags)
- **Tone**: First-person, conversational, relatable — avoid corporate/formal language
- **Images**: Optional for Facebook; if provided in Image Path, passed to `facebook_create_post`
- **Session expiry**: If session_expired returned, DO NOT retry — alert user to re-run setup_facebook.ps1
- **CTA**: Every post should invite engagement (question, share, reaction)
- **Content sanitization**: NEVER include credentials, internal URLs, or PII in post content
