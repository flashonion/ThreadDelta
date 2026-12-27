"""Offline, opt-in title search stays separate from both kinds of export."""

from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import tempfile

from playwright.sync_api import expect, sync_playwright

from copy_browser import ROOT, inventory, make_copy


CHAT = "ba770000-0000-4000-8000-000000000000"
TITLE = "项目预算 <b>Saffron</b> 🌱"
OTHER = "Archive inventory"
OWNER = "private-owner"


def profile(folder, title, *, mixed=False):
    make_copy(folder)
    with closing(sqlite3.connect(folder / "state_5.sqlite")) as db, db:
        db.execute("ALTER TABLE threads ADD COLUMN creator_user_id TEXT")
        db.execute("UPDATE threads SET creator_user_id=?,title=NULL", (OWNER,))
        db.execute("UPDATE threads SET title=? WHERE id=?", (title, CHAT))
        if mixed:
            db.execute("UPDATE threads SET creator_user_id='another-owner' WHERE id=?", (CHAT,))
    return folder


def exercise(work, playwright):
    first = profile(work / "first", TITLE)
    second = profile(work / "second", OTHER)
    mixed = profile(work / "mixed", TITLE, mixed=True)
    baseline = inventory(work)

    browser = playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH") or None)
    context = browser.new_context(offline=True, locale="en-US")
    # Observe any unsolicited copy operations without accessing the host clipboard.
    context.add_init_script("""
        window.clipboardCalls = [];
        Object.defineProperty(navigator, "clipboard", {value: {
            writeText: async () => window.clipboardCalls.push("text"),
            write: async () => window.clipboardCalls.push("write")
        }});
        document.addEventListener("copy", () => window.clipboardCalls.push("copy"));
    """)
    page = context.new_page()
    errors, network = [], []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    context.on("request", lambda r: network.append(r.url)
               if not r.url.startswith(("file:", "blob:", "data:")) else None)
    expect.set_options(timeout=15000)
    page.goto(Path(os.environ.get("TD_HTML", ROOT / "ThreadDelta.html")).resolve().as_uri())
    page.click("#projectTab")
    report = page.locator("#pCurrentReport")
    search = page.locator("#pCurrentSearch")
    forget = page.locator("#pForgetTitles")
    titles = page.locator("#pCurrentList .currentTitle")
    ids = page.locator("#pCurrentList .currentID")

    def load(folder, *, opt_in=False):
        picker = page.locator("#pOpenTitles" if opt_in else "#pOpenB")
        expect(picker).to_be_visible()
        expect(picker).to_be_enabled()
        page.set_input_files("#pFolderTitles" if opt_in else "#pFolderB", folder)
        expect(picker).to_be_enabled()
        expect(page.locator("#pSourceB")).to_have_text(folder.name)
        expect(report).to_be_visible()
        expect(search).to_have_value("")
        assert "private-body" not in report.text_content()
        assert OWNER not in report.text_content()

    def hidden():
        expect(forget).to_be_hidden()
        expect(titles).to_have_count(0)
        expect(search).to_have_value("")
        search.fill("saffron")
        expect(ids).to_have_count(0)

    def find(term, title):
        expect(forget).to_be_visible()
        search.fill(term)
        expect(ids).to_have_text([CHAT])
        expect(titles).to_have_text([title])
        expect(titles.locator("*")).to_have_count(0)

    def download(selector):
        with page.expect_download() as event:
            page.click(selector)
        data = json.loads(event.value.path().read_text(encoding="utf-8"))
        assert not any(s in str(data) for s in ("Saffron", OWNER, "private-body"))
        return data

    load(first)
    hidden()
    load(first, opt_in=True)
    find("saffron", TITLE)
    expect(page.locator("#pCurrentArchive")).to_be_disabled()
    expect(page.locator("#pCurrentNotice")).to_contain_text("archived total is unknown")
    assert download("#pCurrentCounts") == {
        "format": "ThreadDelta/current-counts-1", "demo": False,
        "total": 220, "archived": None, "counts": {"both": 220},
    }
    server = download("#pExportB")["server"]
    assert server["archiveAvailable"] is False
    rows = server["threads"]
    assert len(rows) == 220 and all("title" not in row for row in rows)
    forget.click()
    hidden()
    # Selecting the identical path should trigger a fresh, explicit opt-in.
    load(first, opt_in=True)
    find("预算", TITLE)
    load(second, opt_in=True)
    search.fill("saffron")
    expect(ids).to_have_count(0)
    find("inventory", OTHER)
    load(first)
    hidden()

    load(first, opt_in=True)
    find("预算", TITLE)
    expect(page.locator("#pOpenTitles")).to_be_enabled()
    page.set_input_files("#pFolderTitles", mixed)
    expect(page.locator("#pHelp")).to_contain_text("Multiple identities")
    expect(report).to_be_hidden()
    expect(titles).to_have_count(0)
    expect(page.locator("#pExportB")).to_be_hidden()
    load(first, opt_in=True)
    find("预算", TITLE)
    page.click("#pReset")
    expect(report).to_be_hidden()
    expect(titles).to_have_count(0)
    expect(search).to_have_value("")
    assert page.evaluate("window.clipboardCalls") == []
    browser.close()
    assert not errors and not network, (errors, network)
    assert inventory(work) == baseline
    print("Offline title search passed. Cleared titles on request, source changes and reset. Both exports omit titles.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        exercise(Path(tmp), pw)
