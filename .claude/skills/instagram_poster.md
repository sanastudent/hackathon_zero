# Instagram Poster

## PURPOSE
Create Instagram post drafts from content requests AND publish approved posts to the user's Instagram profile via the Instagram MCP server. Operates in two modes:
- **Mode 1 (Draft)**: Generate post content from a content request file
- **Mode 2 (Publish)**: Send an approved post to Instagram via MCP

**Constitution Compliance**: Principle I (Human-in-the-Loop) — NEVER publish without `[APPROVED]` status. Principle II (MCP-First) — ALL posts via `instagram_create_post` MCP tool.

**IMAGE REQUIRED**: Instagram posts ALWAYS require an image. Requests without an image path must be routed to `Needs_Action/errors/` — no exceptions.

## MODE 1: DRAFT (Content Creation)

### Input
- **Content request file** from `Needs_Action/instagram_*.md`
- File MUST contain: `Image Path:` field with a valid file path
- File should also contain: topic, key points, visual description (optional)

### Output
- **Draft post** saved to `Plans/instagram_[topic-slug].md`
- **On missing image**: Error file in `Needs_Action/errors/ERROR_instagram_[slug].md`

### Instructions

1. **Read the content request** from `Needs_Action/instagram_*.md`
2. **FIRST — validate Image Path** (MANDATORY before any other processing):
   - Look for `Image Path:` field in the file
   - If absent OR value is empty/none/placeholder:
     - Create `Needs_Action/errors/ERROR_instagram_[slug].md` with:
       ```markdown
       ## Image Required
       - **Issue**: Instagram posts require an image file path
       - **Original Request**: [filename]
       - **Action Required**: Add `Image Path: /absolute/path/to/image.jpg` to your request file and resubmit
       ```
     - Log: `DRAFT | [filename] | FAIL | error:missing_image_path`
     - **STOP** — do not create a draft
3. **Extract key information**:
   - Topic or theme
   - Key points or messages
   - Image Path (confirmed present from step 2)
   - Visual description (if provided, use to inform caption style)
4. **Check topic clarity**:
   - If topic is unclear → move to `Needs_Action/errors/ERROR_instagram_[slug].md` with clarification questions
   - Log: `DRAFT | [filename] | FAIL | error:unclear_topic`
5. **Generate Instagram caption**:
   - Hook-first opening (visual, emotional, or curious — Instagram users scroll fast)
   - Main content — visual/storytelling narrative, use emojis throughout
   - Call-to-action (save this, tag a friend, double tap if you agree, etc.)
   - 5–10 relevant hashtags at the end (mix of popular and niche)
   - Emojis: required throughout the caption
   - Conversational but visually-evocative tone
6. **Validate caption**:
   - Character count MUST be ≤ 2,200
   - MUST include 5–10 hashtags
   - MUST include emojis
   - MUST include a call-to-action
   - MUST NOT contain credentials, PII, or sensitive information
7. **Save draft** to `Plans/` with filename: `instagram_[topic-slug].md`
8. **Structure**:
   ```markdown
   # Instagram Post Draft

   ## Post Content
   [The actual caption to be published]

   ## Metadata
   - **Platform**: instagram
   - **Topic**: [topic]
   - **Character Count**: [count]/2200
   - **Hashtags**: [count]
   - **Emojis**: Yes
   - **CTA**: [yes/no]
   - **Image Path**: [path from request — REQUIRED]

   ## Review Checklist
   - [ ] Caption is engaging and visual
   - [ ] 5–10 hashtags included
   - [ ] Emojis used throughout
   - [ ] CTA is clear (save, tag, react)
   - [ ] No sensitive information included
   - [ ] Character count under 2,200
   - [ ] Image path confirmed and file exists
   ```
9. **Log**: `DRAFT | [filename] | SUCCESS`
10. **Inform user**: "Instagram post draft created in Plans/. Confirm image path is correct before approving."

## MODE 2: PUBLISH (Post Execution)

### Input
- **Approved post** from `Pending_Approval/[APPROVED]_instagram_*.md` with Platform: instagram

### Output
- **On success**: File moved to `Done/[POSTED]_*.md` with post URL
- **On failure**: File moved to `Needs_Action/errors/` or `Pending_Approval/[RETRY_FAILED]_*.md`

### Instructions

#### Step 1: Validate Approval Status
1. **Verify** filename starts with `[APPROVED]_`
2. **Verify** Metadata shows Platform: instagram
3. **If not approved**: STOP. Log: `SECURITY | [filename] | REJECTED - Not approved`

#### Step 2: Validate Content
1. **Extract** caption from the "Post Content" section
2. **Extract** image_path from Metadata "Image Path" field
3. **Validate**:
   - `image_path` is non-empty and not "[IMAGE REQUIRED]" placeholder
   - Image file exists at the given path
   - Caption is non-empty
   - Character count ≤ 2,200
   - No credentials or PII detected
4. **If image_path missing or placeholder**:
   - Move to `Needs_Action/errors/ERROR_missing_image_[filename].md` with:
     ```markdown
     ## Image Path Required
     - **Issue**: Instagram post approved without a valid image path
     - **Action**: Assign a real image path to the Metadata "Image Path" field and re-approve
     ```
   - Log: `POST | [filename] | FAIL | error:missing_image_path`
   - **STOP** — do not attempt publishing
5. **If other validation fails**: Move to `Needs_Action/errors/ERROR_[filename].md`

#### Step 3: Publish via Instagram MCP
1. **Call** the `instagram_create_post` MCP tool with:
   - `image_path`: absolute path to the image file
   - `caption`: the post caption
