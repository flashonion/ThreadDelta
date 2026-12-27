// Fixed examples only. Each run creates fresh in-memory Desktop and server
// records and asks the same engines used by the offline checker to read them.
const TrialCases = (() => {
  const node = typeof module !== "undefined" && module.exports;
  const pc = node ? require("../src/projects") : ProjectCheck;
  const batch = node ? require("../src/project-batch") : ProjectBatch;
  const current = node ? require("../src/current") : CurrentProjects;

  const atlas = ["/Work/Atlas", "/Notes/Atlas"];
  const repeat = (count, project) => Array(count).fill(project);
  const idAt = (i) => "TD-" + (101 + i);

  // Keep the working folder fixed even when a project membership changes.
  // A null destination models an explicit Desktop projectless marker.
  function snapshot(roots, origins, destinations = origins, rebuilt = 0) {
    const k = pc.keys;
    const local = {},
      map = {},
      assigned = {},
      free = [];
    const projects = roots.map((root, i) => {
      const id = (i < rebuilt ? "rebuilt-" : "original-") + i;
      const name = root.split("/").pop();
      local[id] = { id, name, rootPaths: [root] };
      map[id] = "server-" + id;
      return local[id];
    });
    const threads = origins.map((origin, i) => {
      const id = idAt(i);
      const target = projects[destinations[i]];
      if (target) assigned[id] = { projectKind: "local", projectId: target.id };
      else free.push(id);
      return {
        id,
        cwd: roots[origin],
        projectId: target ? map[target.id] : null,
        child: false,
        archived: id === "TD-103",
      };
    });
    return pc.read({
      format: pc.FORMAT,
      desktop: {
        [k.local]: local,
        [k.map]: { local: map },
        [k.assigned]: assigned,
        [k.free]: free,
      },
      server: {
        projects: projects.map((p) => ({ ...p, id: map[p.id] })),
        threads,
      },
    });
  }

  function hidden(moved = false) {
    const original = [0, 0, 0, 1, 1];
    const now = original.slice();
    if (moved) now[2] = 1;
    const result = current.inspect(snapshot(atlas, original, now));
    const groups = result.groups
      .filter((g) => g.kind === "paired")
      .map((g) => ({
        name: g.name,
        root: g.roots[0],
        rows: g.rows.map(({ id, archived, cwd, status }) => ({
          id,
          archived,
          cwd,
          status,
        })),
      }));
    return { groups, total: result.rows.length, archived: result.archived };
  }

  function swap(swapped = true) {
    // Preserve the first five IDs from the small Atlas example. Rebuild
    // three projects of 62, 16 and 43 chats alongside 33 unaffected projects.
    const roots = [...atlas, "/Work/Cedar"];
    const original = [
      0,
      0,
      0,
      1,
      1,
      ...repeat(59, 0),
      ...repeat(14, 1),
      ...repeat(43, 2),
    ];
    const restored = original.length;
    for (let i = 1; i <= 33; i++) {
      original.push(...repeat(3, roots.length));
      roots.push("/Work/Project " + i);
    }
    const now = original.slice();
    if (swapped) [now[0], now[3]] = [now[3], now[0]];
    const earlier = snapshot(roots, original);
    const later = snapshot(roots, original, now, 3);
    const result = batch.compare(pc, earlier, later);
    const errors = [];
    const groups = result.groups.map(({ original, rows }) => {
      const root = original.rootPaths[0];
      let verified = 0;
      for (const row of rows) {
        if (row.status === "verified") verified++;
        else
          errors.push({
            id: row.id,
            expected: root,
            actual: row.actual?.rootPaths[0],
          });
      }
      return { name: original.name, root, total: rows.length, verified };
    });
    return {
      total: result.total,
      verified: result.verified,
      restored,
      controls: result.total - restored,
      errors,
      groups,
    };
  }

  function lost(stage = "lost") {
    if (!["lost", "restored", "undone"].includes(stage))
      throw new RangeError("Unknown example stage");
    const original = [...repeat(39, 0), 1, 1];
    const detached = [...repeat(39, null), 1, 1];
    const before = snapshot(atlas, original);
    const afterLoss = snapshot(atlas, original, detached, 1);
    const project = before.catalog[0];
    const review = pc.review(before, afterLoss, project);
    const selected = new Set(
      review.filter((r) => r.status === "prior").map((r) => r.id),
    );
    const sample = pc.plan(project, review, selected, true);
    const now =
      stage === "restored" ? snapshot(atlas, original, original, 1) : afterLoss;
    const checked = pc.verify(sample, now, now.catalog[0]);
    return {
      total: checked.length,
      verified: checked.filter((r) => r.status === "verified").length,
      detached: checked.filter((r) => r.status === "detached").length,
      ids: checked.map((r) => r.id),
    };
  }

  return { hidden, swap, lost };
})();

if (typeof module !== "undefined") module.exports = TrialCases;
