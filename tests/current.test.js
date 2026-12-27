const test = require("node:test");
const assert = require("node:assert/strict");
const pc = require("../src/projects");
const { inspect, folderHints } = require("../src/current");

const k = pc.keys;
const member = (projectId) => ({ projectKind: "local", projectId });
const project = (id, root) => ({ id, name: "Atlas", rootPaths: [root] });
const chat = (id, projectId, extra = {}) => ({
  id,
  projectId,
  cwd: "/work/Atlas",
  archived: false,
  child: false,
  owner: "private owner",
  title: "private title",
  ...extra,
});
const rows = (group) => group.rows.map((r) => r.id);
const find = (report, kind) => report.groups.find((g) => g.kind === kind);
const check = (raw) => inspect(pc.read(raw));

function sample() {
  return {
    format: pc.FORMAT,
    desktop: {
      [k.local]: {
        d1: project("d1", "/work/Atlas"),
        d2: project("d2", "/other/Atlas"),
      },
      [k.map]: { local: { d1: "s1", d2: "s2" } },
      [k.assigned]: {
        one: member("d1"),
        two: member("d1"),
        three: member("d1"),
      },
      [k.free]: ["outside"],
    },
    server: {
      projects: [project("s1", "/work/Atlas"), project("s2", "/other/Atlas")],
      threads: [
        chat("one", "s1", { thread_section_id: "pinned" }),
        chat("two", "s1", {
          archived: true,
          cwd: "/other/Atlas",
          thread_section_id: "notes",
        }),
        chat("three", "s1", { thread_section_id: "active" }),
        chat("outside", null),
      ],
    },
  };
}

test("three chats across sections, then an archived chat moves to a same-name project", () => {
  // openai/codex#69444. The sidebar and working directory do not define a membership.
  const data = sample();
  const before = check(data);
  assert.deepEqual(before.counts, { both: 3, unassigned: 1 });
  assert.deepEqual(rows(before.groups[0]), ["one", "three", "two"]);
  assert.deepEqual(rows(before.groups[1]), []);
  assert.deepEqual(rows(find(before, "unassigned")), ["outside"]);
  assert.equal(before.archived, 1);
  assert.equal(before.rows.find((r) => r.id === "two").cwd, "/other/Atlas");
  assert(!JSON.stringify(before).includes("private"));
  data.desktop[k.assigned].two = member("d2");
  data.server.threads[1].projectId = "s2";
  data.server.projects[1].name = "Recovered";
  const after = check(data);
  assert.deepEqual(rows(after.groups[0]), ["one", "three"]);
  assert.deepEqual(rows(after.groups[1]), ["two"]);
  assert.equal(after.groups[1].serverName, "Recovered");
  assert.equal(after.groups[1].rows[0].archived, true);
});

test("desktop-only assignments, marked server assignments and missing IDs remain distinct", () => {
  // openai/codex#69568. A move can leave threads.project_id null.
  const data = sample();
  data.server.threads[0].projectId = null;
  delete data.desktop[k.assigned].two;
  data.desktop[k.free].push("two");
  data.desktop[k.assigned].gone = member("d1");
  const view = check(data);
  assert.deepEqual(view.counts, {
    both: 1,
    desktop_only: 1,
    server_only: 1,
    missing: 1,
    unassigned: 1,
  });
  assert.deepEqual(rows(find(view, "unassigned")), ["outside"]);
  const byId = new Map(view.rows.map((r) => [r.id, r]));
  assert.equal(byId.get("gone").archived, null);
  assert.equal(byId.get("two").marker, true);
  assert.equal(byId.get("two").db, "s1");
  assert.equal(byId.get("two").desk, null);
  assert.equal(byId.get("two").status, "server_only");
  assert.equal(byId.get("one").db, null);
  assert.equal(byId.get("one").status, "desktop_only");
});

test("a contradiction is visible in both projects but counts once globally", () => {
  const data = sample();
  data.server.threads[1].projectId = "s2";
  const view = check(data);
  assert.deepEqual(view.counts, { both: 2, conflict: 1, unassigned: 1 });
  assert.equal(view.archived, 1);
  assert.equal(view.rows.length, 4);
  assert.equal(
    view.groups[0].rows.find((r) => r.id === "two"),
    view.groups[1].rows[0],
  );
  assert.equal(view.groups[1].rows[0].status, "conflict");
});

