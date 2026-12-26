"""Check system Chrome downloads against a plain local page before testing the app."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import TimeoutError as PlaywrightTimeout, sync_playwright


HTML = Path(__file__).resolve().parents[1] / "ThreadDelta.html"


def read_download(page, link, name, *, keyboard=False):
    with page.expect_download(timeout=15000) as event:
        if keyboard:
            link.press("Enter", timeout=15000)
        else:
            link.click(timeout=15000)
    download = event.value
    assert download.suggested_filename == name
    return json.loads(download.path().read_text(encoding="utf-8"))


def main():
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        control = Path(tmp) / "control.html"
        control.write_text(
            '<a download="control.json" href="data:application/json;charset=utf-8,'
            '%7B%22ok%22%3Atrue%7D">Download</a>', encoding="utf-8"
        )
        browser = pw.chromium.launch(executable_path=os.environ["TD_SYSTEM_CHROME"])
        print("System Chrome native download control", browser.version, flush=True)
        page = browser.new_page(offline=True, accept_downloads=True)
        page.goto(control.as_uri())
        try:
            result = read_download(page, page.locator("a"), "control.json")
        except PlaywrightTimeout:
            # Let Playwright tear down a stalled Chrome process on context exit.
            print("::warning::System Chrome timed out downloading a plain local link. "
                  "ThreadDelta downloads were not tested in this browser.", flush=True)
            return
        assert result == {"ok": True}
        page.close()

        page = browser.new_page(offline=True, accept_downloads=True)
        page.goto(HTML.as_uri())
        page.click("#projectTab")
        page.click("#pBatchDemo")
        link = page.locator("a#pBatchCounts[download]")
        for verified in (220, 218):
            if verified == 218:
                page.check("#pSwap")
            counts = read_download(page, link, "thread-delta-batch-counts.json",
                                   keyboard=verified == 218)
            assert counts == json.loads(page.locator("#pBatchSummary").text_content())
            assert counts["demo"] is True and counts["total"] == 220
            assert counts["counts"]["verified"] == verified
            print(f"System Chrome downloaded and verified {verified}/220.", flush=True)
        browser.close()


if __name__ == "__main__":
    main()
