# ThreadDelta

You copied 105 Codex or Claude Code chat files. The new folder has 105 too. Did you lose one old chat and pick up a new one?

ThreadDelta compares the session IDs and file contents on both sides of a move. Open one HTML file locally in desktop Chrome or Edge. No install, sign-in or uploads.

**[Download ZIP](https://github.com/flashonion/ThreadDelta/archive/refs/heads/main.zip)** · [Single HTML file](./ThreadDelta.html) · [Leave a quick comment](https://github.com/flashonion/ThreadDelta/issues/1) · [中文使用说明](#中文)

**Could you try the beta?** I’ve tested it with synthetic files. If you have a backup, I’d love to know whether the results agree with what you see in your folders. If you get stuck before that, [tell me where](https://github.com/flashonion/ThreadDelta/issues/1). I’ll use the replies to improve file detection and make the instructions clearer. One sentence is enough. Please keep your files private.

1. Extract the ZIP and open **ThreadDelta.html**. For the single file, click GitHub’s **Download raw file** icon first.
2. Click **Try a demo**. Both folders contain seven files. Open **Review** to see the four IDs that need attention.
3. Click **Reset** to check your own copy. If you find a discrepancy, keep both copies and inspect the affected paths before making changes.

| Built-in example | A | B | What it tells you |
|---|---|---|---|
| 44444444…4444 | 16 B | — | Missing in the copied folder |
| 22222222…2222 | 16 B | 8 B | Smaller copy, check the original |
| 55555555…5555 | 16 B | 16 B | Same size, different contents |
| 33333333…3333 | 16 B | 24 B | Original bytes retained at the start |

**Scope** · Local transcript files only. ThreadDelta cannot repair a sidebar, restore a chat, or confirm that the app will load a backup.

## On one computer

Close applications that are writing to the files. Choose the original folder in A and the matching copy in B. Select **Compare**. Expand flagged IDs for paths and suggested checks. Keep originals and confirm important chats open inside the app.

- Codex defaults to `~/.codex/sessions`. Compare `~/.codex/archived_sessions` separately.
- Claude Code defaults to `~/.claude/projects`. Use the corresponding directories if customized.
- On Windows, replace `~` with your home directory. In the macOS folder picker press Command + Shift + G to enter a path.

## Between computers

Select A on the original computer and save a manifest. Take that private JSON file and this HTML to the new machine. Load the manifest in A and choose the copied folder in B. A manifest cannot restore files. Keep it separate from the copy under test.

The page reads matching files locally with the browser File API. Folder pickers may use the word “upload” for local selection. The page makes no network requests and has no analytics. Exporting counts creates a local file only. It includes the demo flag, usage mode, version, exclusions and status totals. Review it before sharing. The manifest includes IDs and fingerprints and should stay private.

## What the checks mean

| Status | Meaning |
| --- | --- |
| Same bytes | Equal lengths and equal content fingerprints |
| Appended | The entire original byte sequence is a prefix of the longer copy |
| Smaller | Fewer bytes, cause unknown |
| Different bytes | The equal-length copy or the start of a longer copy differs |
| Missing / only in B | File ID seen on one side only |
| Duplicate / empty / read failed | Cannot establish a usable match |

The engine keys files by provider and UUID inferred from the filename. It accepts Codex rollout-…-UUID.jsonl with optional _UUID variant suffix and optional .zst, plus Claude UUID.jsonl. It compares raw bytes, including compressed bytes. Each fingerprint is SHA-256 of the ordered concatenation of raw SHA-256 digests of 4 MiB chunks. This app-specific fingerprint differs from a whole-file checksum. The manifest is unsigned and intended for accidental differences. The comparison reads no app databases.

File names are a heuristic. A matching file can itself be incomplete, unreadable in the app, or unrelated to a chat. Recompression, altered metadata, path changes inside logs and renamed IDs can change results. Missing and new are scoped to recognized files in selected folders. Databases, indexes, attachments, cloud-only sessions, many subagent formats and multi-file storage layouts are outside coverage. This tool never migrates, restores, deletes, or repairs anything.

## Development

Use Python 3 to run `python build.py` and Node 22+ for `node --test tests/engine.test.js`. To run the simulated interface test, install jsdom 26 as a development dependency and run `node tests/interface.test.js`. For the browser smoke test, install Python Playwright and Chromium and run `python tests/browser.py`. Set `CHROMIUM_PATH` to override the binary. The test uses temporary folders and synthetic files, exercises both comparison modes, and checks for page errors and network requests.

Contributions are welcome. For an unsupported filename, provide a synthetic example with fake IDs and the expected result. Please include a regression test for behavior changes and rebuild ThreadDelta.html. Licensed under [MIT](LICENSE).

## 中文

**[下载 ZIP](https://github.com/flashonion/ThreadDelta/archive/refs/heads/main.zip)** · [留一句试用反馈](https://github.com/flashonion/ThreadDelta/issues/1)

**想请你帮忙试试这个早期版本。** 目前只用模拟文件测过。如果你手里有备份，想知道工具的结果跟你手动核对的一不一样。哪怕还没跑完，告诉我卡在哪一步也很有用。我会按反馈改进文件识别和操作说明。

- Codex 通常选 `~/.codex/sessions`，归档目录 `~/.codex/archived_sessions` 单独核对。
- Claude Code 通常选 `~/.claude/projects`。Windows 的 `~` 指个人主目录，macOS 可在目录选择框按 Command + Shift + G 输入路径。
- 浏览器的目录选择框可能使用“上传”字样。文件由本地页面读取，程序不会联网。推荐保留两份原件并在应用中另行确认重要对话。

解压后用桌面浏览器打开 **ThreadDelta.html**，点“试用示例”就能看到两边文件总数相同却漏拷了旧会话的情况。真实核对时先关闭写入会话的程序。A 选旧目录，B 选复制后的目录。跨电脑可先在 A 导出清单，再到新电脑导入清单并选择 B。清单含文件 ID 和指纹，请自行保管。仅检查受支持的本地文件，结果无法保证完整恢复。保留原件，并在应用里打开重要会话核实。

[直接在这里留言](https://github.com/flashonion/ThreadDelta/issues/1)，说一句你最希望先改哪里就行。请勿上传聊天记录、清单、真实路径或任何账号数据。
