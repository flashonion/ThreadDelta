const $ = (id) => document.getElementById(id);
let en = !navigator.language.startsWith("zh"),
  A = null,
  B = null,
  rows = null,
  demo = false,
  busy = false,
  page = 0,
  filter = "all",
  aborted = false,
  notice = "";
const t = (z, e) => (en ? e : z);
const copy = {
  privacy: ["● 本地只读 · 无上传", "● Local only · Read-only"],
  title: ["换了电脑，旧会话都在吗？", "Did every chat make the move?"],
  intro: [
    "选择原件和副本，找出漏拷、变短或被改写的会话文件。跨电脑时，可在两端分别导出清单再核对。",
    "Compare local files to find missing, shorter or rewritten sessions. If the folders are on separate computers, save a manifest on each one.",
  ],
  offline: ["无需选择自己的文件", "No personal files needed"],
  src: ["原始记录", "Originals"],
  dst: ["迁移后的副本", "Copied files"],
  choose: ["选择文件夹", "Choose folder"],
  load: ["导入清单", "Load manifest"],
  save: ["导出清单 ↓", "Save manifest ↓"],
  extra: ["＋ 追加目录", "+ Add folder"],
  demo: ["试用示例 →", "Try a demo →"],
  go: ["开始核对 →", "Compare →"],
  reset: ["清空", "Reset"],
  cancel: ["停止", "Stop"],
  help: [
    "选哪个文件夹？怎样跨电脑核对？",
    "Which folders? How do I compare across machines?",
  ],
  help1: [
    "先关闭正在写入记录的应用。Codex 选 ~/.codex/sessions，再用「追加目录」加入 ~/.codex/archived_sessions。Claude Code 选 ~/.claude/projects。Windows 中 ~ 代表用户主目录。两边选择相同范围。",
    "Close active writers. Choose ~/.codex/sessions and use Add folder for ~/.codex/archived_sessions. For Claude Code choose ~/.claude/projects. On Windows ~ means your user folder. Match the scope on both sides.",
  ],
  help2: [
    "两台电脑都可以选目录后导出清单。最后在 A 导入旧清单，在 B 选择新目录或导入新清单。B 文件变长时，选择实际目录才能核实旧内容是否完整保留。清单包含 ID、大小、指纹、存储类别和异常计数，请自行保管。",
    "Save a manifest on each computer. Load the old manifest in A. In B, open the new folder or its manifest. Use the actual B folder to confirm whether a longer copy retains every original byte. Keep manifests private. They include IDs, sizes, fingerprints, storage categories and error counts.",
  ],
  help3: [
    "按文件名识别 Codex rollout、Claude Code 会话和带父会话目录的子代理记录。压缩文件按原始字节核对。数据库、项目归属、附件和云端内容不在检查范围内。请保留原件，在应用中另行确认。",
    "Files are identified by name, including Codex rollouts and Claude Code sessions and nested subagents. Compressed files are compared as stored. Databases, project membership, attachments and cloud content are outside scope. Keep originals and verify in the app.",
  ],
  report: ["核对结果", "Comparison"],
  feedback: ["下载统计（无 ID）", "Counts without IDs"],
  private: ["保存明细（含路径）", "Details with paths"],
  scope: [
    "统计只含汇总数字和模式标记。明细含文件 ID 和可用的相对路径，请保存在本地。",
    "Counts include totals and mode flags. Keep the detailed report private. It lists IDs and available relative paths.",
  ],
  limit: [
    "文件内容相同也可能在侧栏中不可见。请保留原件，在应用里确认对话、项目归属和附件能否打开。",
    "Matching files can still be missing from the sidebar. Keep originals and verify chats, project membership and attachments in the app.",
  ],
  priority: ["需核实的优先", "Review first"],
  size: ["原文件从大到小", "Largest original"],
  loss: ["减少字节最多", "Most bytes lost"],
  all: ["全部 ID", "All IDs"],
  review: ["待核实", "Review"],
  kept: ["原内容保留", "Original retained"],
  missing: ["B 中未找到", "Missing in B"],
  smaller: ["B 文件更小", "Smaller in B"],
  changed: ["内容不同", "Different bytes"],
  duplicate: ["ID 重复", "Duplicate ID"],
  empty: ["存在空文件", "Empty file"],
  unreadable: ["读取失败", "Read failed"],
  extended: ["末尾有新增", "Appended"],
  match: ["内容一致", "Same bytes"],
  new: ["仅 B 有", "Only in B"],
  encoding: ["压缩格式变化", "Encoding changed"],
  longer: ["更长，未核实", "Longer, unverified"],
  relocated: ["归档位置变化", "Archive changed"],
  bad: [
    "请选择有效的 ThreadDelta 清单（最大 64 MiB）。",
    "Select a valid ThreadDelta manifest (up to 64 MiB).",
  ],
  unsupported: [
    "这个目录没有识别到会话。请检查目录范围或追加记录目录。",
    "No supported files in this folder. Check the scope or add a session folder.",
  ],
  noChoice: [
    "未选入文件。空目录无法读取，原来的选择保持不变。",
    "No files selected. Empty folders cannot be read. Previous selections are unchanged.",
  ],
  saved: [
    "清单已生成。它不能恢复聊天，请保留原件。",
    "Manifest generated. It cannot restore chats. Keep your originals.",
  ],
  partial: [
    "部分文件无法读取，已在清单标记。请检查文件权限并重试。",
    "Some files could not be read. The manifest flags them. Check access and try again.",
  ],
  failed: [
    "未完成。请在桌面版 Chrome 或 Edge 中打开本地文件，重新选择记录目录。",
    "Could not finish. Open the local file in desktop Chrome or Edge and reselect the folders.",
  ],
  stopped: [
    "已停止。没有生成本次任务的结果。",
    "Stopped. No results were produced for this run.",
  ],
  tooLarge: [
    "清单超过 64 MiB，请分目录导出。",
    "Manifest exceeds 64 MiB. Save smaller folders separately.",
  ],
};
const why = {
  missing: [
    "请核对选择范围和归档位置。两边都添加对应的归档目录后重试。",
    "Check the selected scope. Add both archive folders and try again.",
  ],
  smaller: [
    "B 字节数较少。请保留 A，手动核对最后几条记录，确认是否重写过。",
    "B has fewer bytes. Keep A and check the last records for any rewrite.",
  ],
  changed: [
    "B 的开头与 A 的完整内容不同。元数据更新或重新压缩也会引起差异。",
    "B does not start with the full original bytes. Metadata edits and recompression can also cause this.",
  ],
  duplicate: [
    "同一侧存在多个文件。请检查是否重复添加目录，或同时存在压缩和未压缩版本。",
    "Check for a folder added twice or both compressed and plain copies. No file was preferred.",
  ],
  empty: [
    "至少一份文件大小为零，请检查其他备份。",
    "At least one file is empty. Check another backup.",
  ],
  unreadable: [
    "无法读取，或导入的清单记录了读取失败。关闭写入程序后，重新选择目录并导出。",
    "A read failed here or when saving a manifest. Close active writers, reselect the folder and export again.",
  ],
  extended: [
    "B 的开头保留了 A 的全部字节，末尾有新增内容。",
    "B starts with all original bytes and contains additional data.",
  ],
  match: ["文件大小和内容指纹一致。", "Size and content fingerprints match."],
  new: [
    "仅在 B 找到这个 ID。覆盖文件之前请确认是否包含新记录。",
    "Only B contains this ID. Check for newer work before replacing anything.",
  ],
  encoding: [
    "一份是压缩文件，另一份是明文，未直接比较内容。请用相同存储格式核实。",
    "One file is compressed and one is plain. Contents were not compared. Check equivalent encodings.",
  ],
  longer: [
    "B 的清单只记录了完整指纹。请在 B 选择实际目录，才能区分末尾追加和改写。",
    "B’s manifest contains a whole-file fingerprint. Select the actual B folder to distinguish an append from a rewrite.",
  ],
  relocated: [
    "内容保留，但文件在活动与归档目录之间移动。请在应用内检查预期位置。",
    "Original bytes are present, but the file moved between active and archived folders. Verify the intended location in the app.",
  ],
};
const label = (k) => copy[k][+en];
const fmt = (n) =>
  n == null
    ? "—"
    : n < 1024
      ? n + " B"
      : n < 1048576
        ? (n / 1024).toFixed(1) + " KiB"
        : n < 2 ** 30
          ? (n / 1048576).toFixed(2) + " MiB"
          : (n / 2 ** 30).toFixed(2) + " GiB";