2. **On success**:
   - Capture the returned `post_url`
   - Log: `YYYY-MM-DD HH:MM:SS | POST | [filename] | SUCCESS | url:[post_url]`
   - Proceed to Step 4 (Success)
3. **On `session_expired`**:
   - Log: `YYYY-MM-DD HH:MM:SS | POST | [filename] | FAIL | error:session_expired`
   - Alert user: "Instagram session expired. Run setup_instagram.ps1 to re-login."
   - Keep file in `Pending_Approval/` with `[APPROVED]_` prefix unchanged
4. **On `validation_error`** (image path issue from MCP):
   - Log: `YYYY-MM-DD HH:MM:SS | POST | [filename] | FAIL | error:validation_error`
   - Move to `Needs_Action/errors/ERROR_[filename].md` with image issue note
5. **On other failure**:
   - Log: `YYYY-MM-DD HH:MM:SS | POST | [filename] | FAIL | error:[error_description]`
   - Proceed to Step 5 (Retry)

#### Step 4: Handle Success
1. **Add post confirmation** to the file:
   ```markdown
   ## Post Confirmation
   - **Posted At**: [YYYY-MM-DD HH:MM:SS]
   - **Post URL**: [instagram_post_url]
   - **Status**: POSTED
   ```
2. **Rename**: change `[APPROVED]_` prefix to `[POSTED]_`
3. **Move** from `Pending_Approval/` to `Done/`
4. **Confirm**: "Instagram post published successfully. Post URL: [url]. File moved to Done/."

#### Step 5: Handle Failure — Retry Once
1. **Wait 60 seconds**
2. **Log**: `RETRY | [filename] | RETRYING`
3. **Call** `instagram_create_post` again (same image_path and caption)
4. **If retry succeeds**: Proceed to Step 4
5. **If retry fails**:
   - Log: `RETRY | [filename] | FAIL | error:[description]`
   - Log: `ESCALATE | [filename] | NEEDS_HUMAN_REVIEW`
   - **Rename** to `[RETRY_FAILED]_` prefix, keep in `Pending_Approval/`
   - **Alert user** with specific error and suggested action

## EXAMPLES

### Example 1: Draft from Content Request (with image)
**Input** (`Needs_Action/instagram_morning_routine.md`):
```
Topic: Morning coffee ritual
Key points:
- Slow mornings are productive mornings
- No phone for first 30 minutes
- Pour-over coffee as meditation
Image Path: /Users/User/Photos/morning_coffee.jpg
```

**Output** (`Plans/instagram_morning_routine.md`):
```markdown
# Instagram Post Draft

## Post Content
The slowest part of my morning is the most productive. ☕

No notifications. No emails. Just the sound of hot water hitting fresh grounds.

Pour-over coffee isn't just a drink — it's 5 minutes of actual stillness before the world starts asking things of you. 🌿

3 things I protect every morning:
- No phone for the first 30 minutes ✅
- One cup, made slowly, intentionally ✅
- A moment to just... be ✅

Your brain is freshest right after waking. Guard that time like it's the most valuable meeting of your day.

What's your morning ritual? Drop it below 👇

#MorningRoutine #SlowMorning #CoffeeLover #MindfulMorning #Productivity #Wellness #PourOver #MorningVibes #SelfCare #Intentional

## Metadata
- **Platform**: instagram
- **Topic**: Morning coffee ritual
- **Character Count**: 618/2200
- **Hashtags**: 10
- **Emojis**: Yes
- **CTA**: Yes (question + comment prompt)
- **Image Path**: /Users/User/Photos/morning_coffee.jpg

## Review Checklist
- [ ] Caption is engaging and visual
- [ ] 5–10 hashtags included
- [ ] Emojis used throughout
- [ ] CTA is clear (save, tag, react)
- [ ] No sensitive information included
- [ ] Character count under 2,200
- [ ] Image path confirmed and file exists
```

### Example 2: Missing Image Path — Error Route
**Input** (`Needs_Action/instagram_no_image.md`):
```
Topic: New product launch
Key points: New service available, early access discount
```

**Process**:
1. Image Path: missing ❌
2. Create `Needs_Action/errors/ERROR_instagram_no_image.md`
3. Log: `DRAFT | instagram_no_image.md | FAIL | error:missing_image_path`
4. STOP — no draft created

### Example 3: Publish Approved Post
**Input**: `Pending_Approval/[APPROVED]_instagram_morning_routine.md`

**Process**:
1. Validate: [APPROVED] ✅, Platform=instagram ✅, image exists ✅, ≤2,200 chars ✅
2. Call `instagram_create_post(image_path="/Users/User/Photos/morning_coffee.jpg", caption="The slowest part...")`
3. Response: `{ "status": "success", "post_url": "https://www.instagram.com/p/xyz" }`
4. Log: `2026-02-14 16:00:00 | POST | instagram_morning_routine.md | SUCCESS | url:https://www.instagram.com/p/xyz`
5. Move to `Done/[POSTED]_instagram_morning_routine.md`

## NOTES
- **NEVER publish without [APPROVED] status** — non-negotiable
- **IMAGE IS MANDATORY**: Instagram has no text-only posts. No image = no draft, no publish.
- **Character limit**: 2,200 characters maximum for Instagram captions
- **Hashtags**: 5–10 hashtags required; mix popular (#Productivity) with niche (#MorningCoffeeLover)
- **Emojis**: Required throughout — Instagram audiences expect them; absence feels robotic
- **Tone**: Hook-first, visual, emotionally resonant — write like a story, not a press release
- **Session expiry**: If session_expired returned, DO NOT retry — alert user to re-run setup_instagram.ps1
- **Image path**: Use absolute paths or paths relative to project root; confirm file exists before approving
- **Content sanitization**: NEVER include credentials, internal URLs, or PII in captions
