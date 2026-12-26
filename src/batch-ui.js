// Small, counts-only reports are native download links. Private exports
// stay out of links and use the separate, on-demand Blob path.
function countLink(anchor, data) {
  const text = data ? JSON.stringify(data, null, 2) : "";
  anchor.hidden = !text;
  if (text)
    anchor.href =
      "data:application/json;charset=utf-8," + encodeURIComponent(text);
  else anchor.removeAttribute("href");
  return text;
}

// Recheck historical lists in memory. Never pass these matched folders to a restore.
function batchView(pc, reasons) {
  const size = 10;
  let result = null,
    demo = false,
    matching = false,
    page = 0,
    groups = [];
  const search = $("pBatchSearch"),
    archived = $("pArchived"),
    issues = $("pBatchProblems");
  const matches = (s, q) => s.toLowerCase().includes(q);
  const verified = (row) => row.status === "verified";
  function clear() {
    result = null;
    groups = [];
    page = 0;
    demo = false;
    matching = false;
    $("pBatchReport").hidden = true;
    countLink($("pBatchCounts"), null);
    $("pCopyStatus").textContent = "";
    $("pArchiveFilter").hidden = true;
    $("pArchiveLabel").textContent = "";
    $("pBatchList").replaceChildren();
    $("pBatchInline").open = false;
    for (const field of [
      "Heading",
      "Note",
      "Scope",
      "Shown",
      "Page",
      "Summary",
    ])
      $("pBatch" + field).textContent = "";
    search.value = "";
    archived.checked = issues.checked = $("pSwap").checked = false;
  }
  function run(a, b, sample = false, identical = false) {
    matching = identical;
    result = ProjectBatch.compare(pc, a, b);
    groups = result.groups
      .map((g) => {
        const rows = [...g.rows].sort(
          (x, y) =>
            Number(verified(x)) - Number(verified(y)) ||
            x.id.localeCompare(y.id),
        );
        const good = rows.filter(verified).length;
        const archivedCount = rows.filter((r) => r.archived).length;
        return {
          ...g,
          rows,
          good,
          archivedCount,
          review: good !== rows.length || !!g.extras,
        };
      })
      .sort(
        (x, y) =>
          Number(y.review) - Number(x.review) || y.rows.length - x.rows.length,
      );
    demo = sample;
    page = 0;
    search.value = "";
    archived.checked = issues.checked = false;
    $("pCopyStatus").textContent = "";
    render();
  }
  function item(g, q) {
    const p = g.original;
    const detail = node("details", "");
    const summary = node("summary", "");
    const label = node(
      "span",
      p.name || p.id || t("原项目待核实", "Unknown earlier project"),
    );
    label.append(node("span", p.rootPaths.join("  ·  "), "sub"));
    if (g.archivedCount)
      label.append(
        node(
          "span",
          t("已归档 " + g.archivedCount + " 条", g.archivedCount + " archived"),
          "sub archiveTag",
        ),
      );
    if (g.extras)
      label.append(
        node(
          "span",
          t(
            "另有关联 ID " + g.extras + " 条，可能包含新会话",
            g.extras === 1
              ? "1 additional ID, possibly a newer chat"
              : g.extras + " additional IDs, possibly newer chats",
          ),
          "sub alertCount",
        ),
      );
    summary.append(
      label,
      node(
        "span",
        g.good + " / " + g.rows.length,
        "pill" + (g.review ? "" : " match"),
      ),
    );
    detail.append(summary);
    function expand() {
      if (!detail.open || detail.children.length > 1) return;
      const body = node("div", "");
      const linked = g.target;
      if (linked) {
        body.append(
          node(
            "p",
            t("当前项目  ", "Current project  ") +
              (linked.name || linked.id) +
              "  ·  " +
              linked.rootPaths.join("  ·  "),
          ),
        );
        body.append(
          node(
            "p",
            t("早期 ID  ", "Earlier ID  ") +
              p.id +
              t("    当前 ID  ", "    Current ID  ") +
              linked.id,
            "sub",
          ),
        );
      }
      const candidates = archived.checked
        ? g.rows.filter((r) => r.archived)
        : g.rows;
      const ids = q ? candidates.filter((row) => matches(row.id, q)) : [];
      const exceptions = candidates.filter((r) => !verified(r));
      let rows = ids.length
        ? ids
        : archived.checked || !exceptions.length
          ? candidates
          : exceptions;
      if (!archived.checked && !ids.length && exceptions.length && g.good) {
        const toggle = node("button", "", "link");
        const setText = () => {
          toggle.textContent =
            rows === exceptions
              ? t(
                  "显示全部 " + g.rows.length + " 条",
                  "Show all " + g.rows.length + " IDs",
                )
              : t("仅看待核实项", "Show exceptions only");
        };
        setText();
        toggle.onclick = () => {
          rows = rows === exceptions ? g.rows : exceptions;
          offset = 0;
          body.querySelectorAll(".inspect").forEach((e) => e.remove());
          setText();
          draw();
        };
        body.append(toggle);
      }
      const more = node("button", t("显示更多会话", "Show more chats"), "link");
      let offset = 0;
      function draw() {
        more.remove();
        for (const r of rows.slice(offset, offset + 25)) {
          const entry = node(
            "div",
            "",
            verified(r) ? "inspect good" : "inspect",
          );
          const message = r.actual
            ? t(
                "两份记录均指向另一个项目  ",
                "Both records point to another project  ",
              ) + [r.actual.name, ...r.actual.rootPaths].join(" · ")
            : verified(r)
              ? t("两端一致", "Both records agree")
              : t(...reasons[r.reason]);
          entry.append(node("code", r.id));
          if (r.archived)
            entry.append(
              node(
                "small",
                t("当前已归档", "Currently archived"),
                "archiveTag",
              ),
            );
          entry.append(node("p", message));
          body.append(entry);
        }
        offset += 25;
        if (offset < rows.length) body.append(more);
      }
      more.onclick = draw;
      draw();
      detail.append(body);
    }
    detail.ontoggle = expand;
    if (
      q &&
      g.rows.some(
        (row) => (!archived.checked || row.archived) && matches(row.id, q),
      )
    ) {
      detail.open = true;
      expand();
    }
    return detail;
  }
  function show(pageNumber) {
    if (!result) return;
    const q = search.value.trim().toLowerCase();
    const visible = groups.filter(
      (g) =>
        (!issues.checked || g.review) &&
        (!archived.checked || g.archivedCount) &&
        (!q ||
          [
            g.original.name,
            g.original.id,
            g.target?.name || "",
            g.target?.id || "",
            ...g.original.rootPaths,
          ].some((s) => matches(s, q)) ||
          g.rows.some(
            (r) => (!archived.checked || r.archived) && matches(r.id, q),
          )),
    );
    page = Math.max(
      0,
      Math.min(pageNumber, Math.ceil(visible.length / size) - 1),
    );
    $("pBatchShown").textContent =
      visible.length + " / " + groups.length + t(" 组", " groups");
    $("pBatchList").replaceChildren(
      ...visible.slice(page * size, (page + 1) * size).map((g) => item(g, q)),
    );
    if (!visible.length && result.total)
      $("pBatchList").append(
        node(
          "p",
          t(
            "无匹配项目，请检查筛选条件。",
            "No matching groups. Check your filters.",
          ),
        ),
      );
    $("pBatchPages").hidden = visible.length <= size;
    $("pBatchPage").textContent =
      page + 1 + " / " + Math.ceil(visible.length / size);
    $("pBatchPrev").disabled = !page;
    $("pBatchNext").disabled = (page + 1) * size >= visible.length;
  }
  function render() {
    if (!result) return;
    $("pBatchReport").hidden = false;
    $("pBatchExample").hidden = !demo;
    const n = groups.filter((g) => g.review).length;
    $("pBatchScope").textContent =
      (demo ? t("模拟数据", "SYNTHETIC DATA") : t("只读复核", "READ ONLY")) +
      "  ·  " +
      groups.length +
      t(" 个早期归属组", " historical groups");
    $("pBatchHeading").textContent = result.total
      ? result.verified +
        " / " +
        result.total +
        t(" 条原归属已核实", " earlier memberships verified")
      : t("没有可核实的早期归属", "No earlier memberships to verify");
    const nArchived = groups.reduce((sum, g) => sum + g.archivedCount, 0);
    $("pArchiveFilter").hidden = !nArchived;
    $("pArchiveLabel").textContent = t(
      "只看当前已归档的 " + nArchived + " 条",
      "Archived only (" + nArchived + ")",
    );
    $("pCopyCounts").hidden = !result.total;
    $("pBatchInline").hidden = !result.total;
    $("pBatchSummary").textContent = countLink(
      $("pBatchCounts"),
      result.total ? counts() : null,
    );
    $("pBatchNote").classList.toggle("ok", !matching && !n && result.total > 0);
    $("pBatchNote").textContent = !result.total
      ? t(
          "请换一份有明确项目归属的早期备份。仅凭目录无法判断原归属。",
          "Choose an earlier backup with explicit assignments. Paths alone cannot establish membership.",
        )
      : (n
          ? t(
              n + " 组需要核实，展开查看原因。",
              n +
                (n === 1 ? " group" : " groups") +
                " to review. Expand a row for details. ",
            )
          : t(
              "两份本地记录均指向预期项目。",
              "Both local stores agree for the listed IDs. ",
            )) +
        t(
          "只核对早期有归属的会话。还请在 Codex 里打开重要会话确认。",
          "Only previously assigned chats are checked. Open important chats in Codex to confirm.",
        );
    if (nArchived)
      $("pBatchNote").textContent += t(
        "其中 " + nArchived + " 条在当前记录中已归档，可能不会显示在侧栏。",
        " The current backup marks " +
          nArchived +
          (nArchived === 1 ? " chat" : " chats") +
          " as archived. Check the archive if you can’t find them in the sidebar.",
      );
    if (matching)
      $("pBatchNote").textContent =
        t(
          "A 和 B 的记录相同。请再确认 B 的备份时间。",
          "A and B have matching records. Double-check when B was taken. ",
        ) + $("pBatchNote").textContent;
    search.placeholder = t(
      "搜索目录、项目或会话 ID",
      "Find folder, project or chat ID",
    );
    search.setAttribute("aria-label", search.placeholder);
    show(page);
  }
  function counts() {
    return {
      format: "ThreadDelta/batch-counts-1",
      demo,
      projects: groups.length,
      total: result.total,
      counts: result.counts,
    };
  }
  $("pCopyCounts").onclick = async () => {
    if (!result?.total) return;
    const active = result;
    const output = $("pBatchSummary");
    const status = $("pCopyStatus");
    try {
      await navigator.clipboard.writeText(output.textContent);
      if (active === result)
        status.textContent = t(
          "已复制统计，不含 ID 和路径。",
          "Copied counts without IDs or paths.",
        );
    } catch {
      if (active !== result) return;
      $("pBatchInline").open = true;
      output.focus();
      window.getSelection()?.selectAllChildren(output);
      status.textContent = t(
        "已选中统计，请按 ⌘C 或 Ctrl+C 复制。",
        "Counts selected. Press ⌘C or Ctrl+C to copy.",
      );
    }
  };
  for (const [control, other] of [
    [archived, issues],
    [issues, archived],
  ])
    control.onchange = () => {
      if (control.checked) other.checked = false;
      show(0);
    };
  search.oninput = () => show(0);
  $("pBatchPrev").onclick = () => show(page - 1);
  $("pBatchNext").onclick = () => show(page + 1);

  function fixture(after, swap = false) {
    const k = pc.keys;
    const local = {},
      assigned = {},
      map = {},
      projects = [],
      threads = [];
    [62, 16, 43, ...Array(33).fill(3)].forEach((count, i) => {
      const name =
        i === 0 || i === 3
          ? "Atlas"
          : i === 1
            ? "Cedar"
            : i === 2
              ? "Field notes"
              : "Project " + (i + 1);
      const rootPaths = [
        (i === 3 ? "/Users/example/Documents/ChatGPT/" : "/Users/example/") +
          name,
      ];
      const prefix = after && i < 3 ? "rebuilt-" : "original-";
      const id = prefix + i,
        sid = "server-" + id;
      local[id] = { id, name, rootPaths };
      map[id] = sid;
      projects.push({ id: sid, name, rootPaths });
      for (let j = 0; j < count; j++) {
        const key = "sample-" + i + "-" + String(j + 1).padStart(2, "0");
        const pid = swap && !j && i < 2 ? prefix + (1 - i) : id;
        assigned[key] = { projectKind: "local", projectId: pid };
        threads.push({
          id: key,
          projectId: "server-" + pid,
          cwd: rootPaths[0],
          child: false,
          archived: after && i === 0 && j >= 59,
        });
      }
    });
    return pc.read({
      format: pc.FORMAT,
      desktop: {
        [k.local]: local,
        [k.map]: { local: map },
        [k.assigned]: assigned,
        [k.free]: [],
      },
      server: { projects, threads },
    });
  }
  function example() {
    run(fixture(false), fixture(true, $("pSwap").checked), true);
  }
  $("pSwap").onchange = example;
  return { clear, run, render, example };
}
