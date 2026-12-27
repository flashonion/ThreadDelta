// All names, paths and records here are synthetic. The public audit gave totals,
// not a list of which IDs overlapped between snapshots.
const test = require("node:test");
const assert = require("node:assert/strict");
const P = require("../src/projects");
const K = P.keys;
const root = "C:\\Work\\Atlas";
const conversationIds = Array.from(
  { length: 39 },
  (_, i) => "thread-" + (i + 1),
);
const controls = ["sibling", "elsewhere"];
const assign = (projectId) => ({ projectKind: "local", projectId });
const project = (id, paths = [root]) => ({
  id,
  name: "Atlas",
  rootPaths: paths,
});
const member = (id, projectId = null) => ({
  id,
  projectId,
  cwd: "c:/work/atlas/src",
  archived: false,
  child: false,
  owner: "1",
});

function before(priorCount = 20) {
  const keys = conversationIds.slice(0, priorCount);
  if (priorCount === 20) keys.push("old-only");
  return {
    [K.local]: {
      old: { ...project("old"), chatGptBacking: { id: "cloud-secret" } },
    },
    [K.assigned]: Object.fromEntries(keys.map((k) => [k, assign("old")])),
    [K.free]: [],
  };
}

function detached() {
  const threads = conversationIds.map((id) => member(id));
  // Old explicit assignment survives a change to a projectless directory.
  threads[0].cwd = "C:/Documents/Codex/unassigned";
  threads[1].archived = true;
  threads[1].title = "private title";
  threads.push(
    { ...member(controls[0]), cwd: root + "-demo" },
    { ...member(controls[1]), cwd: "D:/Elsewhere" },
  );
  return {
    format: P.FORMAT,
    desktop: {
      [K.local]: {},
      [K.free]: [...conversationIds, ...controls],
      [K.assigned]: {},
    },
    server: { projects: [], threads },
  };
}

function replacement() {
  return {
    format: P.FORMAT,
    desktop: {
      [K.local]: { new: project("new") },
      [K.map]: { "local:1": { new: "native" } },
      [K.free]: [],
      [K.assigned]: Object.fromEntries(
        conversationIds.map((k) => [k, assign("new")]),
      ),
    },
    server: {
      projects: [project("native", ["c:/WORK/Atlas/"])],
      threads: conversationIds.map((k) => member(k, "native")),
    },
  };
}

function review(old = before(), current = detached()) {
  const a = P.read(old),
    b = P.read(current),
    target = a.catalog[0];
  return { target, rows: P.review(a, b, target) };
}
function plan() {
  const { target, rows } = review();
  return P.plan(target, rows, new Set(conversationIds));
}
function verify(current, checklist = plan()) {
  const b = P.read(current);
  return P.verify(checklist, b, b.catalog[0]);
}

for (const prior of [20, 21]) {
  test(`39 surviving IDs with ${prior} previous assignments and ${39 - prior} path-only suggestions`, () => {
    const old = before(prior);
    const current = detached();
    assert.equal(Object.keys(old[K.assigned]).length, 21);
    assert.equal(current.desktop[K.free].length, 41);
    const { target, rows } = review(old, current);
    assert.equal(target.linked, true);
    assert.deepEqual(P.totals(rows).counts, {
      prior,
      hint: 39 - prior,
      excluded: 2,
      ...(prior === 20 ? { absent: 1 } : {}),
    });
    assert.deepEqual(
      rows
        .filter(P.selectable)
        .map((r) => r.id)
        .sort(),
      [...conversationIds].sort(),
    );
    if (prior === 20)
      assert.equal(rows.find((r) => r.id === "old-only").status, "absent");
    assert.equal(rows.find((r) => r.id === "thread-1").path, false);
    assert.equal(rows.find((r) => r.id === "thread-2").now.archived, true);
    assert(
      rows
        .filter((r) => r.status === "hint")
        .every((r) => !r.explicit && r.path && r.marker),
    );
  });
}

test("a reviewed selection contains only chosen IDs and preserves evidence strength", () => {
  const { target, rows } = review();
  for (const k of ["old-only", "sibling", "ghost"])
    assert.throws(() => P.plan(target, rows, new Set(["thread-1", k])));
  assert.throws(() => P.plan(target, rows, new Set()));
  const selected = P.plan(
    target,
    rows,
    new Set(["thread-2", "thread-39"]),
    true,
  );
  assert.deepEqual(selected.entries, [
    { id: "thread-2", evidence: "prior" },
    { id: "thread-39", evidence: "hint" },
  ]);
  const serialized = JSON.stringify(selected);
  for (const token of ["cloud-secret", "private title", "thread-15", "/src"])
    assert(!serialized.includes(token));
  const imported = P.readPlan(JSON.parse(serialized));
  assert(imported.demo);
  assert.deepEqual(imported.entries, selected.entries);
  const stats = P.totals(rows, true);
  assert.deepEqual(stats, {
    format: "ThreadDelta/project-counts-1",
    demo: true,
    total: 42,
    counts: { prior: 20, hint: 19, absent: 1, excluded: 2 },
  });
});

