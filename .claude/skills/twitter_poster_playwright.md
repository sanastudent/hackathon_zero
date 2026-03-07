# Twitter/X Poster (Playwright)

## PURPOSE
Create Twitter/X tweet drafts from content requests AND publish approved tweets via the Twitter/X Playwright MCP server. Operates in two modes:
- **Mode 1 (Draft)**: Generate tweet content from a content request file
- **Mode 2 (Publish)**: Send an approved tweet to Twitter/X via MCP

**Constitution Compliance**: Principle I (Human-in-the-Loop) — NEVER publish without `[APPROVED]` status. Principle II (MCP-First) — ALL posts via `twitter_post` MCP tool.

## MODE 1: DRAFT (Content Creation)

### Input
- **Content request file** from `Needs_Action/twitter_*.md`
- File should contain: topic, key points, tone (optional), image path (optional)

### Output
- **Draft tweet** saved to `Plans/twitter_[topic-slug].md`

### Instructions

1. **Read the content request** from `Needs_Action/twitter_*.md`
2. **Extract key information**:
   - Topic or theme
   - Key points or messages
   - Tone (optional — default: conversational/casual)
   - Image Path (if specified, optional for Twitter/X)
3. **Check for clarity**:
   - If the topic is unclear or missing → move file to `Needs_Action/errors/ERROR_twitter_[slug].md` with:
     ```markdown
     ## Clarification Needed
     - **Issue**: Content request lacks clear topic
     - **Questions**:
       1. What specific topic should the tweet cover?
       2. What is the core message or call-to-action?
       3. What tone? (casual / professional / promotional)
     ```
   - Log: `DRAFT | [filename] | FAIL | error:unclear_topic`
4. **Generate tweet**:
   - Punchy opening hook — first 8 words must grab attention
   - Core message — direct, conversational, maximum value per character
   - Optional: 1–3 relevant hashtags (casual, trending where appropriate)
   - Optional: call-to-action (question, link, or emoji prompt)
   - **HARD LIMIT**: tweet text MUST be ≤ 280 characters (verify before saving)
5. **Validate tweet**:
   - Character count MUST be ≤ 280
   - MUST NOT contain credentials, PII, or sensitive information
   - If image path specified but file doesn't exist → add WARNING to metadata
6. **Save draft** to `Plans/` with filename: `twitter_[topic-slug].md`
7. **Structure**:
   ```markdown
   # Twitter/X Post Draft

   ## Post Content
   [The actual tweet text — ≤280 characters]

   ## Metadata
   - **Platform**: twitter
   - **Topic**: [topic]
   - **Character Count**: [count]/280
   - **Hashtags**: [count]
   - **Tone**: [Casual / Professional / Promotional]
   - **Image Path**: [path or none]

   ## Review Checklist
   - [ ] Tweet text is ≤ 280 characters
   - [ ] Opening hook grabs attention
   - [ ] Core message is clear and direct
   - [ ] No sensitive information included
   - [ ] Image path valid (if using image)
   - [ ] → Move to Pending_Approval/ to publish
   ```
8. **Log**: `DRAFT | [filename] | SUCCESS`
9. **Inform user**: "Twitter/X draft created in Plans/. Review and approve when ready."

## MODE 2: PUBLISH (Post Execution)

### Input
- **Approved tweet** from `Pending_Approval/[APPROVED]_twitter_*.md` with Platform: twitter

### Output
- **On success**: File moved to `Done/[POSTED]_*.md` with tweet URL
- **On failure**: File moved to `Needs_Action/errors/` or renamed `[RETRY_FAILED]_*.md`

### Instructions

#### Step 1: Validate Approval Status
1. **Verify** filename starts with `[APPROVED]_`
2. **Verify** Metadata shows Platform: twitter
3. **If not approved**: STOP. Log: `SECURITY | [filename] | REJECTED - Not approved`

#### Step 2: Validate Content
1. **Extract** the tweet text from the "Post Content" section
2. **Extract** image_path from Metadata "Image Path" field (empty string if "none")
3. **Validate**:
   - Content is non-empty
   - Character count ≤ 280
   - No credentials or PII detected
4. **If validation fails**: Move to `Needs_Action/errors/ERROR_[filename].md`

#### Step 3: Publish via Twitter/X MCP
1. **Call** the `twitter_post` MCP tool with:
   - `text`: the tweet text
   - `media_path`: image file path (or "" if no image)
