// Only explicit cross-store mappings can verify a project. Directory matches
// can suggest candidates, never establish membership or identity.
const ProjectCheck = (() => {
  const FORMAT = "ThreadDelta/projects-1",
    PLAN = "ThreadDelta/review-1";
  const keys = {
    local: "local-projects",
    assigned: "thread-project-assignments",
    free: "projectless-thread-ids",
    host: "thread-project-membership-host-ids",
    map: "app-server-project-id-by-legacy-project-id-by-host",
  };
  function need(test) {
    if (!test) throw new Error("Unsupported project data");
  }
  function object(v) {
    need(v && typeof v === "object" && !Array.isArray(v));
    return v;
  }
  function array(v) {
    need(Array.isArray(v));
    return v;
  }
  function str(v) {
    need(typeof v === "string" && !v.includes("\0"));
    return v;
  }
  function id(v) {
    need(
      str(v).trim() === v &&
        v.length > 0 &&
        v.length <= 512 &&
        !/[\r\n\t]/.test(v),
    );
    return v;
  }
  function flag(v) {
    need(typeof v === "boolean");
    return v;
  }
  function unique(m, k, v) {
    need(!m.has(k));
    m.set(k, v);
  }
  function pathKey(raw) {
    let p = str(raw);
    // Match absolute Windows paths, including extended-length paths, by segment.
    // Preserve case and literal backslashes for POSIX directories.
    if (/^(?:[a-z]:[\\/]|\\\\|\/\/)/i.test(p)) {
      p = p
        .replaceAll("\\", "/")
        .replace(/^\/\/\?\/unc\//i, "//")
        .replace(/^\/\/\?\//, "")
        .toLowerCase();
      if (!/^(?:[a-z]:\/|\/\/[^/]+\/[^/]+)/.test(p)) return "";
    } else if (!p.startsWith("/")) return "";
    p = p.replace(/\/+$/, "");
    if (/^[a-z]:$/i.test(p) || /(?:^|\/)\.{1,2}(?:\/|$)/.test(p)) return "";
    return p;
  }
  // The same set may compete for a folder hint. Verification additionally
  // requires the exact original order, including the primary workspace.
  const sameRoots = (a, b, ordered = false) => {
    const left = a.map(pathKey),
      right = b.map(pathKey);
    if (!ordered) {
      left.sort();
      right.sort();
    }
    return (
      !!left.length &&
      left.length === right.length &&
      new Set(left).size === left.length &&
      left.every((x, i) => x && x === right[i])
    );
  };
  const under = (cwd, paths) => {
    const key = pathKey(cwd);
    return paths.some((path) => {
      const root = pathKey(path);
      return !!root && (root === key || key.startsWith(root + "/"));
    });
  };
  // Index competing project folders once. Repeating every project's
  // normalization for every thread can stall large offline profiles.
  function underAny(folder, roots) {
    let key = pathKey(folder);
    while (key) {
      if (roots.has(key)) return true;
      const i = key.lastIndexOf("/");
      if (i < 1) break;
      key = key.slice(0, i);
    }
    return false;
  }
  const remote = (x) => Object.hasOwn(x, "hostId") && x.hostId !== "local";
  function project(x) {
    object(x);
    const rootPaths = array(x.rootPaths).map(str);
    const linked =
      (x.linked !== undefined && flag(x.linked)) ||
      [
        "chatGptBacking",
        "retiredChatGptBacking",
        "chatGptBackingCreation",
      ].some((k) => x[k] != null || x["codex." + k] != null) ||
      rootPaths.some((p) =>
        /(?:^|[\\/])\.chatgpt-projects(?:[\\/]|$)/i.test(p),
      );
    return { id: id(x.id), name: str(x.name), rootPaths, linked };
  }
  function read(input) {
    const raw = object(input),
      pack = raw.format === FORMAT;
    need(pack || raw.format === undefined);
    const d = pack ? raw.desktop : raw,
      s = pack ? raw.server : null;
    need(d || s);
    if (pack) {
      need(d === null || object(d));
      need(s === null || object(s));
    }
    const local = new Map(),
      server = new Map(),
      threads = new Map(),
      assigned = new Map(),
      free = new Set(),
      foreign = new Set(),
      owners = new Set();
    const mapping = new Map(),
      reverse = new Map();
    let localMappings = 0;
    if (d) {
      object(d);
      need(
        [keys.local, keys.assigned, keys.free].some((k) => Object.hasOwn(d, k)),
      );
      for (const [k, v] of Object.entries(
        object(d[keys.local] === undefined ? {} : d[keys.local]),
      )) {
        const x = project(v);
        need(x.id === k);
        x.remote = remote(v);
        x.inactive = !!(v.deleted || v.deletedAt || v.retired || v.inactive);
        local.set(k, x);
      }
      for (const [k, v] of Object.entries(
        object(d[keys.assigned] === undefined ? {} : d[keys.assigned]),
      )) {
        id(k);
        if (v === null) continue;
        if (id(object(v).projectKind) === "local")
          assigned.set(k, id(v.projectId));
        else foreign.add(k);
        if (remote(v)) foreign.add(k);
      }
      if (d[keys.free] !== undefined)
        for (const k of array(d[keys.free])) {
          need(!free.has(id(k)));
          free.add(k);
        }
      if (d[keys.host] !== undefined)
        for (const [k, v] of Object.entries(object(d[keys.host])))
          if (id(v) !== "local") foreign.add(id(k));
      if (d[keys.map] !== undefined)
        for (const [host, pairs] of Object.entries(object(d[keys.map]))) {
          if (host !== "local" && !host.startsWith("local:")) continue;
          localMappings++;
          for (const [k, v] of Object.entries(object(pairs))) {
            id(k);
            id(v);
            mapping.set(k, mapping.has(k) ? null : v);
            reverse.set(v, reverse.has(v) ? null : k);
          }
        }
    }
    if (s) {
      object(s);
      for (const row of array(s.projects)) {
        const x = project(row);
        x.remote = remote(row);
        x.inactive = !!(
          row.deleted ||
          row.deletedAt ||
          row.retired ||
          row.inactive
        );
        unique(server, x.id, x);
      }
      for (const row of array(s.threads)) {
        const k = id(object(row).id),
          owner = row.owner == null ? null : id(row.owner);
        if (owner) owners.add(owner);
        unique(threads, k, {
          id: k,
          owner,
          projectId: row.projectId === null ? null : id(row.projectId),
          cwd: str(row.cwd),
          archived: flag(row.archived),
          child: flag(row.child),
          title: row.title === undefined ? "" : str(row.title),
        });
      }
    }
    const archiveAvailable =
      !!s && (s.archiveAvailable === undefined || flag(s.archiveAvailable));
    if (!archiveAvailable)
      for (const row of threads.values()) need(!row.archived);
    // Snapshot host names can be redacted. An empty map might belong to the
    // active home, so even non-overlapping local maps cannot be combined.
    const multipleLocalMappings = localMappings > 1;
    const catalog = [],
      mappedIds = new Set();
    for (const x of local.values()) {
      const sid = multipleLocalMappings ? null : mapping.get(x.id) || null,
        sp = server.get(sid);
      const ambiguous =
        multipleLocalMappings ||
        (mapping.has(x.id) && (!sid || reverse.get(sid) !== x.id)) ||
        !!(sp && !sameRoots(x.rootPaths, sp.rootPaths, true));
      if (sid) mappedIds.add(sid);
      catalog.push({
        ...x,
        did: x.id,
        sid,
        ambiguous,
        linked: x.linked || !!sp?.linked,
        inactive: x.inactive || !!sp?.inactive,
        remote: x.remote || !!sp?.remote,
      });
    }
    // A server-only baseline can establish historical assignments, never
    // a two-store verification on its own.
    for (const x of server.values())
      if (!mappedIds.has(x.id))
        catalog.push({
          ...x,
          did: null,
          sid: x.id,
          ambiguous: multipleLocalMappings || reverse.has(x.id),
          serverOnly: true,
        });
    return {
      local,
      server,
      threads,
      assigned,
      free,
      foreign,
      catalog,
      multipleLocalMappings,
      archiveAvailable,
      hasServer: !!s,
      hasDesktop: !!d,
      hasCatalog: !!d && Object.hasOwn(d, keys.local),
      hasMarkers: !!d && Object.hasOwn(d, keys.free),
      mixed: owners.size > 1,
    };
  }
  function evidence(a, p, k) {
    const old = a.threads.get(k),
      desk = a.assigned.get(k),
      db = old?.projectId;
    const explicit = !!((p.did && desk === p.did) || (p.sid && db === p.sid));
    const other = !!((desk && desk !== p.did) || (db && db !== p.sid));
    return { explicit, other, old };
  }
  function review(a, b, p) {
    need(a.catalog.includes(p));
    const ids = new Set([
      ...a.assigned.keys(),
      ...a.threads.keys(),
      ...b.free,
      ...b.threads.keys(),
      ...b.assigned.keys(),
    ]);
    const rows = [];
    const byDesktop = new Map(b.catalog.map((x) => [x.did, x]));
    const ambiguous = p.ambiguous || b.multipleLocalMappings;
    const replacements = b.catalog.filter((x) =>
      sameRoots(x.rootPaths, p.rootPaths),
    );
    const riskyTarget =
      replacements.length > 1 ||
      replacements.some(
        (x) =>
          x.ambiguous ||
          x.linked ||
          x.remote ||
          x.inactive ||
          !sameRoots(x.rootPaths, p.rootPaths, true),
      );
    const competitors = new Set(
      [
        ...a.catalog.filter((x) => x !== p),
        ...b.catalog.filter((x) => !replacements.includes(x)),
      ].flatMap((x) => x.rootPaths.map(pathKey)),
    );
    for (const k of ids) {
      const { explicit, old, other } = evidence(a, p, k);
      const now = b.threads.get(k),
        desk = b.assigned.get(k),
        db = now?.projectId,
        marker = b.free.has(k);
      const path = !!(now && under(now.cwd, p.rootPaths));
      if (!explicit && !path && !marker) continue;
      let status, reason;
      if (!explicit && !path) {
        status = "excluded";
        reason = "unrelated";
      } else if (!now) {
        status = "absent";
        reason = b.hasServer ? "noRow" : "noServer";
      } else if (
        ambiguous ||
        p.remote ||
        a.mixed ||
        b.mixed ||
        now.child ||
        old?.child ||
        a.foreign.has(k) ||
        b.foreign.has(k)
      ) {
        status = "blocked";
        reason = ambiguous
          ? "mapping"
          : a.mixed || b.mixed
            ? "owners"
            : now.child || old?.child
              ? "child"
              : "remote";
      } else if (other || a.free.has(k)) {
        status = "blocked";
        reason = "oldConflict";
      } else if (desk || db) {
        const live = byDesktop.get(desk);
        const intact =
          explicit &&
          p.did &&
          desk === p.did &&
          p.sid &&
          p.sid === db &&
          live?.sid === db &&
          !live.ambiguous &&
          !live.remote &&
          !live.inactive &&
          b.hasMarkers &&
          b.server.has(db) &&
          sameRoots(p.rootPaths, live.rootPaths, true) &&
          !marker;
        status = intact ? "intact" : "blocked";
        reason = intact ? "both" : b.hasMarkers ? "assigned" : "markers";
      } else if (!marker) {
        status = "unknown";
        reason = "noMarker";
      } else if (explicit) {
        status = "prior";
        reason = "previous";
      } else if (riskyTarget || underAny(now.cwd, competitors)) {
        status = "blocked";
        reason = "overlap";
      } else {
        status = "hint";
        reason = "directory";
      }
      rows.push({
        id: k,
        status,
        reason,
        explicit,
        path,
        marker,
        now,
        desk,
        db,
      });
    }
    return rows;
  }
  const selectable = (r) => r.status === "prior" || r.status === "hint";
  function plan(p, rows, selected, demo = false) {
    const entries = rows
      .filter((r) => selected.has(r.id) && selectable(r))
      .map((r) => ({ id: r.id, evidence: r.status }));
    need(entries.length > 0 && entries.length === selected.size);
    return {
      format: PLAN,
      demo,
      original: { id: p.id, name: p.name, rootPaths: p.rootPaths },
      entries,
    };
  }
  function readPlan(raw) {
    need(object(raw).format === PLAN);
    const p = project(raw.original),
      seen = new Set();
    const entries = array(raw.entries).map((row) => {
      const k = id(object(row).id);
      need(
        !seen.has(k) && ["prior", "hint", "inventory"].includes(row.evidence),
      );
      seen.add(k);
      return { id: k, evidence: row.evidence };
    });
    need(entries.length > 0);
    return { format: PLAN, demo: flag(raw.demo), original: p, entries };
  }
  // Users with an independent recovery inventory can recheck known IDs without
  // reconstructing a project from directory hints or reusing its old cloud link.
  const threadID = /^[a-zA-Z0-9][a-zA-Z0-9_-]{0,127}$/;
  function canRestore(paths, ids) {
    return (
      ids.length > 0 &&
      ids.length <= 10000 &&
      ids.every((k) => threadID.test(k)) &&
      sameRoots(paths, paths, true)
    );
  }
  function inventory(ids, roots) {
    const lines = (raw) =>
      str(raw)
        .split(/\r?\n/)
        .map((x) => x.trim())
        .filter(Boolean);
    const rootPaths = lines(roots),
      listed = lines(ids);
    need(
      rootPaths.length &&
        rootPaths.every(pathKey) &&
        new Set(rootPaths.map(pathKey)).size === rootPaths.length,
    );
    need(listed.every((x) => threadID.test(x)));
    return readPlan({
      format: PLAN,
      demo: false,
      original: { id: "independent-inventory", name: rootPaths[0], rootPaths },
      entries: listed.map((id) => ({ id, evidence: "inventory" })),
    });
  }
  function verify(input, b, target) {
    const checked = readPlan(input);
    need(b.catalog.includes(target));
    const t = target;
    const rootsMatch = sameRoots(checked.original.rootPaths, t.rootPaths, true);
    return checked.entries.map((item) => {
      const k = item.id,
        now = b.threads.get(k),
        desk = b.assigned.get(k),
        db = now?.projectId,
        marker = b.free.has(k);
      let status = "blocked",
        reason;
      if (!now) {
        status = "absent";
        reason = b.hasServer ? "noRow" : "noServer";
      } else if (!t.did || !t.sid || t.ambiguous || !b.server.has(t.sid)) {
        reason = "mapping";
      } else if (t.remote) {
        reason = "remote";
      } else if (t.inactive) {
        reason = "inactive";
      } else if (!b.hasMarkers) {
        reason = "markers";
      } else if (t.linked) {
        reason = "linked";
      } else if (!rootsMatch) {
        reason = "roots";
      } else if (b.mixed || now.child || b.foreign.has(k)) {
        reason = b.mixed ? "owners" : now.child ? "child" : "remote";
      } else if (!desk && !db && marker) {
        status = "detached";
        reason = "stillFree";
      } else if (desk === t.did && db === t.sid && !marker) {
        status = "verified";
        reason = "both";
      } else {
        reason = "inconsistent";
      }
      return {
        id: k,
        status,
        reason,
        marker,
        now,
        desk,
        db,
        explicit: item.evidence === "prior",
      };
    });
  }
  function totals(rows, demo = false) {
    const counts = {};
    for (const r of rows) counts[r.status] = (counts[r.status] || 0) + 1;
    return {
      format: "ThreadDelta/project-counts-1",
      demo,
      total: rows.length,
      counts,
    };
  }
  return {
    FORMAT,
    PLAN,
    read,
    inventory,
    canRestore,
    review,
    plan,
    readPlan,
    verify,
    selectable,
    totals,
    under,
    underAny,
    sameRoots,
    pathKey,
    keys,
  };
})();
if (typeof module !== "undefined") module.exports = ProjectCheck;
