# Restore reviewed Codex project memberships

[中文步骤](#中文步骤) · [Read-only checker](PROJECT-CHECK.md) · [Download the complete ZIP](https://github.com/flashonion/ThreadDelta/archive/refs/heads/main.zip)

**Experimental, unofficial, local only.** The assistant edits two SQLite databases while Codex is fully closed. It can create a fresh local project for surviving folders and reattach existing chats. Missing transcripts and cloud links remain outside its scope. Keep a separate, complete backup of your profile.

## Try it without your data

**Windows x64** · [Download the standalone EXE](https://github.com/flashonion/ThreadDelta/releases/download/v0.6.0-beta.1/ThreadDelta-Windows-x64.exe). Open it and choose **Try a 39-chat rehearsal**. No installer or separate Python is needed. The beta executable is unsigned. For an integrity check, compare `Get-FileHash .\ThreadDelta-Windows-x64.exe -Algorithm SHA256` with [SHA256SUMS.txt](https://github.com/flashonion/ThreadDelta/releases/download/v0.6.0-beta.1/SHA256SUMS.txt).

**From source** · Extract the source ZIP. With Python 3.11+ and Tk, run `python3 -B recovery_gui.py` or use `Recover-Windows.cmd`. To build the Windows EXE, see the [build and test guide](windows/README.md).

The rehearsal creates two temporary databases, makes and checks backups, builds a new local project, restores 39 associations, checks both stores and two untouched controls, then undoes the changes. It takes no profile paths and never starts Codex. The temporary files are removed when the rehearsal finishes. This tests the assistant on your computer. It cannot test your Codex version or its sync behavior.

## Recover a missing project

1. **Back up the profile and fully quit Codex.** Close Desktop, CLI sessions, IDE integrations and background clients. Check the detected Codex folder. Discovery checks file metadata under `CODEX_HOME` or `~/.codex`. If the field is empty, use **Browse**. Both databases must be together.
2. **Choose a recovery path.** Use **Rebuild missing project** when the old registration is gone and the original directories still exist. If you already have an unlinked local project for those directories, use **Find from backup**. To see local titles during review, enable **Read titles for review** first.
3. **Load an earlier record.** Open a pre-loss `.codex-global-state.json`, JSON backup or ThreadDelta project snapshot. Choose the project and check the folders. Nothing is preselected. **Select all previous** includes eligible historical rows hidden by a search. Check folder hints individually. The display distinguishes missing historical IDs, blocked records and chats already assigned.
4. **Review and confirm.** Click **Review selection**. Check every path, the proposed project and IDs. For a rebuild, check the box and choose **Create local project and restore N**. For an existing project, use **Restore N memberships**. The assistant revalidates the preview, saves both database backups and verifies the changes after reopening both files.
5. **Check persistence.** Restart Codex and open important chats in the sidebar. Fully quit again. Choose **Recheck and undo → Recheck after restart**. **Find latest batch** can locate the record after closing the assistant. Undo removes just the batch’s memberships and keeps the new project, including any chats added later.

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

To finish an interrupted operation after checking its phase, run `python3 recovery.py resume HOME BATCH --expected-phase prepared --closed`. For an interrupted undo, use `--expected-phase undoing`.

```sh
python3 -B -m unittest discover -s tests -p 'test_recovery*.py' -v
python3 -B recovery_gui.py --self-test
python3 -B tests/recovery_lab.py
python3 -B tests/recovery_gui_lab.py
python3 -B tests/rebuild_lab.py
```

The self-test requires a graphical session. It creates and cleans up a temporary profile. The Linux labs need libseccomp, Node 22+ and a compatible Codex CLI. The second lab exercises the GUI callbacks and workers with simulated widgets. With CLI 0.172.0-alpha.2, the offline local server indexed 41 synthetic transcripts. A historical snapshot supplied 21 assignments and the test reviewed 18 folder hints. All 39 approved memberships survived server restart. Reapplying made no changes. Undo survived a second restart. Two controls, unrelated settings and all 41 transcripts stayed unchanged. Unit tests also cover abrupt process exit, simulated split commits, edited backups and overlapping batches.

The rebuild lab starts with no destination in either database. Another synthetic case uses 20 surviving historical members, 19 reviewed hints and one historical ID with no surviving thread. The restarted app-server returned the new project and all 39 selected memberships. The test read all 41 threads individually, undid the changes and checked again after a second restart. It also checked that the assistant would refuse duplicate creation.

These labs simulate the Windows Desktop records. The [original report](https://github.com/openai/codex/issues/53954#issuecomment-7993526472) shared no private IDs. The test cannot establish the exact overlap in that case or predict how the Windows client will reconcile after sign-in.

## 中文步骤

**实验性功能，会直接修改本地两份数据库。** 可为原目录新建本地项目，重新关联现有会话。请先独立备份整个 Codex 数据目录。无法找回缺失的聊天文件或云端链接。

1. Windows x64 可直接[下载独立 EXE](https://github.com/flashonion/ThreadDelta/releases/download/v0.6.0-beta.1/ThreadDelta-Windows-x64.exe)，无需安装 Python。测试版尚未签名，可用 [SHA-256 校验值](https://github.com/flashonion/ThreadDelta/releases/download/v0.6.0-beta.1/SHA256SUMS.txt) 核对文件。点右上角「试恢复 39 条（模拟）」会在临时数据库中演练备份、恢复、复核和撤销。使用源码时需 Python 3.11+ 和 Tk，运行 `python3 -B recovery_gui.py` 或在 Windows 双击 `Recover-Windows.cmd`。
2. 完全退出 Codex、命令行、编辑器插件和后台进程。确认助手识别的目录。识别失败时可手动选择，两份数据库需在同一目录。
3. 项目消失且原目录还在时，点「重建消失的项目」。已有对应的本地项目时，点「从旧记录找回」。载入故障前的 `.codex-global-state.json`、JSON 备份或 ThreadDelta 项目快照。需要查看标题时请在载入前勾选「在核对时读取标题」。
4. 「勾选全部旧归属」包含搜索后隐藏的历史记录，目录线索需逐条确认。重建至少要选中一条有旧归属且工作目录匹配的会话。点「核对并预览」，检查项目和目录。勾选确认后点「新建本地项目并恢复 N 条」。新项目使用全新的 ID，不继承旧云端关联。粘贴 ID 或导入清单仅用于已有项目。
5. 两份完整数据库备份和操作记录保存在数据目录内的 `.threaddelta-recovery/<批次>/`。备份未加密，含私人信息，请勿分享。重启 Codex，从侧栏打开重要会话，完全退出后回到助手，点「重启后复核」。复核通过后可选择「撤销这批变更」。撤销会还原本批会话的归属，保留新项目和之后加入的会话。
6. 操作中断时，保持 Codex 关闭，在「重启后复核与撤销」中点击「查找最近批次」，或手动选择批次目录。助手优先显示中断的批次。先复核，再完成中断的恢复或撤销。若有冲突，请保留备份，用只读检查核实当前记录。

如版本不支持重建，可在桌面端按原顺序为原目录建好无云端关联的本地项目，退出后使用「从旧记录找回」。

实测使用真实的 Linux Codex 本地服务、模拟的 Windows 桌面端记录和 41 条模拟会话。重启后 39 条归属一致，另 2 条保持原状，撤销后再次重启也通过。实际 Windows 客户端的同步结果仍需在应用内确认。
