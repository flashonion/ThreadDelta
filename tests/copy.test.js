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

test("server-only mode requires an explicit request and a single top-level state database", () => {
  for (const value of [undefined, false, "true", 1])
    assert.throws(() => reader.choose([server], value), /pair/);
  const allowed = [
    server,
    file("auth.json"),
    file("private.jsonl"),
    file(server.name + "-shm"),
    file(server.name + "-wal", 0),
    file(server.name + "-journal", 0),
    file(desktop.name, 1, "after/nested"),
  ];
  assert.deepEqual(reader.choose(allowed, true), {
    desktop: undefined,
    server,
  });
  for (const files of [
    pair,
    [],
    [desktop],
    [server, file(desktop.name, 0)],
    [server, file(desktop.name.toUpperCase())],
    [file(server.name.toUpperCase())],
    [file(server.name, 1, "after/nested")],
  ])
    assert.throws(() => reader.choose(files, true), /standalone/);
  for (const extra of [
    server,
    file(server.name.toUpperCase()),
    file(server.name + "-wal", 0, "other"),
  ])
    assert.throws(() => reader.choose([server, extra], true), /pair/);
});

test("server-only mode retains journal and size checks before starting a worker", () => {
  const signal = new AbortController().signal;
  for (const db of pair)
    for (const suffix of ["-wal", "-WAL", "-journal", "-JOURNAL"]) {
      const files = [server, file(db.name + suffix, 1)];
      assert.throws(() => reader.read(files, signal, null, true), /journal/);
    }
  const cap = 256 * 1024 * 1024;
  assert.equal(reader.choose([file(server.name, cap)], true).server.size, cap);
  assert.throws(
    () => reader.read([file(server.name, cap + 1)], signal, null, true),
    /large/,
  );
  assert.throws(() => reader.read(pair, signal, null, true), /standalone/);
});

test("return titles separately on explicit request and ignore a late response after abort", async (t) => {
  let worker;
  const previous = { document: globalThis.document, Worker: globalThis.Worker };
  t.after(() => {
    for (const [key, value] of Object.entries(previous))
      if (value === undefined) delete globalThis[key];
      else globalThis[key] = value;
  });
  globalThis.document = { getElementById: () => ({ textContent: "stub" }) };
  globalThis.Worker = class {
    constructor() {
      worker = this;
    }
    postMessage(request) {
      this.request = request;
    }
    terminate() {
      this.closed = true;
    }
  };
  const controller = new AbortController();
  const result = { desktop: {}, server: {} };
  const response = {
    data: { result, titles: new Map([["id", "private-title"]]) },
  };
  const output = new Map([["stale", "old"]]);
  let pending = reader.read(pair, controller.signal);
  assert.equal(worker.request.includeTitles, false);
  worker.onmessage(response);
  assert.deepEqual(await pending, result);
  pending = reader.read(pair, controller.signal, output);
  assert.equal(worker.request.includeTitles, true);
  assert.equal(output.size, 0);
  worker.onmessage(response);
  assert.deepEqual(await pending, result);
  assert.deepEqual(output, response.data.titles);
  pending = reader.read([server], controller.signal, output, true);
  assert.equal(worker.request.serverOnly, true);
  assert.equal(worker.request.includeTitles, false);
  assert.equal(worker.request.desktop, undefined);
  assert.equal(worker.request.server, server);
  assert.equal(output.size, 0);
  const partial = { desktop: null, server: {} };
  worker.onmessage({ data: { result: partial, titles: response.data.titles } });
  assert.deepEqual(await pending, partial);
  assert.equal(output.size, 0);
  output.set("stale", "old");
  assert.throws(() => reader.read([server], controller.signal, output), /pair/);
  assert.equal(output.size, 0);
  pending = reader.read(pair, controller.signal, output);
  controller.abort();
  await assert.rejects(pending, /cancelled/);
  worker.onmessage(response);
  assert.equal(output.size, 0);
  assert.equal(worker.closed, true);
});
