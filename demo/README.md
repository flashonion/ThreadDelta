# Browser demo

Open [the sample page](../docs/index.html) from a local checkout in a browser. No server or database is required. The site runs in English or Chinese. The language switch and example links work on phones.

- `#hidden` reveals an archived draft across two projects named Atlas. Moving the draft changes its membership while its working folder stays fixed.
- `#swap` checks 121 restored and 99 unchanged sample chats across 36 projects. Two misplaced IDs leave both folder totals unchanged.
- `#lost` models losing, restoring and undoing 39 links in memory. It verifies synthetic snapshots and never runs the Windows writer.

Only `docs/` is served by GitHub Pages. The page has no upload control, database reader or analytics. A copied link opens the example from the beginning in the selected language. Feedback is optional and goes to a public GitHub issue. For real data, use the [offline tools](../README.md) with separate copies.

## Rebuild and test

Run from the repository root. The generated script includes the MIT license and the same three checkers used by the offline page. Edit the source files or `demo/scenarios.js` and rebuild before committing changes to those files.

```sh
python3 demo/build.py
python3 demo/build.py --check
node --test demo/scenarios.test.js
python3 -B demo/check_browser.py
python3 -B demo/navigation_browser.py
```

The two browser checks need Python Playwright and Chromium. Set `CHROMIUM_PATH` to use an installed Chromium. The tests use temporary browser contexts with no real chats, clipboard writes or outgoing network traffic.

Reset affects only the current example. Navigation tests recreate the HTTPS page from local files and check language history, delayed clipboard responses, the manual copy field and accessible chat labels on small screens.