test("incomplete, ambiguous or reordered mappings never merge records by name or path", () => {
  for (const change of [
    (d) => delete d.desktop[k.map],
    (d) => (d.desktop[k.map].local.alias = "s1"),
    (d) => (d.desktop[k.map]["local:extra"] = { d1: "s1" }),
    (d) => (d.desktop[k.map].local.d2 = "s1"),
    (d) => (d.server.projects[0].rootPaths = ["/other/Atlas"]),
    (d) => {
      d.server.projects[0].rootPaths.push("/new");
      d.desktop[k.local].d1.rootPaths.unshift("/new");
    },
    (d) =>
      (d.server.projects[0].rootPaths = d.desktop[k.local].d1.rootPaths = []),
  ]) {
    const data = sample();
    change(data);
    const view = check(data);
    assert.deepEqual(
      view.counts,
      { conflict: 3, unassigned: 1 },
      String(change),
    );
    assert.deepEqual(rows(view.groups.find((g) => g.did === "d1")), [
      "one",
      "three",
      "two",
    ]);
    assert.deepEqual(rows(view.groups.find((g) => g.sid === "s1")), [
      "one",
      "three",
      "two",
    ]);
    assert.equal(view.groups.find((g) => g.sid === "s1").kind, "server");
  }
});

test("a stale local home cannot supply missing links for another local home", () => {
  const data = sample();
  for (const maps of [
    { "local:active": {}, "local:stale": { d1: "s1", d2: "s2" } },
    { "local:1": { d1: "s1" }, "local:2": { d2: "s2" } },
  ]) {
    data.desktop[k.map] = maps;
    const snapshot = pc.read(data);
    assert.equal(snapshot.multipleLocalMappings, true);
    assert(snapshot.catalog.every((p) => p.ambiguous && !(p.did && p.sid)));
    const view = inspect(snapshot);
    assert.equal(find(view, "paired"), undefined);
    assert.deepEqual(view.counts, { conflict: 3, unassigned: 1 });
    assert.equal(view.archived, 1);
  }
});

test("remote hosts do not interfere with a single local mapping", () => {
  const data = sample();
  data.desktop[k.map]["ssh:remote"] = { d1: "s2", d2: "s1" };
  const snapshot = pc.read(data);
  assert.equal(snapshot.multipleLocalMappings, false);
  assert.deepEqual(inspect(snapshot).counts, { both: 3, unassigned: 1 });
});

test("orphaned IDs and absent evidence cannot manufacture unassigned chats", () => {
  const data = sample();
  data.desktop[k.free] = ["gone", "one"];
  data.desktop[k.assigned].two = member("unknown");
  data.server.threads[1].projectId = "unknown";
  const view = check(data);
  assert.deepEqual(view.counts, { both: 1, missing: 1, conflict: 3 });
  assert.deepEqual(rows(find(view, "unassigned")), []);
  assert.deepEqual(rows(find(view, "unresolved")), ["gone", "outside", "two"]);
});

test("a partial snapshot cannot establish two-sided membership", () => {
  const data = sample();
  const left = check(data.desktop);
  assert.deepEqual(left.counts, { desktop_only: 3, blocked: 1 });
  assert.equal(left.rows.find((r) => r.id === "outside").reason, "noServer");
  const right = check({ ...data, desktop: null });
  assert.deepEqual(right.counts, { server_only: 3, conflict: 1 });
  assert(right.rows.every((r) => r.marker === null));
  delete data.desktop[k.free];
  const noList = check(data);
  assert.deepEqual(noList.counts, { blocked: 3, conflict: 1 });
  assert(noList.groups[0].rows.every((r) => r.reason === "markers"));
});

test("empty desktop catalog retains all server projects and separates projectless IDs", () => {
  // openai/codex#70009. Five server assignments and two explicit unassigned chats.
  const data = sample();
  data.desktop[k.local] = {};
  data.desktop[k.assigned] = {};
  data.server.projects = Array.from({ length: 15 }, (_, i) =>
    project("s" + i, "/project/" + i),
  );
  data.server.threads = Array.from({ length: 7 }, (_, i) =>
    chat("id" + i, i < 5 ? "s" + i : null),
  );
  data.desktop[k.free] = data.server.threads.map((r) => r.id);
  const view = check(data);
  assert.equal(view.groups.filter((g) => g.kind === "server").length, 15);
  assert.deepEqual(view.counts, { server_only: 5, unassigned: 2 });
  assert.deepEqual(rows(find(view, "unassigned")), ["id5", "id6"]);
});

