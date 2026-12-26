"""Offline checks for duplicate inputs and archived chats in a restored project."""

from contextlib import closing
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile

from playwright.sync_api import expect, sync_playwright

from copy_browser import ROOT, inventory, make_copy, ps


def exercise(work, playwright):
    before = make_copy(work / "earlier")
    after = make_copy(work / "recovered", rebuilt=True)
    # Archive 61 Atlas chats and just one Paper chat. The remaining 15 Paper
    # chats must disappear from the expanded group when filtering by archive.
    atlas_id = "ba770000-0000-4000-8000-000000000000"
    paper_id = "ba770000-0000-4000-8000-000100000000"
    with closing(sqlite3.connect(after / "state_5.sqlite")) as db, db:
        db.execute("ALTER TABLE threads ADD COLUMN archived INTEGER DEFAULT 0")
        changed = db.execute("""
            UPDATE threads SET archived=1
            WHERE (project_id='server-rebuilt-00' AND id<>?) OR id=?
        """, (atlas_id, paper_id))
        assert changed.rowcount == 62
    snapshot = work / "earlier.json"
    snapshot.write_text(json.dumps(ps.snapshot(before)), encoding="utf-8")
    renamed = work / "different-name.json"
    renamed.write_bytes(snapshot.read_bytes())
    invalid = work / "broken.json"
    invalid.write_text("{", encoding="utf-8")
    baseline = inventory(work)

    browser = playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH") or None)
    page = browser.new_page(offline=True, locale="en-US")
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(Path(os.environ.get("TD_HTML", ROOT / "ThreadDelta.html")).resolve().as_uri())
    page.click("#projectTab")
    same = page.locator("#pSame")
    confirm = page.locator("#pSameConfirm")
    run = page.locator("#pBatchRun")
    heading = page.locator("#pBatchHeading")

    def load(side, path):
        # Direct file injection bypasses the disabled picker while reading.
        picker = "#pOpen" if path.is_dir() else "#pChoose"
        expect(page.locator(picker + side)).to_be_enabled(timeout=15000)
        page.set_input_files(("#pFolder" if path.is_dir() else "#pInput") + side, path)
        expect(page.locator("#pSource" + side)).to_contain_text(path.name, timeout=15000)

    def duplicate():
        expect(same).to_be_visible()
        expect(confirm).not_to_be_checked()
        expect(run).to_be_disabled()
        confirm.check()
        expect(run).to_be_enabled()

    load("A", before)
    load("B", before)
    duplicate()
    run.click()
    expect(page.locator("#pBatchNote")).to_contain_text(
        re.compile(r"same|identical|\bmatch(?:ing)?\b", re.I))

    load("B", after)
    expect(same).to_be_hidden()
    expect(heading).to_be_hidden()
    run.click()
    expect(heading).to_contain_text("220 / 220")
    expect(page.locator("#pArchiveFilter")).to_contain_text("62")
    archived = page.locator("#pArchived")
    problems = page.locator("#pBatchProblems")
    problems.check()
    archived.check()
    expect(problems).not_to_be_checked()
    groups = page.locator("#pBatchList details")
    expect(groups).to_have_count(2)
    paper = groups.filter(has_text="Paper")
    paper.locator("summary").click()
    expect(paper.locator(".inspect code")).to_have_text([paper_id])
    expect(paper.locator(".archiveTag").last).to_contain_text("archived")
    page.fill("#pBatchSearch", atlas_id)
    expect(groups).to_have_count(0)
    page.fill("#pBatchSearch", paper_id)
    expect(page.locator("#pBatchList .inspect code")).to_have_text([paper_id])
    page.fill("#pBatchSearch", "")
    problems.check()
    expect(archived).not_to_be_checked()

    # Verify both clipboard branches without reading the machine clipboard.
    page.evaluate("""() => Object.defineProperty(navigator, "clipboard", {
      configurable: true, value: {writeText: async s => { window.testCounts = s; }}
    })""")
    page.click("#pCopyCounts")
    expect(page.locator("#pCopyStatus")).to_contain_text("Copied")
    copied = page.evaluate("window.testCounts")
    assert copied == page.locator("#pBatchSummary").text_content()
    assert json.loads(copied) == {"format": "ThreadDelta/batch-counts-1", "demo": False,
                                  "projects": 36, "total": 220, "counts": {"verified": 220}}
    page.evaluate("() => Object.defineProperty(navigator, 'clipboard', {value: undefined})")
    page.click("#pCopyCounts")
    expect(page.locator("#pCopyStatus")).to_contain_text("Ctrl+C")
    assert page.evaluate("getSelection().toString()") == copied

    load("A", after)
    duplicate()
    page.click("#pBatchDemo")
    expect(same).to_be_hidden()
    load("A", snapshot)
    load("B", snapshot)
    duplicate()
    load("B", renamed)
    duplicate()
    page.set_input_files("#pInputA", invalid)
    # A report is hidden as soon as reading starts. Wait for the rejection
    # itself before attempting to select a replacement.
    expect(page.locator("#pHelp")).to_contain_text("Unrecognized input", timeout=15000)
    expect(same).to_be_hidden()
    expect(run).to_be_hidden()
    load("A", snapshot)
    duplicate()
    page.click("#pReset")
    expect(same).to_be_hidden()
    assert not page.locator("#pBatchCounts").get_attribute("href")
    assert not page.locator("#pCopyStatus").text_content()
    for side in "AB":
        assert not page.locator("#pSource" + side).text_content()
    browser.close()
    assert not errors, errors
    assert inventory(work) == baseline
    print("Offline duplicate folder and JSON checks passed. 220 memberships verified, 62 archived.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        exercise(Path(tmp), pw)
