# Check and restore Codex project memberships

[中文步骤](#中文步骤) · [Read-only checker](PROJECT-CHECK.md) · [Download the complete ZIP](https://github.com/flashonion/ThreadDelta/archive/refs/heads/main.zip)

**Unofficial, local only.** [Compare project health](#project-health), [browse current chats](#browse-project-chats) or [check a manual recovery](#check-a-manual-recovery) in read-only mode. An experimental restore edits two SQLite databases while Codex is fully closed. It can create a fresh local project for surviving folders and reattach existing chats. Missing transcripts and cloud links remain outside its scope. Keep a separate, complete backup of your profile.

## Try it without your data

**Windows x64** · [Download the standalone EXE](https://github.com/flashonion/ThreadDelta/releases/download/v0.13.0-beta.2/ThreadDelta-Windows-x64.exe). Open it and choose **Try a 39-chat rehearsal**. No installer or separate Python is needed. The beta executable is unsigned. For an integrity check, compare `Get-FileHash .\ThreadDelta-Windows-x64.exe -Algorithm SHA256` with [SHA256SUMS.txt](https://github.com/flashonion/ThreadDelta/releases/download/v0.13.0-beta.2/SHA256SUMS.txt).

**From source** · Extract the source ZIP. With Python 3.11+ and Tk, run `python3 -B recovery_gui.py` or use `Recover-Windows.cmd`. To build the Windows EXE, see the [build and test guide](windows/README.md).

The rehearsal creates two temporary databases, makes and checks backups, builds a new local project, restores 39 associations, checks both stores and two untouched controls, then undoes the changes. It takes no profile paths and never starts Codex. The temporary files are removed when the rehearsal finishes. This tests the assistant on your computer. It cannot test your Codex version or its sync behavior.

## Project health

Use the Windows assistant or the Python helper below. The [offline HTML checker](PROJECT-CHECK.md#recheck-all-projects) also accepts separate backup folders and can recheck all earlier memberships without a command line. Health checks leave both local databases unchanged.

1. **Before an update or move**, fully quit Codex, including CLI and editor sessions. Confirm your profile in the assistant. Open **Project health (read-only)** and choose **Save baseline**. Pick a new JSON filename in a local folder outside the profile.
2. **After the change**, open Codex, let it finish starting up and quit it fully. Select the corresponding profile. Open **Project health (read-only)** → **Compare earlier snapshot** and select the saved file. You can also use an earlier ThreadDelta project snapshot or legacy `.codex-global-state.json` backup from the same profile.
3. **Select a finding** to see what to check. Filter by category, project, chat ID or folder. **Copy all counts only** includes all categories even when filtered. It omits names, paths, titles and IDs.

**No earlier snapshot?** Check for disagreement between Desktop and the local server, unpaired projects and pending changes. A chat that is archived or unassigned may be perfectly normal. You need earlier records to establish a previous membership. For a folder containing database copies, use **Export from copy** in the main window.

| Finding | What to check |
| --- | --- |
| Same name, different folders | Check the full paths before opening or removing a project. This is one reminder per shared name in the active local Desktop catalog. It needs no baseline and adds no flagged chats. |
| Project missing from sidebar order / Duplicate project in sidebar order | Both local project registries may agree while the saved `project-order` list has a missing or duplicate Desktop ID. Open Codex to check the sidebar and open important chats. This is a project-level hint, not a reason to rerun recovery. |
| Retired cloud provisioning record found | A recognized retired record still references the ID of a paired, active, unlinked local project. Keep your backup and verify the project and chats after restarting Codex. Multiple records for that ID count as one finding. |
| Unregistered project with retained ID mapping / retirement record | The current-host Desktop mapping and server creation key still contain the same pair of IDs, absent from both catalogs. A direct retired record can reference that local ID too. Preserve the earlier profile and database journals. This is an identity clue, including after intentional removal; it cannot identify old chat membership, establish the cause or authorize rebuilding with the old IDs. |
| Now unassigned | An earlier assignment and a current unassigned marker exist. Confirm the intended project before considering a restore. A shared folder alone never establishes membership. |
| Project changed | The chat points to a different project ID. Check for a deliberate move or a rebuild, even if the name is unchanged. |
| Project no longer listed / Missing chat record | Check the selected profile and backups. The transcript may still be on disk. If no chat IDs overlap, check that the files belong together first. |
| Inconclusive history / Change pending | Check for a more complete snapshot or wait for migration to finish before comparing again. |

A project-level finding can cover many chats. A chat can have several findings. **Chats flagged** counts unique IDs. The baseline contains private project names, identifiers and paths. It excludes chat titles and messages. Keep the file private and back up transcripts separately.

The sidebar order check covers paired, active, unlinked local projects in the recognized string-list `project-order` setting. It skips absent settings, ignores unrelated entries such as cloud references, and reports unsupported formats separately.

For those same projects, the health check looks for small JSON files directly inside `project-chatgpt-provisioning` containing the exact local project ID, a cloud project ID and the retired state. It reads at most 4096 entries and 64 KiB per ordinary JSON or extensionless file. Unreadable or oversized inputs are reported separately. No record contents, cloud IDs, account IDs or filenames appear in the report. A missing directory or no recognized matches provides no proof that stale records are absent. Neither check can determine visibility in a signed-in Desktop client, the original trigger or whether retirement will recur. Keep provisioning records intact.

With Python 3.11+ from the extracted source directory, run the first command for a current check, the second before the change and the third afterwards. Adjust the profile path as needed. On Windows PowerShell, use `py` in place of `python3`.

```sh
python3 -B recovery_health.py "$HOME/.codex"
python3 -B recovery_health.py "$HOME/.codex" --save "$HOME/threaddelta-before.json"
python3 -B recovery_health.py "$HOME/.codex" --compare "$HOME/threaddelta-before.json"
```

Checks print aggregate JSON. Add `--details` to see private identifiers and paths locally. In a comparison, `expected` counts earlier member IDs, `overlap` counts IDs also represented now and `unchanged` counts confirmed matches.

## Browse project chats

Use this when the project count and visible chats disagree, or you have no list of the original IDs. It reads the local Desktop settings and app-server databases without writing a batch. It does not open chat files or contact a cloud service.

1. Fully quit Codex, including background clients and editor integrations. Open the assistant and confirm the profile. To search by title, enable **Read titles for review** before opening the browser. Titles are off by default.
2. Click **Browse chats (read-only)**. Compare the Desktop and server project counts. Pick a project by name **and folder**. If names repeat, check the full root list. A project is paired only through a unique local ID mapping and matching ordered roots.
3. Select **Archived**, **Desktop only**, **Server only**, **Pending** or **Discrepancies**. Search by chat ID or working directory. Click a row to see its details. **Copy group counts only** covers the whole selected group, including other pages and filtered rows. It leaves out IDs, names, titles and paths.
4. For IDs with an explicit projectless marker and no project link, check **Unassigned**. Check **Project record missing or ambiguous** for unmatched records. A conflict may appear in two projects. Count each ID once across the profile.

| Finding | Interpretation |
| --- | --- |
| Both stores | The two local assignments point to the same paired project. If the chat is invisible, check the sidebar and archive before attempting recovery. |
| Desktop only or Server only | Only one store links the ID to a project. An incomplete migration can coexist with this discrepancy. The flag alone cannot explain it. |
| Conflicting records | The stores disagree about the project, a mapping is ambiguous or explicit evidence is missing. |
| Missing chat record | A referenced ID has no current server thread row. Its transcript may still exist. |
| Pending or unsupported | Check outstanding changes or non-local, child and internal records separately. |

These are local records. The browser cannot predict the removal dialog's count, confirm sidebar sections or pins, check cloud-only conversations or establish which machine will execute a thread. **Active** means the archive flag is off. The saved working directory can differ from the project's root.

### Terminal option

From the extracted [source ZIP](https://github.com/flashonion/ThreadDelta/archive/refs/tags/v0.13.0-beta.2.zip), use Python 3.11+ with the standard library. This command needs no Tk or GUI. Replace the path if your closed profile is elsewhere.

```sh
python3 -B recovery_members.py "$HOME/.codex"
```

The default JSON contains aggregate counts only. The optional `--details` includes private IDs, names and paths. Add `--titles` only with `--details` to read titles. Keep detailed output private. A nonempty WAL or journal stops the check. Never discard those files. A profile copied to a different path may no longer match its host-specific ID mapping.

### Reproduced cases

The [browser tests](tests/test_recovery_members.py) use disposable data based on public reports.

- [#69444](https://github.com/openai/codex/issues/69444) puts three chats in separate sections. The browser finds all three including one archived chat. After a simulated move the counts become two and one.
- [#69568](https://github.com/openai/codex/issues/69568) has a Desktop assignment with a null server project. The test separates one-sided assignments, pending state and missing thread rows.
- [#70009](https://github.com/openai/codex/issues/70009) has zero Desktop project entries and 15 server projects. The browser finds five server-only memberships and seven pending IDs. It does not read a third client catalog or force migration.
- [#70030](https://github.com/openai/codex/issues/70030) inspired a [partial recovery test](tests/test_recovery_partial.py) with 61 prior IDs. Only 50 have current rows. The other 11 remain flagged, five controls stay assigned and undo returns the profile to its original state. This models the later local changes only.

## Check a manual recovery

If you have an independent list of the original chat IDs, you can check the replacement project directly. To work on a disposable copy, including on macOS, follow [the browser steps](PROJECT-CHECK.md#recheck-all-projects). This works without a ThreadDelta batch or an exported snapshot.

1. After restarting Codex, check the sidebar and open important chats. Fully quit Desktop, CLI and IDE clients. Confirm the Codex home in the assistant.
2. Choose **Check IDs (read-only)** and select the current project. Confirm the folders, especially if two projects share a name. The project needs a valid entry in both local databases and no cloud link. If the project itself is missing, use the [snapshot comparison](PROJECT-CHECK.md) to investigate.
3. Paste up to 10,000 distinct chat IDs, one per line, then click **Check IDs**. Use the original list from before the loss. A list copied from the current project could omit the same chats.
4. Review the exceptions. Search by ID or clear **Exceptions only** to see every entry. **Copy counts only** copies aggregate results without chat IDs, project names or paths.

| Result | What to check |
| --- | --- |
| Membership verified | Both local records agree on the selected project. Confirm you can open the chat in Codex. |
| Unassigned | Both records show no assignment and Desktop marks the chat as unassigned. |
| Chat record missing | No matching row in the local server database. Check the profile and original files. |
| Assigned elsewhere | Both records point to another eligible project. Check which one should own this chat. |
| Conflicting records | The records disagree or the other destination could not be confirmed. |
| Cannot verify transcript file | A recorded file failed the metadata checks or multiple rows claim its path. |
| Unsupported chat or pending update | Review pending changes, remote or child chats separately. |

**Why 39 chats can still mean a mismatch.** In one test the replacement project held 39 chats. Only 38 of the 39 expected IDs matched. The last expected chat was unassigned and one other ID was linked to the project. The outside count includes any additional ID linked in either store, counted once. Those may be legitimate newer chats.

The check reads membership records and, where available, file metadata. It does not open messages, change assignments or create a batch. It describes the local state at that moment. A later sync can change it.

## Recover a missing project

1. **Back up the profile and fully quit Codex.** Close Desktop, CLI sessions, IDE integrations and background clients. Check the detected Codex folder. Discovery checks file metadata under `CODEX_HOME` or `~/.codex`. If the field is empty, use **Browse**. Both databases must be together. Click **Check compatibility** for a read-only inspection before selecting a historical file.
2. **Choose a recovery path.** Use **Rebuild missing project** when the old registration is gone and the original directories still exist. If you already have an unlinked local project for those directories, use **Find from backup**. To see local titles during review, enable **Read titles for review** first.
3. **Load an earlier record.** Open a pre-loss `.codex-global-state.json`, JSON backup or ThreadDelta project snapshot. Choose the project and check the folders. Nothing is preselected. When a search is active, **Select visible previous** adds only matching historical rows. Previously checked items stay selected. Review the hidden count or clear the selection before continuing. Check folder hints individually. The display distinguishes missing historical IDs, blocked records and chats already assigned.
4. **Review and confirm.** Click **Review selection**. Check every path, the proposed project and IDs. For a rebuild, check the box and choose **Create local project and restore N**. For an existing project, use **Restore N memberships**. The assistant revalidates the preview, saves both database backups and verifies the changes after reopening both files.
5. **Check persistence.** Restart Codex and open important chats in the sidebar. Fully quit again. Choose **Recheck and undo → Recheck after restart**. **Find latest batch** can locate the record after closing the assistant. Undo removes just the batch’s memberships and keeps the new project, including any chats added later.

### What the compatibility check means

The check reads both closed databases without creating a batch. It checks their structure, counts unassigned markers, filters candidates and counts compatible existing destinations. The summary contains no names, IDs or paths. A candidate is a chat available for review. In the 41-chat test, two candidates are unrelated. Only 39 belong in the batch.

If the server lists transcript paths, the assistant checks for nonempty local JSONL files with matching filenames in the profile’s sessions or archived_sessions folders. The check reads file metadata only. Missing or mismatched files, links and unsupported formats are excluded. With older schemas that omit file paths, verify the files separately. A real restore rechecks the selected batch before writing.

A nonempty database journal stops the compatibility check. Fully exit Codex, keep the journals with the databases and retry with a consistent profile. Never remove journal files to force a pass.

### When a project qualifies for rebuilding

The earlier record must contain the project name, original folders and at least one historical member you select whose working directory matches those folders. The assistant checks that the directories still exist and have the same filesystem identities at review and confirmation. Use local directories without symlinks or junctions. A matching folder alone cannot establish membership.

The supported Desktop profile must retain its project catalog and host mapping settings, even if empty. The server must have the [supported project tables](https://github.com/openai/codex/blob/f8cc658d4616a071489aa0d2d67a04b57cb20412/codex-rs/state/migrations/0049_projects.sql). The assistant checks both catalogs and previous creation keys to avoid rebuilding an existing project. If a project still exists in just one store, inspect that mismatch before proceeding.

If the standalone rebuild is unavailable, you can create a fresh unlinked local project in Codex Desktop for the same folders in order, wait for registration, fully quit and select **Find from backup**. **Paste verified IDs** and **Import list** require an existing project. An imported [HTML checklist](PROJECT-CHECK.md#find-former-members) cannot request project creation.

### If a check stops

| Situation | What to do |
| --- | --- |
| No eligible project | Check for a registered, unlinked local project with the original folders and the expected local profile mapping. |
| Already assigned elsewhere or inconsistent records | Review the affected list against a fresh snapshot. Resolve any ambiguity in Desktop. A conflict stops the batch. |
| Interrupted | Keep Codex closed. Choose **Recheck and undo → Find latest batch**. This prioritizes interrupted operations. You can also select a batch folder yourself. Recheck, then select **Finish interrupted batch** or **Finish interrupted undo**. |
| Two records claim one transcript | Compare the original records against your independent backup. The assistant excludes that chat during review and stops an imported or previously previewed batch containing it. Other chats with their own files can still be reviewed. |
| All IDs match but undo or resume is unavailable | The count describes current project membership. Recheck also validates the original batch backups and looks for conflicting edits. Keep the original batch together. Recheck after locating the original copies. Preserve later assignments and investigate any conflict separately. |
| Want to undo | Recheck first, confirm the batch and choose **Undo this batch**. Undo only changes the memberships this batch added. Later conflicting edits or a newer overlapping batch block undo. |
| Desktop changes the result after restart | Keep the backups and inspect a new snapshot. Do not keep forcing the old association. |

## What is written

The supported profile has a Desktop settings database `.codex-global-state.sqlite` with SQLite user version 1 and a compatible app-server `state_5.sqlite`. An existing destination requires a unique local mapping and matching ordered roots. Every selected thread must exist. Pending migrations or deletion, mixed known account identities, child threads, remote assignments and cloud-backed destinations can block the operation. Legacy JSON is usable as evidence only. Sample checklists cannot be applied.

Each new assignment needs an explicit Desktop projectless marker and a null server project. The assistant sets `threads.project_id`, updates `thread-project-assignments` and removes those IDs from `projectless-thread-ids`. Working folders, archive flags and chat files stay unchanged. It cannot prove that a checklist from another source belongs to you. Use only your own reviewed list.

**Rebuild only.** The assistant generates a fresh Desktop ID and server ID. It inserts a project with empty server metadata, ordered roots and a fresh creation key. It appends a new Desktop catalog entry, ID mapping and project order entry. Missing local host markers are filled for the reviewed chats. No previous cloud link, trust setting or retired ID is copied. Undo also removes host markers added by the batch. It keeps the new project registration.

Before writing, the assistant takes SQLite writer reservations and uses the SQLite backup API to include committed WAL data. **Full unencrypted database backups and a receipt** stay under `<Codex home>/.threaddelta-recovery/<batch>/`. They may contain private data. Allow space for both databases and keep the folders together in a private location. Do not attach them to issues. The receipt records the intended changes and backup checksums. Checksums detect accidental changes. Keep your own independent backup.

Two WAL databases can commit separately in a crash. The assistant records the pending phase before editing. It can complete a split operation only if each store matches a recognized before or after state for the entire affected set. If verification or conflict checks fail, preserve the batch and inspect the records. The assistant never replaces a whole profile on undo.

## Command line and reproduction

Use the GUI for normal recovery. The CLI can target existing registrations only. The commands accept an explicit profile, checklist and batch folder. Replace the words in capitals with your own values. The preview returns the Desktop ID and the current token. Only pass `--closed` when every Codex client has quit.

```sh
python3 recovery_demo.py
python3 recovery.py preview HOME CHECKLIST
python3 recovery.py apply HOME CHECKLIST --target DESKTOP_ID --token TOKEN --closed
python3 recovery.py verify HOME BATCH
python3 recovery.py undo HOME BATCH --closed
```

The read-only `verify` result can include a `blocked` field. A value of `backup` means one of the original backups could not be validated. A value of `assignment` means a Desktop assignment has been edited. A value of `memberships` indicates that the batch no longer has a recognized state. Undo and resume repeat the checks before changes.

To finish an interrupted operation after checking its phase, run `python3 recovery.py resume HOME BATCH --expected-phase prepared --closed`. For an interrupted undo, use `--expected-phase undoing`.

```sh
python3 -B -m unittest discover -s tests -p 'test_*.py' -v
python3 -B recovery_gui.py --self-test
python3 -B tests/recovery_lab.py
python3 -B tests/recovery_gui_lab.py
python3 -B tests/rebuild_lab.py
python3 -B tests/multiproject_lab.py
python3 -B tests/retained_identity_lab.py
```

The self-test requires a graphical session. It creates and cleans up a temporary profile. The Linux labs need libseccomp, Node 22+ and a compatible Codex CLI. The second lab exercises the GUI callbacks and workers with simulated widgets. With CLI 0.172.0-alpha.2, the offline local server indexed 41 synthetic transcripts. A historical snapshot supplied 21 assignments and the test reviewed 18 folder hints. All 39 approved memberships survived server restart. Reapplying made no changes. Undo survived a second restart. Two controls, unrelated settings and all 41 transcripts stayed unchanged. Unit tests also cover abrupt process exit, simulated split commits, edited backups and overlapping batches.

The rebuild lab starts with no destination in either database. Another synthetic case uses 20 surviving historical members, 19 reviewed hints and one historical ID with no surviving thread. The restarted app-server returned the new project and all 39 selected memberships. The test read all 41 threads individually, undid the changes and checked again after a second restart. It also checked that the assistant would refuse duplicate creation.

The Windows workflow also runs the official Codex 0.180.0 app-server with a temporary profile. The test restores to an existing project, removes that test destination, then uses the Chinese GUI to review and rebuild. It reopens the assistant to find the batch, recheck it and undo it. After each server restart, the test reads all 41 synthetic chat bodies and verifies their IDs and project assignments.

A separate [unit test](tests/test_recovery_audit.py) models the distribution reported in [Codex #67678](https://github.com/openai/codex/issues/67678). With three empty replacement projects, the check identifies 120, 33 and 23 unassigned IDs. The other 20 projects retain 118 verified memberships. All IDs are synthetic.

The [multi-project lab](tests/multiproject_lab.py) creates 23 projects with the real local server and removes three in a disposable profile. It rebuilds them with new IDs in separate batches using an earlier inventory. After restarting the server, the test checks all 294 message bodies and memberships. It then undoes only the middle batch, restarts again and checks that 33 are unassigned, the other 143 restored chats remain attached and the 118 unaffected memberships are unchanged. This assumes the threads and files survived and the earlier list is complete.

A second run models the local counts in [Codex #70776](https://github.com/openai/codex/issues/70776). We distributed 99 controls evenly across 33 projects and rebuilt three projects with 62, 16 and 43 chats. The test adds a same-name folder pair in the same disposable profile. It reads all pages of the server project list, checks 220 chats after restart and confirms both paths appear in a single reminder. After undoing only the group of 16, a fresh baseline comparison confirms 204 unchanged memberships. Cross-device sync and the original cloud operation are outside this test.

The retained-identity lab models the reported loss of 11 local memberships with a surviving Desktop ID mapping, server creation key and retirement records. It uses the real offline CLI to create and remove a test project. In CLI 0.172.0-alpha.2 the creation key survived the removal; the lab can seed the reported retained-key shape explicitly if a different CLI removes it. It checks the identity clue with no baseline, compares an independent earlier list, reviews and rebuilds to a fresh local ID, and rechecks the 11 selected chats and two controls after restart and undo. The lab does not simulate cloud synchronization or resurrect the old identity.

These labs simulate the Windows Desktop records. The [original report](https://github.com/openai/codex/issues/53954#issuecomment-7993526472) shared no private IDs. The test cannot establish the exact overlap in that case or predict how the Windows client will reconcile after sign-in.

## 中文步骤

### 项目健康检查

macOS 用户或手上只有数据库副本时，可用[离线网页一次核对多个项目](PROJECT-CHECK.md#中文步骤)，无需运行命令。

1. **升级或迁移前**，完全退出 Codex、命令行和编辑器插件。在 Windows 助手确认数据目录，点「项目健康检查（只读）…」→「保存当前快照…」。选择 Codex 数据目录以外的本地文件夹，使用新的 JSON 文件名。
2. **升级或迁移后**，打开 Codex，等它启动完成再完全退出。确认对应的数据目录，点「项目健康检查（只读）…」→「对比早期快照…」。选择之前保存的文件，也支持同一份资料的旧版 `.codex-global-state.json` 备份或 ThreadDelta 项目快照。
3. 按提示类型筛选，或搜索项目、会话 ID 和路径。点选一行查看建议。「仅复制全部统计」包含筛选前的全部统计，省略项目名、ID、标题和路径。同一条会话可有多条提示，「涉及会话」按 ID 去重。

没有快照也可以检查两端归属冲突、未配对项目和待处理的变更。单凭归档、当前未归属或工作目录相同，无法判断会话曾在哪个项目。手里只有数据库副本时，可用主窗口的「从副本导出快照…」。

- 「同名项目目录不同」会列出完整路径。即使没有早期快照，也能核对当前桌面端同名的本地项目。每个同名组提醒一次，不计入涉及会话数。
- 「侧栏排序缺少项目」或「侧栏排序重复项目」只核对已配对、有效且未绑定云项目的本地项目 ID 在已保存 `project-order` 列表中的出现次数。字段不存在时跳过，无法识别格式时单独提示。请在 Codex 中确认实际侧栏及聊天能否打开。此提示不计入涉及会话数，也无法判断云端退休记录是否会再次生效。
- 「发现旧云端退休记录」只读核对 `project-chatgpt-provisioning` 下直接存放的 JSON 或无后缀文件。识别明确的退休状态以及与当前已配对、有效、未绑定云项目完全一致的本地项目 ID。同一 ID 的多个记录合并成一条项目级提示，报告不含云端 ID、账号 ID 或文件名。部分输入无法读取时单独提醒；没有发现也无法证明没有旧记录。请保留原件及备份，重启 Codex 后再核实。
- 「项目未注册，原 ID 映射仍在」表示当两份本地目录均未列出这对 ID 时，当前主机的桌面端映射与本地服务创建键仍完全一致。如果退休记录也引用该本地 ID，将显示「项目未注册，另有退休记录」。正常删除也可能留下这类痕迹。提示不计入涉及会话数，不证明原归属或删除原因，也不能凭此沿用原 ID 重建项目。请保留原数据库和日志，结合独立旧记录核对。
- 「已失去归属」表示早期有归属记录，当前有明确的未归属标记。先确认是否需要恢复。
- 「归属已变更」可能来自主动移动或重建项目。项目同名时也要核实目录。
- 「缺少会话记录」时，正文文件可能还在。如果没有任何重合的 ID，先检查是否选错数据目录或快照。
- 「原归属待核实」或「待处理」时，可以换用更完整的早期记录，或等迁移结束再核对。

检查不会修改两份数据库。新快照包含项目名、标识符和路径，不含标题或聊天正文。请在本机保管快照，另行备份聊天文件。Python 3.11+ 用户可运行[上面的三条命令](#project-health)，依次检查当前状态、保存快照、对比早期快照。默认输出统计，加 `--details` 可查看私人明细。

### 只读浏览项目会话

完全退出 Codex、命令行和编辑器插件。打开 Windows 助手，确认数据目录，点「只读浏览项目会话…」。无需快照、会话 ID 列表或恢复记录。标题默认关闭，需要时先勾选「在核对时读取标题」。

1. 查看桌面端和本地服务各自记录的项目数。按名称和文件夹选择项目。仅在本机 ID 映射唯一、根目录及顺序一致时合并两端记录。
2. 筛选已归档、仅桌面端、仅本地服务、待处理或需核实的记录。可搜索 ID、工作目录或已启用的标题。选择一行查看详情。「仅复制整组统计」覆盖该组全部记录，不含名称、路径、标题和 ID。
3. 「未归属」显示有明确未归属标记且未关联到项目的记录。记录缺失时聊天文件可能仍在。两端指向不同项目时，同一条会话可能在两组中显示。请先核实迁移状态和归档情况。

此功能只读取两份本地数据库。侧栏分区、置顶、云端会话和删除提示中的计数仍需在应用内核实。没有测过登录后的 Mac 桌面端同步。

使用源码时，在解压后的项目根目录用 Python 3.11+ 运行 `python3 -B recovery_members.py "$HOME/.codex"`。默认只显示统计数字。加 `--details` 会显示私人 ID、项目名和路径，同时加 `--titles` 才会读取标题。保留所有数据库日志文件。

### 只读核对项目归属

手动找回会话后，可以直接用原始 ID 清单核对。无需 ThreadDelta 操作记录或快照。

1. 重启 Codex，从侧栏打开重要会话。完全退出桌面端、命令行和编辑器插件。在助手里确认 Codex 数据目录，点「只读核对 ID…」。
2. 选择当前的本地项目，核对文件夹。同名项目尤其要确认目录。两份本地数据库必须都能识别该项目，并且项目没有云端关联。项目尚未重建时，可先[对比快照](PROJECT-CHECK.md#中文步骤)。
3. 粘贴原始清单，每行一个会话 ID，最多一万条，不能重复。请使用故障前或独立保存的清单，从当前项目现抄的名单可能漏掉同一条会话。
4. 点「只读核对」。有异常时默认仅显示未通过项，可搜索 ID。点「仅复制统计数字」可获得不含 ID、项目名和路径的汇总。

例如，项目里仍有 39 条，核对结果却显示 38 条一致、1 条未归属、清单外另有 1 条。清单外数量按两份数据库中关联到该项目的 ID 去重计算，可能包含后来新建的正常会话。缺失记录、归属冲突、属于其他项目、聊天文件无法核实和暂不支持核对会分别显示。核对只读取本地归属和可用的文件元数据，不打开聊天正文，不写入数据库。后续同步仍可能影响结果。

### 恢复项目归属

**实验性恢复会直接修改本地两份数据库。** 可为原目录新建本地项目，重新关联现有会话。请先独立备份整个 Codex 数据目录。无法找回缺失的聊天文件或云端链接。

1. Windows x64 可直接[下载独立 EXE](https://github.com/flashonion/ThreadDelta/releases/download/v0.13.0-beta.2/ThreadDelta-Windows-x64.exe)，无需安装 Python。测试版尚未签名，可用 [SHA-256 校验值](https://github.com/flashonion/ThreadDelta/releases/download/v0.13.0-beta.2/SHA256SUMS.txt) 核对文件。点右上角「试恢复 39 条（模拟）」会在临时数据库中演练备份、恢复、复核和撤销。使用源码时需 Python 3.11+ 和 Tk，运行 `python3 -B recovery_gui.py` 或在 Windows 双击 `Recover-Windows.cmd`。
2. 完全退出 Codex、命令行、编辑器插件和后台进程。确认助手识别的目录。识别失败时可手动选择，两份数据库需在同一目录。点「检查本机兼容性」，只读查看数据库、可核对会话和目标项目数量。初筛数量包含无关会话，请以核对后的预览为准。若提示未合并的日志，请保留数据库和日志，完全退出 Codex 后重试。
3. 项目消失且原目录还在时，点「重建消失的项目」。已有对应的本地项目时，点「从旧记录找回」。载入故障前的 `.codex-global-state.json`、JSON 备份或 ThreadDelta 项目快照。需要查看标题时请在载入前勾选「在核对时读取标题」。
4. 搜索时「勾选可见旧归属」只添加匹配项。之前已勾选的项目仍会保留，请查看隐藏条数，目录线索需逐条确认。重建至少要选中一条有旧归属且工作目录匹配的会话。点「核对并预览」，检查项目和目录。勾选确认后点「新建本地项目并恢复 N 条」。新项目使用全新的 ID，不继承旧云端关联。粘贴 ID 或导入清单仅用于已有项目。
5. 两份完整数据库备份和操作记录保存在数据目录内的 `.threaddelta-recovery/<批次>/`。备份未加密，含私人信息，请勿分享。重启 Codex，从侧栏打开重要会话，完全退出后回到助手，点「重启后复核」。复核时会单独检查原批次的两份备份和后续编辑。即使显示 39/39，备份缺失、已更改或归属记录被编辑时也会说明原因，停用相应按钮。复核通过后可选择「撤销这批变更」。撤销会还原本批会话的归属，保留新项目和之后加入的会话。
6. 多条记录指向同一份会话文件时，助手会从候选项中排除相关会话。导入的清单或已预览的批次含有这类冲突时会停止操作。请保留原件，用独立备份核对。
7. 操作中断时，保持 Codex 关闭，在「重启后复核与撤销」中点击「查找最近批次」，或手动选择批次目录。助手优先显示中断的批次。先复核，再完成中断的恢复或撤销。若有冲突，请保留备份，用只读检查核实当前记录。

如版本不支持重建，可在桌面端按原顺序为原目录建好无云端关联的本地项目，退出后使用「从旧记录找回」。

数据库中有聊天文件路径时，助手会检查文件存在、非空并核对所在目录和文件名，不读取聊天正文。没有路径时请自行确认原件。

实测使用 Windows 0.180.0 和 Linux 0.172.0-alpha.2 的 Codex 本地服务、模拟的桌面端记录和 41 条模拟会话。重启后 39 条归属一致，另 2 条保持原状，撤销后再次重启也通过。实际 Windows 客户端的同步结果仍需在应用内确认。

[Codex #70776](https://github.com/openai/codex/issues/70776) 描述了两台电脑上的同名目录和归属丢失。测试把两个同名文件夹放在同一份模拟资料中，重建三个项目，分别恢复 62、16、43 条会话。重启后核对 36 个项目和 220 条会话，其余 99 条保持原归属。没有复现跨设备同步。

多项目实验按 [Codex #67678](https://github.com/openai/codex/issues/67678) 的数量构造了 23 个项目，假设 294 条会话和原始清单完整。移除 3 个项目后，分批重建并恢复 120、33、23 条归属。单独撤销中间 33 条后，另外 143 条恢复结果和 118 条原有归属均保留。每次重启本地服务后都逐条读取模拟正文。
