# Check a missing Codex project

[中文步骤](#中文步骤) · [Reproduce the test](#reproduce-the-test) · [Share feedback without private data](https://github.com/flashonion/ThreadDelta/issues/1)

A chat can survive a move and still disappear from its project. ThreadDelta checks **which IDs you can account for**, helps you review the remainder and checks the new membership after a restart. It works on offline copies. You can move reviewed chats in Desktop or use the optional [offline recovery assistant](RECOVERY.md).

**Checking several projects at once?** Use [Project health](RECOVERY.md#project-health) in the assistant to save a private baseline before an update, then compare all local projects in one pass.

**No original list?** [Browse current chats](RECOVERY.md#browse-project-chats) by project, archive flag or one-sided membership in the desktop assistant.

**Have the original IDs and a replacement project?** The desktop assistant can [check a manual recovery](RECOVERY.md#check-a-manual-recovery) directly in read-only mode, without a snapshot or batch.

## Try it in under a minute

Open **ThreadDelta.html** in desktop Chrome or Edge. Choose **Project membership → Try the 39-chat example**. Change the scenario to see the result after a restart, when only the server changed, or when the right number of chats includes one wrong ID.

The [Windows incident report](https://github.com/openai/codex/issues/53954#issuecomment-7993526472) described 21 earlier assignments, 41 unassigned markers, 39 reassigned conversations and an extra historical ID without a surviving thread record. The overlap was private. The example assumes 20 surviving prior assignments, one historical-only entry, 19 folder hints and two unrelated markers. The integration test also covers 21 earlier assignments plus 18 hints. Both are synthetic.

## Find former members

1. **Use stable backups.** Work with copies from the same account and machine. Keep the original backup intact. Quit Codex completely before taking fresh copies. Look in your configured Codex data folder, often `~/.codex` or `%USERPROFILE%\.codex`. A custom SQLite directory may contain the server database.
2. **In A**, load an older `.codex-global-state.json` or its JSON backup from before the project disappeared. Select the original project. For an older SQLite backup, use the helper below on that backup separately. A backup taken after the incident may already lack the project.
3. **In B**, load a current private JSON snapshot from the helper. Include both desktop and server records. A pre-recovery snapshot is useful for detecting detached chats.
4. **Review the evidence.** A previous assignment and a current unassigned marker, together with an existing unassigned server row, give a candidate with documented history. A matching working folder alone needs independent review. Select those hints individually. The bulk checkbox selects historical members on the current page only. Selections stay checked across filters and pages until you clear them. Use `--titles` when preparing a snapshot if it would help you find each chat in the app.
5. **Save the private checklist.** Only the IDs you select are included, with their evidence type and the original project’s name, ID and roots. No previous cloud link is saved. Retain a copy before changing anything.

### Make a private snapshot

The helper runs on Python 3.8+ with the standard library. Place **copies from the same point in time** in a directory called `after` next to the script.

| File | What it supplies |
| --- | --- |
| `.codex-global-state.sqlite` | Desktop project catalog, assignments, projectless markers and local ID mappings in the global settings table |
| `.codex-global-state.json` | Older desktop format. SQLite takes precedence if both are present. |
| `state_5.sqlite` | Local app-server thread rows, project IDs and ordered project roots |

Keep any matching database sidecars with the copies. A nonempty write-ahead log or rollback journal stops extraction. Use a consistent standalone SQLite backup in that case. Do not discard a sidecar to bypass the check. Missing sidecars cannot be detected after the fact.

From the unzipped ThreadDelta directory on Windows, run

```powershell
py project_snapshot.py after -o thread-delta-after.json
```

On macOS or Linux, run

```sh
python3 project_snapshot.py after -o thread-delta-after.json
```

Use `--global-state PATH` or `--state PATH` for renamed copies. The helper opens the SQLite copies read-only. It exports selected metadata to a **new file** and refuses to overwrite one. The browser accepts JSON snapshots up to 64 MiB. Keep them private. Paths, IDs, project names and optional titles can identify you. Titles are off by default. For feedback, **Counts without IDs** exports aggregate counts only.

## Verify after a restart

For a vanished registration with a surviving folder and documented members, **Rebuild missing project** in the [recovery assistant](RECOVERY.md) accepts your earlier snapshot directly. The following manual workflow also works with an existing project.

Create a fresh local project in the desktop app for the original folder(s), if needed. Move only the chats you have checked. Avoid reusing a retired cloud association. Restart the desktop app, check important chats, then quit and take a new pair of snapshots. Generate a new output filename.

Load the **saved checklist in A** and the **new snapshot in B**. Explicitly select the replacement in B. If you already have a reviewed list from another source, open **Already have a list of chat IDs?** in A. Enter the original absolute root paths and the reviewed chat IDs, one per line. This option works without an earlier project registration.

**Both agree** requires the same thread ID in the desktop assignment and server table, an unambiguous local mapping between the two project IDs, matching folders in the same order and a recorded projectless list that excludes the reviewed ID. The new IDs may differ from the original. Missing data, another assignment, a cloud link on the replacement, mixed known owners, child threads or inconsistent mappings can prevent a pass. The result covers the reviewed IDs only. It does not confirm the app’s sidebar, validate transcript bodies, establish account continuity or guarantee future persistence.

The two records can diverge. A [reported Windows case](https://github.com/openai/codex/issues/54482) describes the desktop app undoing a server-side move. A server-only success cannot establish that Desktop kept the change. The HTML checker never edits databases. The separate experimental recovery assistant requires a closed profile and backs up both databases before changing memberships. No earlier records and no independent inventory means no reliable way to reconstruct the exact membership from paths alone.

## Reproduce the test

Run these commands from the source directory.

```sh
python3 build.py
node --test tests/engine.test.js tests/inventory.test.js tests/projects.test.js
python3 -B tests/test_project_snapshot.py
python3 -B tests/projects_browser.py
python3 -B tests/project_pipeline.py
```

The browser test needs Python Playwright and Chromium. The last test needs Linux, libseccomp, Node 22+ and an installed Codex CLI with experimental project support. It starts the **real local app-server** offline inside a temporary home and generates 41 synthetic JSONL transcripts. It creates and deletes only a disposable test project. The service indexes the files, creates the database and handles the assignment changes through its experimental protocol. The test uses simulated Desktop metadata because the Windows client is outside this environment.

| Check with Codex CLI 0.172.0-alpha.2 | Observed |
| --- | --- |
| Compare early and detached snapshots | 21 documented, 18 folder hints, 2 excluded |
| Compare complete and detached snapshots | 39 documented, 2 excluded |
| Reassign reviewed IDs to a fresh project, restart app-server | 39 retained, 2 controls unassigned, 41 transcript files unchanged |
| Supply server data only, or a stale synthetic Desktop snapshot | 0 of 39 pass the two-store check |
| Align synthetic Desktop state with the restarted server | 39 of 39 pass |
| Swap one synthetic Desktop ID for a control while keeping its total at 39 | 38 of 39 pass |

This reproduces the loss of local membership and its reassignment. It does not recreate the original trigger or exercise Windows cloud reconciliation. [Upstream project schema](https://github.com/openai/codex/blob/f8cc658d4616a071489aa0d2d67a04b57cb20412/codex-rs/state/migrations/0049_projects.sql) · [Application protocol](https://github.com/openai/codex/blob/f8cc658d4616a071489aa0d2d67a04b57cb20412/codex-rs/app-server-protocol/src/protocol/v2/thread.rs#L1150-L1157)

## 中文步骤

要一次核对多个项目，可在助手的[项目健康检查](RECOVERY.md#项目健康检查)里保存升级前的快照，升级后选择同一份快照逐条核对。

没有原始清单时，可先[只读浏览项目会话](RECOVERY.md#只读浏览项目会话)，核对项目中尚存的记录。

手上有原始 ID 清单，替代项目也已建好时，可直接在桌面助手里[只读核对项目归属](RECOVERY.md#只读核对项目归属)，无需导出快照或准备恢复记录。

1. 解压后打开 **ThreadDelta.html**，点「项目归属」→「试试 39 条会话的案例」。可切换项目消失、重启成功、仅服务端更新、总数相同但错配一条四种情况。
2. 核对实际数据时，先完全退出 Codex，保留原始备份。A 载入故障前的 `.codex-global-state.json` 或 JSON 备份。只有数据库备份时，用下面的脚本单独生成旧快照。
3. 从同一账号、同一台电脑、同一时间点的完整备份中，将 `state_5.sqlite` 和 `.codex-global-state.sqlite` 的副本放在解压目录下的 `after` 文件夹。旧版可用 `.codex-global-state.json`。请保留对应的数据库日志文件。若脚本提示日志未合并，请改用一致的独立备份，不能直接删日志。
4. Windows 下从解压目录运行 `py project_snapshot.py after -o thread-delta-after.json`，其他系统把 `py` 换成 `python3`。需要按标题找会话时可以加 `--titles`。B 载入生成的 JSON。快照含路径、项目名和会话 ID，请保存在本地。
5. 批量勾选只作用于本页旧归属。切换筛选或翻页会保留已选项。逐条核实仅有目录线索的会话，保存私有清单。项目已消失时，可完全退出 Codex，用[恢复助手](RECOVERY.md#中文步骤)直接载入故障前的记录重建项目。已有目标项目时也可在桌面端手动移入会话。重启应用检查侧栏，再退出并生成一份新快照。
6. A 载入刚才保存的清单，B 载入新快照并选择重建后的项目。如果本来就有核实过的 ID 名单，可直接在 A 展开「已有独立的会话 ID 清单？」，输入原目录与会话 ID。只有两边的项目目录及顺序一致、归属对应且能确认 ID 已移出无项目清单，才会显示两边一致。请在应用里确认重要对话能打开。

本次测试使用真实 Codex 本地服务和模拟会话。Windows 桌面端的项目记录由测试构造。实际事故的 39 个 ID 未公开，工具无法凭目录证明全部原归属，网页本身只做核对。
