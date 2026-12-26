const test = require("node:test");
const assert = require("node:assert/strict");
const TD = require("../src/engine");
const uuid = (n) => "91234567-2222-4333-8444-" + String(n).padStart(12, "0");
function record(n, txt = "012345", dir = "sessions", suffix = "") {
  const name = "rollout-2026-12-23T11-11-11-" + uuid(n) + ".jsonl" + suffix;
  const file = new File([txt], name);
  file.webkitRelativePath = dir + "/" + name;
  return file;
}
const saved = async (x) => TD.parse(JSON.stringify(await TD.snapshot(x)));
test("two computer inventories separate identical, longer, shorter, same-size rewrites and unmatched IDs", async () => {
  const a = TD.select([1, 2, 3, 4, 5].map((n) => record(n)));
  const b = TD.select([
    record(1),
    record(2, "0123456"),
    record(3, "123456"),
    record(4, "0"),
    record(6),
  ]);
  const before = await saved(a),
    after = await saved(b);
  assert.deepEqual(
    (await TD.compare(before, after)).map((x) => x.status),
    ["match", "longer", "changed", "smaller", "missing", "new"],
  );
  assert.equal((await TD.compare(before, b))[1].status, "extended");
  assert.equal((await TD.compare(a, after))[1].status, "longer");
});
test("v1 still imports but storage metadata stays unknown", async () => {
  const a = TD.select([record(1)]);
  const m = await TD.snapshot(a);
  m.format = "ThreadDelta/1";
  m.entries = m.entries.map(({ id, size, sum }) => ({ id, size, sum }));
  const old = TD.parse(JSON.stringify(m));
  assert.equal(old.entries[0].area, "unknown");
  assert.equal((await TD.compare(old, a))[0].status, "match");
});
test("active and archived files can be included together without hiding conflicting IDs", async () => {
  const active = TD.select([record(1)]),
    arch = TD.select([record(1, "012345", "archived_sessions")]);
  const joined = TD.combine(active, arch);
  assert.equal(TD.inventory(joined).archive, 1);
  assert.equal(TD.inventory(joined).duplicateIds, 1);
  assert.equal((await TD.compare(joined, active))[0].status, "duplicate");
  const row = (await TD.compare(await saved(active), await saved(arch)))[0];
  assert.deepEqual(
    [row.status, row.content, row.moved],
    ["relocated", "match", true],
  );
});
test("archive changes never suppress changed contents", async () => {
  const a = TD.select([record(1)]);
  const b = TD.select([record(1, "abcdef", "archived_sessions")]);
  const rows = await TD.compare(a, b);
  assert.equal(rows[0].status, "changed");
  assert.equal(TD.summary(a, b, rows).archiveChanges, 1);
});
test("compression change is unverified, even when the compressed file is smaller", async () => {
  const a = TD.select([record(1)]),
    b = TD.select([record(1, "z", "sessions", ".zst")]);
  assert.equal((await TD.compare(await saved(a), b))[0].status, "encoding");
  assert.equal((await TD.compare(TD.combine(a, b), b))[0].status, "duplicate");
});
test("Claude agent keys include parent session, ignore unrelated filenames", () => {
  const agent = (n) => ({
    name: "agent-b271.jsonl",
    size: 12,
    webkitRelativePath:
      "projects/foo/" + uuid(n) + "/subagents/agent-b271.jsonl",
  });
  const x = TD.select([
    agent(1),
    agent(2),
    { name: "agent-b271.jsonl" },
    { name: "rollout-random-" + uuid(2) + ".jsonl" },
  ]);
  assert.equal(TD.inventory(x).agent, 2);
  assert.equal(x.excluded.possible, 2);
  assert.notEqual(x.entries[0].id, x.entries[1].id);
});
test("failed read is retained, no silent partial success or path leak", async () => {
  const bad = record(1, "personal data", "private-folder");
  bad.slice = () => {
    throw new Error("/private-folder");
  };
  const a = TD.select([bad, record(2)]);
  const raw = JSON.stringify(
    await TD.snapshot(a, () => {}, { allowPartial: true }),
  );
  assert(!raw.includes("personal") && !raw.includes("private-folder"));
  const before = TD.parse(raw),
    after = TD.select([record(1), record(2)]);
  const report = TD.summary(before, after, await TD.compare(before, after));
  assert.equal(report.inventory[0].failed, 1);
  assert.equal(report.counts.unreadable, 1);
  assert.equal(report.counts.match, 1);
});
test("counts omit IDs, private paths, transcript data and fingerprints even when candidates are excluded", async () => {
  const selected = TD.select([
    record(7, "SENSITIVE", "private-area"),
    new File(["unused"], "unrecognized.jsonl"),
  ]);
  const other = await saved(selected);
  const rows = await TD.compare(other, selected);
  const pub = JSON.stringify(TD.summary(other, selected, rows));
  const detail = JSON.stringify(TD.details(other, selected, rows, false));
  for (const token of [
    uuid(7),
    "private-area",
    "SENSITIVE",
    other.entries[0].sum,
    "unrecognized.jsonl",
  ])
    assert(!pub.includes(token));
  assert(
    detail.includes("private-area") &&
      detail.includes(uuid(7)) &&
      detail.includes("unrecognized.jsonl"),
  );
  assert(
    !detail.includes("SENSITIVE") && !detail.includes(other.entries[0].sum),
  );
});
test("abort propagates during scan and during comparison", async () => {
  const a = TD.select([record(1)]);
  const stop = () => {
    throw new DOMException("test", "AbortError");
  };
  await assert.rejects(TD.snapshot(a, stop, { allowPartial: true }), {
    name: "AbortError",
  });
  await assert.rejects(TD.compare(a, a, stop), { name: "AbortError" });
});
test("zero supported files on destination do not disappear from the report", async () => {
  const a = TD.select([record(3)]),
    b = TD.select([new File(["x"], "ignored.jsonl")]);
  assert.equal((await TD.compare(a, b))[0].status, "missing");
  await assert.rejects(TD.compare(b, a));
});
test("malformed v2 manifests never imply matching files", async () => {
  const m = await TD.snapshot(TD.select([record(1)]));
  for (const patch of [
    { size: -1 },
    { id: "__proto__" },
    { area: "private" },
    { sum: null },
    { encoding: "unknown" },
    { failed: true },
  ]) {
    assert.throws(() =>
      TD.parse(
        JSON.stringify({ ...m, entries: [{ ...m.entries[0], ...patch }] }),
      ),
    );
  }
});

