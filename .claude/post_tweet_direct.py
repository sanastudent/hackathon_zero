"""Standalone script to post a tweet with proper GDPR consent handling."""
import asyncio
import os
import random
import sys


async def dismiss_consent(page):
    """Accept or dismiss Twitter's cookie consent dialog properly."""
    try:
        # Check if consent mask is present
        mask = await page.query_selector('[data-testid="twc-cc-mask"]')
        if not mask:
            return False

        print("Cookie consent overlay detected — looking for accept button...")

        # Log what's inside the layers div
        layer_html = await page.evaluate("""() => {
            const layers = document.getElementById('layers');
            return layers ? layers.innerHTML.substring(0, 2000) : 'no layers div';
        }""")
        print(f"Layers content (first 500 chars): {layer_html[:500]}")

        accept_selectors = [
            '[data-testid="gdpr-banner-accept"]',
            'button[data-testid*="accept"]',
            'div[data-testid*="accept"]',
            'span:has-text("Accept all")',
            'button:has-text("Accept all")',
            'button:has-text("Agree")',
            '[role="button"]:has-text("Accept all")',
            '[role="button"]:has-text("Accept")',
        ]
        for sel in accept_selectors:
            try:
                btn = await page.query_selector(sel)
                if btn:
                    print(f"Found accept button: {sel}")
                    await btn.click(force=True)
                    await asyncio.sleep(2)
                    # Check if mask is gone
                    mask2 = await page.query_selector('[data-testid="twc-cc-mask"]')
                    if not mask2:
                        print("Consent accepted successfully!")
                        return True
            except Exception as e:
                print(f"Selector {sel} failed: {e}")
                continue

        # If no button found, try pressing Escape or clicking outside
        print("No accept button found — trying keyboard dismiss...")
        await page.keyboard.press("Escape")
        await asyncio.sleep(1)
        return False
    except Exception as e:
        print(f"Consent dismiss error: {e}")
        return False


async def post_tweet(text: str):
    from playwright.async_api import async_playwright

    session_path = "Secure/twitter_session"

    async with async_playwright() as p:
        browser = await p.chromium.launch_persistent_context(
            session_path,
            headless=False,
            args=[
                "--no-sandbox",
                "--disable-gpu",
                "--disable-blink-features=AutomationControlled",
                "--no-first-run",
            ],
        )

        page = browser.pages[0] if browser.pages else await browser.new_page()

        print("Navigating to home first...")
        for attempt in range(3):
            try:
                await page.goto("https://x.com/home", wait_until="domcontentloaded", timeout=20000)
                break
            except Exception as e:
                if attempt == 2:
                    raise
                print(f"Nav attempt {attempt+1} failed: {e}, retrying...")
                await asyncio.sleep(3)

        await asyncio.sleep(3)

        # Handle consent properly
        await dismiss_consent(page)

        # Navigate to compose
        print("Navigating to compose page...")
        await page.goto("https://x.com/compose/post", wait_until="domcontentloaded", timeout=20000)
        await asyncio.sleep(3)

        await dismiss_consent(page)

        print("Finding and focusing text area...")
        inp = await page.wait_for_selector('[data-testid="tweetTextarea_0"]', timeout=10000)

        # Focus via JS
        await page.evaluate("""() => {
            const el = document.querySelector('[data-testid="tweetTextarea_0"]');
            if (el) el.focus();
        }""")
        await asyncio.sleep(0.5)

        print(f"Typing: {text}")
        for ch in text:
            await page.keyboard.type(ch)
            await asyncio.sleep(random.uniform(0.04, 0.09))

        await asyncio.sleep(2)

        btn_state = await page.evaluate("""() => {
            const el = document.querySelector('[data-testid="tweetTextarea_0"]');
            const btn = document.querySelector('[data-testid="tweetButtonInline"]')
                     || document.querySelector('[data-testid="tweetButton"]');
            return {
                text: el ? el.innerText.trim() : '',
                btnDisabled: btn ? (btn.disabled || btn.getAttribute('aria-disabled') === 'true') : null,
                btnFound: !!btn,
                btnHTML: btn ? btn.outerHTML.substring(0, 300) : 'not found',
            };
        }""")
        print(f"State: text='{btn_state.get('text')}' btnDisabled={btn_state.get('btnDisabled')} btnFound={btn_state.get('btnFound')}")
        print(f"Button HTML: {btn_state.get('btnHTML')}")

        # Try Ctrl+Enter
        print("Pressing Ctrl+Enter to post...")
        await page.keyboard.press("Control+Enter")
        await asyncio.sleep(4)

        final_url = page.url
        print(f"URL after Ctrl+Enter: {final_url}")

        if "compose" not in final_url:
            print("SUCCESS: Tweet posted!")
            await browser.close()
            return final_url

        # JS click fallback
        print("Trying JS click on Post button...")
        await page.evaluate("""() => {
            const btn = document.querySelector('[data-testid="tweetButtonInline"]')
                     || document.querySelector('[data-testid="tweetButton"]');
            if (btn) btn.click();
        }""")
        await asyncio.sleep(4)

        final_url = page.url
        print(f"Final URL: {final_url}")
        if "compose" not in final_url:
            print("SUCCESS!")
        else:
            print("Still on compose. Please check Twitter manually.")

        await browser.close()
        return final_url


if __name__ == "__main__":
    text = sys.argv[1] if len(sys.argv) > 1 else "Video capture test - Twitter working"
    os.chdir(os.path.join(os.path.dirname(__file__), ".."))
    asyncio.run(post_tweet(text))
