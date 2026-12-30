# Check a missing Codex project

[中文步骤](#中文步骤) · [Reproduce the test](#reproduce-the-test) · [Share feedback without private data](https://github.com/flashonion/ThreadDelta/issues/1)

A chat can survive a move and still disappear from its project. ThreadDelta checks **which IDs you can account for**, helps you review the remainder and checks the new membership after a restart. It works on offline copies. You can move reviewed chats in Desktop or use the optional [offline recovery assistant](RECOVERY.md).

**Checking several projects at once?** Use [Recheck all projects](#recheck-all-projects) with two folders of database copies. The [desktop assistant](RECOVERY.md#project-health) can also save a private baseline from a closed profile.

**No original list?** [Browse one copy in your browser](#browse-current-chats) or [check the closed profile in the desktop assistant](RECOVERY.md#browse-project-chats).

**Have the original IDs and a replacement project?** The desktop assistant can [check a manual recovery](RECOVERY.md#check-a-manual-recovery) directly in read-only mode, without a snapshot or batch.

## Try it in under a minute

Open **ThreadDelta.html** in desktop Chrome or Edge. Under **Project membership**, choose **Check 121 restored chats**. The synthetic example follows the numbers from [Codex #70776](https://github.com/openai/codex/issues/70776). It includes 121 reassigned chats and 99 unchanged ones across 36 projects. Tick **Swap two chats** to see the two wrong assignments. Expand a flagged row to see the other folder.

For an earlier point in recovery, choose **Try the 39-chat example**. Change the scenario to see the result after a restart, when only the server changed, or when the right number of chats includes one wrong ID.

The [Windows incident report](https://github.com/openai/codex/issues/53954#issuecomment-7993526472) described 21 earlier assignments, 41 unassigned markers, 39 reassigned conversations and an extra historical ID without a surviving thread record. The overlap was private. The example assumes 20 surviving prior assignments, one historical-only entry, 19 folder hints and two unrelated markers. The integration test also covers 21 earlier assignments plus 18 hints. Both are synthetic.

## Browse current chats

Try **Project membership → Find a hidden chat · demo** first. Move the archived draft to the other Atlas. Open **Chat counts by project** and click **1 archived**. The draft's working folder still points to the first Atlas. Expand **Check the records** to see the two project IDs that establish where it is now.

1. Fully quit Codex, including editor and CLI sessions. Keep a full independent backup of the profile. Put copies of `.codex-global-state.sqlite` and `state_5.sqlite` at the top of a separate working folder. Include matching `-wal`, `-shm` and `-journal` files. A nonempty WAL or rollback journal stops the read. Get a consistent backup from a closed profile and keep all sidecars. The browser cannot detect omitted files.
2. Open **ThreadDelta.html** in recent desktop Chrome or Edge and choose **Project membership**. Leave A empty. In **B**, use **Choose current folder** or load a private snapshot. The folder limit is 256 MiB for the databases combined. For a larger pair use the [snapshot helper](#make-a-private-snapshot).
3. Open **Chat counts by project** and select the folder. **Both agree** requires a matching project in both stores. **Needs review** includes missing or one-sided data. **Unassigned** requires an explicit Desktop marker and a server row with no project. **Archived** can overlap any category. A dash means archive information is unavailable. New snapshots preserve a missing archive column, and the counts report uses `null` for an unknown total. Older snapshot tools may have recorded missing archive flags as false. A conflicting ID can appear under two projects and counts once overall.
4. Choose **Find folder clues** if offered. This separate list shows chats with no recorded project ID whose working folder is at or below a project root. It marks overlapping folders. The list never changes membership counts or creates a restore checklist. An old backup or an independently verified list is needed to establish former membership.
5. To compare against a future copy in the same tab, click **Use this copy as A**. Load a fresh B after the change. For later use, save the private snapshot before closing the page. **Browse B only** lets you return to the current list while keeping the comparison.

**Only have state_5.sqlite?** Use the separate option in B with a folder containing that copy and its sidecars. This view lists server records only and cannot be promoted to A. Missing project IDs stay unresolved. With multiple local mappings, ThreadDelta keeps the two catalogs separate because it cannot identify the active mapping.

**Title search** is optional for a current pair. Click **Open folder with titles** in B. This reads available titles locally and skips empty, malformed or oversized values. **Clear titles**, reset, switching sources or using this copy as A removes the title search. Browser snapshots omit titles. Counts omit paths, IDs and titles, and always cover the entire current copy. The page cannot confirm live sidebar visibility or signed-in sync.

## Check indexed transcript files

If Codex still lists a chat but cannot open it, check file availability separately from project membership. [Codex #71763](https://github.com/openai/codex/issues/71763) reported 228 remaining server rows and 227 missing indexed rollout files. [#71802](https://github.com/openai/codex/issues/71802) reported 15 archived WSL2 rows in one project, with files confirmed for six. These are independent upstream reports, not ThreadDelta trial results.

This optional source-only Python 3.10+ checker reads `state_5.sqlite` and checks **file metadata at the paths recorded in the index**. No Desktop database or pre-incident inventory is required.

1. Fully quit Codex, including CLI and editor sessions. Keep an untouched complete backup of the profile and its database sidecars, including any `thread_history_1.sqlite`. Make a separate working copy with the original directory structure. Do not run against the original profile. A nonempty WAL or rollback journal prevents a check; use a consistent copy, never delete the sidecar.
2. From the extracted ThreadDelta source directory, run the command appropriate for the computer that created the index. Replace both example paths with your own. Use the original absolute profile path explicitly to translate recorded paths into the **working copy**. For WSL2, run inside the Linux environment on its own profile copy.

   Windows (PowerShell):
   ```powershell
   py rollout_coverage.py "D:\Backups\working-copy" --original-home "$env:USERPROFILE\.codex"
   ```

   macOS / Linux:
   ```bash
   python3 rollout_coverage.py "$HOME/Backups/working-copy" --original-home "$HOME/.codex"
   ```

   If you know the exact server project ID, append `--project-id "your-project-id"` locally. Otherwise the report covers all rows. A zero-row project filter does not establish project existence.

3. Read `indexedRows`, `counts` and `byArchive`:

   | Count | Meaning |
   | --- | --- |
   | `presentAtIndexedPath` | Nonempty ordinary JSONL or compressed JSONL file at the recorded location in the selected copy. Its contents were not checked. |
   | `absentAtIndexedPath` | Recorded location absent in the selected copy. The file may exist under a different path, in another backup, or in an omitted folder. |
   | `unverifiedPath` | No supported path under the original sessions folders; no file access attempted. |
   | `unusableAtIndexedPath` | Empty, linked, shared-by-filesystem, inaccessible or otherwise nonordinary location. |
   | `sharedIndexedPath` | More than one index row claims the same path; no availability conclusion. |

Counts for active, archived and unknown archive flags are separate. The report omits path, ID, title and conversation text. It does not inspect paginated SQLite history, recover missing rollouts, prove a chat is resumable, or verify the live sidebar. Keep the original backup and compare complete earlier/current session folders with the offline HTML. A passing structural SQLite check alone does not establish transcript coverage.

The synthetic automated tests reproduce the reported 228-row/227-absent and 15-archived/6-present/9-unverified distributions; they do not reproduce the original incidents. The Linux app-server lab additionally constructs complete and sparse copies of an actual isolated index. Run `python3 -B -m unittest discover -s tests -p test_rollout_coverage.py -v`; the optional Linux CLI lab is `python3 -B tests/rollout_coverage_lab.py`.

## Recheck all projects

1. Fully quit Codex, including editor and CLI clients. Keep a complete, independent backup untouched. Use two separate working folders from the same account and computer, one for each point in time. Use a fresh copy after restarting and quitting Codex to check persistence.
2. Each folder needs `.codex-global-state.sqlite` and `state_5.sqlite` at the top level, with any corresponding `-wal`, `-shm` and `-journal` files. Copy them together. Select only the working folder. A browser may call this an upload. The HTML reads the two databases on your computer in a temporary worker. It never saves database changes.
3. In **Project membership**, choose the earlier folder in A and the current folder in B. Click **Recheck all projects**. Filter to projects needing review, search for an ID or folder and expand the row. An earlier ThreadDelta snapshot or legacy Desktop JSON can also go in A.
4. Only have an earlier list of chat IDs? In A, open **Already have a list of chat IDs?** Enter the original absolute folders in order and the IDs for one project, one per line. Click **Recheck these IDs**. Choose the current folder in B and select the restored project by full path. Repeat with the next list. You can keep the same B folder loaded.

**Matching records.** Check the selected folder or file names in A and B. If the project and thread records used for review match, the page pauses until you confirm both sources. It compares the records, so even a renamed snapshot can trigger this check. The two backups may genuinely agree. Confirm that B is a fresh capture after restart. The page cannot determine backup dates from the records.

**Missing from the sidebar.** Select **Archived only** to see which earlier chat IDs the current thread table marks as archived. Expand a project to see those IDs. Membership totals stay the same. An archived chat can still belong to the right project. An older snapshot may lack archive markers. The page never changes them.

**Reading the result.** The all-project check uses earlier explicit memberships. It matches project folders only when the complete set is unique on both sides and the order agrees. Each original chat ID must appear under that destination in both current stores. A changed project ID is fine after a rebuild. Missing folders, conflicting assignments, cloud-linked destinations or ambiguous mappings can prevent verification. A flagged chat may still open normally. The report covers earlier member IDs and lists additional IDs as counts per matched group. Newer chats may account for those extras. It cannot establish cloud state or whether later sync will preserve the result.

**Keeping your data private.** The databases enter browser memory. The default reader extracts membership metadata and omits chat titles and messages. Local title search is a separate option when opening B alone. **Save private snapshot** creates a separate JSON containing IDs, names and paths. **Download counts without IDs** saves the membership totals. **Copy counts** copies the same JSON. If clipboard access is unavailable, the page selects the text for you. Press ⌘C or Ctrl+C. The totals omit names, paths, IDs and individual archive flags. Reset or close the page to clear the comparison. No undo step is needed for this check. Keep your original full backup for recovery.

**If reading stops.** Recent desktop Chrome or Edge can load a pair up to 256 MiB combined. Keep all sidecars. A nonempty WAL or rollback journal stops the check. Use a consistent standalone backup made with Codex closed. Omitted sidecars cannot be detected. If you have an older layout, a larger pair or a browser without the required support, try [the Python helper](#make-a-private-snapshot). The JSON import limit is 64 MiB.

## Find former members

1. **Use stable backups.** Work with copies from the same account and machine. Keep the original backup intact. Quit Codex completely before taking fresh copies. Look in your configured Codex data folder, often `~/.codex` or `%USERPROFILE%\.codex`. A custom SQLite directory may contain the server database.
2. **In A**, load an older `.codex-global-state.json` or its JSON backup from before the project disappeared. Select the original project. For an earlier SQLite backup, select its folder or use the helper below. A backup taken after the incident may already lack the project.
3. **In B**, choose a current folder or load its private JSON snapshot. Include both desktop and server records. A pre-recovery snapshot is useful for detecting detached chats.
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

Load the **saved checklist in A** and a **fresh folder or snapshot in B**. Explicitly select the replacement in B. If you already have a reviewed list from another source, open **Already have a list of chat IDs?** in A. Enter the original absolute root paths and the reviewed chat IDs, one per line. This option works without an earlier project registration.

**Both agree** requires the same thread ID in the desktop assignment and server table, an unambiguous local mapping between the two project IDs, matching folders in the same order and a recorded projectless list that excludes the reviewed ID. The new IDs may differ from the original. Missing data, another assignment, a cloud link on the replacement, mixed known owners, child threads or inconsistent mappings can prevent a pass. The result covers the reviewed IDs only. It does not confirm the app’s sidebar, validate transcript bodies, establish account continuity or guarantee future persistence.

The two records can diverge. A [reported Windows case](https://github.com/openai/codex/issues/54482) describes the desktop app undoing a server-side move. A server-only success cannot establish that Desktop kept the change. The HTML checker never edits databases. The separate experimental recovery assistant requires a closed profile and backs up both databases before changing memberships. No earlier records and no independent inventory means no reliable way to reconstruct the exact membership from paths alone.

## Reproduce the test

Run these commands from the source directory.

```sh
npm ci --prefix web --ignore-scripts
python3 build.py
export NODE_PATH="$PWD/web/node_modules"
node --test tests/engine.test.js tests/inventory.test.js tests/projects.test.js tests/project-batch.test.js tests/current.test.js tests/copy.test.js tests/sqlite-read.test.js
python3 -B tests/copy_browser.py
python3 -B tests/recheck_browser.py
python3 -B tests/current_browser.py
python3 -B tests/server_browser.py
python3 -B tests/titles_browser.py
python3 -B tests/current_flow.py
python3 -B tests/test_project_snapshot.py
python3 -B tests/projects_browser.py
python3 -B tests/project_pipeline.py
```

The browser tests need Python Playwright and Chromium. [The current-copy case](tests/current_browser.py) models an archived chat moving between same-name projects, inspired by [#69444](https://github.com/openai/codex/issues/69444). [The server-only case](tests/server_browser.py) models [#61294](https://github.com/openai/codex/issues/61294) with 53 projects and 1,059 null project IDs. All 1,059 remain unresolved. It adds 79 synthetic archive flags to test pagination separately.

The last test uses synthetic data and needs Linux, libseccomp, Node 22+ and an installed Codex CLI with experimental project support. It starts the **real local app-server** offline inside a temporary home and generates 41 synthetic JSONL transcripts. It creates and deletes only a disposable test project. The service indexes the files, creates the database and handles the assignment changes through its experimental protocol. The test uses simulated Desktop metadata because the Windows client is outside this environment.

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

### 只查当前会话

先点「项目归属 → 试查侧栏里找不到的会话」，模拟把初稿移到另一个 Atlas。展开「按项目查看会话数」，点「已归档 1」。在「查看归属依据」里能看到，项目变了，工作目录还在原处。

1. 完全退出 Codex、命令行和编辑器插件，保留独立完整备份。另建一个工作文件夹，顶层放 `.codex-global-state.sqlite`、`state_5.sqlite` 的副本及同名的 `-wal`、`-shm`、`-journal`。发现非空 WAL 或回滚日志时，请保留所有文件并改用一致的备份。网页无法发现漏拷的日志。
2. 在电脑上用新版 Chrome 或 Edge 打开 **ThreadDelta.html**，进入「项目归属」。A 留空，在 B 点「选择当前副本文件夹」，或载入已有快照。两份数据库合计不超过 256 MiB。只记得标题时，可单独点「带标题打开副本」。标题仅在本页显示，点「清除标题」、切换来源或转为 A 后清除。网页导出的私人快照省略标题，仍含路径和 ID。
3. 展开「按项目查看会话数」，核对完整路径。可点项目看全部 ID，也可直接点已归档的数量。「两端一致」需要两端归属和项目映射相符。「无项目」要求桌面端明确标记且服务端没有分配。其余归入「待核实」。归档会话仍可能属于项目。「—」表示缺少归档字段，统计中的归档数为 `null`。旧版快照可能已把缺失标记记作未归档。同一 ID 在两个项目下出现时，全局只计一次。
4. 如果出现「按工作目录找线索」，可另查在该目录或子目录下工作过、两端都没有明确项目 ID 的会话。多项目匹配会单独标注。线索不改变项目会话数，也不会生成恢复清单。确认原归属仍需历史记录或独立核实的 ID。
5. 要核对之后的变化，点「把这份记录用作 A」，再给 B 选择新副本。该操作只在当前页面生效，关页前可另存私人快照。对比时可以点「只看当前会话」，再返回先前的结果。

**只有 state_5.sqlite 时**，展开 B 下方同名入口，选包含该副本和日志的文件夹。此模式只查看服务端记录，不能转为 A。项目 ID 为空时保留为待确认。遇到多套本地项目映射且无法确定当前配置时，两端分开展示。网页不能确认登录后的云同步或侧栏实际显示情况。

### 检查数据库索引中的会话文件

如果会话记录仍在数据库中，但打开时提示文件不存在，可从项目源代码运行只读的 `rollout_coverage.py`（Python 3.10+）。先完全退出 Codex，保留一份包含会话目录、数据库、历史库及对应 sidecar 的完整备份；再准备一个目录结构不变的工作副本。脚本只读取副本内的索引与文件元数据，无需桌面端数据库。Windows、macOS 和 Linux 的命令见[上面的操作步骤](#check-indexed-transcript-files)。WSL2 请在 Linux 环境内检查其自身的配置副本。

统计分别显示索引总数、已归档、未归档和归档状态未知的记录，以及登记位置内文件存在、登记位置缺失、无法核实路径、不可用文件和重复路径。结果只包含数量，不含 ID、路径、标题或正文。登记位置缺失不证明文件已永久删除，存在也不代表会话可正常续接。若有未合并的 WAL 或回滚日志，需要换用一致副本，保留日志。此功能不读取历史库正文，也不尝试重建缺失会话。

### 用网页复核所有项目

1. 用电脑上的 Chrome 或 Edge 打开 **ThreadDelta.html**。点「项目归属」→「试试复核 121 条会话」。示例包含 36 个项目，重建的 3 个项目分别恢复 62、16 和 43 条，另外 99 条归属未变。勾选互换两条归属，结果会从 220/220 变成 218/220。展开异常项能看到会话实际所在的目录。
2. 检查自己的文件前，完全退出 Codex、命令行和编辑器插件。保留一份独立、完整、可还原的备份。用同一台电脑、同一账号的早期备份和重启后新备份，分别准备两个工作副本文件夹。每个文件夹顶层都放入 `.codex-global-state.sqlite` 和 `state_5.sqlite`，以及所有对应的 `-wal`、`-shm`、`-journal` 文件。
3. 在 A 选择早期副本文件夹，在 B 选择当前副本文件夹，点「复核全部项目」。只核对早期已有归属记录的会话。原目录需能唯一匹配且顺序一致，两端记录还要指向预期项目。新增会话可能显示为额外关联。无法核实的会话仍可能在本地，请在 Codex 中打开确认。
4. 如果你只有以前导出的 ID 清单，可在 A 展开「已有独立的会话 ID 清单？」，逐行填入一个项目的原始绝对路径和 ID，点「使用这份清单复核」。B 选择当前副本文件夹，按完整路径选择对应项目。下一组可以继续使用同一份 B。
5. 网页只在浏览器内存里读取副本，关闭页面即可结束。每组数据库合计上限 256 MiB。遇到未合并日志请换用一致的备份，保留全部日志。漏拷的日志无法检测。「保存私人快照」会另存含路径、名称和 ID 的 JSON，省略标题和聊天正文。对外反馈可点「复制统计」或「下载统计（无 ID）」。若浏览器不允许自动复制，页面会选中统计文字，按 ⌘C 或 Ctrl+C 即可。

**A、B 记录相同怎么办？** 核对输入区显示的文件夹名或文件名，确认 B 来自恢复或重启后的新备份。即使改过文件名，项目与会话记录一致时也会提示。两次备份可能确实没有变化。核对来源后勾选确认即可继续。网页无法据此判断实际备份时间。

**归属正确，侧栏却少了会话？** 勾选「只看当前已归档」并展开项目，查看 B 中明确标为已归档的会话 ID。筛选时，项目右侧数字仍显示整组的归属核对结果。旧版数据可能没有归档标记。网页不会改变归档状态。

### 查找故障前的归属

也可在助手的[项目健康检查](RECOVERY.md#项目健康检查)里保存升级前的快照。

没有原始清单时，可先[只读浏览项目会话](RECOVERY.md#只读浏览项目会话)，核对项目中尚存的记录。

手上有原始 ID 清单，替代项目也已建好时，可直接在桌面助手里[只读核对项目归属](RECOVERY.md#只读核对项目归属)，无需导出快照或准备恢复记录。

1. 解压后打开 **ThreadDelta.html**，点「项目归属」→「查看 39 条丢失案例」。可切换项目消失、重启成功、仅服务端更新、总数相同但错配一条四种情况。
2. 核对实际数据时，先完全退出 Codex，保留原始备份。A 载入故障前的 `.codex-global-state.json` 或 JSON 备份。只有数据库备份时，可直接选择早期副本文件夹，也可用下面的脚本生成旧快照。
3. 从同一账号、同一台电脑、同一时间点的完整备份中，将 `state_5.sqlite` 和 `.codex-global-state.sqlite` 的副本放在解压目录下的 `after` 文件夹。旧版可用 `.codex-global-state.json`。请保留对应的数据库日志文件。若脚本提示日志未合并，请改用一致的独立备份，不能直接删日志。
4. 如果选择用脚本生成快照，Windows 下从解压目录运行 `py project_snapshot.py after -o thread-delta-after.json`，其他系统把 `py` 换成 `python3`。需要按标题找会话时可以加 `--titles`。B 载入生成的 JSON。快照含路径、项目名和会话 ID，请保存在本地。
5. 批量勾选只作用于本页旧归属。切换筛选或翻页会保留已选项。逐条核实仅有目录线索的会话，保存私有清单。项目已消失时，可完全退出 Codex，用[恢复助手](RECOVERY.md#中文步骤)直接载入故障前的记录重建项目。已有目标项目时也可在桌面端手动移入会话。重启应用检查侧栏，再退出并生成一份新快照。
6. A 载入刚才保存的清单，B 载入新快照并选择重建后的项目。如果本来就有核实过的 ID 名单，可直接在 A 展开「已有独立的会话 ID 清单？」，输入原目录与会话 ID。只有两边的项目目录及顺序一致、归属对应且能确认 ID 已移出无项目清单，才会显示两边一致。请在应用里确认重要对话能打开。

本次测试使用真实 Codex 本地服务和模拟会话。Windows 桌面端的项目记录由测试构造。实际事故的 39 个 ID 未公开，工具无法凭目录证明全部原归属，网页本身只做核对。
