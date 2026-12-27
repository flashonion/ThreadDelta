<section id="projectView" hidden>
  <section class="intro">
    <div>
      <div class="tag">CODEX DESKTOP</div>
      <h1 data-zh="会话还在原来的项目里吗？" data-en="Are your chats in the right projects?"></h1>
      <p data-zh="只查当前归属，直接选 B。核对升级或恢复前后的变化，再加 A。" data-en="Choose B to find chats now. Add A to compare projects before and after a change."></p>
      <div class="flex ptools">
        <button id="pCurrentDemo" class="primary" data-zh="试查侧栏里找不到的会话" data-en="Find a hidden chat · demo"></button>
        <button id="pBatchDemo" data-zh="试试复核 121 条会话" data-en="Check 121 restored chats"></button>
        <button id="pDemo" data-zh="查看 39 条丢失案例" data-en="Try the 39-chat example"></button>
        <button id="pHow" class="link" data-zh="如何准备副本？" data-en="Prepare copies"></button>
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
  <div class="copyTip">
    <strong data-zh="先备份，再选副本" data-en="Start with a backup"></strong>
    <span data-zh="完全退出 Codex，保留独立完整备份。另复制两份数据库及其日志到同一个文件夹，只选这份工作副本。" data-en="Fully quit Codex. Keep a complete backup untouched. Put copies of both databases and their sidecars together in a separate folder. Choose only that folder."></span>
    <div><code>.codex-global-state.sqlite</code> + <code>state_5.sqlite</code></div>
  </div>
  <details id="pGuide" class="pg">
    <summary data-zh="准备本地副本与核对清单" data-en="Prepare private snapshots and use the checklist"></summary>
    <ol>
      <li data-zh="每个时间点使用单独的文件夹，数据库放在顶层。保留同名的 -wal、-shm、-journal。浏览器只能检查你选中的文件，无法发现遗漏的日志。不要删除日志。" data-en="Use one separate folder for each point in time. Keep both databases at the top level with any matching -wal, -shm and -journal files. The browser cannot detect omitted sidecars. Never delete them."></li>
      <li data-zh="只查当前会话时，直接在 B 选择工作副本或载入快照。查看归档或两端不一致的记录，展开「查看归属依据」核对工作目录。默认不读取数据库中的标题。想按标题查找，可在 B 单独选择「带标题打开副本」。" data-en="To browse current chats, choose a working folder or snapshot in B. Filter by archive or membership status and expand Check the records to inspect the working folder. Database titles are omitted by default. Choose Open folder with titles in B for a local title search."></li>
      <li data-zh="在 A 选择早期副本，在 B 选择重启后的新副本。两份副本来自同一台电脑和账号。点击「复核全部项目」，也可单独选择早期项目。支持新版 Chrome 或 Edge，每组数据库合计不超过 256 MiB。" data-en="Choose an earlier copy in A and a fresh copy after restart in B from the same account and device. Select Recheck all projects or choose one earlier project. Use recent Chrome or Edge. Each pair can total up to 256 MiB."></li>
      <li data-zh="只有独立 ID 清单时，在 A 展开清单入口，输入原项目路径和 ID，再在 B 选择当前副本与目标项目。旧版记录或较大的副本也可用下面的 Python 方法。" data-en="If you have independent IDs, expand the list option in A and enter the original paths and IDs. Select the current copy and target in B. For older or larger copies, use the Python option below."></li>
      <li data-zh="找一份故障前的 .codex-global-state.json 或其 .bak，可直接载入 A。也可用下方脚本生成旧快照。没有旧项目登记时，工具无法可靠还原原归属。" data-en="Use an older .codex-global-state.json or its JSON backup in A, or generate an earlier snapshot below. A missing baseline limits what you can establish."></li>
      <li data-zh="完全退出 Codex。从同一账号、同一台电脑的稳定备份中，把 state_5.sqlite 和 .codex-global-state.sqlite（旧版用 .codex-global-state.json）放进同一个独立目录，如 after。保留数据库配套文件。若有未合并日志，请换用一致的完整快照。" data-en="Quit Codex. Use stable copies of state_5.sqlite and .codex-global-state.sqlite (or legacy .codex-global-state.json) together in a folder such as after, from the same account and machine. Keep all sidecars. If a journal is pending, use a consistent standalone backup."></li>
      <li data-zh="可选步骤。在源码解压目录用 Python 3 运行下方命令，B 载入生成的 after.json。Windows 可将 python3 换成 py。需要用标题在桌面端找对话时，可加 --titles。" data-en="Optionally, in the extracted source ZIP directory, run the command below with Python 3. Use py on Windows. Add --titles to identify chats in the desktop app. Load the resulting after.json in B."></li>
    </ol>
    <code class="cmd">python3 project_snapshot.py after -o after.json</code>
    <p data-zh="保存私有清单后，在桌面应用里为原目录建好本地项目。可手动移入会话，或完全退出 Codex，启动恢复助手批量关联。重启并退出应用后，重新生成一份快照。A 载入清单，B 载入新快照，再选择新项目。请在应用里打开重要对话并检查侧栏。" data-en="Save the private checklist and create a local project for the original folders. Move reviewed chats in the app or quit Codex completely and use the recovery assistant. Restart and quit, then capture a fresh snapshot. Load the checklist in A and the new snapshot in B. Select the replacement and check important chats in the sidebar."></p>
    <p data-zh="Windows 独立版支持直接载入旧记录重建已消失的本地项目，需保留原目录和可核实的历史会话。实验性恢复会备份并修改两份本地数据库，请先读 RECOVERY.md。示例清单不能用于恢复。" data-en="The Windows assistant can rebuild a missing project from an earlier record when folders and documented chats survive. Experimental recovery backs up and edits both databases. Read RECOVERY.md first. Sample checklists are excluded."></p>
  </details>
  <div class="cards">
    <section class="card"><div class="flex"><b class="step">A</b><h2 data-zh="早期记录" data-en="Earlier state"></h2><span class="sub" data-zh="对比时选" data-en="For comparisons"></span></div>
      <bdi hidden id="pSourceA" class="sourceName"></bdi>
      <p id="pInfoA"></p>
      <select hidden id="pOriginal" aria-label="Original project"></select>
      <div class="actions">
        <button id="pOpenA" class="primary" data-zh="选择早期副本文件夹" data-en="Choose earlier folder"></button>
        <input type="file" id="pFolderA" webkitdirectory multiple hidden>
        <button id="pChooseA" data-zh="载入旧记录或清单" data-en="Load baseline or checklist"></button></div>
      <input hidden type="file" id="pInputA">
      <button class="link snapshotSave" hidden id="pExportA" data-zh="保存私人快照（含路径与 ID）" data-en="Save private snapshot with paths and IDs"></button>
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
    <section class="card"><div class="flex"><b class="step">B</b><h2 data-zh="当前记录" data-en="Current records"></h2><span class="sub" data-zh="可单独查看" data-en="Works on its own"></span></div>
      <bdi hidden id="pSourceB" class="sourceName"></bdi>
      <p id="pInfoB"></p>
      <select hidden id="pTarget" aria-label="Replacement project"></select>
      <div class="actions">
        <button id="pOpenB" class="primary" data-zh="选择当前副本文件夹" data-en="Choose current folder"></button>
        <input type="file" id="pFolderB" webkitdirectory multiple hidden>
        <button id="pChooseB" data-zh="载入当前快照" data-en="Load current snapshot"></button></div>
      <input hidden type="file" id="pInputB">
      <div id="pTitleOption">
        <button class="link" id="pOpenTitles" data-zh="带标题打开副本" data-en="Open folder with titles"></button>
        <span class="sub" data-zh="只在本页显示，导出时省略" data-en="Shown locally, omitted from exports"></span>
        <input type="file" hidden id="pFolderTitles" webkitdirectory multiple>
      </div>
      <details class="serverHelp" id="pServerHelp">
        <summary data-zh="只有 state_5.sqlite？" data-en="Only have state_5.sqlite?"></summary>
        <p data-zh="请选择包含这份数据库副本和配套日志的文件夹。仅读取本地服务记录，不核实旧归属。载入其他副本后退出此模式。" data-en="Select the folder containing this copy and its sidecars. This only lists local server records. Earlier membership cannot be verified. Choosing a new source exits this mode."></p>
        <button id="pOpenServer" data-zh="只查服务端副本" data-en="Inspect server copy only"></button>
        <input hidden id="pServerFolder" type="file" webkitdirectory multiple>
      </details>
      <button class="link snapshotSave" hidden id="pExportB" data-zh="保存私人快照（含路径与 ID）" data-en="Save private snapshot with paths and IDs"></button>
    </section>
  </div>
  <div id="pSame" class="note" hidden>
    <strong role="status" data-zh="A 和 B 的项目与会话归属记录相同。" data-en="A and B have matching project and chat records."></strong>
    <div data-zh="请确认 B 来自恢复或重启后的新备份。两次备份可能确实没有变化，也可能选了两次同一份副本。" data-en="Check that B comes from a fresh backup after recovery or restart. You may have picked the same copy twice, or the records may genuinely be unchanged."></div>
    <label><input type="checkbox" id="pSameConfirm"> <span data-zh="已核对两份来源，继续查看" data-en="I checked both sources. Show the comparison."></span></label>
  </div>
  <div class="bar strip">
    <div id="pHelp" class="brief" role="status"></div>
    <div class="actions">
      <button id="pStop" hidden data-zh="停止读取" data-en="Stop reading"></button>
      <button id="pBrowseB" hidden data-zh="只看当前会话" data-en="Browse B only"></button>
      <button id="pBatchRun" hidden class="primary" data-zh="复核全部项目" data-en="Recheck all projects"></button>
      <button class="link" id="pReset" data-zh="清空" data-en="Reset"></button></div>
  </div>
  <!--CURRENTVIEW-->
  <section hidden id="pBatchReport" class="card">
    <div class="bar">
      <div><div class="tag" id="pBatchScope"></div><h2 id="pBatchHeading" role="status"></h2></div>
      <div class="flex">
        <button id="pCopyCounts" data-zh="复制统计" data-en="Copy counts"></button>
        <a id="pBatchCounts" class="countLink" download="thread-delta-batch-counts.json" data-zh="下载统计（无 ID）" data-en="Download counts without IDs"></a>
      </div>
    </div>
    <div role="status" id="pCopyStatus" class="sub"></div>
    <details id="pBatchInline">
      <summary data-zh="直接查看统计（无 ID）" data-en="View counts without IDs"></summary>
      <pre id="pBatchSummary" tabindex="0"></pre>
    </details>
    <div id="pBatchExample" hidden>
      <p data-zh="模拟 36 个项目，3 个项目重建后恢复了 62、16、43 条会话，另外 99 条保持原归属。当前有 3 条已归档。" data-en="In this example, three rebuilt projects regained 62, 16 and 43 chats. The other 99 kept their projects. Three chats are archived."></p>
      <label><input type="checkbox" id="pSwap"><span data-zh="互换两条归属，保持每组总数不变" data-en="Swap two chats while keeping each project count the same"></span></label>
    </div>
    <p id="pBatchNote" class="note"></p>
    <div class="bar">
      <input type="search" id="pBatchSearch" autocapitalize="off" autocomplete="off" spellcheck="false">
      <label><input type="checkbox" id="pBatchProblems"><span data-zh="仅看需核实的项目" data-en="Only projects to review"></span></label>
      <label id="pArchiveFilter" hidden><input type="checkbox" id="pArchived"><span id="pArchiveLabel"></span></label>
      <span id="pBatchShown" class="sub"></span>
    </div>
    <div id="pBatchList"></div>
    <div class="bar" id="pBatchPages">
      <button id="pBatchPrev" data-zh="上一页" data-en="Previous"></button>
      <span id="pBatchPage" class="meta"></span>
      <button id="pBatchNext" data-zh="下一页" data-en="Next"></button>
    </div>
  </section>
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
    <div class="bar"><h2 id="pHeading"></h2><a id="pCounts" class="countLink" download="thread-delta-project-counts.json" data-zh="下载统计（无 ID）" data-en="Download counts without IDs"></a></div>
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
