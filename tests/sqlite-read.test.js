// Disposable sql.js copies. No access to a browser profile or Codex home.
const test = require("node:test");
const assert = require("node:assert/strict");
const init = require("sql.js");
const P = require("../src/projects");
const reader = require("../src/sqlite-read");
const K = P.keys;
const roots = ["/Users/test/工作", "/Users/test/other"];
let SQL;
test.before(async () => {
  SQL = await init();
});

function database(prepare) {
  const db = new SQL.Database();
  try {
    prepare(db);
    return db.export();
  } finally {
    db.close();
  }
}
const read = (kind, bytes) => reader.read(SQL, kind, bytes);
const reject = (kind, bytes) =>
  assert.throws(() => read(kind, bytes), {
    message: "Unable to read this SQLite copy.",
  });
const local = { id: "d", name: "Work", rootPaths: roots };
const link = { projectKind: "local", projectId: "d" };
function settings(override = {}, change = () => {}) {
  const records = {
    [K.local]: { d: local },
    [K.assigned]: { first: link },
    [K.free]: ["free"],
    [K.map]: {
      "local:/private-home": { d: "s" },
      "ssh:private-host": { d: "private-ignored" },
    },
    ...override,
  };
  return database((db) => {
    db.run("CREATE TABLE settings(scope TEXT,key TEXT,value TEXT)");
    for (const [key, value] of Object.entries(records)) {
      db.run("INSERT INTO settings VALUES('global',?,?)", [
        key,
        JSON.stringify(value),
      ]);
    }
    db.run(
      "INSERT INTO settings VALUES('global','prompt-history','private-omitted')",
    );
    db.run("INSERT INTO settings VALUES('account',?,'private-omitted')", [
      K.local,
    ]);
    change(db);
  });
}
function state(change = () => {}) {
  return database((db) => {
    db.exec(`
      CREATE TABLE projects(id TEXT,name TEXT,metadata TEXT);
      CREATE TABLE project_roots(project_id TEXT,path TEXT,position INTEGER);
      CREATE TABLE threads(id TEXT,cwd TEXT,project_id TEXT,archived INTEGER,
        creator_account_id TEXT, creator_user_id TEXT,source TEXT,thread_source TEXT,
        attached_thread_parent_id TEXT,title TEXT,first_user_message TEXT);
      INSERT INTO projects VALUES('s','Work','{}');
      INSERT INTO threads VALUES('first','/x','s',0,'private-account','private-user',
        'cli','user',NULL,'private-title','private-body');
      INSERT INTO threads VALUES('free','/y',NULL,1,NULL,NULL,'cli','user',NULL,NULL,NULL);
    `);
    db.run("INSERT INTO project_roots VALUES('s',?,1),('s',?,0)", [
      roots[1],
      roots[0],
    ]);
    change(db);
  });
}
function check(desktop, server) {
  const b = P.read({ format: P.FORMAT, desktop, server });
  const plan = P.inventory("first\nfree", roots.join("\n"));
  return P.verify(plan, b, b.catalog[0]);
}

test("read both WAL-mode copies without modifying bytes and recheck two IDs", () => {
  const a = settings(),
    b = state();
  for (const bytes of [a, b]) bytes[18] = bytes[19] = 2;
  const before = [a.slice(), b.slice()];
  const d = read("desktop", a),
    s = read("server", b);
  assert.deepEqual([a, b], before);
  assert.deepEqual(d[K.map], { "local:1": { d: "s" } });
  assert.deepEqual(s.projects, [
    { id: "s", name: "Work", rootPaths: roots, linked: false },
  ]);
  assert.deepEqual(s.threads, [
    {
      id: "first",
      cwd: "/x",
      projectId: "s",
      archived: false,
      owner: "1",
      child: false,
    },
    {
      id: "free",
      cwd: "/y",
      projectId: null,
      archived: true,
      owner: null,
      child: false,
    },
  ]);
  assert.doesNotMatch(JSON.stringify([d, s]), /private-/);
  assert.deepEqual(
    check(d, s).map((r) => r.status),
    ["verified", "detached"],
  );
});

