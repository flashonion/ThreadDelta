<section id="projectView" hidden>
  <section class="intro">
    <div>
      <div class="tag">CODEX DESKTOP</div>
      <h1 data-zh="会话还在，项目不见了？" data-en="Chats still there, project gone?"></h1>
      <p data-zh="核对原归属，保存确认过的会话。可用随附的恢复助手批量关联，重启后再复核。" data-en="Find former members and save a reviewed checklist. Use the optional recovery assistant to reattach them in one batch, then recheck after restart."></p>
      <div class="flex ptools">
        <button id="pDemo" class="primary" data-zh="试试 39 条会话的案例" data-en="Try the 39-chat example"></button>
        <button id="pHow" class="link" data-zh="怎样准备快照？" data-en="How do I get snapshots?"></button>
      </div>
    </div>
    <svg class="figure" viewBox="0 0 160 110" fill="none" aria-hidden="true">
      <path d="M14 20h30l10 10h90v64H14z" fill="#e2efe9" stroke="#136f5b" stroke-width="2.5" stroke-linejoin="round"/>
      <path d="M14 44H145" stroke="#136f5b" stroke-width="2"/>
      <g stroke-width="2"><path d="M39 58h73m-73 24h73" stroke="#327764"/><path d="M39 70h73" stroke="#db9845" stroke-dasharray="4 3"/></g>
      <g fill="#086655"><circle cx="36" cy="58" r="4"/><circle cx="36" cy="82" r="4"/><circle cx="114" cy="58" r="4"/><circle cx="114" cy="82" r="4"/></g>
      <circle cx="36" cy="70" r="4" fill="#f1aa52"/><circle cx="125" cy="70" r="4" fill="white" stroke="#d18a35" stroke-width="2"/>
    </svg>
  </section>
  <details id="pGuide" class="pg">
    <summary data-zh="准备本地副本与核对清单" data-en="Prepare private snapshots and use the checklist"></summary>
    <ol>
      <li data-zh="找一份故障前的 .codex-global-state.json 或其 .bak，可直接载入 A。也可用下方脚本生成旧快照。没有旧项目登记时，工具无法可靠还原原归属。" data-en="Use an older .codex-global-state.json or its JSON backup in A, or generate an earlier snapshot below. A missing baseline limits what you can establish."></li>
      <li data-zh="完全退出 Codex。从同一账号、同一台电脑的稳定备份中，把 state_5.sqlite 和 .codex-global-state.sqlite（旧版用 .codex-global-state.json）放进同一个独立目录，如 after。保留数据库配套文件。若有未合并日志，请换用一致的完整快照。" data-en="Quit Codex. Use stable copies of state_5.sqlite and .codex-global-state.sqlite (or legacy .codex-global-state.json) together in a folder such as after, from the same account and machine. Keep all sidecars. If a journal is pending, use a consistent standalone backup."></li>
      <li data-zh="在项目解压目录用 Python 3 运行下方命令，B 载入生成的 after.json。Windows 可将 python3 换成 py。需要用标题在桌面端找对话时，可加 --titles。" data-en="In the extracted ZIP directory, run the command below with Python 3. Use py on Windows. Add --titles to identify chats in the desktop app. Load the resulting after.json in B."></li>
    </ol>
    <code class="cmd">python3 project_snapshot.py after -o after.json</code>
    <p data-zh="保存私有清单后，在桌面应用里为原目录建好本地项目。可手动移入会话，或完全退出 Codex，启动恢复助手批量关联。重启并退出应用后，重新生成一份快照。A 载入清单，B 载入新快照，再选择新项目。请在应用里打开重要对话并检查侧栏。" data-en="Save the private checklist and create a local project for the original folders. Move reviewed chats in the app or quit Codex completely and use the recovery assistant. Restart and quit, then capture a fresh snapshot. Load the checklist in A and the new snapshot in B. Select the replacement and check important chats in the sidebar."></p>
    <p data-zh="Windows 独立版支持直接载入旧记录重建已消失的本地项目，需保留原目录和可核实的历史会话。实验性恢复会备份并修改两份本地数据库，请先读 RECOVERY.md。示例清单不能用于恢复。" data-en="The Windows assistant can rebuild a missing project from an earlier record when folders and documented chats survive. Experimental recovery backs up and edits both databases. Read RECOVERY.md first. Sample checklists are excluded."></p>
  </details>
  <div class="cards">
    <section class="card"><div class="flex"><b class="step">A</b><h2 data-zh="故障前的记录" data-en="Earlier state"></h2></div>
      <p id="pInfoA"></p>
      <select hidden id="pOriginal" aria-label="Original project"></select>
      <div class="actions"><button id="pChooseA" class="choose" data-zh="载入旧记录或清单" data-en="Load baseline or checklist"></button></div>
      <input hidden type="file" id="pInputA">
      <details id="pManual" class="pg">
        <summary data-zh="已有独立的会话 ID 清单？" data-en="Already have a list of chat IDs?"></summary>
        <p data-zh="只填你已核实的 ID。可直接保存为恢复清单，也可复查现有项目。" data-en="Enter only IDs you have verified. Save them for recovery or recheck a project."></p>
        <label for="pRoots" data-zh="原项目绝对路径，每行一个" data-en="Original absolute folders, one per line"></label>
        <textarea rows="2" id="pRoots" autocomplete="off" spellcheck="false"></textarea>
        <label for="pIDs" data-zh="仅填会话 ID，每行一个" data-en="Only thread IDs, one per line"></label>
        <textarea rows="4" id="pIDs" autocomplete="off" spellcheck="false"></textarea>
        <div class="flex ptools">
          <button id="pSaveIDs" data-zh="保存为恢复清单" data-en="Save reviewed IDs"></button>
          <button id="pUseIDs" data-zh="使用这份清单复核" data-en="Recheck these IDs"></button>
        </div>
        <p role="alert" id="pBadIDs" hidden data-zh="请检查绝对路径及每行的 ID，去掉重复项、说明文字和标点。恢复清单每批最多 10,000 条。" data-en="Check the absolute paths and IDs. Remove duplicates, descriptions and punctuation. Save up to 10,000 IDs per recovery batch."></p>
      </details>
    </section>
    <section class="card"><div class="flex"><b class="step">B</b><h2 data-zh="当前快照" data-en="Current snapshot"></h2></div>
      <p id="pInfoB"></p>
      <select hidden id="pTarget" aria-label="Replacement project"></select>
      <div class="actions"><button id="pChooseB" class="choose" data-zh="载入当前快照" data-en="Load current snapshot"></button></div>
      <input hidden type="file" id="pInputB">
    </section>
  </div>
  <div class="bar strip">
    <div id="pHelp" class="brief" role="status"></div>
    <button class="link" id="pReset" data-zh="清空" data-en="Reset"></button>
  </div>
  <p id="pNextSteps" class="note" role="status" hidden data-zh="清单下载后，先在 Codex 中为原目录建好本地项目，完全退出 Codex。打开 ThreadDelta-Windows-x64.exe 或 recovery_gui.py，确认数据目录并导入清单，核对后点「恢复」。实验性功能会写入数据库，详见 RECOVERY.md。" data-en="After downloading, set up a local project for the original folders and fully quit Codex. Open ThreadDelta-Windows-x64.exe or recovery_gui.py, confirm the profile and import the checklist, review and select Restore. This experimental feature edits databases. See RECOVERY.md."></p>
  <div id="pCases" hidden>
    <label for="pScenario" class="tag" data-zh="模拟数据" data-en="SYNTHETIC DATA"></label>
    <select id="pScenario">
      <option value="lost" data-zh="项目消失后" data-en="After disappearance"></option>
      <option value="restored" data-zh="重新分配并重启后" data-en="Reassigned and restarted"></option>
      <option value="stale" data-zh="仅服务端更新" data-en="Server updated alone"></option>
      <option value="swapped" data-zh="总数相同，错配一条" data-en="Same count, one wrong ID"></option>
    </select>
    <p class="sub" data-zh="这里假设旧记录的 21 条中有 20 条仍在，另有 19 条只有目录线索。实际事故未公布这些 ID 的交集。重启示例使用预先核对的模拟清单。" data-en="This example assumes 20 of 21 earlier assignments survived and 19 more share the folder. The incident did not disclose that overlap. Restart examples use a predetermined synthetic checklist."></p>
  </div>
  <div id="pReport" class="card" hidden>
    <div class="bar"><h2 id="pHeading"></h2><button id="pCounts" data-zh="下载统计（无 ID）" data-en="Counts without IDs"></button></div>
    <div id="pContext" class="sub"></div>
    <div class="nums" id="pNumbers"></div>
    <p id="pNote" class="note"></p>
    <div id="pReview" class="bar">
      <label class="flex"><input type="checkbox" id="pPriors"><span data-zh="勾选本页旧归属" data-en="Select previous members on this page"></span></label>
      <span id="pOffPage" class="sub" role="status"></span>
      <button id="pClearSelected" data-zh="清空全部勾选" data-en="Clear all selections"></button>
      <button id="pSave" class="primary"></button>
    </div>
    <p id="pBlockedSave" role="alert" class="note" hidden data-zh="清单需要有效且不重复的原项目目录，每批最多 10,000 条。会话 ID 可用英文字母、数字、下划线和短横线，须以字母或数字开头且不超过 128 个字符。" data-en="Check for distinct, valid project folders and select up to 10,000 chats per batch. IDs must start with a letter or digit and use at most 128 letters, digits, underscores or hyphens."></p>
    <div class="flex pfilters">
      <select id="pFilter" aria-label="Membership status"></select>
      <input id="pSearch" type="search" aria-label="ID or title">
      <span class="sub" id="pShowing"></span>
    </div>
    <div id="pRows"></div>
    <div class="meta pages"><button id="pPrev">←</button><span id="pPage"></span><button id="pNext">→</button></div>
  </div>
  <footer data-zh="只读取你选择的副本。快照与清单含会话 ID 和本地路径，请自行保管。本网页只做核对。恢复助手需另外启动。" data-en="Reads selected copies only. Snapshots and checklists contain IDs and paths. Keep them private. This page is read-only. Recovery runs separately."></footer>
</section>
