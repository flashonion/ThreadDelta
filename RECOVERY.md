# Restore reviewed Codex project memberships

[中文步骤](#中文步骤) · [Read-only checker](PROJECT-CHECK.md) · [Download the complete ZIP](https://github.com/flashonion/ThreadDelta/archive/refs/heads/main.zip)

**Experimental, unofficial, local only.** The assistant edits two SQLite databases while Codex is fully closed. It reconnects existing conversations to a local project you choose. Missing conversation files, cloud links and deleted project registrations are outside its scope. Keep a separate, complete backup of your profile.

## Try it without your data

**Windows x64** · [Download the standalone EXE](https://github.com/flashonion/ThreadDelta/releases/download/v0.5.0-beta.1/ThreadDelta-Windows-x64.exe). Open it and choose **Try a 39-chat rehearsal**. No installer or separate Python is needed. The beta executable is unsigned. For an integrity check, compare `Get-FileHash .\ThreadDelta-Windows-x64.exe -Algorithm SHA256` with [SHA256SUMS.txt](https://github.com/flashonion/ThreadDelta/releases/download/v0.5.0-beta.1/SHA256SUMS.txt).

**From source** · Extract the source ZIP. With Python 3.11+ and Tk, run `python3 -B recovery_gui.py` or use `Recover-Windows.cmd`. To build the Windows EXE, see the [build and test guide](windows/README.md).

The rehearsal creates two temporary databases, makes and checks backups, restores 39 associations, checks both stores and two untouched controls, then undoes the changes. It takes no profile paths and never starts Codex. The temporary files are removed when the rehearsal finishes. This tests the assistant on your computer. It cannot test your Codex version or its sync behavior.

## Restore a reviewed list

1. **Set up the destination.** In Codex Desktop, create a fresh local project for the original folders in the original order if needed. Use a project without a ChatGPT link. Once registered, fully quit Desktop, CLI sessions, IDE integrations and background clients. Keep them closed throughout recovery.
2. **Confirm the detected home.** ThreadDelta looks for the two database files in `CODEX_HOME` or the default `~/.codex` using file metadata. It never scans the drive. If discovery fails, use **Browse**. Both databases must be together. A split `CODEX_SQLITE_HOME` is unsupported.
3. **Select chats.** Choose **Find from backup** and open a pre-incident `.codex-global-state.json`, JSON backup or ThreadDelta project snapshot. Select the original and destination pair. No chats are preselected. Choose **Select all previous** for all eligible historical records, including rows hidden by search. Review folder hints individually. To see local titles, enable **Read titles for review** before loading. Click **Review selection** and check the destination, paths and IDs. The selection stays in memory until you apply. For a verified inventory, use **Paste verified IDs**. Previously saved [HTML checklists](PROJECT-CHECK.md#find-former-members) still work with **Import list**.
4. **Restore.** Check the confirmation box and click **Restore N memberships** once. The assistant revalidates the preview, backs up both databases, updates only pending IDs and reopens both databases to verify the result. Already correct IDs stay as they were. Keep the displayed batch folder.
5. **Check persistence.** Restart Codex and open several important conversations from the project. Fully quit again. Choose **Recheck and undo → Recheck after restart** for the same batch. The count covers these IDs in the two databases. Only the app can show whether your conversations open and stay visible.

### If a check stops

| Situation | What to do |
| --- | --- |
| No eligible project | Check for a registered, unlinked local project with the original folders and the expected local profile mapping. |
| Already assigned elsewhere or inconsistent records | Review the affected list against a fresh snapshot. Resolve any ambiguity in Desktop. A conflict stops the batch. |
| Interrupted | Keep Codex closed. Choose **Recheck and undo → Find latest batch**. This prioritizes interrupted operations. You can also select a batch folder yourself. Recheck, then select **Finish interrupted batch** or **Finish interrupted undo**. |
| Want to undo | Recheck first, confirm the batch and choose **Undo this batch**. Undo only changes the memberships this batch added. Later conflicting edits or a newer overlapping batch block undo. |
| Desktop changes the result after restart | Keep the backups and inspect a new snapshot. Do not keep forcing the old association. |

## What is written

The supported profile has a Desktop settings database `.codex-global-state.sqlite` with SQLite user version 1 and a compatible app-server `state_5.sqlite`. The assistant requires a unique local mapping to the selected project, a matching ordered root list and existing thread rows. Pending migrations or deletion, mixed known account identities, child threads, remote assignments and cloud-backed destinations can block the operation. Legacy JSON is usable as evidence only. Sample checklists cannot be applied.

Each new assignment needs an explicit Desktop projectless marker and a null server project. The assistant sets `threads.project_id`, updates `thread-project-assignments` and removes those IDs from `projectless-thread-ids`. It leaves project registrations, working folders, archive flags and chat files alone. It cannot prove that a checklist from another source belongs to you. Use only your own reviewed list.

Before writing, the assistant takes SQLite writer reservations and uses the SQLite backup API to include committed WAL data. **Full unencrypted database backups and a receipt** stay under `<Codex home>/.threaddelta-recovery/<batch>/`. They may contain private data. Allow space for both databases and keep the folders together in a private location. Do not attach them to issues. The receipt records the intended changes and backup checksums. Checksums detect accidental changes. Keep your own independent backup.

Two WAL databases can commit separately in a crash. The assistant records the pending phase before editing. It can complete a split operation only if each store matches a recognized before or after state for the entire affected set. If verification or conflict checks fail, preserve the batch and inspect the records. The assistant never replaces a whole profile on undo.

## Command line and reproduction

Use the GUI for normal recovery. The equivalent commands accept an explicit profile, checklist and batch folder. Replace the words in capitals with your own values. The preview returns the Desktop ID and the current token. Only pass `--closed` when every Codex client has quit.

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
```

The self-test requires a graphical session. It creates and cleans up a temporary profile. The Linux labs need libseccomp, Node 22+ and a compatible Codex CLI. The second lab exercises the GUI callbacks and workers with simulated widgets. With CLI 0.172.0-alpha.2, the offline local server indexed 41 synthetic transcripts. A historical snapshot supplied 21 assignments and the test reviewed 18 folder hints. All 39 approved memberships survived server restart. Reapplying made no changes. Undo survived a second restart. Two controls, unrelated settings and all 41 transcripts stayed unchanged. Unit tests also cover abrupt process exit, simulated split commits, edited backups and overlapping batches.

These labs simulate the Windows Desktop records. The [original report](https://github.com/openai/codex/issues/53954#issuecomment-7993526472) shared no private IDs. The test cannot establish the exact overlap in that case or predict how the Windows client will reconcile after sign-in.

## 中文步骤

**实验性功能，会直接修改本地两份数据库。** 只恢复现有会话与项目的关联。请先独立备份整个 Codex 数据目录。聊天文件已经缺失、云端关联失效或本地项目尚未建好时，需要分别处理。

1. Windows x64 可直接[下载独立 EXE](https://github.com/flashonion/ThreadDelta/releases/download/v0.5.0-beta.1/ThreadDelta-Windows-x64.exe)，无需安装 Python。测试版尚未签名，可用 [SHA-256 校验值](https://github.com/flashonion/ThreadDelta/releases/download/v0.5.0-beta.1/SHA256SUMS.txt) 核对文件。点右上角「试恢复 39 条（模拟）」会在临时数据库中演练备份、恢复、复核和撤销。使用源码时需 Python 3.11+ 和 Tk，运行 `python3 -B recovery_gui.py` 或在 Windows 双击 `Recover-Windows.cmd`。
2. 在桌面端为原目录按原顺序建好无云端关联的本地项目。等注册完成后，完全退出 Codex、命令行、编辑器插件和后台进程。确认助手识别的目录。识别失败时可手动选择。两份数据库需在同一目录。
3. 点「从旧记录找回」，载入故障前的 `.codex-global-state.json`、JSON 备份或 ThreadDelta 项目快照。按需在载入前勾选「在核对时读取标题」。选择原项目和目标，核对历史记录。「勾选全部旧归属」包含搜索后隐藏的历史记录，目录线索需逐条确认。已有独立名单时可直接「粘贴已核实的 ID」或「导入清单」。
4. 点「核对并预览」，检查项目、路径和每条会话。勾选确认后点「恢复 N 条归属」。若发现归属冲突或不支持的数据库版本，助手会停止。已有正确归属的会话保持原样。
5. 两份完整数据库备份和操作记录保存在数据目录内的 `.threaddelta-recovery/<批次>/`。备份未加密，含私人信息，请勿分享。重启 Codex，从侧栏打开重要会话，完全退出后回到助手，点「重启后复核」。复核通过后可选择「撤销这批变更」。
6. 操作中断时，保持 Codex 关闭，在「重启后复核与撤销」中点击「查找最近批次」，或手动选择批次目录。助手优先显示中断的批次。先复核，再完成中断的恢复或撤销。若有冲突，请保留备份，用只读检查核实当前记录。

实测使用真实的 Linux Codex 本地服务、模拟的 Windows 桌面端记录和 41 条模拟会话。重启后 39 条归属一致，另 2 条保持原状，撤销后再次重启也通过。实际 Windows 客户端的同步结果仍需在应用内确认。