test("preserve missing markers and redact remote, inactive and linked records", () => {
  const d = read(
    "desktop",
    settings(
      {
        [K.local]: {
          d: {
            ...local,
            hostId: "private-host",
            deletedAt: 1,
            chatGptBacking: { id: "private-back" },
          },
        },
        [K.assigned]: {
          first: { ...link, hostId: "private-host" },
          second: { projectKind: "cloud", projectId: "private-id" },
          third: null,
        },
        [K.host]: { first: "private-host", free: "local" },
      },
      (db) => db.run("DELETE FROM settings WHERE key=?", [K.free]),
    ),
  );
  assert.equal(Object.hasOwn(d, K.free), false);
  assert.deepEqual(d[K.local].d, {
    ...local,
    hostId: "other",
    linked: true,
    inactive: true,
  });
  assert.deepEqual(d[K.assigned], {
    first: { ...link, hostId: "other" },
    second: { projectKind: "other", projectId: null },
    third: null,
  });
  assert.deepEqual(d[K.host], { first: "other", free: "local" });
  const s = read(
    "server",
    state((db) =>
      db.run("UPDATE projects SET metadata=?", [
        JSON.stringify({
          hostId: "private-server",
          retired: true,
          "codex.retiredChatGptBacking": { id: "private-id" },
        }),
      ]),
    ),
  );
  assert.deepEqual(s.projects[0], {
    id: "s",
    name: "Work",
    rootPaths: roots,
    hostId: "other",
    linked: true,
    inactive: true,
  });
  assert.doesNotMatch(JSON.stringify([d, s]), /private-/);
});

test("old minimal schema keeps projectless rows and recognizes backing folders", () => {
  const s = read(
    "server",
    database((db) =>
      db.exec(`
    CREATE TABLE threads(id,cwd,project_id);
    CREATE TABLE projects(id,name);
    CREATE TABLE project_roots(project_id,path,position);
    INSERT INTO threads VALUES('a','',NULL);
    INSERT INTO projects VALUES('s','');
    INSERT INTO project_roots VALUES('s','C:\\Users\\me\\.CHATGPT-projects\\cloud',0);
  `),
    ),
  );
  assert.equal(s.archiveAvailable, false);
  assert.equal(s.projects[0].linked, true);
  assert.deepEqual(s.threads, [
    {
      id: "a",
      cwd: "",
      archived: false,
      child: false,
      projectId: null,
      owner: null,
    },
  ]);
});

test("anonymize mixed owner identities without hiding the discrepancy", () => {
  const d = read("desktop", settings());
  const s = read(
    "server",
    state((db) =>
      db.run(
        "UPDATE threads SET creator_account_id='private-account', creator_user_id='private-other' WHERE id='free'",
      ),
    ),
  );
  assert.deepEqual(
    s.threads.map((t) => t.owner),
    ["1", "2"],
  );
  assert.doesNotMatch(JSON.stringify(s), /private-/);
  assert.deepEqual(
    check(d, s).map((r) => r.reason),
    ["owners", "owners"],
  );
});

test("child and internal metadata restrict verification", () => {
  for (const [column, value] of [
    ["source", '{"subagent":{}}'],
    ["thread_source", "guardian_review"],
    ["source", "internal:job"],
    ["thread_source", "sub_agent"],
    ["attached_thread_parent_id", "private-parent"],
  ]) {
    const s = read(
      "server",
      state((db) =>
        db.run("UPDATE threads SET " + column + "=? WHERE id='first'", [value]),
      ),
    );
    assert.equal(s.threads[0].child, true);
    assert.doesNotMatch(JSON.stringify(s), /private-/);
    assert.equal(check(read("desktop", settings()), s)[0].reason, "child");
  }
});

test("contradictory settings, repeated nested JSON keys and duplicate IDs fail closed", () => {
  reject("desktop", settings({ [K.local]: { d: { ...local, id: "other" } } }));
  reject("desktop", settings({ [K.free]: ["a", "a"] }));
  reject(
    "desktop",
    settings({}, (db) =>
      db.run("INSERT INTO settings VALUES('global',?,'[]')", [K.free]),
    ),
  );
  for (const raw of [
    "private-invalid",
    '{"first":{"projectKind":"local","projectId":"old","projectId":"d"}}',
    '{"first":null,"f\\u0069rst":null}',
  ]) {
    reject(
      "desktop",
      settings({}, (db) =>
        db.run("UPDATE settings SET value=? WHERE key=?", [raw, K.assigned]),
      ),
    );
  }
  reject(
    "server",
    state((db) =>
      db.run(`UPDATE projects SET metadata='{"linked":true,"linked":false}'`),
    ),
  );
  reject(
    "server",
    state((db) => db.run("UPDATE threads SET id='first'")),
  );
  reject(
    "server",
    state((db) => db.run("UPDATE threads SET id='first'||char(0)||'suffix'")),
  );
  reject(
    "server",
    state((db) => db.run("UPDATE threads SET archived=2")),
  );
});

