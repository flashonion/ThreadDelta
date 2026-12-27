"""Find an archived chat after a move across same-name projects, using B alone."""

from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import tempfile

from playwright.sync_api import expect, sync_playwright

from copy_browser import FOLDERS, ROOT, inventory, make_copy, ps


ARCHIVED, PINNED, ACTIVE = [f"ba770000-0000-4000-8000-0003{n:08}" for n in range(3)]
INCOMING = "ba770000-0000-4000-8000-000000000000"


def profile(folder, swapped=False):
    # #69444. The second Atlas has three chats in separate sidebar sections.
    # Swapping two IDs changes project membership without changing either cwd.
    make_copy(folder, swapped=swapped)
    with closing(sqlite3.connect(folder / "state_5.sqlite")) as db, db:
        db.execute("ALTER TABLE threads ADD COLUMN archived INTEGER DEFAULT 0")
        db.execute("ALTER TABLE threads ADD COLUMN thread_section_id TEXT")
        db.executemany("UPDATE threads SET archived=?, thread_section_id=? WHERE id=?",
                       [(1, "notes", ARCHIVED), (0, "pinned", PINNED), (0, "active", ACTIVE)])
    return folder


def exercise(work, playwright):
    snapshot = ps.snapshot(profile(work / "earlier"), titles=True)
    earlier = work / "earlier.json"
    earlier.write_text(json.dumps(snapshot), encoding="utf-8")
    moved = profile(work / "moved", swapped=True)
    mixed = work / "mixed.json"
    for i in range(2):
        snapshot["server"]["threads"][i]["owner"] = str(i + 1)
    mixed.write_text(json.dumps(snapshot), encoding="utf-8")
    broken = work / "broken.json"
    broken.write_text("{", encoding="utf-8")
    baseline = inventory(work)

    browser = playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH") or None)
    context = browser.new_context(offline=True, locale="en-US")
    page = context.new_page()
    errors, network = [], []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    context.on("request", lambda r: network.append(r.url)
               if not r.url.startswith(("file:", "blob:", "data:")) else None)
    expect.set_options(timeout=15000)
    page.goto(Path(os.environ.get("TD_HTML", ROOT / "ThreadDelta.html")).resolve().as_uri())
    page.click("#projectTab")
    report = page.locator("#pCurrentReport")
    group = page.locator("#pCurrentGroup")
    ids = page.locator("#pCurrentList article code.currentID")
    counts = page.locator("#pCurrentCounts")

    def load(path):
        # Wait for the visible picker before supplying a file to its hidden input.
        expect(page.locator("#pOpenB" if path.is_dir() else "#pChooseB")).to_be_enabled()
        page.set_input_files("#pFolderB" if path.is_dir() else "#pInputB", path)
        expect(page.locator("#pSourceB")).to_have_text(path.name)
        expect(report).to_be_visible()
        expect(page.locator("#pCurrentHeading")).to_contain_text("220")
        expect(page.locator("#pCurrentArchive")).to_contain_text("1")
        assert not page.locator("#pSourceA").text_content()
        assert "private-title" not in report.text_content()

    def choose(root):
        option = group.locator("option").filter(has_text=root)
        expect(option).to_have_count(1)
        group.select_option(value=option.get_attribute("value"))

    def cleared():
        expect(report).to_be_hidden()
        expect(ids).to_have_count(0)
        assert not counts.get_attribute("href")
        assert not page.locator("#pCurrentSummary").text_content()
        assert not page.locator("#pCurrentSearch").input_value()
        assert FOLDERS[3] not in group.text_content()

    load(earlier)
    choose(FOLDERS[3])
    expect(ids).to_have_count(3)
    assert set(ids.all_text_contents()) == {ARCHIVED, PINNED, ACTIVE}
    page.select_option("#pCurrentFilter", "archived")
    expect(ids).to_have_text([ARCHIVED])
    expect(page.locator("#pCurrentList article .archiveTag")).to_be_visible()
    expect(page.locator("#pCurrentList .currentWhere")).to_contain_text(FOLDERS[3])

    load(moved)
    choose(FOLDERS[3])
    expect(ids).to_have_count(3)
    assert set(ids.all_text_contents()) == {INCOMING, PINNED, ACTIVE}
    choose(FOLDERS[0])
    expect(page.locator("#pCurrentShown")).to_contain_text("62")
    expect(ids).to_have_count(25)
    page.click("#pCurrentNext")
    expect(page.locator("#pCurrentPage")).to_have_text("2 / 3")
    page.fill("#pCurrentSearch", ARCHIVED)
    expect(ids).to_have_text([ARCHIVED])
    expect(page.locator("#pCurrentList article .archiveTag")).to_be_visible()
    expect(page.locator("#pCurrentList .currentWhere")).to_contain_text(FOLDERS[0])
    page.click("#pCurrentList article summary")
    expect(page.locator("#pCurrentList article dd").first).to_have_text(FOLDERS[3])

    # The public report must not expose the active filter, project name, paths,
    # titles or IDs. Compare the entire downloaded file with the allowed schema.
    with page.expect_download() as event:
        counts.click()
    assert event.value.suggested_filename == "thread-delta-current-counts.json"
    downloaded = event.value.path().read_text(encoding="utf-8")
    assert downloaded == page.locator("#pCurrentSummary").text_content()
    assert json.loads(downloaded) == {
        "format": "ThreadDelta/current-counts-1", "demo": False, "total": 220,
        "archived": 1, "counts": {"both": 220},
    }
    for invalid, message in [(broken, "Unrecognized input"), (mixed, "Multiple identities")]:
        expect(page.locator("#pChooseB")).to_be_enabled()
        page.set_input_files("#pInputB", invalid)
        expect(page.locator("#pHelp")).to_contain_text(message)
        cleared()
        load(moved)
    page.click("#pReset")
    cleared()
    browser.close()
    assert not errors and not network, (errors, network)
    assert inventory(work) == baseline, "A current-view input changed"
    print("B-only offline checks passed for 220 IDs, two Atlas projects and an archived move.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        exercise(Path(tmp), pw)
