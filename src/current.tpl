  <section hidden id="pCurrentReport" class="card">
    <div class="bar">
      <div><div id="pCurrentScope" class="tag"></div><h2 id="pCurrentHeading" role="status"></h2></div>
      <div class="flex">
      <button id="pPromote" hidden data-zh="把这份记录用作 A" data-en="Use this copy as A"></button>
      <a id="pCurrentCounts" class="countLink" download="thread-delta-current-counts.json" data-zh="下载全局统计（无 ID）" data-en="Download all counts without IDs"></a></div>
    </div>
      <details id="pCurrentShare">
        <summary data-zh="查看统计（无 ID）" data-en="View counts without IDs"></summary>
        <div><p class="sub" data-zh="整份 B 的统计，按 ID 去重，不随筛选变化。" data-en="All of B, counted once per ID, regardless of filters."></p>
          <pre id="pCurrentSummary" tabindex="0"></pre>
        </div>
      </details>
    <div id="pCurrentExample" hidden>
      <p data-zh="两个项目都叫 Atlas。试着移动一条已归档的会话，再按项目筛选。它的工作目录会保持不变。" data-en="Both projects are named Atlas. Move the archived chat, then filter by project. Its working folder stays the same."></p>
      <label><input type="checkbox" id="pCurrentMove"> <span data-zh="模拟移到另一个 Atlas" data-en="Move it to the other Atlas in this example"></span></label>
    </div>
    <details id="pProjectOverview">
      <summary data-zh="按项目查看会话数" data-en="Chat counts by project"></summary>
      <label id="pProjectSearch"><span data-zh="查找项目名称、路径或 ID" data-en="Find a project by name, path or ID"></span>
        <input type="search" id="pProjectFind" autocomplete="off" spellcheck="false" autocapitalize="off">
      </label>
      <div id="pProjectItems"></div>
    </details>
    <div class="currentTools">
      <label><span data-zh="项目和目录" data-en="Project and folder"></span><select id="pCurrentGroup"></select></label>
      <label><span data-zh="筛选会话" data-en="Show chats"></span><select id="pCurrentFilter"></select></label>
      <label><span data-zh="在结果中查找" data-en="Search within results"></span><input type="search" autocomplete="off" spellcheck="false" autocapitalize="off" id="pCurrentSearch"></label>
    </div>
    <p id="pCurrentOrigin" class="sub" hidden></p>
    <div id="pFolderClues" hidden>
      <button id="pRootHints" aria-pressed="false"></button>
      <p id="pRootMessage" role="status"></p>
    </div>
    <div id="pCurrentNumbers">
      <button id="pCurrentBoth"></button>
      <button id="pCurrentReview"></button>
      <button id="pCurrentFree"></button>
      <button id="pCurrentArchive"></button>
    </div>
    <div class="bar currentBrief">
      <div class="sub" id="pCurrentShown" role="status"></div>
      <div class="flex">
        <button class="link" id="pForgetTitles" hidden data-zh="清除标题" data-en="Clear titles"></button>
        <button class="link" id="pCurrentClear" data-zh="清除筛选" data-en="Clear filters"></button>
      </div>
    </div>
    <p id="pCurrentNotice" class="note" hidden></p>
    <div id="pCurrentList"></div>
    <div id="pCurrentNav" class="bar" hidden>
      <button id="pCurrentPrev" data-zh="上一页" data-en="Previous"></button>
      <span id="pCurrentPage" class="sub"></span>
      <button id="pCurrentNext" data-zh="下一页" data-en="Next"></button>
    </div>
    <p class="sub" data-zh="仅反映当前副本。归档与项目归属可同时存在。同一 ID 在两端归属不一致时可能列在两个项目下，全局只计一次。" data-en="Current records only. Archived chats can still belong to projects. Conflicting IDs may appear under two projects but count once in the overall totals."></p>
  </section>
