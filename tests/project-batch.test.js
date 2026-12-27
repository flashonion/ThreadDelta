const test = require("node:test");
const assert = require("node:assert/strict");
const pc = require("../src/projects");
const batch = require("../src/project-batch");
const k = pc.keys;
const link = (projectId) => ({ projectKind: "local", projectId });
const project = (id, paths) => ({ id, name: "Atlas", rootPaths: paths });
const thread = (id, projectId) => ({
  id,
  projectId,
  owner: "1",
  child: false,
  archived: false,
  cwd: "/same/cwd",
  title: "private test title",
});

function snapshot(sizes = [1], rebuild = false) {
  const projects = [],
    threads = [],
    local = {},
    pairs = {},
    assigned = {};
  sizes.forEach((size, index) => {
    const suffix = (rebuild && index < 3 ? "fresh" : "old") + index;
    const did = "d" + suffix,
      sid = "s" + suffix;
    const root =
      index === 3
        ? "/Users/example/Documents/ChatGPT/Atlas"
        : "/Users/example/Atlas" + (index || "");
    local[did] = project(did, [root]);
    projects.push(project(sid, [root]));
    pairs[did] = sid;
    for (let j = 0; j < size; j++) {
      const id = "t-" + index + "-" + j;
      assigned[id] = link(did);
      threads.push(thread(id, sid));
    }
  });
  return {
    format: pc.FORMAT,
    desktop: {
      [k.local]: local,
      [k.assigned]: assigned,
      [k.free]: [],
      [k.map]: { "local:mac": pairs },
    },
    server: { projects, threads },
  };
}

const check = (a, b) => batch.compare(pc, pc.read(a), pc.read(b));
const first = (a, b) => check(a, b).groups[0].rows[0];

test("36 same-name projects, 121 reassigned and 99 unaffected chats", () => {
  // Synthetic local outcome modeled on openai/codex#70776.
  const sizes = [62, 16, 43, ...Array(33).fill(3)];
  const a = snapshot(sizes),
    b = snapshot(sizes, true);
  a.desktop[k.local].dold0.chatGptBacking = { id: "private identifier" };
  b.server.projects.reverse();
  b.server.threads.reverse();
  b.desktop[k.local].dfresh1.name = "Renamed";
  const report = check(a, b);
  assert.equal(report.groups.length, 36);
  assert.equal(report.total, 220);
  assert.equal(report.verified, 220);
  assert.deepEqual(report.counts, { verified: 220 });
  report.groups.forEach(({ original, target, rows, extras }, i) => {
    assert.equal(original.did, "dold" + i);
    assert.equal(target.did, (i < 3 ? "dfresh" : "dold") + i);
    assert.equal(rows.length, sizes[i]);
    assert.equal(extras, 0);
  });
  assert(!JSON.stringify(report).includes("private"));
});

test("disjoint local home mappings cannot verify a batch on either side", () => {
  const standard = snapshot([2, 1]),
    split = snapshot([2, 1]);
  split.desktop[k.map] = {
    "local:1": { dold0: "sold0" },
    "local:2": { dold1: "sold1" },
  };
  for (const report of [check(standard, split), check(split, standard)]) {
    assert.equal(report.total, 3);
    assert.equal(report.verified, 0);
    assert.deepEqual(report.counts, { blocked: 3 });
  }
});

test("swapping two exact IDs across equally named projects preserves totals but fails both rows", () => {
  const a = snapshot([62, 16, 43]),
    b = snapshot([62, 16, 43], true);
  b.desktop[k.assigned]["t-0-0"] = link("dfresh1");
  b.server.threads[0].projectId = "sfresh1";
  b.desktop[k.assigned]["t-1-0"] = link("dfresh0");
  b.server.threads[62].projectId = "sfresh0";
  const report = check(a, b);
  assert.deepEqual(report.counts, { verified: 119, blocked: 2 });
  assert.deepEqual(
    report.groups.map((g) => g.extras),
    [1, 1, 0],
  );
  assert.equal(report.groups[0].rows[0].actual.did, "dfresh1");
  assert.equal(report.groups[1].rows[0].actual.did, "dfresh0");
  b.server.threads[0].projectId = "sfresh0";
  assert.equal(check(a, b).groups[0].rows[0].actual, undefined);
  for (const g of report.groups.slice(0, 2))
    assert.equal(g.rows[0].reason, "inconsistent");
});

