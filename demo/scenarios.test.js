const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const trial = require("./scenarios");

const work = "/Work/Atlas",
  notes = "/Notes/Atlas";
const rowIds = (group) => group.rows.map((r) => r.id);

test("an archived chat changes project, while its working folder and archive flag stay fixed", () => {
  const before = trial.hidden(),
    after = trial.hidden(true);
  assert.deepEqual(before.groups.map(rowIds), [
    ["TD-101", "TD-102", "TD-103"],
    ["TD-104", "TD-105"],
  ]);
  assert.deepEqual(after.groups.map(rowIds), [
    ["TD-101", "TD-102"],
    ["TD-103", "TD-104", "TD-105"],
  ]);
  for (const result of [before, after]) {
    assert.equal(result.total, 5);
    assert.equal(result.archived, 1);
    assert.deepEqual(
      result.groups.map((g) => [g.name, g.root]),
      [
        ["Atlas", work],
        ["Atlas", notes],
      ],
    );
    const rows = result.groups.flatMap((g) => g.rows);
    assert.ok(rows.every((r) => r.status === "both"));
    assert.deepEqual(
      rows.filter((r) => r.archived),
      [{ id: "TD-103", archived: true, cwd: work, status: "both" }],
    );
  }
});

test("historical comparison finds the two swapped IDs despite unchanged project counts", () => {
  const swapped = trial.swap(),
    correct = trial.swap(false);
  assert.equal(swapped.total, 220);
  assert.equal(swapped.verified, 218);
  assert.equal(swapped.restored, 121);
  assert.equal(swapped.controls, 99);
  assert.equal(swapped.groups.length, 36);
  assert.equal(correct.verified, 220);
  assert.deepEqual(correct.errors, []);
  assert.deepEqual(swapped.errors, [
    { id: "TD-101", expected: work, actual: notes },
    { id: "TD-104", expected: notes, actual: work },
  ]);
  assert.deepEqual(
    swapped.groups.slice(0, 3).map((g) => [g.total, g.verified]),
    [
      [62, 61],
      [16, 15],
      [43, 43],
    ],
  );
  assert.ok(
    swapped.groups.slice(3).every((g) => g.total === 3 && g.verified === 3),
  );
  assert.deepEqual(
    swapped.groups.map((g) => g.total),
    correct.groups.map((g) => g.verified),
  );
});

test("review and recheck cover the same 39 IDs across loss, restoration and undo", () => {
  const ids = Array.from({ length: 39 }, (_, i) => "TD-" + (101 + i));
  const missing = { total: 39, verified: 0, detached: 39, ids };
  assert.deepEqual(trial.lost(), missing);
  assert.deepEqual(trial.lost("restored"), {
    total: 39,
    verified: 39,
    detached: 0,
    ids,
  });
  assert.deepEqual(trial.lost("undone"), missing);
  assert.throws(() => trial.lost("unexpected"), RangeError);
});

test("the browser build runs the same examples without a DOM, network, storage or Node APIs", () => {
  const context = vm.createContext(
    {},
    { codeGeneration: { strings: false, wasm: false } },
  );
  for (const script of [
    "../src/projects",
    "../src/project-batch",
    "../src/current",
    "./scenarios",
  ])
    vm.runInContext(fs.readFileSync(require.resolve(script), "utf8"), context);
  const result = vm.runInContext(
    "JSON.stringify([TrialCases.hidden(true),TrialCases.swap(),TrialCases.lost('restored')])",
    context,
  );
  assert.deepEqual(JSON.parse(result), [
    trial.hidden(true),
    trial.swap(),
    trial.lost("restored"),
  ]);
  assert.doesNotMatch(
    result,
    /"(?:desktop|server|title|owner|entries|projectId|settings|format|rootPaths|demo|marker|desk|db)"/,
  );
  assert.deepEqual(Object.keys(trial), ["hidden", "swap", "lost"]);
});

test("discarding or changing a result cannot affect the next visitor", () => {
  const old = trial.hidden();
  old.groups[0].rows[0].id = "replaced";
  old.groups[0].root = "/changed";
  assert.equal(trial.hidden().groups[0].rows[0].id, "TD-101");
  assert.equal(trial.hidden().groups[0].root, work);
  const testCase = trial.swap();
  testCase.errors.length = 0;
  assert.equal(trial.swap().errors.length, 2);
  const lost = trial.lost();
  lost.ids.length = 0;
  assert.equal(trial.lost().ids.length, 39);
});
