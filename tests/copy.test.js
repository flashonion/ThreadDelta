const test = require("node:test");
const assert = require("node:assert/strict");
const reader = require("../src/copy");
const file = (name, size = 4096, dir = "after") => ({
  name,
  size,
  webkitRelativePath: dir + "/" + name,
});
const desktop = file(".codex-global-state.sqlite");
const server = file("state_5.sqlite");
const pair = [desktop, server];

test("only the two databases at the top level reach the reader", () => {
  const extra = [
    file("auth.json"),
    file("private.jsonl"),
    file(server.name, 1, "after/nested"),
    file("state_5.sqlite-shm"),
    file(server.name + "-wal", 0),
  ];
  assert.deepEqual(reader.choose([...pair, ...extra]), { desktop, server });
});
test("missing, duplicate and separated copies are rejected", () => {
  for (const files of [
    [desktop],
    [...pair, desktop],
    [...pair, file(server.name.toUpperCase())],
    [server, file(desktop.name, 1, "other")],
    [server, file(desktop.name, 1, "after/nested")],
  ]) {
    assert.throws(() => reader.choose(files), /pair/);
  }
});
test("nonempty WAL and rollback journals on either side stop the read", () => {
  for (const db of pair)
    for (const suffix of ["-wal", "-WAL", "-journal"])
      assert.throws(
        () => reader.choose([...pair, file(db.name + suffix)]),
        /journal/,
      );
});
test("a combined size limit is enforced before allocating browser memory", () => {
  const cap = 256 * 1024 * 1024;
  assert.throws(
    () => reader.choose([file(desktop.name, cap), server]),
    /large/,
  );
  assert.equal(
    reader.choose([file(desktop.name, cap - server.size), server]).server,
    server,
  );
});
test("aborted reads never start a worker", async () => {
  const controller = new AbortController();
  controller.abort();
  await assert.rejects(reader.read(pair, controller.signal), /cancelled/);
});
