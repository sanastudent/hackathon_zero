"""
Standalone Facebook post test using the existing saved session.
Uses JS click to bypass overlay interception on the Post button.
Run: python .claude/test_fb_post.py
"""
import asyncio
import json
import os
from pathlib import Path

SESSION_STATE = Path(__file__).parent.parent / "Secure" / "facebook_session" / "session_state.json"
POST_TEXT = "Test post from AI Employee - Gold Tier Phase 2 validation ✅ #AIEmployee #Automation"


async def main():
    from playwright.async_api import async_playwright

    if not SESSION_STATE.exists():
        print(f"ERROR: session_state.json not found at {SESSION_STATE}")
        return

    with open(SESSION_STATE, encoding="utf-8") as f:
        state = json.load(f)

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=False, args=["--no-sandbox", "--disable-gpu"])
        ctx = await browser.new_context(storage_state=state)
        page = await ctx.new_page()

        print("Navigating to facebook.com...")
        await page.goto("https://www.facebook.com", wait_until="domcontentloaded")
        await page.wait_for_timeout(3000)

        # Find and click composer
        composer_selectors = [
            '[aria-label*="What\'s on your mind"]',
            '[placeholder*="What\'s on your mind"]',
            '[role="button"]:has-text("What\'s on your mind")',
        ]
        composer = None
        for sel in composer_selectors:
            try:
                composer = await page.wait_for_selector(sel, timeout=5000)
                if composer:
                    print(f"Found composer: {sel}")
                    break
            except Exception:
                continue

        if not composer:
            print("ERROR: Could not find composer")
            await browser.close()
            return

        await composer.click()
        await page.wait_for_timeout(1500)

        # Type the text
        print("Typing post text...")
        await page.keyboard.type(POST_TEXT, delay=30)
        await page.wait_for_timeout(1000)

        # Find Post button
        post_btn_selectors = [
            '[aria-label="Post"]',
            'div[aria-label="Post"][role="button"]',
            'button:has-text("Post")',
        ]
        post_btn = None
        for sel in post_btn_selectors:
            try:
                btn = await page.wait_for_selector(sel, timeout=5000)
                if btn:
                    post_btn = btn
                    print(f"Found Post button: {sel}")
                    break
            except Exception:
                continue

        if not post_btn:
            print("ERROR: Post button not found")
            await page.screenshot(path=str(Path(__file__).parent.parent / "Assets" / "fb_debug.png"))
            print("Screenshot saved to Assets/fb_debug.png")
            await browser.close()
            return

        # Try regular click first, fall back to JS click
        print("Clicking Post button...")
        try:
            await post_btn.click(timeout=5000)
            print("Regular click succeeded")
        except Exception as e:
            print(f"Regular click failed ({e}), trying JS click...")
            await page.evaluate("(el) => el.click()", post_btn)
            print("JS click dispatched")

        await page.wait_for_timeout(3000)
        print(f"Current URL after post attempt: {page.url}")

        # Check for success
        try:
            await page.wait_for_selector('[role="alert"], [data-testid="toast"]', timeout=5000)
            print("SUCCESS: Toast/alert detected — post likely published")
        except Exception:
            print("No toast detected, but post may still have been published")
            await page.screenshot(path=str(Path(__file__).parent.parent / "Assets" / "fb_post_result.png"))
            print("Result screenshot saved to Assets/fb_post_result.png")

        await browser.close()
        print("Done.")


asyncio.run(main())
