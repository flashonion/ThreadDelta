"""Offline Chromium recheck of disposable Codex database copies, based on #70776."""

from contextlib import closing
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import tempfile

from playwright.sync_api import expect, sync_playwright
from test_project_snapshot import desktop_db, ps


ROOT = Path(__file__).resolve().parents[1]
SIZES = (62, 16, 43) + (3,) * 33
FOLDERS = ["/Users/test/Atlas", "/Users/test/Paper", "/Users/test/Notes",
           "/Users/test/Documents/ChatGPT/Atlas"] + [f"/Users/test/Control-{i}" for i in range(32)]


def make_copy(folder, *, rebuilt=False, swapped=False):
    folder.mkdir()
    catalog, mapping, memberships = {}, {}, {}
    with closing(sqlite3.connect(folder / "state_5.sqlite")) as db, db:
        db.executescript("""
            CREATE TABLE projects(id TEXT PRIMARY KEY, name TEXT, metadata TEXT);
            CREATE TABLE project_roots(project_id TEXT, position INTEGER, path TEXT);
            CREATE TABLE threads(id TEXT PRIMARY KEY, project_id TEXT, cwd TEXT,
                                 title TEXT, first_user_message TEXT);
        """)
        for i, root in enumerate(FOLDERS):
            key = ("rebuilt" if rebuilt and i < 3 else "original") + f"-{i:02}"
            name = root.split("/")[-1]
            catalog[key] = dict(id=key, name=name, rootPaths=[root])
            mapping[key] = "server-" + key
            db.execute("INSERT INTO projects VALUES (?,?,'{}')", (mapping[key], name))
            db.execute("INSERT INTO project_roots VALUES (?,0,?)", (mapping[key], root))

        keys = list(catalog)
        for i, size in enumerate(SIZES):
            for n in range(size):
                tid = f"ba770000-0000-4000-8000-{i:04}{n:08}"
                # Keep both counts and working folders intact while replacing one
                # member of each Atlas project in both local stores.
                owner = 3 - i if swapped and n == 0 and i in (0, 3) else i
                key = keys[owner]
                memberships[tid] = dict(projectKind="local", projectId=key)
                db.execute("INSERT INTO threads VALUES (?,?,?,'private-title','private-body')",
                           (tid, mapping[key], FOLDERS[i]))

    desktop_db(folder / ".codex-global-state.sqlite", {
        ps.PROJECTS: catalog, ps.ASSIGNMENTS: memberships, ps.PROJECTLESS: [],
        ps.MAPPING: {"local:/Users/test/.codex": mapping},
    })
    return folder


def inventory(folder):
    return {p.relative_to(folder): (p.read_bytes(), p.stat().st_mtime_ns)
            for p in folder.rglob("*") if p.is_file()}


