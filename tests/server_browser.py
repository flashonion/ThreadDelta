"""Offline server-only inventory with missing project IDs and shared Windows roots."""

from collections import Counter
from contextlib import closing
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import tempfile

from playwright.sync_api import expect, sync_playwright

from copy_browser import ROOT, inventory


FOLDERS = [rf"C:\example\work-{i:03}" for i in range(55)]
IDS = [f"synthetic-{i:04}" for i in range(1059)]


def make_server(folder):
    # Synthetic counts from Codex #61294. The 79 archive flags are a separate
    # pagination case inspired by #49125, not a claim about the Windows report.
    folder.mkdir()
    (folder / ".codex-global-state.json").write_text('{"local-projects":{}}', encoding="utf-8")
    projects = [(f"server-{i:02}", f"Workspace {i:02}") for i in range(53)]
    roots = [(key, 0, FOLDERS[i]) for i, (key, _) in enumerate(projects)]
    # Two additional folders, then seven shared folders. Folder 0 occurs three times.
    for i, index in enumerate([53, 54, 0, 1, 2, 3, 4, 5, 6, 0]):
        roots.append((projects[30 + i][0], 1, FOLDERS[index]))
    frequency = Counter(path for _, _, path in roots)
    assert len(roots) == 63 and len(frequency) == 55 and sum(n > 1 for n in frequency.values()) == 7
    with closing(sqlite3.connect(folder / "state_5.sqlite")) as db, db:
        db.executescript("""
            CREATE TABLE projects(id TEXT PRIMARY KEY, name TEXT);
            CREATE TABLE project_roots(project_id TEXT, position INTEGER, path TEXT);
            CREATE TABLE threads(id TEXT PRIMARY KEY, project_id TEXT, cwd TEXT, archived INTEGER);
        """)
        db.executemany("INSERT INTO projects VALUES (?,?)", projects)
        db.executemany("INSERT INTO project_roots VALUES (?,?,?)", roots)
        db.executemany("INSERT INTO threads VALUES (?,NULL,?,?)",
                       ((tid, FOLDERS[i % len(FOLDERS)], int(i < 79)) for i, tid in enumerate(IDS)))
    return folder


def exercise(work, playwright):
    copy = make_server(work / "server-only")
    pending = shutil.copytree(copy, work / "with-wal")
    (pending / "state_5.sqlite-wal").write_bytes(b"pending changes")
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
    summary = page.locator("#pCurrentSummary")
    ids = page.locator("#pCurrentList article code.currentID")

    def load():
        expect(page.locator("#pOpenServer")).to_be_enabled()
        page.set_input_files("#pServerFolder", copy)
        expect(report).to_be_visible()
        expect(page.locator("#pCurrentHeading")).to_contain_text("1059")
        expect(page.locator("#pCurrentNotice")).to_contain_text("Desktop records are missing")
        expect(page.locator("#pPromote")).to_be_hidden()

    def choose(label):
        option = group.locator("option").filter(has_text=label)
        expect(option).to_have_count(1)
        group.select_option(value=option.get_attribute("value"))

    def rejected(message):
        # Wait for the actual rejection before injecting another selection.
        expect(page.locator("#pHelp")).to_contain_text(re.compile(message, re.I))
        expect(report).to_be_hidden()
        expect(ids).to_have_count(0)
        assert not summary.text_content()
        assert not page.locator("#pCurrentCounts").get_attribute("href")

    load()
    for key, count in [("Both", 0), ("Free", 0), ("Review", 1059), ("Archive", 79)]:
        expect(page.locator("#pCurrent" + key + " b")).to_have_text(str(count))
    expect(group.locator("option").filter(has_text="Workspace ")).to_have_count(53)
    for label in ("Workspace 00", "Workspace 10"):  # Shared and unique roots.
        choose(label)
        expect(ids).to_have_count(0)
        # Explicit clues are a separate view, even when the root is unique.
        index = int(label.split()[1])
        matches = set(IDS[index::len(FOLDERS)])
        clues = page.locator("#pRootHints")
        expect(clues).to_contain_text(f"({len(matches)})")
        clues.click()
        assert set(ids.all_text_contents()) == matches
        overlap = len(matches) if index == 0 else 0
        expect(page.locator("#pRootMessage")).to_contain_text(f" {overlap} also match")
        expect(page.locator(".folderClue").filter(has_text="Also matches")).to_have_count(overlap)
        assert json.loads(summary.text_content())["counts"] == {"conflict": 1059}
        clues.click()
        expect(ids).to_have_count(0)
    choose("Unresolved project")
    expect(page.locator("#pCurrentShown")).to_contain_text("1059")
    page.fill("#pCurrentSearch", FOLDERS[0])
    assert set(ids.all_text_contents()) == set(IDS[::len(FOLDERS)])
    page.fill("#pCurrentSearch", "")
    page.select_option("#pCurrentFilter", "archived")
    seen = []
    for number in range(1, 5):
        if number > 1:
            page.click("#pCurrentNext")
        expect(page.locator("#pCurrentPage")).to_have_text(f"{number} / 4")
        seen.extend(ids.all_text_contents())
    assert len(seen) == 79 and set(seen) == set(IDS[:79])
    expect(page.locator("#pCurrentNext")).to_be_disabled()
    assert json.loads(summary.text_content()) == {
        "format": "ThreadDelta/current-counts-1", "demo": False,
        "total": 1059, "archived": 79, "counts": {"conflict": 1059},
    }

    expect(page.locator("#pOpenB")).to_be_enabled()
    page.set_input_files("#pFolderB", copy)
    rejected(r"\.codex-global-state\.sqlite")
    load()
    expect(page.locator("#pOpenServer")).to_be_enabled()
    page.set_input_files("#pServerFolder", pending)
    rejected("WAL|journal")
    browser.close()
    assert not errors and not network, (errors, network)
    assert inventory(work) == baseline, "An input file changed"
    print("Server-only check passed. 53 projects, 1059 unresolved IDs and 79 archived across four pages.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        exercise(Path(tmp), pw)
