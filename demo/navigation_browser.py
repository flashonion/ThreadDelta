"""Exercise browser history and sharing on a locally intercepted HTTPS origin."""

import os
import re
from pathlib import Path
import unittest
from urllib.parse import unquote, urlsplit

from playwright.sync_api import expect, sync_playwright


DOCS = Path(__file__).resolve().parents[1] / "docs"
SITE = "https://flashonion.github.io/ThreadDelta/"
ASSETS = {SITE: DOCS / "index.html", **{
    SITE + name: DOCS / name
    for name in ("app.js", "trial.js", "styles.css", "mark.svg")
}}


class Navigation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        cls.browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH") or None)
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.errors = []
        self.addCleanup(self.assertFalse, self.errors)
        context = self.browser.new_context(
            viewport={"width": 320, "height": 568}, locale="en-US",
            is_mobile=True, has_touch=True, offline=True, service_workers="block",
        )
        self.addCleanup(context.close)
        context.route("**/*", self.serve)
        self.page = context.new_page()
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.page.set_default_timeout(2500)
        # Keep the actual clipboard untouched. Resolve or reject each write on demand.
        self.page.add_init_script("""
            window.writes = [];
            Object.defineProperty(navigator, 'clipboard', {value: {
                writeText: text => new Promise((resolve, reject) =>
                    window.writes.push({text, resolve, reject}))
            }});
        """)
        self.page.goto(SITE + "?lang=en&source=test#hidden")

    def serve(self, route):
        url = urlsplit(route.request.url)._replace(query="", fragment="").geturl()
        if url in ASSETS and route.request.method == "GET":
            route.fulfill(path=ASSETS[url])
        else:
            self.errors.append(route.request.url)
            route.abort()

    def check_view(self, language, scene, count):
        expect(self.page.locator("html")).to_have_attribute("lang", language, timeout=1500)
        expect(self.page.locator('[data-case][aria-pressed="true"]')).to_have_attribute(
            "data-case", scene, timeout=1500)
        expect(self.page.locator(".stat strong")).to_have_text(count, timeout=1500)

    def test_language_and_scene_follow_history(self):
        page = self.page
        page.tap("#case-swap")
        page.tap("#fix")
        page.tap("#lang")
        self.check_view("zh-CN", "swap", "220 / 220")
        page.go_back()
        self.assertEqual(page.url, SITE + "?lang=en&source=test#hidden")
        self.check_view("en", "hidden", "4 / 5")
        page.go_forward()
        self.check_view("zh-CN", "swap", "220 / 220")
        page.reload()
        self.check_view("zh-CN", "swap", "218 / 220")

    def test_late_clipboard_response_cannot_change_another_example(self):
        page = self.page
        page.tap("#share")
        page.tap("#case-lost")
        page.evaluate("window.writes[0].reject()")
        self.assertTrue(page.locator("#shareBox").is_hidden())
        self.assertEqual(page.input_value("#shareText"), "")
        page.tap("#share")
        page.tap("#case-hidden")
        page.evaluate("window.writes[1].resolve()")
        self.assertEqual(page.locator("#share").inner_text().strip(), "Copy link")

    def test_mobile_accessibility_tree_retains_all_chat_ids(self):
        page = self.page
        page.tap("#case-lost")
        for phase in ("lost", "restore", "undo"):
            if phase != "lost":
                page.tap("#" + phase)
            snapshot = page.locator(".cells").aria_snapshot()
            self.assertEqual(re.findall(r"TD-\d+", snapshot),
                             [f"TD-{n}" for n in range(101, 140)])

    def test_reset_only_affects_the_current_example(self):
        page = self.page
        page.tap("#archive")
        page.tap("#case-lost")
        page.tap("#restore")
        page.tap("#case-swap")
        page.tap("#fix")
        page.tap("#reset")
        self.check_view("en", "swap", "218 / 220")
        page.tap("#case-lost")
        self.check_view("en", "lost", "39 / 39")
        page.tap("#case-hidden")
        self.check_view("en", "hidden", "5 / 5")

    def test_manual_copy_remains_in_view_on_short_screens(self):
        page = self.page
        page.locator("#share").evaluate("button => button.scrollIntoView({block: 'end'})")
        page.tap("#share")
        page.evaluate("window.writes[0].reject()")
        expect(page.locator("#shareText")).to_be_in_viewport(ratio=0.95, timeout=1500)

    def test_guide_matches_example_and_language(self):
        page = self.page
        for scene, filename, en, zh in [
            ("hidden", "PROJECT-CHECK.md", "browse-current-chats", "只查当前会话"),
            ("swap", "PROJECT-CHECK.md", "recheck-all-projects", "用网页复核所有项目"),
            ("lost", "RECOVERY.md", "recover-a-missing-project", "恢复项目归属"),
        ]:
            page.tap("#case-" + scene)
            for anchor in (en, zh):
                href = unquote(page.locator("#guide").get_attribute("href"))
                self.assertEqual(href, f"https://github.com/flashonion/ThreadDelta/blob/main/{filename}#{anchor}")
                self.assertTrue(page.locator("#downloadApp").get_attribute("href").endswith("/ThreadDelta.html"))
                page.tap("#lang")

    def test_download_instructions_keep_the_active_example_url(self):
        page = self.page
        page.tap("#case-swap")
        before = page.url
        page.tap("#get")
        expect(page.locator("#offline")).to_be_in_viewport()
        self.assertEqual(page.url, before)
        page.reload()
        self.check_view("en", "swap", "218 / 220")

    def test_only_last_copy_can_change_the_manual_link(self):
        page = self.page
        page.tap("#share")
        page.tap("#share")
        page.evaluate("window.writes[1].resolve()")
        page.evaluate("window.writes[0].reject()")
        self.assertTrue(page.locator("#shareBox").is_hidden())
        expect(page.locator("#share")).to_have_text("Copy link")

    def test_shared_link_uses_only_current_language_and_example(self):
        page = self.page
        page.tap("#case-lost")
        page.tap("#restore")
        page.tap("#lang")
        page.tap("#share")
        link = page.evaluate("window.writes[0].text")
        self.assertEqual(link, SITE + "?lang=zh#lost")
        page.evaluate("window.writes[0].resolve()")
        expect(page.locator("#share")).to_have_text("已复制")
        page.goto(link)
        self.check_view("zh-CN", "lost", "0 / 39")
        page.tap("#share")
        page.evaluate("window.writes[0].reject()")
        expect(page.locator("#shareText")).to_be_visible()
        expect(page.locator("#shareText")).to_have_value(link)


if __name__ == "__main__":
    unittest.main()
