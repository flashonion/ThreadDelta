// Folder selection is essential: individual SQLite files can hide an outstanding journal.
const CopyReader = (() => {
  const desktop = ".codex-global-state.sqlite",
    server = "state_5.sqlite";
  const limit = 256 * 1024 * 1024;
  const messages = {
    pair: [
      "请选一个副本文件夹，顶层需包含 .codex-global-state.sqlite 和 state_5.sqlite。只有旧版 JSON 时请改用载入快照。",
      "Select a copy folder with both .codex-global-state.sqlite and state_5.sqlite at its top level. Use the JSON option for a legacy backup.",
    ],
    standalone: [
      "请选顶层含 state_5.sqlite 及配套日志的副本文件夹。若两份数据库都在，请用上面的常规入口。",
      "Choose a copy folder with state_5.sqlite and its sidecars at the top level. If both databases are present, use the regular folder picker.",
    ],
    journal: [
      "检测到非空 WAL 或回滚日志。请保留所有配套文件，改用关闭 Codex 后取得的一致备份。",
      "Nonempty WAL or rollback journal detected. Keep all sidecars. Use a consistent standalone backup from a closed Codex profile.",
    ],
    large: [
      "两份数据库合计超过 256 MiB。请用下方 Python 方法在副本上生成 JSON，再载入。",
      "The databases exceed 256 MiB combined. Use the Python helper on your copies and load its JSON.",
    ],
    runtime: [
      "此浏览器没能启动离线数据库读取器。请用新版 Chrome 或 Edge 打开原始 HTML，或载入 JSON。",
      "Could not start the offline SQLite reader. Open the original HTML in a recent Chrome or Edge, or load a JSON snapshot.",
    ],
    desktop: [
      "无法核实桌面端数据库。请核实副本是否完整、版本是否受支持。",
      "Could not read the Desktop database. Check the backup and schema version.",
    ],
    server: [
      "无法核实本地服务数据库。请核实副本是否完整、版本是否受支持。",
      "Could not read the local server database. Check the backup and schema version.",
    ],
    read: [
      "副本无法读取或在读取期间发生变化，请重新选择稳定副本。",
      "Could not read a stable copy. Reselect a complete backup.",
    ],
    timeout: [
      "读取超时。请改用 Python 从副本生成 JSON。",
      "The read timed out. Use the Python snapshot helper on your copies.",
    ],
    cancelled: ["读取已取消。", "Read cancelled."],
  };
  function choose(files, serverOnly = false) {
    const found = new Map();
    let folder;
    for (const file of files) {
      const parts = file.webkitRelativePath.split("/");
      if (parts.length !== 2 || !parts[0]) continue;
      const [parent, raw] = parts,
        name = raw.toLowerCase();
      if (
        ![desktop, server].some((k) =>
          [k, k + "-wal", k + "-journal"].includes(name),
        )
      )
        continue;
      if (found.has(name) || (folder && parent !== folder)) throw Error("pair");
      folder = parent;
      found.set(name, file);
    }
    const left = found.get(desktop),
      right = found.get(server);
    // Only the explicit current-only entry point can accept a lone server
    // database. Never downgrade an incomplete pair or ignore a broken Desktop.
    if (serverOnly === true) {
      if (left || !right || right.name !== server) throw Error("standalone");
    } else if (!left || !right || left.name !== desktop || right.name !== server)
      throw Error("pair");
    for (const k of [desktop, server]) {
      if (found.get(k + "-wal")?.size || found.get(k + "-journal")?.size)
        throw Error("journal");
    }
    if ((left?.size || 0) + right.size > limit) throw Error("large");
    return { desktop: left, server: right };
  }
  function read(files, signal, titleMap = null, serverOnly = false) {
    const output = titleMap instanceof Map ? titleMap : null;
    output?.clear();
    const pair = choose(files, serverOnly);
    return new Promise((resolve, reject) => {
      let worker, url, timer;
      let settled = false;
      const cancel = () => finish({ error: "cancelled" });
      function finish({ result, error, titles }) {
        // A response queued before cancellation must not repopulate a view.
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        signal.removeEventListener("abort", cancel);
        worker?.terminate();
        if (url) URL.revokeObjectURL(url);
        if (!result || error) return reject(Error(error || "runtime"));
        if (output && serverOnly !== true && titles instanceof Map)
          for (const [id, title] of titles) output.set(id, title);
        resolve(result);
      }
      try {
        if (signal.aborted) return cancel();
        const code = document.getElementById("sqlWorker").textContent;
        url = URL.createObjectURL(
          new Blob([code], { type: "text/javascript" }),
        );
        worker = new Worker(url);
        worker.onmessage = ({ data }) => finish(data);
        worker.onerror = worker.onmessageerror = () =>
          finish({ error: "runtime" });
        signal.addEventListener("abort", cancel, { once: true });
        timer = setTimeout(() => finish({ error: "timeout" }), 60000);
        worker.postMessage({
          ...pair,
          includeTitles: !!output && serverOnly !== true,
          serverOnly: serverOnly === true,
          wasm: document.getElementById("sqlWasm").textContent,
        });
      } catch {
        finish({ error: "runtime" });
      }
    });
  }
  return { choose, read, messages };
})();
if (typeof module !== "undefined") module.exports = CopyReader;
