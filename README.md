# ThreadDelta

[![macOS and Windows tests](https://github.com/flashonion/ThreadDelta/actions/workflows/recovery-windows.yml/badge.svg?branch=main)](https://github.com/flashonion/ThreadDelta/actions/workflows/recovery-windows.yml)

Find out which chats still belong to a Codex project or check whether your Codex and Claude Code session files survived a move. ThreadDelta runs locally without a sign-in.

**[Try it in your browser](https://flashonion.github.io/ThreadDelta/?lang=en)** · **[手机直接试用](https://flashonion.github.io/ThreadDelta/?lang=zh)**

Anyone can try the examples on a phone or computer. No account, installation or backup needed. [Find an archived draft](https://flashonion.github.io/ThreadDelta/?lang=en#hidden), [spot two misplaced chats](https://flashonion.github.io/ThreadDelta/?lang=en#swap) or [undo a simulated restore](https://flashonion.github.io/ThreadDelta/?lang=en#lost). The online demo uses sample data only. For your own files, download an offline tool.

**[Windows assistant](https://github.com/flashonion/ThreadDelta/releases/download/v0.13.0-beta.2/ThreadDelta-Windows-x64.exe)** · **[Download ZIP](https://github.com/flashonion/ThreadDelta/archive/refs/heads/main.zip)** · [Offline checker](https://github.com/flashonion/ThreadDelta/releases/download/v0.13.0-beta.2/ThreadDelta.html) · [Share a result](https://github.com/flashonion/ThreadDelta/issues/1) · [中文使用说明](#中文)

**A project shows a chat count but you can't find the chat?** Open **ThreadDelta.html** in desktop Chrome or Edge. Choose **Project membership → Find a hidden chat · demo**. Move the archived draft between two projects named Atlas. Open **Chat counts by project** and click **1 archived** to find it.

![The archived draft belongs to Notes/Atlas and still has Work/Atlas as its working folder](examples/current-chats.png)

**Only have today's backup?** Fully quit Codex. Keep a complete backup untouched and [prepare a separate copy](PROJECT-CHECK.md#browse-current-chats). Choose **B → Choose current folder**. Select a project to see the IDs. **Open folder with titles** adds local title search. If the original assignment is missing, check **Find folder clues**. A folder match alone cannot establish where a chat belonged.

**Did all your chats go back to the right folders?** Open **ThreadDelta.html** in desktop Chrome or Edge and choose **Project membership → Check 121 restored chats**. Try swapping two chats. Each project keeps its original count, and the report points to both misplaced IDs.

To check your own data, keep a full backup untouched. Choose separate earlier and current database copies in A and B, then click **Recheck all projects**. The offline page works without Python. [Folder setup and results](PROJECT-CHECK.md#recheck-all-projects).

![The synthetic recheck identifies two swapped IDs across 36 projects](examples/project-recheck.png)

**Updating Codex or moving your projects?** Quit Codex and confirm the profile in the Windows assistant. Open **Project health (read-only)** and choose **Save baseline**. After the change, quit Codex again and choose **Compare earlier snapshot** to find chats that moved or lost their project. [Read the guide or use Python](RECOVERY.md#project-health).

**Two projects with the same name?** Project health shows the full paths when active local Desktop projects share a name and point to different folders. You can check this before removing a project, even without a backup.

**Looking for the last chat in a Codex project?** Fully quit Codex, open the Windows assistant and confirm the profile. Choose **Browse chats (read-only)** and select the project by its folder. You can filter archived chats, see pending changes and compare Desktop with the local server. No ID list or backup needed. [View instructions, including the Python option](RECOVERY.md#browse-project-chats).

### Check session files after a backup

1. Download the offline checker or unzip the ZIP. Open **ThreadDelta.html** in desktop Chrome or Edge.
2. Click **Try a demo**, then **Review**. Each side has seven files. Four IDs need a closer look.
3. Click **Reset** to check a backup. Keep both copies until you’ve checked the flagged files and opened important chats in the app.

## Chats missing from a Codex project?

Choose **Project membership → Try the 39-chat example**. Compare a pre-incident project against current Desktop and server records. Review folder hints separately, save a private checklist and recheck the IDs after restarting the app. If you already know the expected IDs, paste your list locally to check the replacement project.

The HTML file can open folders containing both SQLite copies, or read JSON snapshots made with the assistant or Python helper. [Step-by-step guide and reproducible test results](PROJECT-CHECK.md).

### Check or restore a Codex project on Windows

[Download ThreadDelta for Windows x64](https://github.com/flashonion/ThreadDelta/releases/download/v0.13.0-beta.2/ThreadDelta-Windows-x64.exe) · [SHA-256](https://github.com/flashonion/ThreadDelta/releases/download/v0.13.0-beta.2/SHA256SUMS.txt) · [Recovery guide](RECOVERY.md)

**Already put the chats back by hand?** Fully quit Codex, open the EXE and confirm the profile. Choose **Check IDs (read-only)**, select the current local project, check its folders and paste the expected chat IDs, one per line. No previous ThreadDelta batch or snapshot needed. [How to read the results](RECOVERY.md#check-a-manual-recovery).

**Want to try a restore first?** Choose **Try a 39-chat rehearsal**. It backs up, restores and undoes a batch in temporary databases. No Python installation needed. This beta is unsigned.

Fully quit Codex and check the detected profile. Choose **Check compatibility** for a read-only summary of the local databases, unassigned chats and eligible projects. If you plan to restore memberships, keep an independent backup and locate a pre-loss project snapshot or JSON backup.

| What survived? | Choose |
| --- | --- |
| Folders and chats, but the project is gone | **Rebuild missing project** creates a new local project and restores the memberships you approve. |
| A registered local project for the same folders | **Find from backup** reattaches reviewed chats to that project. |
| An existing project and a verified ID list | **Paste verified IDs** or **Import list**. |

A confirmed restore edits two local databases. Recovery is experimental. It never recreates a cloud link. Recheck after restarting Codex. Undo restores the previous memberships and keeps the new project. The HTML page stays read-only.

![Sample recheck with one of 39 chats assigned only on the server](examples/restart-check.png)

**Have a backup handy?** I’ve tested this beta on synthetic files. I’d love to hear how one result compares with what you find by hand. [Tell me where it got something wrong or where you got stuck](https://github.com/flashonion/ThreadDelta/issues/1). I’ll use the replies to improve detection and the folder instructions. One sentence is enough. Please keep your data private.

## On one computer

Close apps that are writing to the files. Choose the original folder in **A** and the corresponding copy in **B**. Match the scope on both sides.

| App | Choose folder | Optional |
| --- | --- | --- |
| Codex | `~/.codex/sessions` | Use **+ Add folder** for `~/.codex/archived_sessions` on each side. |
| Claude Code | `~/.claude/projects` | Nested subagent logs with a recognized parent directory are included. |

Use your actual data directories if customized. On Windows, `~` means your home folder. In the macOS picker, press Command + Shift + G to enter a path.

**Renamed a Claude Code project?** Compare a backup of its old subfolder under `~/.claude/projects` (A) with just the new subfolder (B). A whole-tree scan can show **Same bytes** even when the only match is still in the old folder. Expand the row under **All IDs** to check the B path. Manifests omit paths. Keep the backup and confirm the chat opens in Claude Code from the new project.

Check the number of recognized files, byte totals and exclusions. Choose **Compare**, then **Review**. Expand any row for the ID, available relative paths and a suggested check. Sort by **Most bytes lost** to start with the largest size differences.

## Between computers

On the original computer, choose the folder(s) in A and **Save manifest**. Take the private JSON and HTML to the new computer. Load the JSON in A, select the copied folder(s) in B and compare.

You can also **save a manifest on each computer** and load both later. If B is longer, select the actual B folder to check whether it starts with all the original bytes. A manifest alone can’t answer that question. A partial manifest keeps unreadable IDs flagged. Recheck access, reselect the directory and export again.

## What the results mean

| Result | Interpretation |
| --- | --- |
| Same bytes | Length and content fingerprint match. |
| Appended | Every original byte is present at the start of a longer B. |
| Longer, unverified | B is a manifest. The original prefix still needs checking. |
| Smaller in B / Different bytes | B is shorter, or a same-length comparison of the original against B differs. |
| Missing in B / Only in B | ID recognized on one side only. Check folder scope and exclusions. |
| Archive changed | Original bytes retained, with a move between active and archived folders. Other content problems keep their own label. |
| Encoding changed | Plain and Zstandard files need a separate content check. |
| Duplicate ID / Empty file / Read failed | Open the details before drawing a conclusion. |

[Reproduce the equal-totals test](examples/). Both synthetic folders have 105 recognized files and 18,480 recognized bytes. There are 103 matches, one same-size rewrite, one missing ID and one new ID.

**File comparison limits** · A matching file can still be absent from the sidebar. Use the separate project check to compare membership records. Attachments, cloud-only chats and in-app access remain outside coverage. The HTML checker only reads the files you select. Keep the originals.

## What stays local

Folder selection may be labeled “upload” by your browser. The page reads selected files locally and makes no network requests. Downloads stay on your device.

| Export | Contents |
| --- | --- |
| Private project snapshot | Project names, IDs, folders and membership metadata from database copies. The browser export excludes chat titles and messages. |
| Project batch counts | Number of groups and earlier IDs, status totals and a demo flag. No names, paths or IDs. |
| Counts without IDs | Aggregate file and byte totals, status and exclusion counts, version and mode flags. Review before sharing. |
| Details with paths | Private report with IDs, sizes, available relative paths and potential exclusions. |
| Manifest | Private inventory with IDs, sizes, storage metadata, fingerprints and read failures. No chat text or file paths. |

Detection uses filenames. Codex rollouts use `rollout-YYYY-MM-DDTHH-MM-SS-UUID.jsonl` with optional `_UUID` before the extension and optional `.zst`. Claude Code files use `UUID.jsonl` or `UUID/subagents/agent-….jsonl`. Other layouts can be missed. IDs include the provider. Renames, metadata edits and recompression can change results.

Fingerprints use SHA-256 over the concatenated binary SHA-256 digests of ordered 4 MiB chunks. This is an app-specific fingerprint of stored bytes. Manifests are unsigned and intended for detecting accidental differences. Version 1 manifests still load with unknown archive and compression metadata. The manifest size limit is 64 MiB.

## Development

The public demo shares the offline project checkers. [Rebuild and test the examples](demo/README.md) when changing the checkers.

The checked-in HTML is ready to open. To rebuild it, use Python 3.8+ and Node 22+ with npm. The build embeds [sql.js](https://github.com/sql-js/sql.js) and its license, with a compressed WebAssembly binary. Browser checks use a disposable worker and require no downloads. The build dependencies are pinned in [web/package-lock.json](web/package-lock.json).

```sh
npm ci --prefix web --ignore-scripts
python3 build.py
export NODE_PATH="$PWD/web/node_modules"
node --test tests/engine.test.js tests/inventory.test.js tests/projects.test.js tests/project-batch.test.js tests/current.test.js tests/copy.test.js tests/sqlite-read.test.js
```

For the simulated interface, install `jsdom@26` locally and run `node --test tests/*.test.js`. For browser checks, install Python Playwright and Chromium and run `python3 tests/browser.py`, `python3 tests/projects_browser.py`, `python3 tests/copy_browser.py` and `python3 tests/recheck_browser.py`. For single-copy browsing run `python3 tests/current_browser.py`, `python3 tests/current_flow.py`, `python3 tests/server_browser.py` and `python3 tests/titles_browser.py`. Set `CHROMIUM_PATH` to override the binary. For the native download check, point `TD_SYSTEM_CHROME` at an installed Chrome binary and run `python3 tests/native_download.py`. This test starts with a plain local download to distinguish a browser timeout from an application error. The browser tests use temporary synthetic files and check downloads, partial reads, both languages, small screens and network requests.

Contributions welcome. Please use fake IDs in filename examples, include a regression test for behavior changes and rebuild ThreadDelta.html. Licensed under [MIT](LICENSE).

## 中文

**[在线试用](https://flashonion.github.io/ThreadDelta/?lang=zh)**，手机或电脑都能打开。没用过 Codex 也可以试，无需账号、安装或准备备份。

用模拟数据[找回归档草稿](https://flashonion.github.io/ThreadDelta/?lang=zh#hidden)、[找出两条放错项目的会话](https://flashonion.github.io/ThreadDelta/?lang=zh#swap)，或[模拟恢复并撤销 39 条项目关联](https://flashonion.github.io/ThreadDelta/?lang=zh#lost)。核对自己的文件请下载离线版。

**[Windows 免安装恢复助手](https://github.com/flashonion/ThreadDelta/releases/download/v0.13.0-beta.2/ThreadDelta-Windows-x64.exe)** · **[离线核对网页](https://github.com/flashonion/ThreadDelta/releases/download/v0.13.0-beta.2/ThreadDelta.html)** · **[下载 ZIP](https://github.com/flashonion/ThreadDelta/archive/refs/heads/main.zip)** · [留一句试用反馈](https://github.com/flashonion/ThreadDelta/issues/1)

**项目里显示还有会话，侧栏却找不到？** 在电脑的 Chrome 或 Edge 打开 **ThreadDelta.html**，点「项目归属」→「试查侧栏里找不到的会话」。模拟把初稿移到另一个同名项目后，展开「按项目查看会话数」，点「已归档 1」就能找到它。

**只有当前备份也能查。** 完全退出 Codex，保留独立完整备份，[另做工作副本](PROJECT-CHECK.md#只查当前会话)。在 B 点「选择当前副本文件夹」。只记得标题时可用「带标题打开副本」。没有归属记录时，选择项目后可单独按工作目录找线索。目录匹配不能证明原归属。

**刚刚找回会话，想核对有没有放错项目？** 在电脑的 Chrome 或 Edge 里打开 **ThreadDelta.html**，点「项目归属」→「试试复核 121 条会话」。勾选互换两条归属，即使每组总数没变，也能看到哪两条放错了项目。

**归属都对得上，侧栏却少了会话？** 勾选「只看当前已归档的会话」查看对应 ID。选到两份项目与会话记录相同的副本时，网页会提醒你核对来源。

核对自己的记录时，请保留独立完整备份。A、B 分别选择早期和当前的数据库副本文件夹，点「复核全部项目」。网页离线运行，无需安装 Python。[如何准备副本和查看结果](PROJECT-CHECK.md#中文步骤)

**准备升级 Codex 或迁移项目？** 完全退出 Codex，打开 Windows 助手，确认数据目录。点「项目健康检查（只读）…」→「保存当前快照…」。升级后再退出 Codex，点「对比早期快照…」，查看哪些会话换了项目或失去了归属。[中文步骤和 Python 用法](RECOVERY.md#项目健康检查)

**两个同名项目，打开后进了不同的文件夹？** 「项目健康检查」会列出同名本地项目的完整路径。删除项目前可直接核实，无需旧快照。

**项目里还有一条会话，却找不到？** 完全退出 Codex，打开 Windows 助手，确认目录，点「只读浏览项目会话…」。按文件夹找项目，可以筛选归档、待处理和两端归属不一致的记录。无需事先收集 ID。[查看说明和 Python 用法](RECOVERY.md#只读浏览项目会话)

**项目从侧栏消失了？** 打开「项目归属」体验 39 条会话的案例。可以读取旧项目记录、筛选会话、保存清单，并在重启后逐条复核。可在桌面助手中导出数据库副本的只读快照。[中文操作步骤](PROJECT-CHECK.md#中文步骤)

**已经手动恢复了？** 完全退出 Codex，打开 Windows 助手，确认数据目录后点「只读核对 ID…」。选择当前本地项目，核对目录，粘贴原始 ID 清单，每行一个。即使总数相同，也能发现漏掉的会话。无需恢复记录和快照。[如何看结果](RECOVERY.md#只读核对项目归属)

**[一键恢复项目归属](RECOVERY.md#中文步骤)** · Windows x64 用户直接打开 EXE，点「试恢复 39 条（模拟）」即可演练。这个测试版未签名，无需安装 Python。完全退出 Codex 并确认目录后，点「检查本机兼容性」，查看能核对的会话和项目数。实际恢复前请独立备份。原文件夹还在、项目已经消失时，点「重建消失的项目」。已有同目录的本地项目时，点「从旧记录找回」。载入故障前的记录，核对后再确认。实验性助手会修改两份本地数据库。撤销时保留新建项目。

换电脑或整理备份时，可以用 ThreadDelta 找出漏拷、变短、被改写或移到归档的会话文件。用桌面版 Chrome 或 Edge 打开 **ThreadDelta.html**，点「试用示例」和「待核实」，不用选自己的文件。

1. 先关闭正在写入会话的应用，点「清空」。A 选原件，B 选副本。Codex 通常选 `~/.codex/sessions`，可用「追加目录」加入 `~/.codex/archived_sessions`。Claude Code 选 `~/.claude/projects`。两边选择相同范围。
2. 跨电脑时，可在旧电脑导出 A 清单，带到新电脑导入，再选择 B 目录。也可以两台电脑各导出一份清单。遇到「更长，未核实」，用 B 的实际目录重新核对，就能区分末尾追加和内容改写。
3. 看一下排除项，点「开始核对」，展开待核实记录查看原因。若导出时有文件读取失败，页面会列出相应文件，清单也会保留标记。

**Claude Code 项目改名后怎么核对？** A 选备份中 `~/.claude/projects` 下的旧项目子目录，B 只选新项目子目录。核对整个目录时，即使文件只在旧目录里，也可能显示「内容一致」。可在「全部 ID」展开记录查看 B 的路径。清单不含路径。请保留备份，并在新项目里用 Claude Code 打开会话确认。

所有处理都在本地进行。清单和含路径的明细请自行保管。统计文件只有汇总数字、版本和模式标记。会话文件核对与项目归属核对分开进行。网页只做核对。助手只能重新关联已有会话，无法恢复缺失的聊天文件。请保留原件，并在应用里打开重要会话核实。

目前只用模拟数据测过。手里有备份的话，想请你挑一条结果手动核对一下。[告诉我哪里判断错了，或哪一步让你犹豫](https://github.com/flashonion/ThreadDelta/issues/1)，我会据此改进识别和说明。请勿附聊天、路径、ID、清单或明细。
