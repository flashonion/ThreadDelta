// Recheck all explicit historical memberships without creating a repair plan.
const ProjectBatch = (() => {
  // A second project with the same folders in a different order still
  // competes for the match. Check exact order after establishing uniqueness.
  function folderKey(pc, project) {
    const paths = project.rootPaths.map(pc.pathKey);
    if (
      !paths.length ||
      paths.some((x) => !x) ||
      new Set(paths).size !== paths.length
    )
      return null;
    return JSON.stringify(paths.sort());
  }

  function index(pc, snapshot) {
    const desktop = new Map(),
      server = new Map(),
      folders = new Map();
    const add = (map, key, project) => {
      if (key !== null) map.set(key, map.has(key) ? null : project);
    };
    for (const p of snapshot.catalog) {
      add(desktop, p.did, p);
      add(server, p.sid, p);
      const key = folderKey(pc, p);
      add(folders, key, p);
      // A bad mapping can hide a second, competing server root in the
      // combined catalog. That path cannot establish a unique match either.
      const other = snapshot.server.get(p.sid);
      if (other && p.ambiguous) {
        const second = folderKey(pc, other);
        if (second !== null && second !== key) folders.set(second, null);
      }
    }
    return { desktop, server, folders };
  }

  function history(a, old) {
    const unknown = { id: "", name: "", rootPaths: [], unknown: true };
    const ids = new Set(a.assigned.keys()),
      groups = new Map();
    for (const row of a.threads.values()) if (row.projectId) ids.add(row.id);
    // Count a disputed ID only once, even when the two stores point to
    // different projects. Never infer an earlier membership from the cwd.
    for (const id of ids) {
      const row = a.threads.get(id);
      const left = old.desktop.get(a.assigned.get(id));
      const right = old.server.get(row?.projectId);
      const p = left || right || unknown;
      let reason = null;
      if (a.mixed) reason = "owners";
      else if (p.remote || a.foreign.has(id)) reason = "remote";
      else if (row?.child) reason = "child";
      else if (p.unknown || p.ambiguous || p.inactive) reason = "oldMapping";
      else if (a.free.has(id)) reason = "oldConflict";
      else if (a.hasDesktop && a.hasServer) {
        // A legacy single-store source is useful. If both stores were
        // supplied, neither may silently override missing or contrary data.
        if (!p.did || !p.sid || !a.server.has(p.sid) || !a.hasMarkers)
          reason = "oldMapping";
        else if (left !== right) reason = "oldConflict";
      }
      if (!groups.has(p)) groups.set(p, new Map());
      groups.get(p).set(id, reason);
    }
    return groups;
  }

  function currentMembers(b, live) {
    const groups = new Map();
    function add(project, id) {
      if (!project) return;
      if (!groups.has(project)) groups.set(project, new Set());
      groups.get(project).add(id);
    }
    for (const [id, did] of b.assigned) add(live.desktop.get(did), id);
    for (const row of b.threads.values())
      add(live.server.get(row.projectId), row.id);
    return groups;
  }

  function compare(pc, a, b) {
    const old = index(pc, a),
      live = index(pc, b);
    const current = currentMembers(b, live);
    const groups = [],
      counts = {};
    let total = 0;
    for (const [original, expected] of history(a, old)) {
      const key = folderKey(pc, original);
      const candidate = live.folders.get(key);
      let problem = null;
      if (!key) problem = "roots";
      else if (old.folders.get(key) !== original || candidate === null)
        problem = "overlap";
      else if (
        !candidate ||
        !pc.sameRoots(original.rootPaths, candidate.rootPaths, true)
      )
        problem = "roots";
      else if (
        candidate.ambiguous ||
        !candidate.did ||
        !candidate.sid ||
        !b.server.has(candidate.sid)
      )
        problem = "mapping";

      const target = problem ? null : candidate;
      const rows = [],
        entries = [];
      for (const [id, priorIssue] of expected) {
        const reason = priorIssue || problem;
        if (reason) rows.push({ id, status: "blocked", reason });
        else entries.push({ id, evidence: "prior" });
      }
      if (entries.length) {
        const input = { format: pc.PLAN, original, entries, demo: false };
        for (const { id, status, reason } of pc.verify(input, b, target)) {
          const item = { id, status, reason };
          // Show a different actual folder only if both current records
          // agree on that destination. A matching cwd cannot prove it.
          if (reason === "inconsistent" && !b.free.has(id)) {
            const actual = live.desktop.get(b.assigned.get(id));
            if (
              actual &&
              actual !== target &&
              !actual.ambiguous &&
              !actual.remote &&
              !actual.inactive &&
              !actual.linked &&
              actual.sid &&
              b.server.has(actual.sid) &&
              actual === live.server.get(b.threads.get(id)?.projectId)
            ) {
              item.actual = actual;
            }
          }
          rows.push(item);
        }
      }

      // Extras are the union of current desktop and server IDs outside the
      // earlier group. Newly created chats can legitimately contribute.
      let extras = null;
      if (
        target &&
        !target.linked &&
        !target.remote &&
        !target.inactive &&
        !b.mixed &&
        b.hasMarkers
      ) {
        extras = 0;
        for (const id of current.get(target) || [])
          if (!expected.has(id)) extras++;
      }
      total += rows.length;
      for (const row of rows)
        counts[row.status] = (counts[row.status] || 0) + 1;
      groups.push({ original, target, rows, extras });
    }
    return { groups, total, verified: counts.verified || 0, counts };
  }
  return { compare };
})();
if (typeof module !== "undefined") module.exports = ProjectBatch;