test("a NULL server project alone and a Desktop-only snapshot cannot prove detachment", () => {
  const raw = detached();
  raw.desktop[K.free] = [];
  const { rows } = review(before(), raw);
  assert.equal(rows.filter(P.selectable).length, 0);
  assert.equal(rows.find((r) => r.id === "thread-1").status, "unknown");
  const desktopOnly = review(before(), detached().desktop).rows;
  assert.equal(desktopOnly.filter(P.selectable).length, 0);
  assert.equal(desktopOnly.find((r) => r.id === "thread-1").reason, "noServer");
});

test("neither old projectless markers nor existing assignments may be reclassified by path", () => {
  const a = before(),
    b = detached();
  a[K.free] = ["thread-1", "thread-28"];
  a[K.assigned]["thread-29"] = assign("other");
  b.desktop[K.assigned]["thread-30"] = assign("other");
  b.server.threads[30].projectId = "other";
  const { rows } = review(a, b);
  for (const i of [1, 28, 29, 30, 31])
    assert.equal(rows.find((r) => r.id === "thread-" + i).status, "blocked");
});

test("archive membership, child threads, remote hosts and mixed owners stay distinct", () => {
  const a = before(),
    b = detached();
  b.server.threads[0].child = true;
  b.desktop[K.host] = { "thread-3": "durable", "thread-4": "local" };
  a[K.host] = { "thread-5": "other" };
  b.desktop[K.assigned]["thread-6"] = {
    projectKind: "remote",
    projectId: "old",
  };
  const { rows } = review(a, b);
  assert.deepEqual(
    rows.slice(0, 6).map((r) => r.reason),
    ["child", "previous", "remote", "previous", "remote", "remote"],
  );
  b.server.threads[1].owner = "2";
  assert(!review(a, b).rows.some(P.selectable));
  const after = replacement();
  after.server.threads[10].owner = "2";
  assert(verify(after).every((r) => r.status === "blocked"));
});

test("directory hints respect path boundaries, drive letters, UNC and POSIX case", () => {
  for (const [cwd, path, expected] of [
    ["c:/work/ATLAS/src", root, true],
    [String.raw`\\?\C:\Work\Atlas\src`, root, true],
    [String.raw`\\?\UNC\Host\Share\Work\Atlas`, "//host/share/work", true],
    ["C:/Work/Atlas-B", root, false],
    ["C:/Work/Atlas/../Elsewhere", root, false],
    ["C:/Work/Atlas", "C:/", false],
    ["/work/Atlas", "/work/atlas", false],
    ["/work/atlas/logs", "/work/atlas/", true],
    ["relative/atlas", "relative", false],
    ["/home/src", "/", false],
  ])
    assert.equal(P.under(cwd, [path]), expected, cwd);
  assert(P.sameRoots([root, "/other"], ["/other", "c:/WORK/ATLAS"]));
  assert(!P.sameRoots([], []));
  assert(!P.sameRoots([root], [root, "/other"]));
});

test("competing roots on either side block directory-based recovery", () => {
  for (const side of ["old", "current"]) {
    const a = before(),
      b = detached();
    (side === "old" ? a : b.desktop)[K.local].nested = project("nested", [
      "C:/Work/Atlas/src",
    ]);
    const { rows } = review(a, b);
    assert.equal(rows.find((r) => r.id === "thread-39").reason, "overlap");
    assert.equal(rows.find((r) => r.id === "thread-2").status, "prior");
  }
  const current = detached();
  current.desktop[K.local] = {
    first: project("first"),
    second: project("second"),
  };
  const { rows } = review(before(), current);
  assert.equal(rows.find((r) => r.id === "thread-39").reason, "overlap");
});

test("a server-only baseline supports evidence but a single store cannot verify recovery", () => {
  const old = replacement();
  old.desktop = null;
  const { rows } = review(old);
  assert.equal(rows.filter((r) => r.status === "prior").length, 39);
  assert(verify(old).every((r) => r.status === "blocked"));
});

test("a fresh project can verify all 39 reviewed IDs, without trusting order or name", () => {
  const b = replacement();
  b.server.threads.reverse();
  b.desktop[K.local].new.name = "Renamed";
  const results = verify(b);
  assert.deepEqual(P.totals(results).counts, { verified: 39 });
  assert.deepEqual(
    results.map((r) => r.id),
    conversationIds,
  );
  assert.equal(results.filter((r) => r.explicit).length, 20);
  assert.deepEqual(P.totals(review(b, b).rows).counts, { intact: 39 });
});

