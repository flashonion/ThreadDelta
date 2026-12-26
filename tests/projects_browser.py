"""Offline browser workflow with a synthetic legacy JSON and two pairs of SQLite snapshots."""
from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from playwright.sync_api import sync_playwright
from test_project_snapshot import desktop_db

ROOT = Path(__file__).resolve().parents[1]
IDS = [f"ba770000-0000-4000-8000-{i:012d}" for i in range(41)]
PATH = r"C:\Work\人工复核"
PROJECTS = "local-projects"
MEMBERS = "thread-project-assignments"
FREE = "projectless-thread-ids"
LINKS = "app-server-project-id-by-legacy-project-id-by-host"


def project(key):
    return {"id": key, "name": "Atlas", "rootPaths": [PATH]}


def assignments(ids, key):
    return {tid: {"projectKind": "local", "projectId": key} for tid in ids}


def make_copy(parent, stage):
    folder = parent / stage
    folder.mkdir()
    done = stage == "restart"
    desktop_db(folder / ".codex-global-state.sqlite", {
        PROJECTS: {"fresh": project("fresh")} if done else {},
        MEMBERS: assignments(IDS[:39], "fresh") if done else {},
        FREE: IDS[39:] if done else IDS,
        LINKS: {"local:home": {"fresh": "second"}} if done else {},
    })
    with closing(sqlite3.connect(folder / "state_5.sqlite")) as db:
        db.executescript("""
            CREATE TABLE projects (id TEXT PRIMARY KEY, name TEXT);
            CREATE TABLE project_roots (project_id TEXT, position INTEGER, path TEXT);
            CREATE TABLE threads (id TEXT PRIMARY KEY, cwd TEXT, project_id TEXT, title TEXT);
        """)
        if done:
            db.execute("INSERT INTO projects VALUES ('second','New project')")
            db.execute("INSERT INTO project_roots VALUES ('second',0,?)", (PATH,))
        for i, tid in enumerate(IDS):
            db.execute("INSERT INTO threads VALUES (?,?,?,?)",
                       (tid, PATH if i < 39 else PATH + "-tmp",
                        "second" if done and i < 39 else None, "Example <b>title</b> " + str(i)))
        db.commit()
    output = parent / (stage + ".json")
    subprocess.run([sys.executable, str(ROOT / "project_snapshot.py"), str(folder),
                    "--titles", "-o", str(output)], check=True)
    return output


