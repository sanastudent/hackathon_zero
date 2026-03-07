# Social Content Planner

## PURPOSE
Generate four coordinated social media drafts (LinkedIn, Facebook, Instagram, Twitter/X) from a single topic in one operation. Each draft is adapted to its platform's voice, limits, and style. All four are saved to `Plans/` for independent review and approval.

**Constitution Compliance**: Principle I — All three drafts require individual approval before publishing. This skill creates drafts ONLY — publishing requires separate `[APPROVED]_` workflow per platform.

**Key behaviour**: The Instagram draft always includes `Image Path: [IMAGE REQUIRED]` — the user MUST assign a real image path before submitting for Instagram approval.

## INPUT FORMAT

Create a file in `Needs_Action/` or pass content directly:

```markdown
Topic: [1-2 sentence description of the topic]
Key Points:
- [Point 1]
- [Point 2]
- [Point 3]
Target Audience: [optional — who should read this]
```

Minimum viable input: `Topic:` field with at least 5 words.

## VALIDATION

Before generating any content:
1. **Topic present**: If topic is absent or fewer than 5 words → create error file `Needs_Action/errors/ERROR_social_planner_[slug].md` with:
   ```markdown
   ## Clarification Needed
   - **Issue**: Topic too vague for cross-platform planning
   - **Questions**:
     1. What is the specific topic or theme? (5+ words please)
     2. What is the main message or takeaway?
     3. Who is the primary audience?
   ```
   Log: `SOCIAL_PLANNER | [slug] | FAIL | error:unclear_topic`
   **STOP** — do not create any drafts.

2. **Key points**: At least 1 key point preferred; if absent, extract them from the topic description.

3. **Target audience**: If not specified, default to "general professional/consumer audience".

## CONTENT GENERATION RULES

### Core principle: Same message, three voices

All three drafts must share the **same core angle and key message**. The differentiation is ONLY in:
- Tone and voice
- Character limit and structure
- Hashtag count and style
- Emoji usage

### Platform-specific style guide

| Attribute | LinkedIn | Facebook | Instagram | Twitter/X |
|-----------|----------|----------|-----------|-----------|
| Tone | Professional, third-person insight | Conversational, first-person story | Hook-first, visual, emoji-driven | Conversational, punchy, direct |
| Person | We/I (professional context) | I (personal, relatable) | You/I (visual narrative) | We/You (bold statement) |
| Length | ≤ 3,000 chars | ≤ 63,206 chars (aim ≤ 1,000) | ≤ 2,200 chars | ≤ 280 chars (strict) |
| Hashtags | 3–5 (industry terms) | 2–3 (casual) | 5–10 (mix popular + niche) | 1–2 (or none) |
| Emojis | Minimal (0–2) | Optional (0–3) | Required throughout | Optional (0–2) |
| CTA | Thought leadership question | Personal engagement question | Save/tag/comment prompt | Question or trending hook |
| Hook | Data point or contrarian insight | Relatable moment or question | Visual statement or emotion | Strongest single insight, boldly stated |

## INSTRUCTIONS

### Step 1: Parse Input
1. Extract: topic, key points, target audience
2. Run validation (see above)
3. Generate a topic slug for filenames: lowercase, hyphens, no special chars (e.g., "AI automation in 2026" → "ai-automation-2026")

### Step 2: Draft LinkedIn Post
Follow `linkedin_poster.md` Mode 1 logic:
- Opening hook: industry insight, data point, or contrarian statement
- 3 main points in numbered or bulleted format
- Professional narrative — we/I as a practitioner
- Call-to-action: thought leadership question
- 3–5 professional, industry-specific hashtags
- Target ≤ 3,000 characters
- No emojis (or at most 1–2 for visual breaks)
- Save to `Plans/linkedin_[slug].md`

### Step 3: Draft Facebook Post
Follow `facebook_poster.md` Mode 1 logic:
- Opening hook: relatable personal moment or observation
- Story-driven content — first-person, conversational
- Make the same core points but framed as personal experience
- Call-to-action: casual question ("What do you think?" / "Has this happened to you?")
- 2–3 casual hashtags (not overly corporate)
- Target ≤ 1,000 characters (well within 63,206 limit)
- Optional 1–3 emojis for naturalness
- Save to `Plans/facebook_[slug].md`

