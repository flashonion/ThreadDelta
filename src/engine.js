// ThreadDelta compares selected files locally. It never opens files for writing.
const TD = (() => {
  const block = 4 * 1024 * 1024;
  const uuid = "[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}";
  const stamp = "[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}-[0-9]{2}-[0-9]{2}";
  const codex = new RegExp(
    "^rollout-" +
      stamp +
      "-(" +
      uuid +
      "(?:_" +
      uuid +
      ")?)\\.jsonl(?:\\.zst)?$",
    "i",
  );
  const claude = new RegExp("^(" + uuid + ")\\.jsonl$", "i");
  const child = new RegExp(
    "(?:^|/)(" + uuid + ")/subagents/agent-([a-z0-9_-]{1,120})\\.jsonl$",
    "i",
  );
  const valid = new RegExp(
    "^(?:codex:" +
      uuid +
      "(?:_" +
      uuid +
      ")?|claude:" +
      uuid +
      "|agent:" +
      uuid +
      "/[a-z0-9_-]{1,120})$",
  );
  const statuses = [
    "missing",
    "empty",
    "smaller",
    "changed",
    "unreadable",
    "duplicate",
    "encoding",
    "longer",
    "relocated",
    "extended",
    "match",
    "new",
  ];
  function key(file) {
    const c = file.name.match(codex),
      a = file.name.match(claude);
    if (c) return "codex:" + c[1].toLowerCase();
    if (a) return "claude:" + a[1].toLowerCase();
    const childMatch = file.webkitRelativePath?.match(child);
    return childMatch
      ? "agent:" +
          childMatch[1].toLowerCase() +
          "/" +
          childMatch[2].toLowerCase()
      : null;
  }
  function select(list) {
    const entries = [],
      excluded = { other: 0, possible: 0 },
      skipped = [];
    for (const file of list) {
      const id = key(file);
      if (id) {
        const parts = (file.webkitRelativePath || "")
          .toLowerCase()
          .split("/")
          .slice(0, -1);
        const scope =
          id.startsWith("codex:") &&
          parts
            .reverse()
            .find(
              (name) => name === "archived_sessions" || name === "sessions",
            );
        const area =
          scope === "archived_sessions"
            ? "archive"
            : scope === "sessions"
              ? "active"
              : "unknown";
        entries.push({
          id,
          size: file.size,
          file,
          area,
          encoding: /\.zst$/i.test(file.name) ? "zstd" : "plain",
        });
      } else if (
        /\.jsonl(?:\..+)?$|^rollout-|\.sqlite(?:-wal|-shm)?$/i.test(file.name)
      ) {
        excluded.possible++;
        skipped.push(file);
      } else excluded.other++;
    }
    return { entries, excluded, skipped };
  }
  function combine(first, extra) {
    return {
      entries: first.entries.concat(extra.entries),
      excluded: {
        other: first.excluded.other + extra.excluded.other,
        possible: first.excluded.possible + extra.excluded.possible,
      },
      skipped: first.skipped.concat(extra.skipped),
    };
  }
  function inventory(s) {
    const counts = {
      files: s.entries.length,
      bytes: 0,
      codex: 0,
      claude: 0,
      agent: 0,
      active: 0,
      archive: 0,
      empty: 0,
      failed: 0,
      duplicateIds: 0,
    };
    const once = new Set(),
      many = new Set();
    for (const x of s.entries) {
      counts.bytes += x.size;
      counts[x.id.split(":")[0]]++;
      if (x.area === "archive" || x.area === "active") counts[x.area]++;
      if (!x.size) counts.empty++;
      if (x.failed) counts.failed++;
      if (once.has(x.id)) many.add(x.id);
      once.add(x.id);
    }
    counts.duplicateIds = many.size;
    return counts;
  }

  // Preserve the version 1 fingerprint for cross-version comparisons.
  const digest = async (data) =>
    new Uint8Array(await crypto.subtle.digest("SHA-256", data));
  async function fingerprint(file, length = file.size, tick = () => {}) {
    const hashes = new Uint8Array(Math.ceil(length / block) * 32);
    for (let i = 0; i < length; i += block) {
      const buf = await file
        .slice(i, Math.min(i + block, length))
        .arrayBuffer();
      if (buf.byteLength !== Math.min(block, length - i))
        throw Error("incomplete");
      hashes.set(await digest(buf), (i / block) * 32);
      tick(buf.byteLength);
    }
    return Array.from(await digest(hashes), (x) =>
      x.toString(16).padStart(2, "0"),
    ).join("");
  }
  const nonnegative = (n) => Number.isSafeInteger(n) && n >= 0;
  function parse(raw) {
    const m = JSON.parse(raw);
    const legacy = m?.format === "ThreadDelta/1";
    if (
      (!legacy && m?.format !== "ThreadDelta/2") ||
      !Array.isArray(m.entries) ||
      !m.entries.length ||
      ![m.excluded?.possible, m.excluded?.other].every(nonnegative)
    )
      throw Error("manifest");
    const entries = m.entries.map((x) => {
      if (
        !x ||
        typeof x.id !== "string" ||
        !valid.test(x.id) ||
        !nonnegative(x.size)
      )
        throw Error("entry");
      const failed = !legacy && x.failed === true && x.sum === null;
      if (
        !failed &&
        (x.failed || typeof x.sum !== "string" || !/^[0-9a-f]{64}$/.test(x.sum))
      )
        throw Error("sum");
      const area = legacy ? "unknown" : x.area,
        encoding = legacy ? "unknown" : x.encoding;
      if (
        !["active", "archive", "unknown"].includes(area) ||
        !(legacy || ["plain", "zstd"].includes(encoding))
      )
        throw Error("metadata");
      return { id: x.id, size: x.size, sum: x.sum, area, encoding, failed };
    });
    if (!Number.isSafeInteger(inventory({ entries }).bytes))
      throw Error("total");
    return {
      entries,
      legacy,
      manifest: true,
      excluded: { other: m.excluded.other, possible: m.excluded.possible },
    };
  }
  async function snapshot(a, tick = () => {}, options = {}) {
    if (!a.entries.length || a.manifest) throw Error("empty or already saved");
    const entries = [];
    for (const { id, size, file, area, encoding } of a.entries) {
      let sum;
      try {
        sum = await fingerprint(file, size, tick);
      } catch (error) {
        if (!options.allowPartial || error.name === "AbortError") throw error;
        entries.push({ id, size, area, encoding, sum: null, failed: true });
        continue;
      }
      entries.push({ id, size, area, encoding, sum });
    }
    return { format: "ThreadDelta/2", excluded: a.excluded, entries };
  }
  const group = (a) => {
    const m = new Map();
    for (const x of a.entries) {
      if (!m.has(x.id)) m.set(x.id, []);
      m.get(x.id).push(x);
    }
    return m;
  };
  async function classify(aa, bb, tick) {
    const [x] = aa,
      [y] = bb;
    if (aa.length > 1 || bb.length > 1) return "duplicate";
    if (x?.failed || y?.failed) return "unreadable";
    if (!y) return "missing";
    if (!x) return "new";
    if (!x.size || !y.size) return "empty";
    if (
      x.encoding !== "unknown" &&
      y.encoding !== "unknown" &&
      x.encoding !== y.encoding
    )
      return "encoding";
    if (x.size > y.size) return "smaller";
    // A manifest holds one full fingerprint. It cannot prove prefix equality for a longer B.
    if (x.size < y.size && !y.file) return "longer";
    let reading = aa;
    try {
      const sum = x.sum || (await fingerprint(x.file, x.size, tick));
      reading = bb;
      const same = sum === (y.sum || (await fingerprint(y.file, x.size, tick)));
      return same ? (x.size === y.size ? "match" : "extended") : "changed";
    } catch (error) {
      if (error.name === "AbortError") throw error;
      // Mark only the failing side of this report. Retrying a transient
      // error must still read the file in the original selection.
      reading[0] = { ...reading[0], failed: true };
      return "unreadable";
    }
  }
  async function compare(a, b, tick = () => {}, pause) {
    if (!a.entries.length) throw Error("no source");
    const A = group(a),
      B = group(b),
      rows = [];
    for (const id of new Set([...A.keys(), ...B.keys()])) {
      const aa = A.get(id) || [],
        bb = B.get(id) || [],
        [x] = aa,
        [y] = bb;
      const content = await classify(aa, bb, tick);
      const moved = !!(
        aa.length === 1 &&
        bb.length === 1 &&
        x.area !== "unknown" &&
        y.area !== "unknown" &&
        x.area !== y.area
      );
      const status =
        moved && ["match", "extended"].includes(content)
          ? "relocated"
          : content;
      rows.push({ id, status, content, moved, a: aa, b: bb });
      tick(0);
      if (pause && rows.length % 512 === 0) await pause();
    }
    return rows;
  }
  function counts(rows) {
    const result = Object.fromEntries(statuses.map((k) => [k, 0]));
    for (const r of rows) result[r.status]++;
    return result;
  }
  // Keep shareable data allowlisted. Never spread original records into an export.
  function summary(a, b, rows, demo = false) {
    return {
      version: "0.12",
      demo,
      fromManifest: !!a.manifest,
      toManifest: !!b.manifest,
      inventory: [a, b].map((s, i) => {
        const result = inventory(s);
        if (!s.manifest) {
          const key = i ? "b" : "a";
          result.failed = rows.filter((row) =>
            row[key].some((x) => x.failed),
          ).length;
        }
        return result;
      }),
      excluded: [a, b].map((s) => ({
        possible: s.excluded.possible,
        other: s.excluded.other,
      })),
      counts: counts(rows),
      archiveChanges: rows.filter((x) => x.moved).length,
    };
  }
  function details(a, b, rows, demo) {
    const item = (x) => ({
      size: x.size,
      location: x.area,
      encoding: x.encoding,
      readFailed: !!x.failed,
      path: x.file?.webkitRelativePath || x.file?.name || null,
    });
    return {
      scope: "Recognized local session files only",
      summary: summary(a, b, rows, demo),
      files: rows.map((r) => ({
        id: r.id,
        status: r.status,
        bytes: r.content,
        archiveChanged: r.moved,
        a: r.a.map(item),
        b: r.b.map(item),
      })),
      excludedCandidates: [a, b].map(
        (x) => x.skipped?.map((f) => f.webkitRelativePath || f.name) ?? null,
      ),
    };
  }
  return {
    select,
    parse,
    snapshot,
    compare,
    key,
    fingerprint,
    inventory,
    combine,
    summary,
    details,
    counts,
    statuses,
  };
})();
if (typeof module !== "undefined") module.exports = TD;