test("a replacement with the right total but one differently assigned ID fails that row", () => {
  const b = replacement();
  b.server.threads[8].projectId = "other";
  assert.deepEqual(P.totals(verify(b)).counts, { verified: 38, blocked: 1 });
  const result = verify(b).find((r) => r.id === "thread-9");
  assert.equal(result.reason, "inconsistent");
  b.server.threads[8] = member("unrelated", "native");
  assert.deepEqual(P.totals(verify(b)).counts, { verified: 38, absent: 1 });
});

test("retained projectless markers and one-sided changes cannot pass the restart check", () => {
  const b = replacement();
  b.desktop[K.free] = ["thread-1", "thread-2"];
  delete b.desktop[K.assigned]["thread-2"];
  b.server.threads[1].projectId = null;
  b.server.threads[2].projectId = null;
  b.desktop[K.host] = { "thread-4": "other" };
  b.server.threads[4].child = true;
  const rows = verify(b);
  assert.deepEqual(
    rows.slice(0, 5).map((r) => r.reason),
    ["inconsistent", "stillFree", "inconsistent", "remote", "child"],
  );
  assert.deepEqual(P.totals(rows).counts, {
    verified: 34,
    blocked: 4,
    detached: 1,
  });
});

test("unmapped, ambiguous, unrelated or cloud-linked replacement projects fail closed", () => {
  for (const change of [
    (b) => delete b.desktop[K.map],
    (b) => (b.desktop[K.map] = { "ssh:remote": { new: "native" } }),
    (b) => (b.desktop[K.map]["local:2"] = { new: "another-server" }),
    (b) => (b.desktop[K.map]["local:1"].other = "native"),
    (b) => (b.server.projects[0].rootPaths = ["C:/work/wrong"]),
    (b) => {
      b.desktop[K.local].new.rootPaths = b.server.projects[0].rootPaths = [
        "C:/work/wrong",
      ];
    },
    (b) => (b.desktop[K.local].new.chatGptBacking = { id: "secret" }),
    (b) => (b.server.projects[0].linked = true),
  ]) {
    const b = replacement();
    change(b);
    assert(verify(b).every((r) => r.status === "blocked"));
  }
});

test("multiple local homes prevent verification and checklist selection on either side", () => {
  const ambiguous = replacement();
  ambiguous.desktop[K.map]["local:2"] = {};
  assert(
    verify(ambiguous).every(
      (r) => r.status === "blocked" && r.reason === "mapping",
    ),
  );
  const free = detached();
  free.desktop[K.map] = ambiguous.desktop[K.map];
  for (const { target, rows } of [review(ambiguous), review(before(), free)]) {
    assert.equal(rows.filter((r) => r.reason === "mapping").length, 39);
    assert(!rows.some(P.selectable));
    assert.throws(() => P.plan(target, rows, new Set(conversationIds)));
  }
  const single = replacement();
  single.desktop[K.map]["ssh:remote"] = { new: "another-server" };
  assert(verify(single).every((r) => r.status === "verified"));
});

test("reject unsupported imports, duplicate rows, malformed marker and assignment types", () => {
  for (const patch of [
    (b) => (b.format = "ThreadDelta/2"),
    (b) => b.server.threads.push(b.server.threads[0]),
    (b) => b.server.projects.push(b.server.projects[0]),
    (b) => (b.server.threads[0].child = "false"),
    (b) => (b.server.threads[0].id = "\0id"),
    (b) => (b.desktop[K.local].new.id = "different"),
    (b) => (b.desktop[K.free] = [null]),
    (b) =>
      (b.desktop[K.assigned].bad = { projectKind: "local", projectId: null }),
  ]) {
    const b = replacement();
    patch(b);
    assert.throws(() => P.read(b));
  }
  for (const raw of [
    {},
    null,
    [],
    { format: P.FORMAT, desktop: null, server: null },
  ])
    assert.throws(() => P.read(raw));
  const p = plan(),
    row = p.entries[0];
  for (const patch of [
    { demo: 1 },
    { format: "ThreadDelta/2" },
    { entries: [] },
    { entries: [row, row] },
    { entries: [{ id: "", evidence: "prior" }] },
    { entries: [{ ...row, evidence: "verified" }] },
  ])
    assert.throws(() => P.readPlan({ ...p, ...patch }));
});