test("live read errors identify the affected copy without poisoning later reads", async () => {
  for (const badSide of ["a", "b"]) {
    const pair = { a: record(1), b: record(1) };
    const bad = pair[badSide],
      original = bad.slice;
    bad.slice = () => {
      throw Error("private details");
    };
    const a = TD.select([pair.a]),
      b = TD.select([pair.b]);
    const rows = await TD.compare(a, b);
    const report = TD.details(a, b, rows);
    assert.equal(report.files[0].status, "unreadable");
    for (const [index, side] of ["a", "b"].entries()) {
      assert.equal(report.files[0][side][0].readFailed, side === badSide);
      assert.equal(
        report.summary.inventory[index].failed,
        Number(side === badSide),
      );
    }
    assert(!JSON.stringify(report).includes("private details"));
    bad.slice = original;
    assert.equal((await TD.compare(a, b))[0].status, "match");
  }
});

test("the closest Codex scope identifies nested active and archive files", () => {
  const nested = TD.select([
    record(1, "a", "archived_sessions/old/.codex/sessions/2026/01/01"),
    record(2, "b", "sessions/old/.codex/archived_sessions"),
  ]);
  assert.deepEqual(
    nested.entries.map((x) => x.area),
    ["active", "archive"],
  );
});

test("large manifest comparisons allow cancellation between batches", async () => {
  const input = TD.select([record(0)]);
  const manifest = await saved(input);
  manifest.entries = Array.from({ length: 1500 }, (_, i) => ({
    ...manifest.entries[0],
    id: "codex:" + uuid(i),
  }));
  let visited = 0;
  const stop = async () => {
    throw new DOMException("stop", "AbortError");
  };
  await assert.rejects(
    TD.compare(manifest, manifest, () => visited++, stop),
    { name: "AbortError" },
  );
  assert(visited > 0 && visited < 1500);
});
