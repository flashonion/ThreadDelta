(() => {
  const pc = ProjectCheck;
  const names = {
    all: ["全部", "All"],
    prior: ["有旧归属记录", "Previous membership"],
    hint: ["仅目录相符", "Folder hint"],
    excluded: ["缺少项目线索", "No project link"],
    absent: ["未找到会话记录", "No thread row"],
    intact: ["归属未变", "Unchanged"],
    unknown: ["证据不足", "Uncertain"],
    blocked: ["需单独核实", "On hold"],
    verified: ["两端一致", "Both agree"],
    detached: ["仍无项目", "Still unassigned"],
    hold: ["其余记录", "Other records"],
  };
  const reasons = {
    manyHomes: [
      "检测到多套本地项目映射，无法确定当前使用哪一套。请按两端分别核对，暂不确认归属。",
      "Several local project maps were found. The active map is unknown. Check each side separately.",
    ],
    oldMapping: [
      "早期项目或对应关系不完整，无法核实原归属。",
      "The earlier project or its mapping is incomplete. Check the original records.",
    ],
    unrelated: [
      "无项目标记与这个项目没有可见联系。",
      "No evidence connecting this unassigned ID to the project.",
    ],
    noRow: [
      "当前线程表里未找到该 ID。无法由此判断聊天文件是否保留。",
      "ID missing from the current thread table. Transcript availability is unknown.",
    ],
    noServer: [
      "缺少当前线程表，无法确认会话是否仍在。",
      "No current thread table to establish whether this chat survives.",
    ],
    mapping: [
      "两个项目 ID 的对应关系缺失、有歧义，或目录不一致。",
      "Missing or ambiguous ID mapping, or mismatched roots.",
    ],
    owners: [
      "检测到多个身份。请检查备份所属的账号。",
      "Multiple identities found. Check the account associated with the backup.",
    ],
    child: [
      "子任务或内部记录，请单独检查。",
      "Child or internal thread. Check separately.",
    ],
    remote: ["涉及非本地主机或项目。", "Non-local host or project."],
    oldConflict: [
      "旧记录中另有归属，或当时已标为无项目。",
      "Earlier state shows another project or an unassigned marker.",
    ],
    both: [
      "桌面端和服务端的归属及映射相符。请在侧栏打开会话确认。",
      "Desktop membership, server membership and mapping agree. Open the chat in the app to confirm.",
    ],
    assigned: [
      "当前已有归属或两端冲突，请保留现状并核实。",
      "Current assignment or conflicting records. Check before moving.",
    ],
    noMarker: [
      "没有明确的无项目标记。仅凭项目字段为空无法判断。",
      "No explicit unassigned marker. A null project field alone is inconclusive.",
    ],
    previous: [
      "旧记录有该项目的明确归属，当前会话存在且标为无项目。",
      "Recorded in the old project. The thread exists and is marked unassigned.",
    ],
    overlap: [
      "多个项目使用相同或嵌套的目录，或目标映射有疑问。",
      "Overlapping folders or uncertain replacement mapping.",
    ],
    directory: [
      "仅工作目录相符。请先在应用中确认会话内容，再决定是否勾选。",
      "Only the working folder matches. Check the chat in the app before selecting.",
    ],
    inactive: [
      "目标项目已停用或有删除标记，请核对当前项目。",
      "The target is inactive or marked for deletion. Check the current project.",
    ],
    markers: [
      "当前快照缺少无项目清单。请用完整的桌面端记录重新生成快照。",
      "The unassigned list is missing. Capture a complete Desktop snapshot.",
    ],
    linked: [
      "目标有云端关联标记，请检查是否沿用了已失效的关联。",
      "The target carries a cloud link. Check whether it reuses a retired association.",
    ],
    roots: [
      "目标目录或顺序有变化，或缺少可核验的绝对路径。",
      "Check the original folders, their order and the absolute paths.",
    ],
    stillFree: [
      "服务端未分配，桌面端仍标为无项目。",
      "Unassigned in both records.",
    ],
    inconsistent: [
      "项目 ID 未在两端对上，或仍有无项目标记。",
      "The assignments disagree or an unassigned marker remains.",
    ],
  };
  const batch = batchView(pc, reasons);
  const current = currentView(pc, reasons);
  const copies = { A: null, B: null };
  const sources = { A: "", B: "" };
  const confirmSources = $("pSameConfirm");
  let reading = null,
    serverOnly = false,
    same = false;

  function updateSources() {
    same = !!(a && b && !example && ProjectBatch.sameRecords(a, b));
    confirmSources.checked = false;
  }
  const needsCheck = () => same && !confirmSources.checked;
  confirmSources.onchange = () => runReview();
  const labelP = (k) =>
      k === "hold" && checklist ? t("需复核", "Needs review") : names[k][+en],
    selected = new Set();
  let a = null,
    b = null,
    checklist = null,
    rows = null,
    example = false,
    original = -1,
    target = -1,
    filterP = "all",
    pageP = 0,
    err = "",
    loading = false;
  const count = (k) => rows.filter((r) => r.status === k).length;
  const isHold = (r) =>
    !["prior", "hint", "verified", "detached", "intact", "excluded"].includes(
      r.status,
    );
  const clearResult = () => {
    batch.clear();
    current.clear();
    $("pCounts").removeAttribute("href");
    $("pNextSteps").hidden = true;
    selected.clear();
    currentPage = [];
    $("pPage").textContent = $("pShowing").textContent = "";
    updateChoice();
    pageP = 0;
    filterP = "all";
    $("pSearch").value = "";
    rows = null;
    $("pRows").replaceChildren();
  };
  function clearManual() {
    $("pManual").open = false;
    $("pIDs").value = "";
    $("pRoots").value = "";
    $("pBadIDs").hidden = true;
  }
  const resetAll = () => {
    clearManual();
    clearResult();
    serverOnly = false;
    $("pServerHelp").open = false;
    copies.A = copies.B = null;
    sources.A = sources.B = "";
    same = confirmSources.checked = false;
    a = b = checklist = null;
    original = target = -1;
    example = false;
    err = "";
    $("pScenario").value = "lost";
  };
  function staticLabels() {
    document
      .querySelectorAll("[data-zh]")
      .forEach((e) => (e.textContent = en ? e.dataset.en : e.dataset.zh));
    $("pSearch").placeholder = t("搜索 ID 或标题", "Find ID or title");
  }
  function switchView(on) {
    $("filesView").hidden = on;
    $("projectView").hidden = !on;
    $("projectTab").setAttribute("aria-pressed", String(on));
    $("fileTab").setAttribute("aria-pressed", String(!on));
  }
  $("fileTab").onclick = () => switchView(false);
  $("projectTab").onclick = () => switchView(true);
  $("lang").addEventListener("click", () => {
    staticLabels();
    if (example && current.active()) current.demo();
    render();
  });
  $("pHow").onclick = () => {
    $("pGuide").open = true;
    $("pGuide").scrollIntoView({ block: "nearest" });
  };
  $("pReset").onclick = () => {
    resetAll();
    render();
  };
  const info = (s) =>
    [
      s.hasDesktop
        ? t("含桌面记录", "Desktop present")
        : t("缺桌面记录", "Desktop absent"),
      s.hasServer
        ? s.threads.size + t(" 条会话", " thread rows")
        : t("无会话库", "No thread database"),
      s.hasMarkers
        ? s.free.size + t(" 条无项目标记", " unassigned markers")
        : t("无项目清单缺失", "Unassigned list absent"),
    ].join(" · ");
  const describe = (p) =>
    [p.name, ...p.rootPaths, p.id].filter(Boolean).join(" · ");
  function chooseProject(el, data, index, show) {
    el.hidden = !show;
    el.replaceChildren();
    if (!show || !data) return;
    el.add(new Option(t("选择项目…", "Select project…"), "-1"));
    data.catalog.forEach((x, i) =>
      el.add(
        new Option(
          describe(x) +
            (x.serverOnly ? t("（仅服务端）", " (server only)") : ""),
          String(i),
        ),
      ),
    );
    el.value = String(index);
  }
  function runReview() {
    clearResult();
    if (needsCheck()) return render();
    if (checklist && b && target >= 0)
      rows = pc.verify(checklist, b, b.catalog[target]);
    else if (a && b && original >= 0)
      rows = pc.review(a, b, a.catalog[original]);
    if (rows) {
      const rank = checklist
        ? ["blocked", "detached", "absent", "verified"]
        : [
            "prior",
            "hint",
            "blocked",
            "unknown",
            "absent",
            "intact",
            "excluded",
          ];
      rows.sort(
        (x, y) =>
          rank.indexOf(x.status) - rank.indexOf(y.status) ||
          x.id.localeCompare(y.id),
      );
    }
    render();
  }
  $("pOriginal").onchange = (e) => {
    original = Number(e.target.value);
    runReview();
  };
  $("pTarget").onchange = (e) => {
    target = Number(e.target.value);
    runReview();
  };
  function saveReviewed(plan) {
    download("thread-delta-private-checklist.json", plan);
    $("pNextSteps").hidden = plan.demo;
    if (!plan.demo) $("pNextSteps").scrollIntoView({ block: "nearest" });
  }
  $("pUseIDs").onclick = () => useInventory(false);
  $("pSaveIDs").onclick = () => useInventory(true);
  function useInventory(save) {
    let imported;
    try {
      imported = pc.inventory($("pIDs").value, $("pRoots").value);
      if (
        save &&
        !pc.canRestore(
          imported.original.rootPaths,
          imported.entries.map((x) => x.id),
        )
      ) {
        $("pBadIDs").hidden = false;
        return;
      }
    } catch {
      $("pBadIDs").hidden = false;
      return;
    }
    if (example || serverOnly) resetAll();
    else clearManual();
    err = "";
    copies.A = null;
    checklist = imported;
    sources.A = "";
    a = null;
    updateSources();
    original = target = -1;
    runReview();
    if (save) saveReviewed(imported);
  }
  async function loadCopy(
    side,
    source,
    folder,
    titleSearch = false,
    standalone = false,
  ) {
    if (!source || loading) return;
    if (
      standalone &&
      (side !== "B" || !folder || (!example && (a || checklist)))
    )
      return;
    if (example || serverOnly) resetAll();
    const privateTitles =
      titleSearch && side === "B" && !a && !checklist ? new Map() : null;
    clearResult();
    copies[side] = null;
    sources[side] = "";
    same = confirmSources.checked = false;
    err = "";
    loading = true;
    reading = folder ? new AbortController() : null;
    target = -1;
    if (side === "A") {
      clearManual();
      a = checklist = null;
      original = -1;
    } else b = null;
    render();
    try {
      let raw;
      if (folder) {
        raw = await CopyReader.read(
          source,
          reading.signal,
          privateTitles,
          standalone,
        );
      } else {
        if (source.size > 64 * 1024 * 1024) throw Error();
        if ((await source.slice(0, 16).text()).startsWith("SQLite format 3")) {
          err = "sqlite";
          return;
        }
        raw = JSON.parse((await source.text()).replace(/^\uFEFF/, ""));
      }
      if (side === "A" && raw?.format === pc.PLAN) {
        const reviewed = pc.readPlan(raw);
        if (reviewed.demo) {
          err = "demo";
          return;
        }
        checklist = reviewed;
      } else {
        const data = pc.read(raw);
        if (side === "B" && data.mixed) {
          err = "owners";
          return;
        }
        if (side === "A") {
          a = data;
          if (a.catalog.length === 1) original = 0;
        } else {
          // A JSON used for B-only browsing might include titles. Do not
          // reveal them later when the user switches into comparison mode.
          if (!folder && !a && !checklist)
            for (const row of data.threads.values()) row.title = "";
          b = data;
          serverOnly = standalone;
        }
        if (folder && !standalone) copies[side] = raw;
      }
      sources[side] = folder
        ? CopyReader.choose(source, standalone).server.webkitRelativePath.split(
            "/",
          )[0]
        : source.name;
    } catch (error) {
      err = folder
        ? Object.hasOwn(CopyReader.messages, error.message)
          ? error.message
          : "read"
        : "invalid";
    } finally {
      loading = false;
      reading = null;
      updateSources();
      if (err === "sqlite") $("pGuide").open = true;
      if (!err && side === "B" && b && !a && !checklist) {
        current.load(b, privateTitles);
        render();
        $("pCurrentReport").scrollIntoView({ block: "start" });
      } else runReview();
    }
  }
  $("pCurrentDemo").onclick = () => {
    resetAll();
    example = true;
    current.demo();
    render();
    $("pCurrentReport").scrollIntoView({ block: "start" });
  };
  $("pPromote").onclick = () => {
    if (
      !b ||
      a ||
      checklist ||
      !b.hasDesktop ||
      serverOnly ||
      example ||
      loading
    )
      return;
    // This is an in-memory change of roles. It never copies a file to disk.
    a = b;
    b = null;
    copies.A = copies.B;
    copies.B = null;
    sources.A = sources.B;
    sources.B = "";
    original = a.catalog.length === 1 ? 0 : -1;
    target = -1;
    err = "";
    updateSources();
    runReview();
    $("pOpenB").focus();
    $("pSourceA").scrollIntoView({ block: "center" });
  };
  $("pOpenServer").onclick = () => $("pServerFolder").click();
  $("pServerFolder").onchange = (e) => {
    const files = Array.from(e.target.files);
    e.target.value = "";
    if (files.length) return loadCopy("B", files, true, false, true);
  };
  $("pOpenTitles").onclick = () => $("pFolderTitles").click();
  $("pFolderTitles").onchange = (e) => {
    const files = Array.from(e.target.files);
    e.target.value = "";
    if (files.length) return loadCopy("B", files, true, true);
  };
  $("pBrowseB").onclick = () => {
    if (!b || loading || example || needsCheck()) return;
    if (current.active()) {
      current.clear();
      render();
      return;
    }
    current.load(b);
    render();
    $("pCurrentReport").scrollIntoView({ block: "start" });
  };
  $("pStop").onclick = () => reading?.abort();
  for (const side of ["A", "B"]) {
    $("pChoose" + side).onclick = () => $("pInput" + side).click();
    $("pOpen" + side).onclick = () => $("pFolder" + side).click();
    $("pExport" + side).onclick = () => {
      if (copies[side])
        download("thread-delta-private-" + side + ".json", copies[side]);
    };
    for (const folder of [true, false]) {
      const input = $((folder ? "pFolder" : "pInput") + side);
      input.onchange = (e) => {
        const files = Array.from(e.target.files);
        e.target.value = "";
        if (files.length)
          return loadCopy(side, folder ? files : files[0], folder);
      };
    }
  }
  $("pBatchRun").onclick = () => {
    if (loading || !a || !b || example || needsCheck()) return;
    clearResult();
    original = target = -1;
    try {
      batch.run(a, b, false, same);
    } catch {
      err = "invalid";
    }
    render();
    $("pBatchReport").scrollIntoView({ block: "start" });
  };
  $("pBatchDemo").onclick = () => {
    resetAll();
    example = true;
    batch.example();
    render();
    $("pBatchReport").scrollIntoView({ block: "start" });
  };
  function guide() {
    if (loading) return t("正在本地读取…", "Reading locally…");
    if (Object.hasOwn(CopyReader.messages, err))
      return t(...CopyReader.messages[err]);
    if (err === "sqlite")
      return t(
        "请使用上方文件夹按钮选择包含两份数据库副本和日志的目录，或载入脚本生成的 JSON。",
        "Choose a folder with both database copies and sidecars above, or load an extracted JSON snapshot.",
      );
    if (err === "owners") return t(...reasons.owners);
    if (err === "demo")
      return t(
        "示例清单不能用于真实核对。",
        "Sample checklists cannot be used for real data.",
      );
    if (err)
      return t(
        "未识别的文件。请选择有效项目快照，或在 A 载入清单，最大 64 MiB。",
        "Unrecognized input. Load a project snapshot or use A for a checklist. Limit 64 MiB.",
      );
    if (a?.multipleLocalMappings || b?.multipleLocalMappings)
      return t(...reasons.manyHomes);
    if (serverOnly && current.active())
      return t(
        "仅查看本地服务记录。选择 A 或新的 B 会退出此模式。",
        "Server copy only. Choosing A or a new B exits this view.",
      );
    if (current.active())
      return example
        ? t(
            "这是模拟数据，选择自己的副本即可退出示例。",
            "Synthetic data. Choosing your own copy ends the demo.",
          )
        : t(
            "正在查看 B 中的记录。可按项目、归档状态和会话 ID 查找。",
            "Browsing B. Filter by project or archive status, or search for an ID.",
          );
    if (needsCheck())
      return t(
        "先核对 A 和 B 的来源。",
        "Check both sources before comparing.",
      );
    if (a && b && !example && original < 0)
      return t(
        "可一次复核所有有早期归属的会话，或在 A 选择一个项目查看线索。",
        "Recheck all earlier memberships, or choose one project in A for a closer look.",
      );
    if (example && !b)
      return t(
        "正在查看模拟数据。选择自己的文件时会自动清除示例。",
        "Using synthetic data. Choosing your own files clears the example.",
      );
    if (!a && !checklist)
      return t(
        "没有早期备份也能查。直接在 B 选择当前副本。",
        "No earlier backup? Choose your current copy in B.",
      );
    if (a && !a.catalog.length)
      return t(
        "旧记录中没有可选项目，请换一份更早的快照。",
        "No project in the baseline. Try an earlier backup.",
      );
    if (a && !b)
      return t(
        "请在 B 选择当前副本文件夹或快照。",
        "Choose the current copy folder or snapshot in B.",
      );
    if (a && original < 0)
      return t("选择需要核对的原项目。", "Choose an original project.");
    if (!b)
      return t(
        "请在 B 选择当前副本文件夹或快照。",
        "Choose the current copy folder or snapshot in B.",
      );
    if (checklist && !b.catalog.length)
      return t(
        "当前快照中没有可选的新项目，无法复核。",
        "No replacement project in the current snapshot.",
      );
    if (checklist && target < 0)
      return t(
        "请在 B 明确选择重建后的项目。",
        "Select the replacement project in B.",
      );
    if (!b.hasServer)
      return t(
        "缺少 state_5.sqlite 中的会话记录。请用脚本生成完整 B 快照。",
        "Missing state_5.sqlite thread data. Use the script to make a complete B snapshot.",
      );
    if (!b.hasDesktop)
      return t(
        "只有服务端记录，缺少桌面端标记。",
        "Only server records supplied. Desktop markers are missing.",
      );
    if (checklist)
      return t(
        "复核的是你选入清单的会话。请确保 B 来自重启后的新备份。",
        "Checking the selected IDs. Use a fresh B snapshot taken after restarting the app.",
      );
    const p = a.catalog[original];
    const gone = p.did && b.hasCatalog && !b.local.has(p.did);
    return (
      (gone
        ? t(
            "当前桌面端已没有原项目 ID。",
            "Original Desktop project ID absent. ",
          )
        : t(
            "检查归属和无项目标记。",
            "Checking assignments and unassigned markers. ",
          )) +
      (p.linked
        ? t(
            "旧项目带有云端关联，请勿复制旧关联。",
            "Old project has a cloud link. Avoid reusing it.",
          )
        : "")
    );
  }
  function render() {
    batch.render();
    current.render();
    if (current.active()) {
      $("pBatchReport").hidden = true;
      $("pNextSteps").hidden = true;
    }
    $("pPromote").hidden =
      !current.active() ||
      !b?.hasDesktop ||
      !!a ||
      !!checklist ||
      example ||
      serverOnly;
    $("pServerHelp").hidden = $("pTitleOption").hidden =
      !example && !!(a || checklist);
    $("pBrowseB").hidden =
      !b ||
      example ||
      loading ||
      needsCheck() ||
      (current.active() && !a && !checklist);
    $("pBrowseB").textContent = current.active()
      ? t("返回对比", "Back to comparison")
      : t("只看当前会话", "Browse B only");
    $("pSame").hidden = !same;
    $("pBatchRun").disabled = needsCheck();
    $("pBatchRun").hidden = loading || !a || !b || example || current.active();
    for (const side of ["A", "B"]) {
      const name = $("pSource" + side);
      name.hidden = !sources[side];
      name.textContent = sources[side];
    }
    $("pStop").hidden = !reading;
    for (const side of ["A", "B"])
      $("pExport" + side).hidden = !copies[side] || loading;

    $("pInfoA").textContent = checklist
      ? checklist.entries.length +
        t(" 条已确认 · ", " reviewed · ") +
        checklist.original.name
      : a
        ? info(a)
        : t(
            "选择升级前的数据库副本、旧版 JSON、项目快照或 ID 清单。",
            "Choose earlier database copies, Desktop JSON, a snapshot or a checklist.",
          );
    $("pInfoB").textContent = b
      ? info(b)
      : t(
          "用当前副本查找会话、归档和项目归属。",
          "Find chats, archives and project assignments in a current copy.",
        );
    chooseProject($("pOriginal"), a, original, !!a && a.catalog.length > 0);
    chooseProject(
      $("pTarget"),
      b,
      target,
      !!checklist && !!b && b.catalog.length > 0,
    );
    for (const key of [
      "pOpenA",
      "pOpenB",
      "pBatchDemo",
      "pCurrentDemo",
      "pOpenTitles",
      "pOpenServer",
      "pChooseA",
      "pChooseB",
      "pDemo",
      "pReset",
      "pUseIDs",
      "pSaveIDs",
      "pOriginal",
      "pTarget",
    ])
      $(key).disabled = loading;
    $("pHelp").textContent = guide();
    $("pCases").hidden = !example || !b;
    $("pReport").hidden = !rows || current.active();
    if (!rows) {
      $("pHeading").textContent = "";
      $("pNote").textContent = "";
      $("pContext").textContent = "";
      $("pNumbers").replaceChildren();
      $("pFilter").replaceChildren();
      return;
    }
    const p = checklist ? b.catalog[target] : a.catalog[original];
    const n = checklist ? count("verified") : count("prior");
    $("pHeading").textContent = checklist
      ? n + " / " + rows.length + t(" 条归属一致", " memberships agree")
      : t("逐条核对原归属", "Review former members");
    $("pContext").textContent = [
      (p.name || p.id) + " · " + p.id,
      p.rootPaths.join("  ·  ") || t("没有项目目录", "No project folders"),
    ].join("\n");
    const keys = checklist
      ? ["all", "verified", "detached", "hold"]
      : ["all", "prior", "hint", "hold"];
    const totals = pc.totals(rows, example);
    countLink($("pCounts"), totals);
    const counts = totals.counts;
    const number = (k) =>
      k === "all"
        ? rows.length
        : k === "hold"
          ? rows.filter((r) => !keys.includes(r.status)).length
          : counts[k] || 0;
    $("pNumbers").replaceChildren();
    $("pFilter").replaceChildren();
    for (const key of keys) {
      const button = node(
        "button",
        labelP(key),
        (key === filterP ? "on " : "") +
          (["verified", "prior"].includes(key)
            ? "ok"
            : key === "hint" || key === "detached"
              ? "warn"
              : ""),
      );
      button.prepend(node("b", number(key), "num"));
      button.onclick = () => {
        filterP = key;
        pageP = 0;
        $("pSearch").value = "";
        render();
      };
      $("pNumbers").append(button);
    }
    for (const key of [
      ...keys,
      ...Object.keys(counts).filter((k) => !keys.includes(k)),
    ])
      $("pFilter").add(new Option(labelP(key) + " (" + number(key) + ")", key));
    $("pFilter").value = filterP;
    $("pReview").hidden = !!checklist;
    $("pNote").classList.toggle("ok", !!checklist && n === rows.length);
    $("pNote").textContent = checklist
      ? n === rows.length
        ? t(
            "清单中的 ID 在两份记录中都指向所选项目。仍需在桌面端打开对话确认。",
            "Both stores agree for the selected IDs. Confirm that the chats open in the app.",
          )
        : t(
            "仍有会话未通过两端复核。展开对应记录查看原因。",
            "Some IDs could not be confirmed in both stores. Check each reason.",
          )
      : t(
          "旧归属是历史证据。目录相同的会话请逐条看过再勾选。仅真实清单可用于本地恢复。",
          "Review each folder hint in the app. Only real checklists can be used for local recovery.",
        );
    showRows();
  }
  let currentPage = [];
  function updateChoice() {
    $("pNextSteps").hidden = true;
    const prior = currentPage.filter((r) => r.status === "prior"),
      n = prior.filter((x) => selected.has(x.id)).length;
    $("pPriors").checked = n > 0 && n === prior.length;
    $("pPriors").disabled = !prior.length;
    $("pPriors").indeterminate = n > 0 && n < prior.length;
    const hidden =
      selected.size - currentPage.filter((r) => selected.has(r.id)).length;
    $("pOffPage").textContent = hidden
      ? t(
          "另有 " + hidden + " 条已选记录不在当前页",
          hidden + " selected outside this page",
        )
      : "";
    $("pClearSelected").disabled = !selected.size;
    $("pSave").textContent =
      t("保存私有清单", "Save private checklist") + " (" + selected.size + ")";
    const allowed =
      !!selected.size &&
      pc.canRestore(a.catalog[original].rootPaths, [...selected]);
    $("pSave").disabled = !allowed;
    $("pBlockedSave").hidden = !selected.size || allowed;
  }
  function showRows() {
    const q = $("pSearch").value.toLowerCase().trim();
    const shown = rows.filter(
      (r) =>
        (filterP === "all" ||
          r.status === filterP ||
          (filterP === "hold" &&
            (isHold(r) || r.status === "intact" || r.status === "excluded"))) &&
        (r.id + " " + (r.now?.title || "")).toLowerCase().includes(q),
    );
    const pages = Math.ceil(shown.length / 25);
    $("pPrev").disabled = pageP === 0;
    $("pNext").disabled = pageP + 1 >= pages;
    $("pPage").textContent = (pages ? pageP + 1 : 0) + " / " + pages;
    $("pShowing").textContent =
      shown.length + t(" 条", shown.length === 1 ? " ID" : " IDs");
    const list = $("pRows");
    list.replaceChildren();
    if (!shown.length)
      list.append(node("p", t("没有符合条件的记录。", "No matching records.")));
    currentPage = shown.slice(pageP * 25, pageP * 25 + 25);
    updateChoice();
    for (const r of currentPage) {
      const article = node("article", ""),
        wrap = node("div", ""),
        header = node("div", "", "flex");
      if (pc.selectable(r)) {
        const box = document.createElement("input");
        box.type = "checkbox";
        box.setAttribute("aria-label", r.id);
        box.checked = selected.has(r.id);
        box.onchange = () => {
          if (box.checked) selected.add(r.id);
          else selected.delete(r.id);
          updateChoice();
        };
        article.append(box);
      }
      header.append(
        node("span", labelP(r.status), "pill " + r.status),
        node("code", r.id),
      );
      if (r.now?.archived)
        header.append(node("small", t("已归档", "Archived")));
      if (r.now?.title) wrap.append(node("b", r.now.title));
      const details = node("details", ""),
        dash = "—";
      details.append(node("summary", reasons[r.reason][+en]));
      for (const [name, value] of [
        [t("当前目录", "Current folder"), r.now?.cwd],
        [t("桌面项目", "Desktop project ID"), r.desk],
        [t("服务端项目", "Server project ID"), r.db],
        [
          t("无项目标记", "Unassigned marker"),
          r.marker ? t("有", "Yes") : t("未见", "Not seen"),
        ],
      ])
        details.append(node("div", name + " · " + (value || dash)));
      wrap.append(header, details);
      article.append(wrap);
      list.append(article);
    }
  }
  $("pFilter").onchange = (e) => {
    filterP = e.target.value;
    pageP = 0;
    render();
  };
  $("pSearch").oninput = () => {
    pageP = 0;
    showRows();
  };
  $("pPrev").onclick = () => {
    pageP--;
    showRows();
  };
  $("pNext").onclick = () => {
    pageP++;
    showRows();
  };
  $("pClearSelected").onclick = () => {
    selected.clear();
    showRows();
  };
  $("pPriors").onchange = (e) => {
    for (const r of currentPage)
      if (r.status === "prior") {
        if (e.target.checked) selected.add(r.id);
        else selected.delete(r.id);
      }
    showRows();
  };
  $("pSave").onclick = () =>
    saveReviewed(pc.plan(a.catalog[original], rows, selected, example));
  function sample(which) {
    resetAll();
    example = true;
    $("pScenario").value = which;
    const root = "C:/Example/Atlas",
      k = pc.keys;
    const ids = Array.from(
      { length: 41 },
      (_, i) => "d3100000-0000-4000-8000-" + String(i + 1).padStart(12, "0"),
    );
    const members = ids.slice(0, 39),
      old = ids.slice(0, 20).concat("d3100000-0000-4000-8000-000000000099");
    const assignments = (list, pid) =>
      Object.fromEntries(
        list.map((k) => [k, { projectKind: "local", projectId: pid }]),
      );
    const project = (id) => ({ id, name: "Atlas", rootPaths: [root] });
    const left = pc.read({
      [k.local]: { old: { ...project("old"), linked: true } },
      [k.assigned]: assignments(old, "old"),
    });
    const active = which !== "lost";
    const current =
      which === "stale" || !active
        ? []
        : which === "swapped"
          ? members.slice(1).concat(ids[39])
          : members;
    const right = pc.read({
      format: pc.FORMAT,
      desktop: {
        [k.local]: active ? { fresh: project("fresh") } : {},
        [k.map]: active ? { local: { fresh: "server-new" } } : {},
        [k.assigned]: assignments(current, "fresh"),
        [k.free]: ids.filter((x) => !current.includes(x)),
      },
      server: {
        projects: active ? [project("server-new")] : [],
        threads: ids.map((id, i) => ({
          id,
          cwd: i < 39 ? root : "C:/Example/Other",
          projectId: active && i < 39 ? "server-new" : null,
          child: false,
          archived: i === 7,
        })),
      },
    });
    b = right;
    if (!active) {
      a = left;
      original = 0;
    } else {
      checklist = {
        format: pc.PLAN,
        original: project("old"),
        demo: true,
        entries: members.map((id, i) => ({
          id,
          evidence: i < 20 ? "prior" : "hint",
        })),
      };
      target = 0;
    }
    runReview();
  }
  $("pDemo").onclick = () => {
    sample("lost");
    $("pCases").scrollIntoView({ block: "start" });
  };
  $("pScenario").onchange = (e) => sample(e.target.value);
  staticLabels();
  render();
  if (location.hash === "#projects") switchView(true);
})();
