"""Browse projects, promote a title-enabled copy and switch between B and comparison."""

import json
import os
from pathlib import Path
import tempfile

from playwright.sync_api import expect, sync_playwright

from copy_browser import FOLDERS, ROOT, inventory, make_copy


CHAT = "ba770000-0000-4000-8000-000000000000"


def exercise(work, playwright):
    original = make_copy(work / "original")
    replacement = make_copy(work / "recovered", rebuilt=True, swapped=True)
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
    current = page.locator("#pCurrentReport")
    search = page.locator("#pCurrentSearch")
    overview = page.locator("#pProjectOverview summary")
    projects = page.locator("#pProjectItems .openProject")
    find = page.locator("#pProjectFind")
    batch = page.locator("#pBatchReport")
    heading = page.locator("#pBatchHeading")
    run = page.locator("#pBatchRun")
    browse = page.locator("#pBrowseB")

    def no_titles():
        expect(page.locator("#pForgetTitles")).to_be_hidden()
        expect(current.locator(".currentTitle")).to_have_count(0)
        assert "private-title" not in page.locator("#projectView").text_content()

    def load_b(folder):
        expect(page.locator("#pOpenB")).to_be_enabled()
        page.set_input_files("#pFolderB", folder)
        expect(page.locator("#pSourceB")).to_have_text(folder.name)
        expect(page.locator("#pSourceA")).to_have_text(original.name)
        expect(current).to_be_hidden()
        no_titles()

    expect(page.locator("#pOpenTitles")).to_be_visible()
    page.set_input_files("#pFolderTitles", original)
    expect(current).to_be_visible()
    search.fill("private-title")
    expect(current.locator(".currentTitle").first).to_have_text("private-title")
    overview.click()
    expect(projects).to_have_count(len(FOLDERS))
    find.fill("atlas")
    expect(projects).to_have_count(2)
    expect(projects.filter(has_text=FOLDERS[0])).to_contain_text("(62)")
    expect(projects.filter(has_text=FOLDERS[3])).to_contain_text("(3)")
    find.fill("server-original-03")
    expect(projects).to_contain_text(FOLDERS[3])
    page.click("#pPromote")
    expect(page.locator("#pSourceA")).to_have_text(original.name)
    expect(page.locator("#pSourceB")).to_be_hidden()
    expect(current).to_be_hidden()
    expect(search).to_have_value("")
    expect(find).to_have_value("")
    expect(projects).to_have_count(0)
    expect(page.locator("#pExportB")).to_be_hidden()
    expect(page.locator("#pExportA")).to_be_visible()
    no_titles()

    load_b(original)
    expect(page.locator("#pSame")).to_be_visible()
    expect(run).to_be_disabled()
    expect(browse).to_be_hidden()
    page.check("#pSameConfirm")
    run.click()
    expect(heading).to_contain_text("220 / 220")

    load_b(replacement)
    expect(page.locator("#pSame")).to_be_hidden()
    expect(page.locator("#pSameConfirm")).not_to_be_checked()
    expect(batch).to_be_hidden()
    run.click()
    expect(heading).to_contain_text("218 / 220")
    page.check("#pBatchProblems")
    page.fill("#pBatchSearch", CHAT)
    expect(page.locator("#pBatchList .inspect")).to_contain_text(FOLDERS[3])
    summary = page.locator("#pBatchSummary").text_content()
    assert json.loads(summary)["counts"] == {"verified": 218, "blocked": 2}

    browse.click()
    expect(batch).to_be_hidden()
    expect(current).to_be_visible()
    expect(page.locator("#pPromote")).to_be_hidden()
    no_titles()
    search.fill("private-title")
    expect(current.locator(".currentID")).to_have_count(0)
    search.fill(CHAT)
    expect(current.locator(".currentWhere")).to_contain_text(FOLDERS[3])
    browse.click()
    expect(current).to_be_hidden()
    expect(batch).to_be_visible()
    expect(heading).to_contain_text("218 / 220")
    expect(page.locator("#pBatchProblems")).to_be_checked()
    expect(page.locator("#pBatchSearch")).to_have_value(CHAT)
    expect(page.locator("#pBatchList .inspect")).to_contain_text(FOLDERS[3])
    assert page.locator("#pBatchSummary").text_content() == summary
    no_titles()

    page.click("#pCurrentDemo")
    expect(batch).to_be_hidden()
    expect(page.locator("#pPromote")).to_be_hidden()
    draft = current.locator("article").filter(has_text="sample-draft")
    expect(draft.locator(".currentWhere")).to_contain_text("/Work/Atlas")
    page.check("#pCurrentMove")
    for title in ["已归档的初稿", "Archived draft"]:
        page.click("#lang")
        expect(draft.locator(".currentTitle")).to_have_text(title)
        expect(draft.locator(".currentWhere")).to_contain_text("/Notes/Atlas")
    overview.click()
    expect(find).to_be_hidden()
    work_atlas = projects.filter(has_text="/Work/Atlas")
    notes_atlas = projects.filter(has_text="/Notes/Atlas")
    expect(work_atlas).to_contain_text("(2)")
    expect(notes_atlas).to_contain_text("(1)")
    work_atlas.click()
    ids = current.locator(".currentID")
    expect(ids).to_have_text(["sample-brief", "sample-todo"])
    search.fill("brief")
    overview.click()
    archive = page.locator(".projectLine").filter(has_text="/Notes/Atlas").locator(".openArchived")
    expect(archive).to_have_text("1 archived")
    archive.click()
    expect(search).to_have_value("")
    expect(page.locator("#pCurrentFilter")).to_have_value("archived")
    expect(ids).to_have_text(["sample-draft"])
    draft.locator("summary").click()
    expect(draft.locator("dd").first).to_have_text("/Work/Atlas")
    overview.click()
    notes_atlas.click()
    expect(page.locator("#pCurrentFilter")).to_have_value("all")
    expect(ids).to_have_text(["sample-draft"])
    browser.close()
    assert not errors and not network, (errors, network)
    assert inventory(work) == baseline, "A promoted or current copy changed"
    print("Title clearing, comparison round trip, project overview and bilingual demo passed.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        exercise(Path(tmp), pw)
