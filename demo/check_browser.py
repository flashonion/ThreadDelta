"""Check the public sample without contacting a server or opening private data.

Install Python Playwright and Chromium. To use a system browser instead, set
CHROMIUM_PATH to the executable before running python3 -B demo/check_browser.py.
"""

import os
from pathlib import Path
import re

from playwright.sync_api import expect, sync_playwright


SITE = Path(__file__).resolve().parents[1] / "docs" / "index.html"


def check(browser, width):
    mobile = width < 700
    context = browser.new_context(
        offline=True, locale="en-US", viewport={"width": width, "height": 800},
        is_mobile=mobile, has_touch=mobile, reduced_motion="reduce",
    )
    problems = []
    context.on("request", lambda req: problems.append(req.url)
               if not req.url.startswith(("file:", "data:")) else None)
    context.on("requestfailed", lambda req: problems.append((req.url, req.failure)))
    page = context.new_page()
    page.on("pageerror", lambda err: problems.append(str(err)))
    page.on("websocket", lambda ws: problems.append(ws.url))
    page.on("download", lambda download: problems.append(download.suggested_filename))
    page.on("filechooser", lambda _: problems.append("Opened a file chooser"))
    page.on("popup", lambda _: problems.append("Opened a popup"))
    # Exercise the manual copy option without accessing the system clipboard.
    page.add_init_script("Object.defineProperty(navigator, 'clipboard', {value: undefined})")
    page.goto(SITE.as_uri())
    result = page.locator("#result")

    def layout():
        expect(result).to_be_visible()
        expect(page.locator('input[type="file"], [webkitdirectory]')).to_have_count(0)
        ids = page.locator("[id]").evaluate_all("els => els.map(el => el.id)")
        assert len(set(ids)) == len(ids), {key for key in ids if ids.count(key) > 1}
        expect(page.locator('[data-case][aria-pressed="true"]')).to_have_count(1)
        size = page.evaluate("() => [innerWidth, document.documentElement.scrollWidth]")
        assert max(size) <= width + 1, (width, size)
        assert not problems, problems

    def activate(name, key="Enter"):
        control = page.locator("#" + name)
        expect(control).to_be_visible()
        expect(control).to_be_enabled()
        if mobile:
            control.tap()
        else:
            control.focus()
            expect(control).to_be_focused()
            control.press(key)

    def ratio(n, total):
        expected = re.compile(rf"(?<!\d){n}\s*/\s*{total}(?!\d)")
        expect(result).to_contain_text(expected, use_inner_text=True)
        layout()

    def archive(folder=None):
        for root in ("/Work/Atlas", "/Notes/Atlas"):
            group = result.locator(f'[data-root="{root}"]')
            expect(group).to_contain_text(root, use_inner_text=True)
            if folder == root:
                expect(group).to_contain_text("TD-103", use_inner_text=True)
            else:
                expect(group).not_to_contain_text("TD-103", use_inner_text=True)
        layout()

    for locale in ("en", "zh"):
        if locale == "zh":
            activate("lang")
        expect(page.locator("html")).to_have_attribute("lang", re.compile("^" + locale))
        expect(page.locator("#heroTitle")).to_contain_text(
            re.compile(r"[一-鿿]" if locale == "zh" else "[A-Za-z]"))
        expect(page.locator("#case-hidden")).to_be_visible()
        archive()
        activate("archive")
        archive("/Work/Atlas")
        activate("move", "Space")
        archive("/Notes/Atlas")
        activate("lang")
        archive("/Notes/Atlas")
        activate("lang")
        activate("reset")
        archive()

        activate("case-swap")
        ratio(218, 220)
        activate("fix")
        ratio(220, 220)
        activate("reset")
        ratio(218, 220)

        activate("case-lost")
        ratio(0, 39)
        activate("share")
        expect(page.locator("#shareText")).to_have_value(
            f"https://flashonion.github.io/ThreadDelta/?lang={locale}#lost")
        activate("restore")
        ratio(39, 39)
        activate("undo")
        ratio(0, 39)
        activate("restore")
        activate("reset")
        ratio(0, 39)
        activate("case-hidden")
        activate("reset")
    page.goto(SITE.as_uri() + "?lang=zh#swap")
    expect(page.locator("html")).to_have_attribute("lang", "zh-CN")
    ratio(218, 220)
    context.close()
    assert not problems, problems
    print(f"{width}px passed in English and Chinese with {'touch' if mobile else 'keyboard'}.")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH") or None)
        for width in (320, 390, 1280):
            check(browser, width)
        browser.close()
    print("Three offline examples passed. No file selection, downloads or external requests.")