test("reject conflicting root positions, repeated paths and orphan root rows", () => {
  for (const sql of [
    "UPDATE project_roots SET position=0",
    "UPDATE project_roots SET path='/x'",
    "UPDATE project_roots SET project_id='unknown'",
    "UPDATE project_roots SET position=NULL",
  ]) {
    reject(
      "server",
      state((db) => db.run(sql)),
    );
  }
});

test("only ordinary tables with the expected fields and intact SQLite headers qualify", () => {
  reject(
    "desktop",
    database((db) =>
      db.run(
        "CREATE VIEW settings AS SELECT 'global' AS scope,'projectless-thread-ids' AS key,'[]' AS value",
      ),
    ),
  );
  reject(
    "server",
    state((db) => db.exec("DROP TABLE threads; CREATE TABLE threads(id,cwd);")),
  );
  reject(
    "server",
    state((db) =>
      db.exec(
        "DROP TABLE projects; CREATE VIEW projects AS SELECT 's' AS id,'Work' AS name;",
      ),
    ),
  );
  reject("server", new Uint8Array(4096));
  reject("desktop", settings().slice(0, -1));
  reject("server", state().slice(0, -4096));
  reject("desktop", state());
  reject("other", settings());
});

test("opt-in titles use a separate map and never enter the project snapshot", () => {
  const bytes = state((db) =>
    db.run("UPDATE threads SET title=? WHERE id='free'", [
      "  项目 <b>on hold</b> 🎨  ",
    ]),
  );
  const original = bytes.slice();
  const defaultReport = read("server", bytes);
  const titles = new Map([["stale", "old title"]]);
  const report = reader.read(SQL, "server", bytes, titles);
  assert.deepEqual(report, defaultReport);
  assert.deepEqual(
    titles,
    new Map([
      ["first", "private-title"],
      ["free", "项目 <b>on hold</b> 🎨"],
    ]),
  );
  assert.doesNotMatch(JSON.stringify(report), /private-|on hold/);
  assert.deepEqual(bytes, original);

  reader.read(SQL, "desktop", settings(), titles);
  assert.equal(titles.size, 0);
  titles.set("stale", "old title");
  assert.throws(() => reader.read(SQL, "server", new Uint8Array(32), titles), {
    message: "Unable to read this SQLite copy.",
  });
  assert.equal(titles.size, 0);
});

test("skip title queries by default, for absent columns and for mixed owners", () => {
  const queries = [];
  const instrumented = {
    Database: class extends SQL.Database {
      prepare(sql, ...args) {
        queries.push(sql);
        return super.prepare(sql, ...args);
      }
    },
  };
  const titles = new Map([["old", "discard"]]);
  const data = state();
  reader.read(instrumented, "server", data);
  reader.read(instrumented, "server", data, true);
  const mixed = state((db) =>
    db.run("UPDATE threads SET creator_user_id='another' WHERE id='free'"),
  );
  reader.read(instrumented, "server", mixed, titles);
  assert.equal(titles.size, 0);
  reader.read(
    instrumented,
    "server",
    state((db) => db.run("ALTER TABLE threads DROP COLUMN title")),
    titles,
  );
  assert.equal(titles.size, 0);
  assert.equal(
    queries.some((q) => /\btitle\b/i.test(q)),
    false,
  );
  reader.read(instrumented, "server", data, titles);
  assert.equal(titles.get("first"), "private-title");
  assert.equal(queries.filter((q) => /\btitle\b/i.test(q)).length, 1);
  assert.equal(
    queries.some((q) => /first_user_message/i.test(q)),
    false,
  );
});

test("skip malformed or oversized titles, keeping the other rows available", () => {
  const bytes = state((db) => {
    db.exec(`
      INSERT INTO threads(id, cwd, title) VALUES
      ('empty', '', '   '), ('nul', '', 'name' || char(0) || 'suffix'),
      ('invalid', '', CAST(x'FF' AS TEXT)), ('binary', '', x'4142');
    `);
    for (const [id, name] of [
      ["limit", "🌱".repeat(1024)],
      ["long", "🌱".repeat(1025)],
    ])
      db.run("INSERT INTO threads (id, cwd, title) VALUES (?, '', ?)", [
        id,
        name,
      ]);
    db.run("UPDATE threads SET archived=0 WHERE archived IS NULL");
  });
  const titles = new Map();
  const report = reader.read(SQL, "server", bytes, titles);
  assert.deepEqual(report, read("server", bytes));
  assert.equal(report.threads.length, 8);
  assert.deepEqual(
    titles,
    new Map([
      ["first", "private-title"],
      ["limit", "🌱".repeat(1024)],
    ]),
  );
});
