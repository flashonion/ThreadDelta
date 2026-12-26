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
    $("pNextSteps").hidden = true;
    selected.clear();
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
  const describe = (p) => (p.name || p.id) + " · " + p.id;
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
    if (example) resetAll();
    else clearManual();
    err = "";
    checklist = imported;
    a = null;
    original = target = -1;
    runReview();
    if (save) saveReviewed(imported);
  }
  for (const side of ["A", "B"]) {
    $("pChoose" + side).onclick = () => $("pInput" + side).click();
    $("pInput" + side).onchange = async (e) => {
      const file = e.target.files[0];
      e.target.value = "";
      if (!file || loading) return;
      if (example) resetAll();
      clearResult();
      err = "";
      loading = true;
      target = -1;
      if (side === "A") {
        clearManual();
        a = checklist = null;
        original = -1;
      } else b = null;
      render();
      try {
        if (file.size > 64 * 1024 * 1024) throw Error();
        if ((await file.slice(0, 16).text()).startsWith("SQLite format 3")) {
          err = "sqlite";
          return;
        }
        const raw = JSON.parse((await file.text()).replace(/^\uFEFF/, ""));
        if (side === "A" && raw?.format === pc.PLAN) {
          const reviewed = pc.readPlan(raw);
          if (reviewed.demo) {
            err = "demo";
            return;
          }
          checklist = reviewed;
        } else {
          const data = pc.read(raw);
          if (side === "A") {
            a = data;
            if (a.catalog.length === 1) original = 0;
          } else b = data;
        }
      } catch {
        err = "invalid";
      } finally {
        loading = false;
        if (err === "sqlite") $("pGuide").open = true;
        runReview();
      }
    };
  }
  function guide() {
    if (loading) return t("正在本地读取…", "Reading locally…");
    if (err === "sqlite")
      return t(
        "请先用上方脚本读取数据库副本，再选择生成的 JSON。",
        "Use the script above to extract your database copy. Load the generated JSON here.",
      );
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
    if (!a && !checklist)
      return t(
        "先选择旧记录。复核时，直接在 A 载入之前保存的清单。",
        "Start with the earlier state. For a recheck, load your saved checklist in A.",
      );
    if (a && !a.catalog.length)
      return t(
        "旧记录中没有可选项目，请换一份更早的快照。",
        "No project in the baseline. Try an earlier backup.",
      );
    if (a && original < 0)
      return t("选择需要核对的原项目。", "Choose an original project.");
    if (!b)
      return t("请在 B 载入当前快照。", "Load the current snapshot in B.");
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
    $("pInfoA").textContent = checklist
      ? checklist.entries.length +
        t(" 条已确认 · ", " reviewed · ") +
        checklist.original.name
      : a
        ? info(a)
        : t(
            "旧版全局状态 JSON、项目快照或复核清单。",
            "Older Desktop JSON, project snapshot or saved checklist.",
          );
    $("pInfoB").textContent = b
      ? info(b)
      : t(
          "使用脚本从桌面端与服务端数据库副本生成的 JSON。",
          "JSON extracted from copies of the desktop and server databases.",
        );
    chooseProject($("pOriginal"), a, original, !!a && a.catalog.length > 0);
    chooseProject(
      $("pTarget"),
      b,
      target,
      !!checklist && !!b && b.catalog.length > 0,
    );
    for (const key of [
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
    $("pCases").hidden = !example;
    $("pReport").hidden = !rows;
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
      describe(p),
      p.rootPaths.join("  ·  ") || t("没有项目目录", "No project folders"),
    ].join("\n");
    const keys = checklist
      ? ["all", "verified", "detached", "hold"]
      : ["all", "prior", "hint", "hold"];
    const counts = pc.totals(rows).counts;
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
    const hidden = selected.size - currentPage.filter((r) => selected.has(r.id)).length;
    $("pOffPage").textContent = hidden
      ? t("另有 " + hidden + " 条已选记录不在当前页", hidden + " selected outside this page")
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
  $("pCounts").onclick = () =>
    download("thread-delta-project-counts.json", pc.totals(rows, example));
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