test("legacy and server-only sources use assignments without inferring from working directories", () => {
  const a = snapshot([1]),
    b = snapshot([3], true);
  delete a.desktop[k.map];
  delete a.desktop[k.free];
  a.server.threads.push(thread("unassigned", null));
  b.server.threads.push(thread("another", "sfresh0"));
  b.desktop[k.assigned].extra = link("dfresh0");
  for (const source of [a.desktop, { ...a, desktop: null }]) {
    const report = check(source, b);
    assert.deepEqual(report.counts, { verified: 1 });
    assert.equal(report.groups[0].extras, 4);
  }
  assert.deepEqual(check({ [k.assigned]: {} }, b), {
    groups: [],
    total: 0,
    verified: 0,
    counts: {},
  });
});

test("missing, unassigned and disputed memberships are distinct", () => {
  const a = snapshot([4]),
    b = snapshot([4]);
  b.server.threads.pop();
  delete b.desktop[k.assigned]["t-0-1"];
  b.server.threads[1].projectId = null;
  b.desktop[k.free].push("t-0-1", "t-0-2");
  const report = check(a, b);
  assert.deepEqual(report.counts, {
    verified: 1,
    detached: 1,
    blocked: 1,
    absent: 1,
  });
  assert.deepEqual(
    report.groups[0].rows.map((r) => r.reason),
    ["both", "stillFree", "inconsistent", "noRow"],
  );
});

test("one-sided, ambiguous, conflicting or unsupported history cannot turn into a pass", () => {
  for (const modify of [
    (a) => delete a.desktop[k.assigned]["t-0-0"],
    (a) => delete a.desktop[k.free],
    (a) => delete a.desktop[k.map],
    (a) => (a.desktop[k.map]["local:second"] = { dold0: "sold0" }),
    (a) => (a.desktop[k.map]["local:mac"].another = "sold0"),
    (a) => a.desktop[k.free].push("t-0-0"),
    (a) => (a.desktop[k.host] = { "t-0-0": "remote" }),
    (a) => (a.desktop[k.local].dold0.inactive = true),
    (a) => (a.server.threads[0].projectId = null),
    (a) => (a.server.threads[0].child = true),
    (a) => a.server.threads.push({ ...thread("two", null), owner: "2" }),
    (a) => (a.server.threads.length = 0),
    (a) => (a.server.projects.length = 0),
    (a) => (a.server.projects[0].rootPaths = ["/elsewhere"]),
  ]) {
    const a = snapshot(),
      b = snapshot();
    modify(a);
    assert.deepEqual(check(a, b).counts, { blocked: 1 }, String(modify));
  }
  const a = snapshot([1, 1]);
  a.server.threads[0].projectId = "sold1";
  const result = check(a, snapshot([1, 1]));
  assert.equal(result.total, 2);
  assert.deepEqual(result.counts, { blocked: 1, verified: 1 });
  assert.equal(result.groups[0].rows[0].reason, "oldConflict");
});

test("orphaned former IDs appear once and remain unresolved", () => {
  const a = snapshot([2]),
    b = snapshot([2]);
  a.desktop[k.assigned]["t-0-0"] = link("missing");
  a.server.threads[0].projectId = "missing-server";
  const report = check(a, b);
  assert.equal(report.total, 2);
  assert.equal(report.verified, 1);
  const orphan = report.groups.find((g) => g.original.unknown);
  assert.equal(orphan.target, null);
  assert.equal(orphan.extras, null);
  assert.deepEqual(orphan.rows, [
    { id: "t-0-0", status: "blocked", reason: "oldMapping" },
  ]);
});