test("mixed accounts stop the inventory before any rows are returned", () => {
  const data = sample();
  data.server.threads[2].owner = "another owner";
  assert.throws(() => check(data), /^Error: owners$/);
});

test("child, foreign, inactive and cloud-linked records never count as confirmed", () => {
  for (const [reason, change] of [
    ["child", (d) => (d.server.threads[0].child = true)],
    ["remote", (d) => (d.desktop[k.host] = { one: "another-machine" })],
    ["remote", (d) => (d.desktop[k.assigned].one.projectKind = "remote")],
    ["remote", (d) => (d.server.projects[0].hostId = "other")],
    ["inactive", (d) => (d.desktop[k.local].d1.deleted = true)],
    ["linked", (d) => (d.server.projects[0].linked = true)],
  ]) {
    const data = sample();
    change(data);
    const row = check(data).rows.find((r) => r.id === "one");
    assert.equal(row.status, "blocked");
    assert.equal(row.reason, reason);
  }
  const data = sample();
  data.server.threads[3].child = true;
  assert.deepEqual(rows(find(check(data), "unassigned")), []);
});

test("large current snapshots retain every ID without changing their inputs", () => {
  const data = sample();
  data.server.threads = Array.from({ length: 15000 }, (_, i) =>
    chat("chat-" + i, "s1", { archived: i % 3 === 0 }),
  );
  data.desktop[k.assigned] = Object.fromEntries(
    data.server.threads.map((r) => [r.id, member("d1")]),
  );
  data.desktop[k.free] = [];
  const input = pc.read(data);
  const baseline = structuredClone(input);
  const view = inspect(input);
  assert.equal(view.archived, 5000);
  assert.equal(view.counts.both, 15000);
  assert.equal(new Set(rows(view.groups[0])).size, 15000);
  view.groups[0].roots[0] = "/mutated-in-test";
  assert.deepEqual(input, baseline);
});

test("folder clues exclude assigned, child and remote IDs without changing project counts", () => {
  const data = sample();
  data.server.threads.push(
    chat("nested", null, { cwd: "/work/Atlas/src" }),
    chat("near", null, { cwd: "/work/AtlasTwo" }),
    chat("case", null, { cwd: "/work/atlas" }),
    chat("relative", null, { cwd: "/work/Atlas/../other" }),
    chat("child", null, { child: true }),
    chat("remote", null),
  );
  data.desktop[k.host] = { remote: "foreign" };
  const view = check(data);
  const before = structuredClone(view);
  const result = cluesFor(view, 0);
  assert.deepEqual(rows(result), ["nested", "outside"]);
  assert.equal(result.shared.size, 0);
  assert.deepEqual(view, before);
  assert.deepEqual(rows(cluesFor(view, 1)), []);
  data.desktop[k.local].d1.linked = true;
  assert.deepEqual(rows(cluesFor(check(data), 0)), []);
});

function cluesFor(view, index) {
  return folderHints(pc, view, view.groups[index]);
}

test("folder clues flag nested and shared roots, including Windows aliases", () => {
  const data = sample();
  data.desktop = null;
  data.server.projects[0].rootPaths = ["C:/Work/Atlas", "C:/work/Notes"];
  data.server.projects[1].rootPaths = ["c:/work/atlas/sub", "C:/Work/Notes"];
  data.server.threads = [
    chat("overlap", null, { cwd: "C:/WORK/Atlas/sub/src" }),
    chat("same", null, { cwd: String.raw`\\?\C:\Work\Notes` }),
    chat("just-one", null, { cwd: "c:/work/ATLAS/source" }),
    chat("outside", null, { cwd: "c:/work/ATLAS-unrelated" }),
  ];
  const view = check(data),
    hints = cluesFor(view, 0);
  assert.deepEqual(rows(hints), ["just-one", "overlap", "same"]);
  assert.deepEqual([...hints.shared], ["overlap", "same"]);
  assert.deepEqual(
    view.groups.map((g) => g.rows.length),
    [0, 0, 0, 4],
  );
});

test("unknown archive coverage stays distinct from an empty archive", () => {
  const data = sample();
  data.server.threads[1].archived = false;
  assert.equal(check(data).archived, 0);
  data.server.archiveAvailable = false;
  const view = check(data);
  assert.equal(view.archived, null);
  assert(view.rows.every((r) => r.archived === null));
  assert.equal(check(data.desktop).archived, null);
  assert.deepEqual(view.counts, { both: 3, unassigned: 1 });
  data.server.threads[1].archived = true;
  assert.throws(() => check(data), /Unsupported/);
});
