// Only fixed example states reach the renderer. Never render URL text as markup.
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const icon = (name) =>
    '<svg aria-hidden="true"><use href="#icon-' + name + '"/></svg>';
  const repo = "https://github.com/flashonion/ThreadDelta";
  const hosted = ["https:", "http:"].includes(location.protocol);
  function language() {
    const lang = new URLSearchParams(location.search).get("lang");
    return lang === "zh" || (lang !== "en" && /^zh/i.test(navigator.language));
  }
  let chinese = language();
  const t = (en, zh) => (chinese ? zh : en);
  const scenes = ["hidden", "swap", "lost"];
  const current = () =>
    scenes.find((k) => location.hash === "#" + k) || "hidden";
  let active = current();
  let showArchived = false,
    moved = false,
    swapped = true,
    stage = "lost";
  let shareTimer,
    shareRequest = 0;
  const names = {
    "TD-101": ["Release notes", "发布说明"],
    "TD-102": ["Backup checklist", "备份清单"],
    "TD-103": ["First draft", "第一版草稿"],
    "TD-104": ["Meeting notes", "会议记录"],
    "TD-105": ["Research links", "研究资料"],
  };
  function set(id, text) {
    const el = $(id);
    (el.querySelector("span") || el).textContent = text;
  }
  function labels() {
    document.documentElement.lang = chinese ? "zh-CN" : "en";
    document.title = t(
      "ThreadDelta · Try a Codex project check",
      "ThreadDelta · 体验 Codex 会话核对",
    );
    set("lang", t("中文", "English"));
    set("get", t("Offline app", "离线版"));
    set("tag", t("Interactive demo", "在线体验"));
    set("heroTitle", t("Where did my chats go?", "我的会话去哪了？"));
    set(
      "lead",
      t(
        "Try three Codex project checks with sample data. No account or files needed.",
        "用模拟数据试试三种 Codex 会话核对。无需注册、安装或上传文件。",
      ),
    );
    set("case-hidden", t("Find a chat", "找会话"));
    set("case-swap", t("Check a restore", "查错放"));
    set("case-lost", t("Try undo", "试回滚"));
    set("safe", t("Sample data only", "仅用模拟数据"));
    set("reset", t("Reset", "重置"));
    if (active === "lost") {
      set("nextTitle", t("Before a real restore", "实际恢复前先核对"));
      set(
        "nextText",
        t(
          "Quit Codex, keep a full backup and check a separate copy with the read-only HTML. The experimental Windows assistant writes to two databases when you restore or undo.",
          "完全退出 Codex，保留完整备份，先用离线网页只读核对副本。Windows 助手的恢复和撤销属于实验功能，会修改两份数据库。",
        ),
      );
      set("guide", t("Restore and undo guide", "查看恢复与撤销步骤"));
      $("guide").href =
        repo +
        "/blob/main/RECOVERY.md#" +
        t("recover-a-missing-project", "恢复项目归属");
    } else if (active === "swap") {
      set("nextTitle", t("Check your own restore", "复核自己的恢复结果"));
      set(
        "nextText",
        t(
          "Quit Codex and keep a full backup. Open the offline HTML in desktop Chrome or Edge. Under Project membership, select the earlier copy in A and the current copy in B.",
          "完全退出 Codex 并保留完整备份。在电脑上用 Chrome 或 Edge 打开离线网页，点「项目归属」，A 选早期副本，B 选当前副本。",
        ),
      );
      set("guide", t("Compare two copies", "如何复核两个副本"));
      $("guide").href =
        repo +
        "/blob/main/PROJECT-CHECK.md#" +
        t("recheck-all-projects", "用网页复核所有项目");
    } else {
      set("nextTitle", t("Find a chat in your backup", "在自己的备份中找会话"));
      set(
        "nextText",
        t(
          "Quit Codex and keep a full backup. Open the offline HTML in desktop Chrome or Edge. Under Project membership, leave A empty and choose a separate copy in B.",
          "完全退出 Codex 并保留完整备份。在电脑上用 Chrome 或 Edge 打开离线网页，点「项目归属」，A 留空，B 选另做的当前副本。",
        ),
      );
      set("guide", t("Prepare a copy", "如何准备副本"));
      $("guide").href =
        repo +
        "/blob/main/PROJECT-CHECK.md#" +
        t("browse-current-chats", "只查当前会话");
    }
    set("downloadApp", t("Download read-only HTML", "下载只读核对网页"));
    set(
      "ask",
      t(
        "Did the result make sense? A sentence helps.",
        "结果看明白了吗？欢迎留一句试用感受。",
      ),
    );
    set("feedback", t("Give feedback on GitHub", "在 GitHub 反馈"));
    $("shareText").setAttribute("aria-label", t("Demo link", "试用链接"));
  }
  function intro(title, detail, high, caption, ok = false) {
    return (
      '<div class="scene-head"><div><h2 id="case-title">' +
      title +
      "</h2><p>" +
      detail +
      '</p></div><div class="stat ' +
      (ok ? "ok" : "") +
      '"><strong>' +
      high +
      "</strong><span>" +
      caption +
      "</span></div></div>"
    );
  }
  function button(id, mark, label, secondary = false) {
    return (
      '<button id="' +
      id +
      '" class="' +
      (secondary ? "outline" : "primary") +
      '">' +
      icon(mark) +
      label +
      "</button>"
    );
  }
  function task(message, buttons, success = false) {
    return (
      '<div class="task ' +
      (success ? "done" : "") +
      '"><p>' +
      message +
      '</p><div class="task-actions">' +
      buttons +
      "</div></div>"
    );
  }
  function hidden() {
    const report = TrialCases.hidden(moved);
    const visible = report.total - (showArchived ? 0 : report.archived);
    const box = report.groups
      .map((g) => {
        const list = g.rows.filter((r) => showArchived || !r.archived);
        const rows = list
          .map(
            (r) =>
              '<li class="chat ' +
              (r.archived ? "found" : "") +
              '">' +
              icon(r.archived ? "archive" : "chat") +
              "<span>" +
              t(...names[r.id]) +
              "</span>" +
              (r.archived
                ? "<small>" + t("Archived", "已归档") + "</small>"
                : "") +
              "<code>" +
              r.id +
              "</code></li>",
          )
          .join("");
        return (
          '<section class="folder" data-root="' +
          g.root +
          '"><div class="folderHead">' +
          icon("folder") +
          "<strong>" +
          g.name +
          "</strong><code>" +
          g.root +
          "</code></div><ul>" +
          rows +
          "</ul></section>"
        );
      })
      .join("");
    const heading = intro(
      t("One chat is missing from the sidebar", "侧栏怎么少了一条会话？"),
      t(
        "Two projects share the name Atlas. Your backup has five chats. Check the archive to find the draft.",
        "两个项目都叫 Atlas。备份里有五条会话，试着从归档里找出那份草稿。",
      ),
      visible + " / " + report.total,
      t("chats visible", "可见会话"),
      showArchived,
    );
    const record = report.groups.find((g) => g.rows.some((r) => r.archived));
    const chat = record.rows.find((r) => r.archived);
    const where = "<code>" + record.root + "</code>",
      cwd = "<code>" + chat.cwd + "</code>";
    const note = !showArchived
      ? t(
          "An archived chat can still belong to a project.",
          "会话归档后，仍然可以属于原来的项目。",
        )
      : moved
        ? t(
            "The draft now belongs to " +
              where +
              ". Its working folder is still " +
              cwd +
              ".",
            "草稿已移入 " + where + "，工作目录仍是 " + cwd + "。",
          )
        : t(
            "Found the draft in " +
              where +
              ". Move it and check what happens to its working folder.",
            "在 " + where + " 找到了草稿。移动它，看看工作目录会不会跟着变。",
          );
    const buttons = showArchived
      ? button("archive", "archive", t("Hide archived", "隐藏归档"), true) +
        button(
          "move",
          "swap",
          moved
            ? t("Move back", "移回原项目")
            : t("Move to other Atlas", "移到另一个 Atlas"),
        )
      : button("archive", "archive", t("Show archived", "显示已归档会话"));
    return (
      heading +
      '<div class="folders">' +
      box +
      "</div>" +
      task(note, buttons, showArchived)
    );
  }
  function swap() {
    const result = TrialCases.swap(swapped);
    const ok = result.verified === result.total;
    const heading = intro(
      t("The counts match. Do the chats?", "数量对了，会话也放对了吗？"),
      t(
        "Compare 121 restored chats and 99 unchanged chats across 36 projects. Both Atlas folders have the expected count.",
        "36 个项目中，121 条会话刚恢复，99 条未变。两个 Atlas 的会话数都对得上。",
      ),
      result.verified + " / " + result.total,
      t("IDs verified", "归属一致"),
      ok,
    );
    const cards = result.groups
      .slice(0, 2)
      .map((g) => {
        const bad = result.errors.find((r) => r.expected === g.root);
        const line = bad
          ? '<div class="mismatch"><b>' +
            t(...names[bad.id]) +
            "</b> <code>" +
            bad.id +
            "</code><p>" +
            t("Found in ", "实际出现在 ") +
            "<code>" +
            bad.actual +
            "</code></p></div>"
          : '<div class="match">' +
            icon("check") +
            t(
              "All " + g.total + " chats match",
              g.total + " 条会话归属全部一致",
            ) +
            "</div>";
        return (
          '<section class="folder"><div class="folderHead">' +
          icon("folder") +
          "<strong>" +
          g.name +
          "</strong><code>" +
          g.root +
          "</code></div>" +
          '<div class="compare"><div class="pair"><span>' +
          t("Correct chats", "归属正确") +
          "</span><b>" +
          g.verified +
          " / " +
          g.total +
          "</b></div>" +
          line +
          "</div></section>"
        );
      })
      .join("");
    return (
      heading +
      '<div class="folders">' +
      cards +
      "</div>" +
      task(
        ok
          ? t(
              "All 220 IDs now match their earlier projects.",
              "220 条会话均已回到原来的项目。",
            )
          : t(
              "Two chats traded places. Their IDs reveal the swap.",
              "两条会话互换了位置，逐条核对 ID 才能发现。",
            ),
        ok
          ? button("fix", "swap", t("Swap again", "再次互换"), true)
          : button(
              "fix",
              "check",
              t("Correct both and recheck", "纠正两条并复核"),
            ),
        ok,
      )
    );
  }
  function lost() {
    const report = TrialCases.lost(stage);
    const restored = stage === "restored",
      undone = stage === "undone";
    const heading = intro(
      t("Restore 39 chats, then undo", "试着恢复 39 条会话，再撤销"),
      t(
        "An earlier backup lists 39 chats in Atlas. Their records survived, but the project links disappeared.",
        "旧备份记录了 Atlas 下的 39 条会话。会话记录还在，项目关联却丢了。",
      ),
      report.verified + " / " + report.total,
      t("links verified", "已核实的关联"),
      restored,
    );
    const cells = report.ids
      .map(
        (id) =>
          "<li><span>" +
          id +
          "</span>" +
          icon(restored ? "check" : "chat") +
          "</li>",
      )
      .join("");
    const status = restored
      ? t("Back in Atlas", "已回到 Atlas")
      : t("Unassigned", "无项目");
    const caption = undone
      ? t(
          "Undo complete. The 39 chats are unassigned again. Their records are intact.",
          "已撤销。39 条会话再次显示为无项目，记录仍在。",
        )
      : restored
        ? t(
            "All 39 chats are back in Atlas. Try undoing this batch.",
            "39 条会话已回到 Atlas。试试撤销这次恢复。",
          )
        : t(
            "Rehearse the change here. Your own files stay untouched.",
            "在示例里演练恢复，操作只影响这批模拟记录。",
          );
    return (
      heading +
      '<section class="folder"><div class="folderHead">' +
      icon("folder") +
      "<strong>Atlas</strong><code>/Work/Atlas</code></div>" +
      '<div class="gridBody ' +
      (restored ? "linked" : "") +
      '"><div class="pair"><span>' +
      status +
      "</span><b>" +
      (restored ? report.verified : report.detached) +
      "</b></div>" +
      '<ul class="cells">' +
      cells +
      "</ul><p>" +
      t(
        "Each cell is one sample chat. Two unrelated chats stay untouched.",
        "每格代表一条模拟会话。另外两条无关会话保持原样。",
      ) +
      "</p></div></section>" +
      task(
        caption,
        restored
          ? button("undo", "return", t("Undo this batch", "撤销这一批"))
          : button("restore", "check", t("Simulate restore", "模拟恢复")),
        restored,
      )
    );
  }
  function clearShare() {
    ++shareRequest;
    clearTimeout(shareTimer);
    set("share", t("Copy link", "复制链接"));
    $("shareBox").hidden = true;
    $("shareText").value = "";
  }
  function render(focus) {
    clearShare();
    labels();
    for (const key of scenes)
      $("case-" + key).setAttribute("aria-pressed", String(active === key));
    $("result").innerHTML = { hidden, swap, lost }[active]();
    $("live").textContent =
      $("result").querySelector(".stat").innerText +
      " · " +
      $("result").querySelector(".task p").innerText;
    if (focus && $(focus)) {
      $(focus).focus({ preventScroll: true });
      // Revealing an archived row also adds a second action on narrow screens.
      const next = focus === "archive" && showArchived ? $("move") : $(focus);
      next.scrollIntoView({ block: "nearest" });
    }
  }
  function reset() {
    if (active === "hidden") showArchived = moved = false;
    if (active === "swap") swapped = true;
    if (active === "lost") stage = "lost";
    render();
  }
  $("reset").onclick = reset;
  $("lang").onclick = () => {
    chinese = !chinese;
    if (hosted) {
      const url = new URL(location.href);
      url.searchParams.set("lang", chinese ? "zh" : "en");
      history.replaceState(null, "", url);
    }
    render();
  };
  $("tabs").onclick = (e) => {
    const tab = e.target.closest("button");
    if (!tab || active === tab.dataset.case) return;
    active = tab.dataset.case;
    location.hash = active;
    render();
  };
  function followHistory() {
    // Back/Forward can restore a different query without firing hashchange.
    const nextLanguage = hosted ? language() : chinese;
    const next = location.hash === "#offline" ? active : current();
    if (active === next && chinese === nextLanguage) return;
    active = next;
    chinese = nextLanguage;
    render();
  }
  window.addEventListener("popstate", followHistory);
  window.addEventListener("hashchange", followHistory);
  $("get").onclick = (event) => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey)
      return;
    // Visiting the download instructions should not replace the example URL.
    event.preventDefault();
    $("offline").focus({ preventScroll: true });
    $("offline").scrollIntoView({ block: "start" });
  };
  $("result").onclick = (e) => {
    const key = e.target.closest("button")?.id;
    if (!key) return;
    if (key === "archive") showArchived = !showArchived;
    if (key === "move") moved = !moved;
    if (key === "fix") swapped = !swapped;
    if (key === "restore") stage = "restored";
    if (key === "undo") stage = "undone";
    render(key === "restore" ? "undo" : key === "undo" ? "restore" : key);
  };
  $("share").onclick = async () => {
    clearShare();
    const request = shareRequest;
    const url = new URL(
      location.protocol === "https:"
        ? location.origin + location.pathname
        : "https://flashonion.github.io/ThreadDelta/",
    );
    url.searchParams.set("lang", chinese ? "zh" : "en");
    url.hash = active;
    const link = url.toString();
    try {
      await navigator.clipboard.writeText(link);
      if (request !== shareRequest) return;
      set("share", t("Copied", "已复制"));
      $("live").textContent = t(
        "Link to this example copied.",
        "已复制这个示例的链接。",
      );
      shareTimer = setTimeout(
        () => set("share", t("Copy link", "复制链接")),
        2300,
      );
    } catch {
      if (request !== shareRequest) return;
      $("shareBox").hidden = false;
      $("shareText").value = link;
      $("shareText").focus({ preventScroll: true });
      $("shareText").select();
      $("shareText").scrollIntoView({ block: "nearest" });
      $("live").textContent = t(
        "Copy the selected link to share this example.",
        "请手动复制已选中的示例链接。",
      );
    }
  };
  render();
})();
