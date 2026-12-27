// Browse a single ProjectCheck.read snapshot. This view never constructs a
// repair plan and does not infer former memberships from a working folder.
const CurrentProjects = (() => {
  function index(snapshot) {
    const groups = [],
      desktop = new Map(),
      server = new Map();
    function add(kind, project, did = null, sid = null) {
      const group = {
        kind,
        name: project?.name ?? "",
        canExplore: !!project && !restriction(project),
        roots: project ? [...project.rootPaths] : [],
        did,
        sid,
        rows: [],
      };
      if (did) desktop.set(did, group);
      if (sid) {
        server.set(sid, group);
        const name = snapshot.server.get(sid).name;
        if (did && name !== group.name) group.serverName = name;
      }
      groups.push(group);
      return group;
    }
    // ProjectCheck has already validated one-to-one IDs and the ordered roots.
    // Its combined catalog may hide a server record behind an ambiguous link.
    // Give every such record a separate group below, even if its name matches.
    for (const p of snapshot.catalog) {
      if (!p.did) continue;
      const paired =
        p.sid && snapshot.server.has(p.sid) && !p.ambiguous && !p.remote;
      if (paired) add("paired", p, p.did, p.sid);
      else add("desktop", p, p.did);
    }
    for (const p of snapshot.server.values())
      if (!server.has(p.id)) add("server", p, null, p.id);
    const free = add("unassigned");
    const unresolved = add("unresolved");
    return { groups, desktop, server, free, unresolved };
  }

  function restriction(project) {
    if (project?.remote) return "remote";
    if (project?.inactive) return "inactive";
    if (project?.linked) return "linked";
    return null;
  }

  function classify(s, row, left, right, unresolved, thread) {
    const reason =
      (thread?.child && "child") ||
      (s.foreign.has(row.id) && "remote") ||
      restriction(s.local.get(row.desk)) ||
      restriction(s.server.get(row.db));
    if (reason) {
      row.reason = reason;
      return "blocked";
    }
    if (s.hasServer && !thread) return "missing";
    if (left === unresolved || right === unresolved) return "conflict";
    if (left) {
      if (row.marker || (right && left !== right)) return "conflict";
      if (!right) return "desktop_only";
      if (!s.hasMarkers) {
        row.reason = "markers";
        return "blocked";
      }
      return "both";
    }
    // A stale Desktop projectless marker can coexist with a server assignment.
    // Keep the positive membership visible together with its marker.
    if (right) return "server_only";
    if (!s.hasServer) {
      row.reason = "noServer";
      return "blocked";
    }
    return row.marker ? "unassigned" : "conflict";
  }

  function inspect(s) {
    if (s.mixed) throw new Error("owners");
    const { groups, desktop, server, free, unresolved } = index(s);
    const ids = new Set(s.threads.keys());
    for (const source of [s.assigned.keys(), s.free, s.foreign])
      for (const id of source) ids.add(id);
    const rows = [],
      counts = {};
    let archived = 0;
    for (const id of [...ids].sort()) {
      const thread = s.threads.get(id);
      // Pick only display fields, even when an imported JSON includes titles.
      const row = {
        id,
        archived: s.archiveAvailable ? (thread?.archived ?? null) : null,
        cwd: thread?.cwd ?? "",
        desk: s.assigned.get(id) ?? null,
        db: thread?.projectId ?? null,
        marker: s.hasMarkers ? s.free.has(id) : null,
      };
      const left = row.desk ? desktop.get(row.desk) || unresolved : null;
      const right = row.db ? server.get(row.db) || unresolved : null;
      row.status = classify(s, row, left, right, unresolved, thread);
      // One disputed chat may need inspection in two projects. Only the global
      // row list defines distinct totals, including the number archived.
      if (left) left.rows.push(row);
      if (right && left !== right) right.rows.push(row);
      if (!left && !right)
        (row.status === "unassigned" ? free : unresolved).rows.push(row);
      rows.push(row);
      counts[row.status] = (counts[row.status] || 0) + 1;
      if (row.archived) archived++;
    }
    if (!unresolved.rows.length) groups.pop();
    return {
      groups,
      rows,
      counts,
      archived: s.archiveAvailable ? archived : null,
    };
  }

  // Working folders are independent clues. Do not add these rows to a group,
  // set a project ID or feed the result back into verification.
  function folderHints(pc, report, group) {
    const matches = { rows: [], shared: new Set() };
    if (!group?.canExplore || !report.groups.includes(group)) return matches;
    const roots = new Set(group.roots.map(pc.pathKey).filter(Boolean));
    if (!roots.size) return matches;
    const others = new Set();
    for (const other of report.groups) {
      if (other === group) continue;
      for (const path of other.roots) {
        const key = pc.pathKey(path);
        if (key) others.add(key);
      }
    }
    for (const row of report.rows) {
      if (
        row.desk ||
        row.db ||
        !["unassigned", "conflict"].includes(row.status)
      )
        continue;
      if (!pc.underAny(row.cwd, roots)) continue;
      matches.rows.push(row);
      if (pc.underAny(row.cwd, others)) matches.shared.add(row.id);
    }
    return matches;
  }
  return { inspect, folderHints };
})();
if (typeof module !== "undefined") module.exports = CurrentProjects;