const node = (tag, txt, cls) => {
  const e = document.createElement(tag);
  e.textContent = txt;
  if (cls) e.className = cls;
  return e;
};
const pathOf = (x) =>
  x.file?.webkitRelativePath || x.file?.name || t("来自清单", "Manifest");
const side = (k) => (k === "A" ? A : B);
function assign(k, value) {
  if (k === "A") A = value;
  else B = value;
}
function inventoryPanel(k) {
  const s = side(k),
    out = $("stats" + k),
    txt = $(k.toLowerCase() + "n");
  out.replaceChildren();
  $("extra" + k).hidden = !s || s.manifest || demo;
  $(k === "A" ? "save" : "saveB").disabled =
    busy || !s?.entries.length || !!s.manifest || demo;
  if (!s) {
    txt.textContent =
      k === "A"
        ? t(
            "选择旧电脑的会话目录或旧清单。",
            "Choose the old session folder or manifest.",
          )
        : t(
            "选择新电脑或备份盘的对应目录或清单。",
            "Choose the matching folder or saved manifest.",
          );
    return;
  }
  const v = TD.inventory(s);
  txt.textContent =
    (demo ? t("示例", "Demo") : s.name) +
    " · " +
    v.files +
    t(" 个文件", " files") +
    " · " +
    fmt(v.bytes);
  const parts = [
    ["Codex", v.codex],
    ["Claude", v.claude],
    [t("子代理", "Subagents"), v.agent],
    [t("归档", "Archived"), v.archive],
    [t("已排除", "Excluded"), s.excluded.possible + s.excluded.other],
    [t("空文件", "Empty"), v.empty],
    [t("重复 ID", "Duplicate IDs"), v.duplicateIds],
    [t("读取失败", "Read errors"), v.failed],
  ];
  parts.forEach(([name, n], i) => {
    if (n)
      out.append(node("span", name + " " + n, i >= 4 ? "stat bad" : "stat"));
  });
  if (s.legacy)
    out.append(
      node(
        "div",
        t(
          "旧清单未记录压缩与归档信息。",
          "Legacy manifest. Encoding and archive metadata are unavailable.",
        ),
        "bad",
      ),
    );
  if (!s.manifest && s.entries.length) {
    const largest = node("details", "");
    largest.append(
      node(
        "summary",
        t("查看最大的 5 个文件", "Inspect the five largest files"),
      ),
    );
    const ol = node("ol", "");
    for (const x of [...s.entries].sort((a, b) => b.size - a.size).slice(0, 5))
      ol.append(node("li", fmt(x.size) + " · " + pathOf(x)));
    largest.append(ol);
    out.append(largest);
  }
  if (s.failedPaths?.length) {
    const details = node("details", "");
    const ol = node("ol", "");
    details.open = true;
    details.append(
      node(
        "summary",
        t("上次导出时未读到的文件", "Unreadable during last export") +
          " (" +
          s.failedPaths.length +
          ")",
        "bad",
      ),
    );
    for (const path of s.failedPaths.slice(0, 30)) ol.append(node("li", path));
    if (s.failedPaths.length > 30)
      ol.append(
        node(
          "li",
          t(
            "仅显示前 30 项，完整 ID 在清单中。",
            "First 30 shown. The manifest lists all affected IDs.",
          ),
        ),
      );
    details.append(ol);
    out.append(details);
  }
  if (s.skipped?.length) {
    const details = node("details", "");
    const ol = node("ol", "");
    details.append(
      node(
        "summary",
        t(
          "查看可能相关的排除项（最多 30 条）",
          "View potential exclusions (first 30)",
        ),
      ),
    );
    for (const file of s.skipped.slice(0, 30))
      ol.append(node("li", pathOf({ file })));
    details.append(ol);
    out.append(details);
  }
}
function display() {
  document.documentElement.lang = en ? "en" : "zh-CN";
  document
    .querySelectorAll("[data-t]")
    .forEach((e) => (e.textContent = label(e.dataset.t)));
  $("lang").textContent = en ? "中文" : "English";
  $("guide").textContent = busy
    ? t("正在本地核对…", "Checking locally…")
    : demo
      ? t(
          "示例两边各 7 个文件，点「待核实」查看差异。",
          "Demo · Seven files on each side. Select Review to see the differences.",
        )
      : t(
          "Codex 选 sessions，可追加 archived_sessions。Claude Code 选 projects。",
          "Choose sessions for Codex and add archived_sessions if needed. Choose projects for Claude Code.",
        );
  for (const id of [
    "pickA",
    "pickB",
    "load",
    "loadB",
    "extraA",
    "extraB",
    "reset",
    "go",
    "demo",
    "lang",
  ])
    $(id).disabled = busy;
  inventoryPanel("A");
  inventoryPanel("B");
  $("go").disabled = busy || !A?.entries.length || !B;
  $("prog").hidden = !busy;
  $("cancel").hidden = !busy;
  $("results").hidden = !rows;
  $("notice").textContent = notice ? label(notice) : "";
  $("search").placeholder = t("搜索 ID 或相对路径", "Find ID or path");
  if (rows) report();
}
function clearReport() {
  rows = null;
  filter = "all";
  page = 0;
  notice = "";
  $("search").value = "";
  $("order").value = "priority";
  $("list").replaceChildren();
}
function reset() {
  A = B = null;
  demo = false;
  clearReport();
  display();
}
$("reset").onclick = reset;
$("lang").onclick = () => {
  en = !en;
  display();
};
$("cancel").onclick = () => {
  aborted = true;
};
function pick(id, cb) {
  // Chromium can signal cancellation when the chosen directory is empty.
  // Warn before the user mistakes an earlier report for the new selection.
  const noChoice = () => {
    if (busy) return;
    notice = "noChoice";
    $("notice").textContent = label(notice);
  };
  $(id).oncancel = noChoice;
  $(id).onchange = async (e) => {
    const f = Array.from(e.target.files);
    e.target.value = "";
    if (busy) return;
    if (!f.length) return noChoice();
    if (demo) reset();
    clearReport();
    await cb(f);
    display();
  };
}
for (const k of ["A", "B"]) {
  const id = "f" + k.toLowerCase(),
    mid = k === "A" ? "fm" : "fmB";
  for (const [button, fileInput] of [
    ["pick" + k, id],
    ["extra" + k, "more" + k],
    [k === "A" ? "load" : "loadB", mid],
  ]) {
    $(button).onclick = () => $(fileInput).click();
  }
  for (const input of [id, "more" + k])
    pick(input, (files) => {
      const old = side(k),
        extra = input !== id && old && !old.manifest;
      const next = TD.select(files);
      const value = extra ? TD.combine(old, next) : next;
      if (extra) value.multipleFolders = true;
      const name = files[0].webkitRelativePath?.split("/")[0] || files[0].name;
      value.name = extra ? old.name + " + " + name : name;
      assign(k, value);
      if (!next.entries.length) notice = "unsupported";
    });
  pick(mid, async ([f]) => {
    assign(k, null);
    busy = true;
    aborted = false;
    display();
    try {
      if (f.size > 64 * 1024 * 1024) throw Error();
      const s = TD.parse(await f.text());
      s.name = f.name;
      if (aborted) notice = "stopped";
      else assign(k, s);
    } catch {
      notice = "bad";
    } finally {
      busy = false;
    }
  });
}
function download(name, data) {
  const blob = new Blob([JSON.stringify(data, null, 2)], {
    type: "application/json",
  });
  if (data.format === "ThreadDelta/2" && blob.size > 64 * 1024 * 1024) {
    notice = "tooLarge";
    return;
  }
  const a = document.createElement("a");
  a.download = name;
  a.href = URL.createObjectURL(blob);
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 15000);
}
function checkStop() {
  if (aborted) throw new DOMException("Stopped", "AbortError");
}
async function run(saveSide = null) {
  if (busy) return;
  clearReport();
  busy = true;
  aborted = false;
  display();
  const progress = $("prog");
  progress.removeAttribute("value");
  const total = saveSide ? TD.inventory(side(saveSide)).bytes : 0;
  let done = 0,
    compared = 0,
    lastPaint = -Infinity;
  const tick = (n) => {
    checkStop();
    done += n;
    if (!n) compared++;
    const now = performance.now();
    if (now - lastPaint < 40) return;
    lastPaint = now;
    if (total > 0) {
      progress.max = total;
      progress.value = done;
    }
    $("guide").textContent =
      t("已读取 ", "Read ") +
      fmt(done) +
      (total ? " / " + fmt(total) : "") +
      (compared ? " · " + compared + " IDs" : "");
  };
  try {
    if (!globalThis.crypto?.subtle) throw Error();
    if (saveSide) {
      const snapshot = await TD.snapshot(side(saveSide), tick, {
        allowPartial: true,
      });
      checkStop();
      const selection = side(saveSide);
      selection.failedPaths = selection.entries
        .filter((_, i) => snapshot.entries[i].failed)
        .map(pathOf);
      const bad = selection.failedPaths.length;
      notice = bad ? "partial" : "saved";
      download(
        "thread-delta-" + saveSide + (bad ? "-partial" : "") + "-manifest.json",
        snapshot,
      );
    } else {
      const result = await TD.compare(A, B, tick, async () => {
        // Manifest-only comparisons have no File reads to yield to the UI.
        await new Promise((resolve) => setTimeout(resolve, 0));
        checkStop();
      });
      checkStop();
      rows = result;
    }
  } catch (e) {
    notice = e.name === "AbortError" ? "stopped" : "failed";
  } finally {
    busy = false;
    display();
  }
}
$("go").onclick = () => run();
$("save").onclick = () => run("A");
$("saveB").onclick = () => run("B");
$("demo").onclick = async () => {
  reset();
  demo = true;
  const sample = (i, s) =>
    new File(
      [s],
      (i % 2 ? "rollout-2026-12-01T10-10-10-" : "") +
        String(i).repeat(8) +
        "-aaaa-4000-8000-00000000000" +
        i +
        ".jsonl",
    );
  const one = '{"n":1}\n',
    two = one + '{"n":2}\n';
  A = TD.select([1, 2, 3, 4, 5, 6, 7].map((i) => sample(i, two)));
  B = TD.select([
    sample(1, two),
    sample(2, one),
    sample(3, two + one),
    sample(5, two.replace("2", "9")),
    sample(6, ""),
    sample(7, two),
    sample(8, one),
  ]);
  await run();
};
const rank = (r) =>
  r.status === "new" ? 2 : ["match", "extended"].includes(r.status) ? 1 : 0;
