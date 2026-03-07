"""Standalone Instagram post script — no MCP, no auto_init race condition."""
import asyncio
import json
import os
import random
import sys

IMAGE_PATH = r"C:\Users\User\Desktop\hackathon_zero\Assets\instagram_smoke_test.png"
CAPTION = "Video capture test - Instagram working"
SESSION_DIR = r"C:\Users\User\Desktop\hackathon_zero\Secure\instagram_session"
STATE_FILE = os.path.join(SESSION_DIR, "session_state.json")


async def main():
    from playwright.async_api import async_playwright

    print("[1/7] Launching browser...")
    async with async_playwright() as pw:
        ctx = await pw.chromium.launch_persistent_context(
            user_data_dir=SESSION_DIR,
            headless=False,
            args=[
                "--no-sandbox", "--disable-gpu", "--disable-gpu-compositing",
                "--disable-dev-shm-usage", "--disable-blink-features=AutomationControlled",
                "--no-first-run", "--no-default-browser-check",
                "--window-size=1280,900", "--window-position=100,100",
            ],
        )
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()

        print("[2/7] Restoring session cookies...")
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            state = json.load(f)
        ig_cookies = [c for c in state.get("cookies", []) if "instagram" in c.get("domain", "")]
        await ctx.add_cookies(ig_cookies)
        print(f"       Restored {len(ig_cookies)} Instagram cookies")

        print("[3/7] Navigating to Instagram...")
        await page.goto("https://www.instagram.com", wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(2)

        if "/accounts/login" in page.url:
            print("ERROR: Session expired — need to log in again")
            await ctx.close()
            return

        print("[4/7] Opening create dialog via sidebar button...")
        # Click the "Create" (New post) button in the left nav
        create_clicked = False
        for sel in [
            'a[href="/create/select/"]',
            '[aria-label="New post"]',
            'svg[aria-label="New post"]',
            'a:has-text("Create")',
        ]:
            try:
                el = await page.wait_for_selector(sel, timeout=3000)
                if el:
                    await el.click()
                    create_clicked = True
                    print(f"       Clicked create via '{sel}'")
                    break
            except Exception:
                pass

        if not create_clicked:
            # JS fallback: find and click the New post SVG or its parent
            create_clicked = await page.evaluate("""() => {
                const svgs = document.querySelectorAll('svg[aria-label="New post"]');
                for (const svg of svgs) {
                    const link = svg.closest('a') || svg.parentElement;
                    if (link) { link.click(); return true; }
                }
                // Try sidebar 'Create' link by text
                const links = Array.from(document.querySelectorAll('a, [role="link"]'));
                for (const l of links) {
                    if (l.textContent.trim() === 'Create') { l.click(); return true; }
                }
                return false;
            }""")
            if create_clicked:
                print("       Clicked create via JS fallback")

        await asyncio.sleep(2)

        # Select "Post" if a type picker appears (Post / Reel / Story)
        try:
            post_opt = await page.wait_for_selector(
                '[role="menuitem"]:has-text("Post"), button:has-text("Post")', timeout=3000)
            if post_opt:
                await post_opt.click()
                await asyncio.sleep(1)
        except Exception:
            pass

        await asyncio.sleep(2)
        print(f"       Current URL: {page.url}")
        await page.screenshot(path=r"C:\Users\User\Desktop\hackathon_zero\Assets\ig_debug_screenshot.png")
        print("       Screenshot saved")

        print("[5/7] Uploading image...")
        uploaded = False
        for sel in ['button:has-text("Select from computer")',
                    '[role="button"]:has-text("Select from computer")']:
            try:
                btn = await page.wait_for_selector(sel, timeout=5000)
                if btn:
                    async with page.expect_file_chooser(timeout=5000) as fc_info:
                        await btn.click()
                    fc = await fc_info.value
                    await fc.set_files(IMAGE_PATH)
                    uploaded = True
                    print(f"       Uploaded via '{sel}'")
                    break
            except Exception:
                pass

        if not uploaded:
            try:
                async with page.expect_file_chooser(timeout=5000) as fc_info:
                    dz = await page.query_selector('[role="button"][tabindex="0"]')
                    if dz:
                        await dz.click()
                fc = await fc_info.value
                await fc.set_files(IMAGE_PATH)
                uploaded = True
                print("       Uploaded via dropzone")
            except Exception:
                pass

        if not uploaded:
            print("ERROR: Could not find file upload button")
            await ctx.close()
            return

        await asyncio.sleep(3)
        try:
            await page.wait_for_selector(
                'button:has-text("Next"), [role="button"]:has-text("Next")', timeout=15000)
        except Exception:
            pass

        print("[6/7] Navigating to caption screen...")
        caption_check = """() => {
            const sels = ['div[aria-label*="Write a caption"]', 'textarea[aria-label*="caption"]',
                          'div[data-lexical-editor="true"]', 'div[role="textbox"]'];
            return sels.some(s => !!document.querySelector(s));
        }"""
        for step in range(5):
            try:
                if await page.evaluate(caption_check):
                    print(f"       Caption screen at step {step}")
                    break
            except Exception:
                pass
            try:
                nb = await page.wait_for_selector(
                    'button:has-text("Next"), [role="button"]:has-text("Next")', timeout=5000)
                if nb:
                    await nb.click()
                    await asyncio.sleep(2.5)
            except Exception:
                break

        await asyncio.sleep(2)

        # Find caption input
        caption_input = None
        for sel in ['textarea[aria-label*="caption"]', 'div[aria-label*="Write a caption"]',
                    'div[data-lexical-editor="true"]', 'div[role="textbox"]',
                    'div[contenteditable="true"]']:
            try:
                el = await page.wait_for_selector(sel, timeout=4000)
                if el:
                    box = await el.bounding_box()
                    if box and box.get("width", 0) > 50:
                        caption_input = el
                        print(f"       Caption input: {sel}")
                        break
            except Exception:
                pass

        if not caption_input:
            print("ERROR: Could not find caption input")
            await ctx.close()
            return

        await caption_input.click()
        await asyncio.sleep(0.5)
        for ch in CAPTION:
            await page.keyboard.type(ch)
            await asyncio.sleep(random.uniform(0.03, 0.10))

        # Click Share
        share_btn = None
        for sel in ['button:has-text("Share")', '[role="button"]:has-text("Share")']:
            try:
                share_btn = await page.wait_for_selector(sel, timeout=5000)
                if share_btn:
                    break
            except Exception:
                pass

        if not share_btn:
            print("ERROR: Could not find Share button")
            await ctx.close()
            return

        # Use JS click to bypass overlay elements intercepting pointer events
        await page.evaluate("""() => {
            const btns = Array.from(document.querySelectorAll(
                'button, [role="button"], div[role="button"]'
            ));
            const shareBtn = btns.find(b => b.textContent.trim() === 'Share');
            if (shareBtn) shareBtn.click();
        }""")
        print("[7/7] Share clicked — waiting for confirmation...")

        try:
            await page.wait_for_selector(
                ':has-text("Your post has been shared")', timeout=30000)
            print("SUCCESS: Post shared!")
        except Exception:
            print("WARNING: Confirmation not detected — may still have posted")

        await asyncio.sleep(5)
        await page.screenshot(path=r"C:\Users\User\Desktop\hackathon_zero\Assets\ig_debug_screenshot.png")
        print(f"Final URL: {page.url}")
        print("Final screenshot saved.")
        await ctx.close()


if __name__ == "__main__":
    asyncio.run(main())