test("independent ID inventory rechecks memberships without needing an old registration", () => {
  const manual = P.inventory(conversationIds.join("\r\n"), root);
  assert.equal(manual.entries.length, 39);
  assert(manual.entries.every((e) => e.evidence === "inventory"));
  assert.deepEqual(P.totals(verify(replacement(), manual)).counts, {
    verified: 39,
  });
  for (const [ids, folder] of [
    ["a\na", root],
    ["a,b", root],
    ["title x", root],
    ["a", ""],
    ["", root],
    ["b", "relative"],
    ["a", root + "\n" + root],
  ])
    assert.throws(() => P.inventory(ids, folder));
});
test("malformed snapshot sections cannot silently disable a check", () => {
  assert.throws(() => P.read({ ...replacement(), desktop: false }));
  assert.throws(() => P.read({ ...replacement(), server: 0 }));
});

test("recheck requires explicit marker coverage and rejects repeated markers", () => {
  const current = replacement();
  delete current.desktop[K.free];
  assert(verify(current).every((r) => r.reason === "markers"));
  assert(
    review(replacement(), current).rows.every((r) => r.status === "blocked"),
  );
  current.desktop[K.free] = ["thread-1", "thread-1"];
  assert.throws(() => P.read(current));
});

test("project and assignment host IDs cannot be masked by matching local IDs", () => {
  const current = replacement();
  current.desktop[K.assigned]["thread-1"].hostId = "other";
  assert.deepEqual(P.totals(verify(current)).counts, {
    blocked: 1,
    verified: 38,
  });
  current.server.projects[0].hostId = "other";
  assert(verify(current).every((r) => r.reason === "remote"));
  delete current.server.projects[0].hostId;
  current.desktop[K.local].new.hostId = "other";
  assert(verify(current).every((r) => r.reason === "remote"));
  assert(!review(current).rows.some(P.selectable));
  const old = before();
  old[K.assigned]["thread-2"].hostId = "other";
  assert.equal(
    review(old).rows.find((r) => r.id === "thread-2").reason,
    "remote",
  );
});

test("retired destinations and prefixed cloud markers cannot pass verification", () => {
  for (const [key, value] of [
    ["deleted", true],
    ["deletedAt", 42],
    ["retired", true],
    ["inactive", true],
    ["codex.chatGptBacking", {}],
    ["codex.retiredChatGptBacking", {}],
    ["codex.chatGptBackingCreation", {}],
  ]) {
    const current = replacement();
    current.desktop[K.local].new[key] = value;
    assert(
      verify(current).every((r) => r.status === "blocked"),
      key,
    );
  }
});

test("the same folder set in a different order never confirms the original project", () => {
  const current = replacement();
  const roots = [root, "D:/Shared"];
  const checklist = P.inventory(conversationIds.join("\n"), roots.join("\n"));
  current.desktop[K.local].new.rootPaths = [...roots];
  current.server.projects[0].rootPaths = [...roots];
  assert(verify(current, checklist).every((r) => r.status === "verified"));
  current.server.projects[0].rootPaths.reverse();
  assert(verify(current, checklist).every((r) => r.reason === "mapping"));
  current.desktop[K.local].new.rootPaths.reverse();
  assert(verify(current, checklist).every((r) => r.reason === "roots"));
  assert(
    !review(beforeMulti(roots), current).rows.some(
      (r) => r.status === "intact",
    ),
  );
  function beforeMulti(paths) {
    const old = replacement();
    old.desktop[K.local].new.rootPaths = old.server.projects[0].rootPaths =
      paths;
    return old;
  }
});

test("large nested profiles keep only unambiguous folder hints", () => {
  const old = before(0);
  const data = detached();
  data.desktop[K.free] = [];
  data.server.threads = [];
  for (let i = 0; i < 200; ++i) {
    const id = "p-" + i;
    data.desktop[K.local][id] = project(id, [root + "/dept/" + i]);
  }
  for (let i = 0; i < 10000; ++i) {
    const id = "candidate-" + i;
    data.server.threads.push({
      ...member(id),
      cwd: root + "/dept/" + (i % 400) + "/logs/tmp",
    });
    data.desktop[K.free].push(id);
  }
  assert.deepEqual(P.totals(review(old, data).rows).counts, {
    blocked: 5000,
    hint: 5000,
  });
});

test("HTML recovery checklist constraints match the desktop importer", () => {
  const ids = Array.from({ length: 10000 }, (_, i) => "thread-" + i);
  assert(P.canRestore([root], ids));
  assert(!P.canRestore([root], [...ids, "overflow"]));
  assert(!P.canRestore([root], ["invalid:id"]));
  assert(!P.canRestore([root, root], ["thread-1"]));
  assert(!P.canRestore([], ["thread-1"]));
});
