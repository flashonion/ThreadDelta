// Current records are for browsing only. This view never builds a checklist.
function currentView(pc, reasons) {
  const pick = $("pCurrentGroup"),
    filter = $("pCurrentFilter"),
    search = $("pCurrentSearch");
  const labels = {
    all: ["全部会话", "All chats"],
    both: ["两端一致", "Both agree"],
    archived: ["已归档", "Archived"],
    review: ["待核实", "Needs review"],
    desktop_only: ["仅桌面端", "Desktop only"],
    server_only: ["仅服务端", "Server only"],
    conflict: ["归属有疑问", "Conflicting or unclear"],
    missing: ["缺会话记录", "Missing thread row"],
    unassigned: ["无项目", "Unassigned"],
    blocked: ["需单独检查", "Check separately"],
  };
  const details = {
    both: [
      "两端记录和项目对应关系一致。",
      "The two stores agree on the project.",
    ],
    desktop_only: [
      "只有桌面记录显示了项目归属。",
      "Only the Desktop record links this ID to a project.",
    ],
    server_only: [
      "只有本地服务记录显示了项目归属。",
      "Only the local server links this ID to a project.",
    ],
    missing: reasons.noRow,
    conflict: [
      "记录冲突或映射不完整，无法确定唯一归属。",
      "Conflicting or incomplete records prevent a unique match.",
    ],
    unassigned: [
      "桌面端明确标为无项目，本地服务也没有分配。",
      "Desktop marks this ID as unassigned and the server shows no project.",
    ],
  };
  const label = (key) => t(...labels[key]);
  const perPage = 25;
  const stats = [
    ["Both", "both"],
    ["Review", "review"],
    ["Free", "unassigned"],
    ["Archive", "archived"],
  ];
  const review = (r) => !["both", "unassigned"].includes(r.status);
  const accepts = (r, key) =>
    key === "all" ||
    (key === "review"
      ? review(r)
      : key === "archived"
        ? !!r.archived
        : key === r.status);
  let report = null,
    titles = null,
    sample = false,
    page = 0,
    partial = "",
    manyHomes = false,
    hintGroup = null,
    clues = null,
    showHints = false,
    linked = new Map();
  function clear() {
    report = titles = hintGroup = clues = null;
    showHints = false;
    $("pFolderClues").hidden = true;
    $("pRootHints").textContent = $("pRootMessage").textContent = "";
    partial = "";
    manyHomes = false;
    $("pProjectOverview").open = false;
    $("pProjectFind").value = "";
    $("pProjectItems").replaceChildren();
    sample = false;
    page = 0;
    linked.clear();
    $("pCurrentReport").hidden = true;
    $("pCurrentMove").checked = false;
    $("pCurrentShare").open = false;
    $("pCurrentExample").hidden = true;
    $("pCurrentNav").hidden = true;
    $("pForgetTitles").hidden = true;
    countLink($("pCurrentCounts"), null);
    pick.replaceChildren();
    filter.replaceChildren();
    search.value = "";
    for (const id of [
      "Scope",
      "Heading",
      "Summary",
      "List",
      "Shown",
      "Page",
      "Origin",
      "Notice",
      ...stats.map((s) => s[0]),
    ])
      $("pCurrent" + id).replaceChildren();
  }
  function describe(g) {
    if (g.kind === "unassigned") return label("unassigned");
    if (g.kind === "unresolved") return t("项目待确认", "Unresolved project");
    const side = g.kind === "paired" ? "" : label(g.kind + "_only");
    return [
      g.name || g.serverName || t("未命名", "Untitled"),
      g.serverName && g.name ? g.serverName : "",
      ...g.roots,
      side,
    ]
      .filter(Boolean)
      .join(" · ");
  }
  function load(s, titleMap = null, demo = false) {
    report = CurrentProjects.inspect(s);
    sample = demo;
    titles = titleMap;
    manyHomes = !!s.multipleLocalMappings;
    partial = !s.hasServer
      ? "noServer"
      : !s.hasDesktop
        ? "desktop"
        : !s.hasMarkers
          ? "markers"
          : "";
    linked = new Map();
    for (const g of report.groups) {
      for (const row of g.rows) {
        if (!linked.has(row.id)) linked.set(row.id, []);
        linked.get(row.id).push(g);
      }
    }
    page = 0;
    $("pCurrentShare").open = false;
    render();
  }
  function describeRow(r) {
    const article = node("article", "");
    const tags = node("div", "", "currentBadges");
    tags.append(
      node("span", label(r.status), "pill " + (review(r) ? "" : "match")),
    );
    if (r.archived)
      tags.append(node("span", label("archived"), "pill archiveTag"));
    const body = node("div", "", "currentText");
    const title = titles?.get(r.id);
    if (title) body.append(node("bdi", title, "currentTitle"));
    body.append(node("code", r.id, "currentID"));
    const memberships = linked.get(r.id);
    for (const g of memberships) {
      const where = node("div", "", "currentWhere");
      if (memberships.length > 1) {
        const fromDesktop =
          r.desk &&
          (g.did === r.desk ||
            (!g.did && !g.sid && memberships.some((x) => x.sid === r.db)));
        where.append(
          node(
            "strong",
            (fromDesktop ? t("桌面端", "Desktop") : t("服务端", "Server")) +
              " · ",
          ),
        );
        where.append(
          node("bdi", describe(g)),
          node("code", " · " + (fromDesktop ? r.desk : r.db)),
        );
      } else where.append(node("bdi", describe(g)));
      body.append(where);
    }
    if (showHints) {
      const message = clues.shared.has(r.id)
        ? t("也匹配其他项目目录", "Also matches another project folder")
        : t("仅目录线索", "Folder clue only");
      body.append(node("div", message + " · " + r.cwd, "folderClue"));
    }
    const detail = node("details", "");
    detail.append(node("summary", t("查看归属依据", "Check the records")));
    detail.append(
      node(
        "p",
        r.status === "conflict" && !r.desk && !r.db
          ? t(
              "没有可核实的项目归属。工作目录只能提供线索。",
              "No confirmed project. A working folder alone cannot establish membership.",
            )
          : t(
              ...(reasons[r.reason] ||
                details[r.status] ||
                reasons.inconsistent),
            ),
      ),
    );
    const fields = node("dl", "");
    for (const [name, value] of [
      [t("工作目录", "Working folder"), r.cwd],
      [t("桌面项目 ID", "Desktop project ID"), r.desk],
      [t("服务端项目 ID", "Server project ID"), r.db],
      [
        t("无项目标记", "Unassigned marker"),
        r.marker === null
          ? t("缺少记录", "Unavailable")
          : r.marker
            ? t("有", "Present")
            : t("未见", "Not set"),
      ],
    ]) {
      fields.append(node("dt", name), node("dd", value || "—"));
    }
    detail.append(fields);
    body.append(detail);
    article.append(body, tags);
    return article;
  }
  function show(next = 0) {
    if (!report) return;
    const g = pick.value === "" ? null : report.groups[Number(pick.value)];
    if (g !== hintGroup) {
      hintGroup = g;
      clues = g ? CurrentProjects.folderHints(pc, report, g) : null;
      showHints = false;
    }
    const n = clues?.rows.length || 0;
    $("pFolderClues").hidden = n === 0;
    $("pRootHints").textContent = showHints
      ? t(
          "返回项目记录（" + g.rows.length + "）",
          "Back to project records (" + g.rows.length + ")",
        )
      : t("按工作目录找线索（" + n + "）", "Find folder clues (" + n + ")");
    $("pRootHints").setAttribute("aria-pressed", String(showHints));
    $("pRootMessage").textContent = showHints
      ? t(
          "以下会话只匹配工作目录，没有项目归属证据。它们不计入该项目。其中 " +
            clues.shared.size +
            " 条也匹配其他项目的目录。",
          "These chats match the folder only. They do not count as project members. " +
            clues.shared.size +
            " also match another project's folders.",
        )
      : t(
          "有会话在这个目录下工作过，未找到明确归属。",
          "Some chats used this folder without a recorded project.",
        );
    const source = showHints ? clues.rows : g ? g.rows : report.rows;
    const term = search.value.trim().toLowerCase();
    const contains = (s) => s?.toLowerCase().includes(term);
    const groupHits = new Set();
    if (term)
      for (const group of report.groups)
        if (
          [
            group.name,
            group.serverName,
            group.did,
            group.sid,
            ...group.roots,
          ].some(contains)
        )
          groupHits.add(group);
    const counts = { both: 0, review: 0, unassigned: 0, archived: 0 };
    const visible = [];
    for (const r of source) {
      if (
        term &&
        ![r.id, r.cwd, r.desk, r.db, titles?.get(r.id)].some(contains) &&
        !linked.get(r.id).some((x) => groupHits.has(x))
      )
        continue;
      if (r.archived) counts.archived++;
      counts[review(r) ? "review" : r.status]++;
      if (accepts(r, filter.value)) visible.push(r);
    }
    for (const [id, key] of stats) {
      const btn = $("pCurrent" + id);
      btn.disabled = key === "archived" && report.archived === null;
      btn.replaceChildren(
        node("b", btn.disabled ? "—" : String(counts[key])),
        node("span", label(key)),
      );
      btn.setAttribute("aria-pressed", String(filter.value === key));
    }
    $("pCurrentOrigin").hidden = !g;
    $("pCurrentOrigin").textContent = g
      ? [describe(g), g.did, g.sid].filter(Boolean).join("  ·  ")
      : "";
    $("pCurrentClear").disabled = !g && !search.value && filter.value === "all";
    const pages = Math.ceil(visible.length / perPage);
    page = Math.max(0, Math.min(next, pages - 1));
    const start = page * perPage;
    $("pCurrentShown").textContent = t(
      "显示 " + visible.length + " 条，范围内共 " + source.length + " 条",
      "Showing " + visible.length + " of " + source.length + " IDs",
    );
    const list = $("pCurrentList");
    list.replaceChildren(
      ...visible.slice(start, start + perPage).map(describeRow),
    );
    if (!visible.length)
      list.append(
        node(
          "p",
          source.length
            ? t(
                "没有匹配的记录。请调整筛选条件。",
                "No matches. Try clearing the filters.",
              )
            : t(
                "这份副本中没有该范围的会话记录。",
                "No chat records in this selection.",
              ),
          "currentEmpty",
        ),
      );
    $("pCurrentNav").hidden = pages <= 1;
    $("pCurrentPage").textContent = (pages ? page + 1 : 0) + " / " + pages;
    $("pCurrentPrev").disabled = !page;
    $("pCurrentNext").disabled = page + 1 >= pages;
  }
  function projectRows() {
    const list = $("pProjectItems");
    list.replaceChildren();
    if (!report) return;
    const term = $("pProjectFind").value.trim().toLowerCase();
    for (const [i, g] of report.groups.entries()) {
      if (!g.did && !g.sid) continue;
      const line = pick.options[i + 1].text;
      if (
        term &&
        ![line, g.did, g.sid].some((x) => x?.toLowerCase().includes(term))
      )
        continue;
      const row = node("div", "", "projectLine");
      const open = (status) => {
        showHints = false;
        pick.value = String(i);
        filter.value = status;
        search.value = "";
        $("pProjectOverview").open = false;
        show();
        pick.focus();
        pick.scrollIntoView({ block: "center" });
      };
      const all = node("button", "", "openProject");
      all.append(node("bdi", line));
      all.onclick = () => open("all");
      row.append(all);
      const n = g.rows.filter((r) => r.archived).length;
      if (n) {
        const archive = node(
          "button",
          t("已归档 " + n, n + " archived"),
          "openArchived",
        );
        archive.setAttribute("aria-label", archive.textContent + " · " + line);
        archive.onclick = () => open("archived");
        row.append(archive);
      }
      list.append(row);
    }
    if (!list.childElementCount)
      list.append(node("p", t("未找到项目。", "No matching projects."), "sub"));
  }
  $("pProjectFind").oninput = projectRows;
  $("pProjectOverview").ontoggle = () => {
    if ($("pProjectOverview").open) projectRows();
    else $("pProjectItems").replaceChildren();
  };
  function render() {
    if (!report) return;
    $("pCurrentReport").hidden = false;
    $("pCurrentExample").hidden = !sample;
    $("pCurrentScope").textContent = sample
      ? t("模拟数据 · 查看当前会话", "SYNTHETIC DATA · CURRENT CHATS")
      : t("仅查看 B · 本地只读", "CURRENT COPY · READ ONLY");
    const projects = report.groups.filter((g) => g.did || g.sid);
    $("pCurrentHeading").textContent = t(
      report.rows.length + " 条会话记录 · " + projects.length + " 个项目条目",
      report.rows.length +
        " chat IDs · " +
        projects.length +
        " project " +
        (projects.length === 1 ? "entry" : "entries"),
    );
    const { counts, archived } = report;
    $("pCurrentSummary").textContent = countLink($("pCurrentCounts"), {
      format: "ThreadDelta/current-counts-1",
      demo: sample,
      total: report.rows.length,
      archived,
      counts,
    });
    const previous = pick.value,
      status = filter.value || "all";
    pick.replaceChildren(
      new Option(
        t("全部项目和未分配记录", "All projects and unassigned records"),
        "",
      ),
    );
    const seen = new Map();
    for (const g of report.groups) {
      const line = describe(g);
      seen.set(line, (seen.get(line) || 0) + 1);
    }
    for (const [i, g] of report.groups.entries()) {
      const line = describe(g);
      const suffix = seen.get(line) > 1 ? " · " + (g.did || g.sid) : "";
      pick.add(
        new Option(line + suffix + "  (" + g.rows.length + ")", String(i)),
      );
    }
    pick.value = previous;
    $("pProjectOverview").hidden = !projects.length;
    $("pProjectSearch").hidden =
      projects.length < 6 && !$("pProjectFind").value;
    if ($("pProjectOverview").open) projectRows();
    filter.replaceChildren(
      ...Object.keys(labels).map((k) => new Option(label(k), k)),
    );
    filter.querySelector('[value="archived"]').disabled = archived === null;
    filter.value = status === "archived" && archived === null ? "all" : status;
    search.placeholder = t(
      titles?.size ? "标题、ID 或目录" : "会话 ID、项目或目录",
      titles?.size ? "Title, ID or folder" : "Chat ID, project or folder",
    );
    $("pForgetTitles").hidden = !titles || sample;
    const notes = [];
    if (archived === null)
      notes.push(
        t(
          "这份副本没有归档字段，归档数量未知。",
          "Archive status is unavailable in this copy. The archived total is unknown.",
        ),
      );
    if (manyHomes) notes.push(t(...reasons.manyHomes));
    if (partial)
      notes.push(
        partial === "desktop"
          ? t(
              "缺少桌面端记录，无法核实两端归属。",
              "Desktop records are missing. Only the server can be inspected.",
            )
          : t(...reasons[partial]),
      );
    if (titles && !sample)
      notes.push(
        titles.size
          ? t(
              "当前显示本机标题。清除标题后可继续按 ID 查找。",
              "Local titles are visible. Clear them to return to ID search.",
            )
          : t(
              "未找到可显示的标题，仍能按 ID 查看。",
              "No usable titles found. Search by ID instead.",
            ),
      );
    $("pCurrentNotice").hidden = !notes.length;
    $("pCurrentNotice").textContent = notes.join(" ");
    show(page);
  }
  function demo() {
    const k = pc.keys,
      moved = $("pCurrentMove").checked;
    const project = (id, name, root) => ({ id, name, rootPaths: [root] });
    const groups = [
      project("original", "Atlas", "/Work/Atlas"),
      project("other", "Atlas", "/Notes/Atlas"),
      project("third", "Archive tools", "/Work/Tools"),
    ];
    const pairs = Object.fromEntries(
      groups.map((g) => [g.id, "server-" + g.id]),
    );
    const assigned = {},
      threads = [],
      names = new Map();
    const entries = [
      ["brief", "original", "original", "Project brief", "项目概览"],
      [
        "draft",
        moved ? "other" : "original",
        moved ? "other" : "original",
        "Archived draft",
        "已归档的初稿",
      ],
      ["todo", "original", "original", "Next steps", "待办清单"],
      ["tools", "third", null, "Meeting notes", "会议记录"],
      ["free", null, null, "Unassigned idea", "未分配的想法"],
    ];
    for (const [key, did, sid, english, chinese] of entries) {
      const id = "sample-" + key;
      if (did) assigned[id] = { projectKind: "local", projectId: did };
      names.set(id, t(chinese, english));
      threads.push({
        id,
        cwd:
          key === "tools"
            ? "/Work/Tools"
            : key === "free"
              ? "/Work/Atlas/Research"
              : "/Work/Atlas",
        projectId: sid ? pairs[sid] : null,
        child: false,
        archived: key === "draft",
      });
    }
    const data = pc.read({
      format: pc.FORMAT,
      desktop: {
        [k.local]: Object.fromEntries(groups.map((g) => [g.id, g])),
        [k.map]: { local: pairs },
        [k.assigned]: assigned,
        [k.free]: ["sample-free"],
      },
      server: {
        projects: groups.map((g) => ({ ...g, id: pairs[g.id] })),
        threads,
      },
    });
    load(data, names, true);
  }
  $("pRootHints").onclick = () => {
    if (!clues?.rows.length) return;
    showHints = !showHints;
    filter.value = "all";
    search.value = "";
    show();
  };
  pick.onchange = () => {
    if (showHints) {
      filter.value = "all";
      search.value = "";
    }
    showHints = false;
    show();
  };
  filter.onchange = search.oninput = () => show();
  for (const [id, key] of stats)
    $("pCurrent" + id).onclick = () => {
      filter.value = filter.value === key ? "all" : key;
      show();
    };
  $("pCurrentClear").onclick = () => {
    pick.value = "";
    filter.value = "all";
    search.value = "";
    show();
  };
  $("pCurrentPrev").onclick = () => show(page - 1);
  $("pCurrentNext").onclick = () => show(page + 1);
  $("pCurrentMove").onchange = demo;
  $("pForgetTitles").onclick = () => {
    titles?.clear();
    titles = null;
    search.value = "";
    render();
  };
  return { load, clear, demo, render, active: () => !!report };
}
