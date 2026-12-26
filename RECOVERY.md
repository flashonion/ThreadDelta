# Restore reviewed Codex project memberships

[中文步骤](#中文步骤) · [Read-only checker](PROJECT-CHECK.md) · [Download the complete ZIP](https://github.com/flashonion/ThreadDelta/archive/refs/heads/main.zip)

**Experimental, unofficial, local only.** The assistant edits two SQLite databases while Codex is fully closed. It reconnects existing conversations to a local project you choose. Missing conversation files, cloud links and deleted project registrations are outside its scope. Keep a separate, complete backup of your profile.

## Try it without your data

Extract the whole ZIP. With **Python 3.11+ and Tk** installed, double-click **Recover-Windows.cmd** on Windows. Elsewhere run `python3 -B recovery_gui.py`. No third-party Python packages are required.

Click **Try a 39-chat rehearsal**. It creates two temporary databases, makes and checks backups, restores 39 associations, checks both stores and two untouched controls, then undoes the changes. It takes no profile paths and never starts Codex. The temporary files are removed when the rehearsal finishes. This tests the assistant on your computer. It cannot test your Codex version or its sync behavior.

## Restore a reviewed list

1. **Prepare your checklist.** In **ThreadDelta.html → Project membership**, [check earlier and current records](PROJECT-CHECK.md#find-former-members). Use **Save read-only snapshot** in the assistant to turn stable database copies into JSON for the checker. Check folder hints individually before saving a private checklist. If you already have a verified inventory, use **Already have a list of chat IDs? → Save reviewed IDs** with the original absolute folders and the IDs. Keep the JSON private.
2. **Set up the destination in Codex Desktop.** If the project disappeared, create a fresh local project for the same folders in the same order. Let the app register it. Use a project without a ChatGPT link. Fully quit Desktop, CLI sessions, IDE integrations and background clients. Keep them closed throughout the operation.
3. **Preview.** In **Restore memberships**, select the original Codex data directory (often `%USERPROFILE%\.codex` or `~/.codex`) and your private checklist. Both databases must be in this directory. Check the project, paths, IDs and evidence in the preview. If more than one project qualifies, select the right one.
4. **Restore.** Check the confirmation box and click **Restore N memberships** once. The assistant revalidates the preview, backs up both databases, updates only pending IDs and reopens both databases to verify the result. Already correct IDs stay as they were. Keep the displayed batch folder.
5. **Check persistence.** Restart Codex and open several important conversations from the project. Fully quit again. Choose **Recheck and undo → Recheck after restart** for the same batch. The count covers these IDs in the two databases. Only the app can show whether your conversations open and stay visible.

### If a check stops

| Situation | What to do |
| --- | --- |
| No eligible project | Check for a registered, unlinked local project with the original folders and the expected local profile mapping. |
| Already assigned elsewhere or inconsistent records | Review the affected list against a fresh snapshot. Resolve any ambiguity in Desktop. A conflict stops the batch. |
| Interrupted | Keep Codex closed. Reload the same checklist to find the interrupted batch, or select its folder under **Recheck and undo**. Recheck, then select **Finish interrupted batch** or **Finish interrupted undo**. |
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
python3 -B tests/recovery_lab.py
python3 -B tests/recovery_gui_lab.py
```

The Linux labs need libseccomp, Node 22+ and a compatible Codex CLI. The second lab exercises the GUI callbacks and workers with simulated widgets. With CLI 0.172.0-alpha.2, the offline local server indexed 41 synthetic transcripts. A historical snapshot supplied 21 assignments and the test reviewed 18 folder hints. All 39 approved memberships survived server restart. Reapplying made no changes. Undo survived a second restart. Two controls, unrelated settings and all 41 transcripts stayed unchanged. Unit tests also cover abrupt process exit, simulated split commits, edited backups and overlapping batches.

These labs simulate the Windows Desktop records. The [original report](https://github.com/openai/codex/issues/53954#issuecomment-7993526472) shared no private IDs. The test cannot establish the exact overlap in that case or predict how the Windows client will reconcile after sign-in.

## 中文步骤

**实验性功能，会直接修改本地两份数据库。** 只恢复现有会话与项目的关联。请先独立备份整个 Codex 数据目录。聊天文件已经缺失、云端关联失效或本地项目尚未建好时，需要分别处理。

1. 解压完整压缩包。安装带 Tk 的 Python 3.11 或更高版本后，在 Windows 双击 **Recover-Windows.cmd**。其他系统可运行 `python3 -B recovery_gui.py`。点右上角 **试恢复 39 条（模拟）**，可在临时数据库里完整演练备份、恢复、复核和撤销。演练不会读取你的 Codex 目录。
2. 在 **ThreadDelta.html → 项目归属** [核对旧记录和当前快照](PROJECT-CHECK.md#中文步骤)。助手里的「导出只读快照」可以从稳定的离线副本生成 JSON。逐条核实只有目录线索的会话，保存私有清单。已有核实过的 ID 时，在 A 展开「已有独立的会话 ID 清单？」，填写原目录和 ID，点「保存为恢复清单」。
3. 在 Codex 桌面端确认本地目标项目存在。项目已消失时，用原目录按原顺序建一个新项目，保持它与云端项目无关联。等注册完成后，完全退出 Codex、命令行、编辑器插件及相关后台进程。
4. 在助手里选择同时包含 `.codex-global-state.sqlite` 和 `state_5.sqlite` 的实际数据目录，以及私有清单。核对项目、路径和所有会话，勾选确认后点 **恢复 N 条归属**。已有正确归属的会话会保留。遇到两边记录不一致、其他归属或无法识别的版本，助手会停止。
5. 两份完整数据库备份和操作记录保存在数据目录内的 `.threaddelta-recovery/<批次>/`。备份未加密，含私人信息，请勿分享。重启 Codex，从侧栏打开重要会话，完全退出后回到助手，点「重启后复核」。复核通过后可选择「撤销这批变更」。
6. 操作中断时，保持 Codex 关闭，重新选择同一清单，或在「重启后复核与撤销」中选择批次目录。先复核，再完成中断的恢复或撤销。若有冲突，请保留备份，用只读检查核实当前记录。

实测使用真实的 Linux Codex 本地服务、模拟的 Windows 桌面端记录和 41 条模拟会话。重启后 39 条归属一致，另 2 条保持原状，撤销后再次重启也通过。实际 Windows 客户端的同步结果仍需在应用内确认。