test("current verification requires both local stores and a usable unlinked project", () => {
  for (const modify of [
    (b) => (b.desktop = null),
    (b) => (b.server = null),
    (b) => delete b.desktop[k.map],
    (b) => delete b.desktop[k.free],
    (b) => (b.desktop[k.map]["local:mac"].another = "sold0"),
    (b) => (b.server.projects[0].rootPaths = ["/other"]),
    (b) => (b.server.projects[0].linked = true),
    (b) => (b.desktop[k.local].dold0.retired = true),
    (b) => (b.desktop[k.local].dold0.hostId = "remote"),
    (b) => b.server.threads.push({ ...thread("two", null), owner: "2" }),
  ]) {
    const b = snapshot();
    modify(b);
    const report = check(snapshot(), b);
    assert.equal(report.verified, 0, String(modify));
    assert.equal(report.groups[0].extras, null);
  }
});

test("ordered absolute roots must be unambiguous across both snapshots", () => {
  const a = snapshot(),
    b = snapshot();
  const one = ["C:/Work/Foo", "E:/Elsewhere"];
  const two = ["c:\\WORK\\Foo\\", "e:/ELSEWHERE"];
  a.desktop[k.local].dold0.rootPaths = a.server.projects[0].rootPaths = one;
  b.desktop[k.local].dold0.rootPaths = b.server.projects[0].rootPaths = two;
  assert.equal(first(a, b).status, "verified");
  two.reverse();
  assert.equal(first(a, b).reason, "roots");
  two.reverse();
  for (const data of [a, b]) {
    data.desktop[k.local].other = project("other", [...two].reverse());
    assert.equal(first(a, b).reason, "overlap");
    delete data.desktop[k.local].other;
  }
  const current = snapshot([1, 1]);
  current.server.projects[1].rootPaths = current.server.projects[0].rootPaths;
  assert.equal(first(snapshot(), current).reason, "overlap");
  const renamed = snapshot();
  renamed.desktop[k.local].dold0.rootPaths =
    renamed.server.projects[0].rootPaths = ["/users/example/Atlas"];
  assert.equal(first(snapshot(), renamed).reason, "roots");
});

test("large inputs verify exact IDs without mutation or truncation", () => {
  const sizes = [10001, ...Array(100).fill(50)];
  const a = pc.read(snapshot(sizes)),
    b = pc.read(snapshot(sizes, true));
  const old = structuredClone(a),
    current = structuredClone(b);
  const report = batch.compare(pc, a, b);
  assert.equal(report.verified, 15001);
  assert.equal(report.groups.length, 101);
  assert.deepEqual(a, old);
  assert.deepEqual(b, current);
});

test("a record match ignores file and row order, titles and other irrelevant fields", () => {
  const a = snapshot([2, 2]),
    b = structuredClone(a);
  b.server.threads.reverse();
  b.server.projects.reverse();
  b.server.threads.forEach((row) => delete row.title);
  b.desktop[k.local] = Object.fromEntries(
    Object.entries(b.desktop[k.local]).reverse(),
  );
  assert(batch.sameRecords(pc.read(a), pc.read(b)));
  for (const mutate of [
    (x) => x.server.threads.pop(),
    (x) => (x.server.threads[0].archived = true),
    (x) => (x.server.threads[0].projectId = "sold0"),
    (x) => (x.desktop[k.assigned]["t-0-1"] = link("dold1")),
    (x) => (x.desktop[k.map]["local:mac"].dold1 = "sold0"),
    (x) => x.desktop[k.free].push("t-1-1"),
    (x) => (x.server.projects[0].rootPaths = ["/other"]),
    (x) => delete x.desktop[k.free],
    (x) => (x.desktop[k.host] = { "t-0-1": "remote" }),
  ]) {
    const other = structuredClone(b);
    mutate(other);
    assert.equal(
      batch.sameRecords(pc.read(a), pc.read(other)),
      false,
      String(mutate),
    );
  }
});

test("archive flags follow current exact IDs and never change the membership verdict", () => {
  const a = snapshot([3]),
    b = snapshot([3], true);
  a.server.threads[2].archived = true;
  b.server.threads[0].archived = true;
  b.server.threads[1].archived = true;
  b.server.threads[1].projectId = null;
  b.server.threads.reverse();
  const report = check(a, b);
  assert.deepEqual(report.counts, { verified: 2, blocked: 1 });
  assert.deepEqual(
    report.groups[0].rows.filter((r) => r.archived).map((r) => r.id),
    ["t-0-0", "t-0-1"],
  );
});