### Step 4: Draft Instagram Post
Follow `instagram_poster.md` Mode 1 logic:
- Opening hook: visual or emotional statement (Instagram users scroll fast)
- Visual narrative — describe what the image shows/feels like
- Key points framed as visual takeaways with emojis
- Call-to-action: save this / tag someone / drop a comment
- 5–10 hashtags at the end (mix: 2-3 popular e.g. #Productivity, 2-3 mid-tier, 2-3 niche)
- Target ≤ 2,200 characters
- Emojis required throughout
- **Image Path: `[IMAGE REQUIRED — assign before submitting for approval]`**
- Save to `Plans/instagram_[slug].md`

### Step 5: Draft Twitter/X Tweet
Follow `twitter_poster.md` Mode 1 logic:
- Single tweet ≤280 characters — no exceptions
- Compress the strongest single insight into the hook (first 10–15 words)
- Add a brief CTA or question if characters allow (question, link prompt, engagement hook)
- 1–2 hashtags maximum (include only if character budget allows after core message)
- Optional 0–2 emojis (more casual: use one; more professional: skip)
- If image_path is provided in the input: preserve it in metadata (image optional on Twitter)
- Save to `Plans/twitter_[slug].md`

### Step 6: Cross-Platform Consistency Check
After generating all four:
1. Verify all four drafts cover the same **core message/angle** — a reader of all four should recognise they're from the same campaign
2. Verify tone differentiation is clear (LinkedIn = authoritative, Facebook = personal, Instagram = visual, Twitter = punchy/direct)
3. Verify character limits are respected (Twitter ≤280 is strict; LinkedIn ≤3000; Instagram ≤2200)
4. Verify hashtag counts are within platform ranges
5. Verify the Twitter tweet is a true standalone (not an abbreviated version of another draft — it must make sense with no context)

### Step 7: Log and Report
1. Log: `SOCIAL_PLANNER | [slug] | SUCCESS | drafts:4`
2. Inform user:
   ```
   4 social media drafts created in Plans/:
   - Plans/linkedin_[slug].md (LinkedIn — professional tone)
   - Plans/facebook_[slug].md (Facebook — conversational tone)
   - Plans/instagram_[slug].md (Instagram — visual/emoji tone)
   - Plans/twitter_[slug].md (Twitter/X — ≤280 chars, punchy)

   IMPORTANT: Assign a real image path to Plans/instagram_[slug].md before approving for Instagram.
   Review each draft individually and move to Pending_Approval/ with [APPROVED]_ prefix to publish.
   ```

## FILE STRUCTURE

Each draft follows its platform's structure:

### LinkedIn draft (`Plans/linkedin_[slug].md`):
```markdown
# LinkedIn Post Draft

## Post Content
[Professional post text]

## Metadata
- **Platform**: linkedin
- **Topic**: [topic]
- **Character Count**: [X]/3000
- **Hashtags**: [N]
- **CTA**: yes
- **Target Audience**: [audience]
- **Tone**: Professional

## Review Checklist
- [ ] Content is accurate and professional
- [ ] Hashtags are relevant to the industry
- [ ] CTA is clear and engaging
- [ ] No sensitive information included
- [ ] Character count under 3000
```

### Facebook draft (`Plans/facebook_[slug].md`):
```markdown
# Facebook Post Draft

## Post Content
[Conversational post text]

## Metadata
- **Platform**: facebook
- **Topic**: [topic]
- **Character Count**: [X]/63206
- **Hashtags**: [N]
- **CTA**: yes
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

### Instagram draft (`Plans/instagram_[slug].md`):
```markdown
# Instagram Post Draft

## Post Content
[Visual, emoji-rich caption]

## Metadata
- **Platform**: instagram
- **Topic**: [topic]
- **Character Count**: [X]/2200
- **Hashtags**: [N]
- **Emojis**: Yes
- **CTA**: yes
- **Image Path**: [IMAGE REQUIRED — assign before submitting for approval]

## Review Checklist
- [ ] Caption is engaging and visual
- [ ] 5–10 hashtags included
- [ ] Emojis used throughout
- [ ] CTA is clear (save, tag, react)
- [ ] No sensitive information included
- [ ] Character count under 2,200
- [ ] Image path confirmed and file exists ← REQUIRED before approval
```

## EXAMPLE

### Input:
```
Topic: AI automation is transforming how small businesses operate in 2026
Key Points:
- Automated email responses save 2 hours per day
- Human approval keeps quality high
- Start with one workflow, then expand
Target Audience: Small business owners and solopreneurs
```

### Output (3 files in Plans/):

**Plans/linkedin_ai-automation-2026.md**:
```
The small business productivity gap is closing — and AI automation is the reason.

In 2026, operators who embrace workflow automation aren't replacing human judgment — they're freeing it.

Three patterns we're seeing from early adopters:

1. Email response automation saves 2+ hours daily — not by sending generic replies, but by drafting context-aware responses for human review
2. The approval loop is the feature, not a bottleneck — every automated draft passes through human eyes before delivery
3. One workflow first, then scale — the businesses winning aren't those who automated everything overnight

The result: faster responses, better quality, and more time for the work that actually requires you.

What's the first workflow you'd automate in your business?

#BusinessAutomation #AI #SmallBusiness #Productivity #FutureOfWork
```

**Plans/facebook_ai-automation-2026.md**:
```
I got 2 hours back every day last month. Here's the embarrassingly simple thing I did.

I stopped writing every email response from scratch. Instead, AI drafts it — I review, tweak if needed, and send. Takes me 30 seconds instead of 10 minutes.

The key? I still approve everything. Nothing goes out without my eyes on it. That's not a limitation — it's the whole point.

Started with email. Now I've done the same for social media scheduling and client follow-ups.

One workflow at a time. That's all it takes.

Have you tried automating anything in your business yet?

#SmallBusiness #Automation #WorkSmarter
```

**Plans/instagram_ai-automation-2026.md**:
```
2 hours. Every single day. 🕐

That's how much time small business owners are getting back with smart automation in 2026.

Not by removing humans from the process — by removing the REPETITIVE parts and keeping the humans for what actually matters. ✅

Here's the 3-step move that's working:
1️⃣ Let AI draft → you review → you send
2️⃣ Start with email responses (easiest win)
3️⃣ Expand to social + follow-ups once you trust the system

The secret isn't automation. It's the approval layer that keeps quality high. 🎯

Save this if you've been putting off automating your workflow 👇

#BusinessAutomation #SmallBusiness #Entrepreneur #ProductivityHacks #AI #WorkSmart #TimeManagement #BusinessGrowth #Solopreneur #2026
```

## NOTES
- **Four drafts, four approvals**: Each platform requires its own `[APPROVED]_` file in `Pending_Approval/`
- **Instagram image**: NEVER mark the image path as anything other than `[IMAGE REQUIRED]` unless the user provides a real path at creation time
- **Independence**: The three drafts are independent — user can approve LinkedIn but hold Facebook, etc.
- **Consistency**: Same angle, different voice — this is a content campaign, not three separate posts
- **Naming**: Use the SAME slug for all three files (e.g., `linkedin_ai-2026.md`, `facebook_ai-2026.md`, `instagram_ai-2026.md`) for easy campaign tracking