const matches = (r, f) =>
  f === "all" ||
  (f === "review" && rank(r) === 0) ||
  (f === "kept" && rank(r) === 1) ||
  f === r.status;
function needsClaudeScopeCheck(r) {
  const child = r.id.startsWith("agent:");
  if ((!child && !r.id.startsWith("claude:")) || rank(r) !== 1) return false;
  if (B.manifest || B.multipleFolders) return true;
  // The picker includes the selected root. A subagent adds <id>/subagents/.
  const path = r.b[0].file?.webkitRelativePath;
  return path && path.split("/").length > (child ? 4 : 2);
}
function report() {
  $("mode").textContent = demo ? t("模拟数据", "SAMPLE DATA") : "";
  $("coverage").textContent = [A, B]
    .map(
      (s, i) =>
        "AB"[i] +
        " · " +
        s.entries.length +
        t(" 个已识别，排除 ", " included, excluded ") +
        (s.excluded.other + s.excluded.possible),
    )
    .join("    /    ");
  $("nums").replaceChildren();
  $("filter").replaceChildren();
  const counts = TD.counts(rows);
  counts.all = rows.length;
  counts.kept = counts.match + counts.extended;
  counts.review = counts.all - counts.kept - counts.new;
  for (const f of [
    "all",
    "review",
    "kept",
    "new",
    ...TD.statuses.filter((k) => k !== "new" && counts[k]),
  ]) {
    const n = counts[f];
    if (["all", "review", "kept", "new"].includes(f)) {
      const b = node("button", label(f), filter === f ? "on" : "");
      b.prepend(node("b", n, "num"));
      b.onclick = () => {
        filter = f;
        page = 0;
        $("search").value = "";
        report();
      };
      $("nums").append(b);
    }
    $("filter").add(new Option(label(f) + " (" + n + ")", f));
  }
  $("filter").value = filter;
  const summary = counts.review
    ? TD.statuses
        .filter((k) => counts[k] && !["new", "match", "extended"].includes(k))
        .map((k) => label(k) + " × " + counts[k])
        .join("  ·  ")
    : t(
        "所有已识别原件的字节均保留，请在应用中另行确认。",
        "All recognized original bytes are present. Check in-app access separately.",
      );
  $("summary").textContent = summary;
  const notes = [];
  if (rows.some(needsClaudeScopeCheck))
    notes.push(
      B.manifest
        ? t(
            "B 清单不含路径。若要核对 Claude Code 项目改名后的会话，请单独选择新项目目录作为 B。",
            "The B manifest has no paths. To check a renamed Claude Code project, select just the new project folder as B.",
          )
        : t(
            "Claude Code 项目改名后，匹配的文件可能仍在旧项目目录。请在「全部 ID」展开记录查看 B 的路径，或只选新项目目录作为 B 重新核对。",
            "After a Claude Code project rename, a match may still be in the old project folder. Expand the row under All IDs to check the B path, or select just the new project folder as B and compare again.",
          ),
    );
  const n = A.excluded.possible + B.excluded.possible;
  if (n)
    notes.push(
      t(
        "有 " + n + " 个可能相关的文件未纳入比对。",
        n + " potentially relevant files were excluded.",
      ),
    );
  if (!B.entries.length)
    notes.push(
      t(
        "B 未识别到会话，先检查目录和文件格式。",
        "No sessions recognized in B. Check scope and formats first.",
      ),
    );
  if (counts.longer)
    notes.push(
      t(
        "想确认变长的文件是否只是追加？在 B 选实际目录重试。",
        "To verify whether longer files are appends, choose the actual B folder.",
      ),
    );
  if (A.legacy || B.legacy)
    notes.push(
      t(
        "旧版清单缺少压缩和归档信息，请留意格式差异。",
        "Legacy manifests lack storage metadata. Check compression changes manually.",
      ),
    );
  const sameSelection =
    !demo &&
    !A.manifest &&
    !B.manifest &&
    A.name === B.name &&
    A.entries.length === B.entries.length &&
    A.entries.every((x, i) => {
      const y = B.entries[i];
      return (
        x.file.webkitRelativePath === y.file.webkitRelativePath &&
        x.size === y.size &&
        x.file.lastModified === y.file.lastModified
      );
    });
  if (sameSelection)
    notes.push(
      t(
        "两侧文件路径、大小和修改时间相同。请确认 A 和 B 分别选了原件和副本，浏览器无法区分完整路径。",
        "Relative paths, sizes and timestamps match. Check that A and B are separate folders. Browsers hide full paths.",
      ),
    );
  if (A.manifest && B.manifest && A.name === B.name)
    notes.push(
      t(
        "两份清单同名，请确认来自不同副本。",
        "Both manifests have the same name. Check that they came from different copies.",
      ),
    );
  const v = [TD.inventory(A), TD.inventory(B)];
  if (!!v[0].archive !== !!v[1].archive)
    notes.push(
      t(
        "只有一侧识别到归档，请检查另一侧是否需要追加 archived_sessions。",
        "Archive files found on one side only. Check whether to add archived_sessions on the other side.",
      ),
    );
  $("warn").hidden = !notes.length;
  $("warn").textContent = notes.join(" ");
  list();
}
$("filter").onchange = (e) => {
  filter = e.target.value;
  page = 0;
  report();
};
$("search").oninput = $("order").onchange = () => {
  page = 0;
  list();
};
$("prev").onclick = () => {
  page--;
  list();
};
$("next").onclick = () => {
  page++;
  list();
};
function sizeOf(list) {
  return list.reduce((a, x) => a + x.size, 0);
}
function sortRows(x, y) {
  const mode = $("order").value;
  if (mode === "size") return sizeOf(y.a) - sizeOf(x.a);
  if (mode === "loss")
    return sizeOf(y.a) - sizeOf(y.b) - (sizeOf(x.a) - sizeOf(x.b));
  return (
    TD.statuses.indexOf(x.status) - TD.statuses.indexOf(y.status) ||
    x.id.localeCompare(y.id)
  );
}
function list() {
  if (!rows) return;
  const q = $("search").value.trim().toLowerCase();
  const shown = rows
    .filter(
      (r) =>
        matches(r, filter) &&
        (!q ||
          r.id.includes(q) ||
          r.a
            .concat(r.b)
            .some((x) => x.file && pathOf(x).toLowerCase().includes(q))),
    )
    .sort(sortRows);
  $("count").textContent =
    shown.length + t(" 条 · A / B 文件大小", " IDs · A / B sizes");
  $("list").replaceChildren();
  const pages = Math.ceil(shown.length / 30);
  $("prev").disabled = page <= 0;
  $("next").disabled = page + 1 >= pages;
  $("page").textContent = pages ? page + 1 + " / " + pages : "0 / 0";
  if (!shown.length)
    $("list").append(node("p", t("没有匹配项。", "No matching IDs.")));
  for (const r of shown.slice(page * 30, page * 30 + 30)) {
    const d = node("details", "", "row"),
      s = node("summary", ""),
      parts = r.id.split(":");
    const provider = {
      codex: "Codex",
      claude: "Claude",
      agent: t("子代理", "Agent"),
    }[parts[0]];
    s.append(
      node("span", label(r.status), "pill " + r.status),
      node(
        "span",
        provider + " · " + parts[1].slice(0, 8) + "…" + parts[1].slice(-4),
      ),
    );
    for (const side of ["a", "b"])
      s.append(
        node(
          "span",
          side.toUpperCase() +
            " " +
            (r[side].length > 1 ? "×" + r[side].length : fmt(r[side][0]?.size)),
        ),
      );
    d.append(s, node("p", why[r.status][+en]), node("code", r.id));
    if (r.moved)
      d.append(
        node("div", label("relocated") + " · " + label(r.content), "tip"),
      );
    for (const side of ["a", "b"])
      for (const x of r[side]) {
        const area = {
          active: t("活动", "Active"),
          archive: t("归档", "Archived"),
          unknown: "",
        }[x.area];
        const path = node(
          "div",
          [
            side.toUpperCase(),
            area,
            pathOf(x),
            x.size + " B",
            x.encoding === "zstd" ? "Zstd" : "",
            x.failed ? label("unreadable") : "",
          ]
            .filter(Boolean)
            .join(" · "),
          "sub",
        );
        path.style.overflowWrap = "anywhere";
        d.append(path);
      }
    $("list").append(d);
  }
}
$("feedback").onclick = () =>
  download("thread-delta-counts.json", TD.summary(A, B, rows, demo));
$("private").onclick = () =>
  download("thread-delta-private-details.json", TD.details(A, B, rows, demo));
display();