def exercise(work, playwright):
    before = work / "old.json.bak"
    before.write_text(json.dumps({PROJECTS: {"prior": project("prior")},
                                  MEMBERS: assignments(IDS[:21], "prior")}), encoding="utf-8")
    mid = make_copy(work, "lost")
    after = make_copy(work, "restart")
    browser = playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH")
                                         or shutil.which("chromium") or None)
    page = browser.new_page(locale="zh-CN", viewport={"width": 1150, "height": 880})
    errors, network = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda req: network.append(req.url) if not req.url.startswith("file:") else None)
    page.set_default_timeout(45000)

    def el(key):
        return page.locator("#" + key)

    def export(key, name):
        with page.expect_download() as event:
            el(key).click()
        path = work / name
        event.value.save_as(path)
        return json.loads(path.read_text(encoding="utf-8"))

    page.goto((ROOT / "ThreadDelta.html").as_uri())
    el("projectTab").click()
    el("pDemo").click()
    assert el("pSave").is_disabled()
    assert export("pCounts", "demo.json")["counts"] == {
        "prior": 20, "hint": 19, "excluded": 2, "absent": 1}
    for case, n in [("restored", 39), ("stale", 0), ("swapped", 38)]:
        el("pScenario").select_option(case)
        assert el("pHeading").inner_text().startswith(f"{n} / 39 ")
    el("pScenario").select_option("lost")
    for width in [1150, 768, 390, 320]:
        page.set_viewport_size({"width": width, "height": 900})
        for _ in range(2):
            el("lang").click()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
            if os.environ.get("PREVIEW_DIR") and width in (1150, 390):
                page.screenshot(path=str(Path(os.environ["PREVIEW_DIR"]) /
                                          f"check-{width}-{_}.png"))
    el("pPriors").check()
    assert export("pSave", "sample.json")["demo"]
    assert el("pNextSteps").is_hidden()
    page.set_input_files("#pInputA", work / "sample.json")
    el("pHelp").filter(has_text="示例清单").wait_for()
    assert el("pReport").is_hidden()
    page.set_viewport_size({"width": 1150, "height": 880})
    page.set_input_files("#pInputA", before)
    el("pOriginal").wait_for()
    page.set_input_files("#pInputB", mid)
    el("pReport").wait_for()
    assert "21" in el("pNumbers").inner_text() and "18" in el("pNumbers").inner_text()
    assert not page.locator("#pRows b b").count()
    el("pSearch").fill("title</b> 20")
    el("pPriors").check()
    assert "(1)" in el("pSave").inner_text()
    el("pSearch").fill("title</b> 38")
    assert el("pPriors").is_disabled()
    assert "1" in el("pOffPage").inner_text()
    el("pClearSelected").click()
    assert el("pSave").is_disabled() and not el("pOffPage").inner_text()
    el("pSearch").fill("")
    el("pPriors").check()
    assert "(21)" in el("pSave").inner_text()
    el("pFilter").select_option("hint")
    assert page.locator("#pRows input:checked").count() == 0
    el("pSearch").fill("title</b> 38")
    assert page.locator("#pRows article").count() == 1
    el("pSearch").fill("")
    for item in page.locator("#pRows input").all():
        item.check()
    chosen = export("pSave", "review.json")
    assert el("pNextSteps").is_visible()
    assert not chosen["demo"] and {x["id"] for x in chosen["entries"]} == set(IDS[:39])
    assert "Example" not in json.dumps(chosen)
    assert sum(x["evidence"] == "hint" for x in chosen["entries"]) == 18
    el("pReset").click()
    page.set_input_files("#pInputA", work / "review.json")
    el("pInfoA").filter(has_text="39").wait_for()
    page.set_input_files("#pInputB", after)
    el("pTarget").wait_for()
    assert el("pReport").is_hidden()
    el("pTarget").select_option("0")
    el("pHeading").filter(has_text="39 / 39").wait_for()
    assert el("pReview").is_hidden()
    el("pNext").click()
    assert el("pPage").inner_text() == "2 / 2"
    counts = export("pCounts", "summary.json")
    assert counts == {"format": "ThreadDelta/project-counts-1", "demo": False,
                      "total": 39, "counts": {"verified": 39}}
    # Without an explicit projectless list, agreeing IDs alone cannot prove recovery.
    incomplete = json.loads(after.read_text(encoding="utf-8"))
    del incomplete["desktop"][FREE]
    partial = work / "partial.json"
    partial.write_text(json.dumps(incomplete), encoding="utf-8")
    page.set_input_files("#pInputB", partial)
    el("pInfoB").filter(has_text="无项目清单缺失").wait_for()
    el("pTarget").select_option("0")
    el("pHeading").filter(has_text="0 / 39").wait_for()
    assert "缺少无项目清单" in el("pRows").inner_text()
    el("pReset").click()
    page.locator("#pManual summary").click()
    el("pRoots").fill(PATH)
    page.set_viewport_size({"width": 320, "height": 800})
    for _ in range(2):
        el("lang").click()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    el("pIDs").fill("abc\nabc")
    el("pSaveIDs").click()
    assert el("pBadIDs").is_visible()
    el("pIDs").fill("\n".join(IDS[:39]))
    manual = export("pSaveIDs", "manual.json")
    assert manual["format"] == "ThreadDelta/review-1" and not manual["demo"]
    assert manual["entries"] == [{"id": k, "evidence": "inventory"} for k in IDS[:39]]
    assert manual["original"]["rootPaths"] == [PATH]
    assert el("pNextSteps").is_visible() and not el("pIDs").input_value()
    el("pReset").click()
    assert el("pNextSteps").is_hidden()
    page.set_viewport_size({"width": 1150, "height": 880})
    page.locator("#pManual summary").click()
    el("pRoots").fill(PATH)
    el("pIDs").fill("abc\nabc")
    el("pUseIDs").click()
    assert el("pBadIDs").is_visible()
    el("pIDs").fill("\n".join(IDS[:39]))
    el("pUseIDs").click()
    assert el("pIDs").input_value() == ""
    page.set_input_files("#pInputB", after)
    el("pTarget").select_option("0")
    el("pHeading").filter(has_text="39 / 39").wait_for()
    page.set_input_files("#pInputB", work / "restart" / "state_5.sqlite")
    el("pHelp").filter(has_text="数据库副本").wait_for()
    assert el("pReport").is_hidden() and el("pGuide").evaluate("(e)=>e.open")
    page.set_input_files("#pInputA", work / "summary.json")
    el("pHelp").filter(has_text="未识别").wait_for()
    assert el("pReport").is_hidden()
    el("fileTab").click()
    el("demo").click()
    page.wait_for_selector(".row")
    assert not errors and not network, (errors, network)
    browser.close()
    print("Offline Chromium workflow passed, including 39 selected IDs and restart recheck.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
        exercise(Path(folder), pw)