2. **On success**:
   - Capture the returned `tweet_url`
   - Log: `YYYY-MM-DD HH:MM:SS | TWEET | [filename] | SUCCESS | url:[tweet_url]`
   - Proceed to Step 4 (Success)
3. **On `session_expired`**:
   - Log: `YYYY-MM-DD HH:MM:SS | TWEET | [filename] | FAIL | error:session_expired`
   - Alert user: "Twitter session expired. Run setup_twitter.ps1 to re-login."
   - Keep file in `Pending_Approval/` with `[APPROVED]_` prefix unchanged
4. **On other failure**:
   - Log: `YYYY-MM-DD HH:MM:SS | TWEET | [filename] | FAIL | error:[description]`
   - Proceed to Step 5 (Retry)

#### Step 4: Handle Success
1. **Add post confirmation** to the file:
   ```markdown
   ## Post Confirmation
   - **Posted At**: [YYYY-MM-DD HH:MM:SS]
   - **Tweet URL**: [tweet_url]
   - **Status**: POSTED
   ```
2. **Rename**: change `[APPROVED]_` prefix to `[POSTED]_`
3. **Move** from `Pending_Approval/` to `Done/`
4. **Confirm**: "Tweet published successfully. URL: [url]. File moved to Done/."

#### Step 5: Handle Failure — Retry Once
1. **Wait 60 seconds**
2. **Log**: `RETRY | [filename] | RETRYING`
3. **Call** `twitter_post` again
4. **If retry succeeds**: Proceed to Step 4
5. **If retry fails**:
   - Log: `RETRY | [filename] | FAIL | error:[description]`
   - **Rename** to `[RETRY_FAILED]_` prefix, keep in `Pending_Approval/`
   - **Alert user** with specific error and suggested action

## EXAMPLES

### Example 1: Draft from Content Request
**Input** (`Needs_Action/twitter_product_launch.md`):
```
Topic: Launching new AI employee automation tool
Key points:
- No API keys needed
- Works with Playwright session
- Post tweets hands-free
Tone: Casual / excited
```

**Output** (`Plans/twitter_product_launch.md`):
```markdown
# Twitter/X Post Draft

## Post Content
We just shipped something that posts tweets for you — no API keys, no OAuth setup.

Just log in once. Session saves. Posts happen automatically. 🤖

The future of social automation is here.

#AI #Automation #BuildInPublic

## Metadata
- **Platform**: twitter
- **Topic**: AI employee automation tool launch
- **Character Count**: 192/280
- **Hashtags**: 3
- **Tone**: Casual / Excited
- **Image Path**: none

## Review Checklist
- [ ] Tweet text is ≤ 280 characters
- [ ] Opening hook grabs attention
- [ ] Core message is clear and direct
- [ ] No sensitive information included
- [ ] Image path valid (if using image)
- [ ] → Move to Pending_Approval/ to publish
```

### Example 2: Publish Approved Tweet
**Input**: `Pending_Approval/[APPROVED]_twitter_product_launch.md`

**Process**:
1. Validate: [APPROVED] ✅, Platform=twitter ✅, ≤280 chars ✅
2. Call `twitter_post(text="We just shipped something...", media_path="")`
3. Response: `{ "status": "success", "tweet_url": "https://x.com/yourhandle/status/123456" }`
4. Log: `2026-03-05 10:00:00 | TWEET | twitter_product_launch.md | SUCCESS | url:https://x.com/yourhandle/status/123456`
5. Move to `Done/[POSTED]_twitter_product_launch.md`

### Example 3: Unclear Content Request
**Input** (`Needs_Action/twitter_vague.md`):
```
Post something about my business.
```

**Process**:
1. Topic: unclear ❌
2. Move to `Needs_Action/errors/ERROR_twitter_vague.md`
3. Add clarification questions
4. Log: `DRAFT | twitter_vague.md | FAIL | error:unclear_topic`

## NOTES
- **NEVER publish without [APPROVED] status** — non-negotiable
- **Character limit**: 280 characters HARD MAXIMUM — count before saving draft
- **Hashtags**: 1–3 optional; casual/trending only, not corporate tags
- **Tone**: punchy, direct, conversational — Twitter rewards brevity
- **Images**: Optional; if provided in Image Path, passed to `twitter_post`
- **Session expiry**: If session_expired returned, DO NOT retry — alert user to run setup_twitter.ps1
- **MCP tool**: Use `twitter_post` — NOT `twitter_create_post` (Twitter Playwright MCP naming)
- **Content sanitisation**: NEVER include credentials, internal URLs, or PII in tweet text