def exercise(work, playwright, *, system_chrome=None):
    before = make_copy(work / "before")
    after = make_copy(work / "recovered", rebuilt=True)
    swapped = make_copy(work / "swapped", rebuilt=True, swapped=True)
    blocked = []
    for extra in ("state_5.sqlite-wal", ".codex-global-state.sqlite-journal"):
        folder = shutil.copytree(after, work / ("with-" + extra))
        (folder / extra).write_bytes(b"pending changes")
        blocked.append((folder, re.compile("wal|journal", re.I)))
    incomplete = work / "missing-desktop"
    incomplete.mkdir()
    shutil.copy2(after / "state_5.sqlite", incomplete)
    blocked.append((incomplete, re.compile("sqlite|database|missing", re.I)))
    baseline = inventory(work)

    browser = playwright.chromium.launch(
        executable_path=system_chrome or os.environ.get("CHROMIUM_PATH") or None,
    )
    context = browser.new_context(locale="en-US", offline=True)
    page = context.new_page()
    page.set_default_timeout(45000)
    expect.set_options(timeout=15000)
    print("System Chrome in-page check" if system_chrome else "Full offline check including downloads",
          browser.version, flush=True)
    errors, network = [], []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    context.on("request", lambda r: network.append(r.url)
               if not r.url.startswith(("file:", "blob:", "data:")) else None)
    page.goto(Path(os.environ.get("TD_HTML", ROOT / "ThreadDelta.html")).resolve().as_uri())
    page.click("#projectTab")
    page.set_input_files("#pFolderA", before)
    expect(page.locator("#pInfoA")).to_contain_text("220")
    heading = page.locator("#pBatchHeading")

    def check(folder, verified):
        page.set_input_files("#pFolderB", folder)
        expect(page.locator("#pInfoB")).to_contain_text("220")
        page.click("#pBatchRun")
        expect(heading).to_contain_text(f"{verified} / 220")
        print(f"Rechecked {verified} of 220 IDs.", flush=True)
        summary = page.locator("#pBatchSummary")
        if not summary.is_visible():
            page.click("#pBatchInline summary")
        expect(summary).to_be_visible()
        counts = json.loads(summary.inner_text())
        # Require an exact public schema in both the page and the file.
        expected = {"verified": verified}
        if verified < 220:
            expected["blocked"] = 220 - verified
        assert counts == {"format": "ThreadDelta/batch-counts-1", "demo": False, "projects": 36,
                          "total": 220, "counts": expected}

        if not system_chrome:
            with page.expect_download() as event:
                page.click("#pBatchCounts")
            assert json.loads(event.value.path().read_text(encoding="utf-8")) == counts

    check(after, 220)
    check(swapped, 218)
    page.check("#pBatchProblems")
    expect(page.locator("#pBatchList summary")).to_have_count(2)
    page.fill("#pBatchSearch", "ba770000-0000-4000-8000-000000000000")
    expect(page.locator("#pBatchList details")).to_have_count(1)
    expect(page.locator("#pBatchList .inspect")).to_contain_text(FOLDERS[3])
    if not system_chrome:
        with page.expect_download() as exported:
            page.click("#pExportA")
        private = json.loads(exported.value.path().read_text(encoding="utf-8"))
        assert len(private["server"]["threads"]) == 220
        for secret in ("private-title", "private-body", "/Users/test/.codex"):
            assert secret not in str(private)
    for folder, reason in blocked:
        page.set_input_files("#pFolderB", folder)
        expect(page.locator("#pHelp")).to_have_text(reason)
        expect(heading).to_be_hidden()
        assert not page.locator("#pBatchSummary").text_content()
        expect(page.locator("#pBatchRun")).to_be_hidden()
        expect(page.locator("#pInfoB")).not_to_contain_text("220")
        check(after, 220)
    # Recheck the smallest project with an independent inventory and no older database.
    page.click("#pReset")
    page.click("#pManual summary")
    page.fill("#pRoots", FOLDERS[1])
    ids = [f"ba770000-0000-4000-8000-0001{n:08}" for n in range(16)]
    page.fill("#pIDs", "\n".join(ids))
    page.click("#pUseIDs")
    page.set_input_files("#pFolderB", after)
    page.select_option("#pTarget", "1")
    expect(page.locator("#pHeading")).to_contain_text("16 / 16")
    page.click("#pBatchDemo")
    expect(heading).to_contain_text("220 / 220")
    page.check("#pSwap")
    expect(heading).to_contain_text("218 / 220")
    expect(page.locator("#pExportB")).to_be_hidden()
    page.click("#pBatchNext")
    expect(page.locator("#pBatchPage")).to_have_text("2 / 4")
    page.check("#pBatchProblems")
    page.locator("#pBatchList summary").first.click()
    expect(page.locator("#pBatchList .inspect")).to_have_count(1)
    page.locator("#pBatchList .link").first.click()
    expect(page.locator("#pBatchList .inspect")).to_have_count(25)
    page.click("#pBatchInline summary")
    assert json.loads(page.locator("#pBatchSummary").inner_text())["demo"]
    for width in (1100, 390, 320):
        page.set_viewport_size({"width": width, "height": 790})
        for _ in range(2):
            page.click("#lang")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
    page.click("#pReset")
    expect(heading).to_be_hidden()
    assert not page.locator("#pBatchList").inner_text()
    assert not page.locator("#pBatchSummary").text_content()
    browser.close()
    assert not errors and not network, (errors, network)
    assert inventory(work) == baseline, "An input file changed"
    print("Offline database copies passed. 220/220 recovered, 218/220 after a swap. Journal and pair guards passed.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        exercise(Path(tmp), pw)
        # Also verify the installed browser with downloads unavailable. The full
        # check above always validates actual files using Playwright's browser.
        if chrome := os.environ.get("TD_SYSTEM_CHROME"):
            with tempfile.TemporaryDirectory() as second:
                exercise(Path(second), pw, system_chrome=chrome)
