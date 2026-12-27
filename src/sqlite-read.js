// Extract the same limited project metadata as project_snapshot.py. The caller
// checks the folder for journals before passing each standalone copy to sql.js.
const SQLiteRead = (() => {
  const projects = "local-projects",
    assignments = "thread-project-assignments",
    free = "projectless-thread-ids",
    hosts = "thread-project-membership-host-ids",
    mapping = "app-server-project-id-by-legacy-project-id-by-host";
  const keys = [projects, assignments, free, hosts, mapping];

  function need(valid) {
    if (!valid) throw new Error("Invalid project data");
  }
  function text(value, empty = false) {
    need(
      typeof value === "string" &&
        !value.includes("\0") &&
        (empty || value.trim()),
    );
    return value;
  }
  function record(value) {
    need(value && typeof value === "object" && !Array.isArray(value));
    return value;
  }
  function strings(items) {
    need(Array.isArray(items));
    return items.map((value) => text(value));
  }
  function mapValues(obj, clean) {
    return Object.fromEntries(
      Object.entries(record(obj)).map(([key, value]) => [
        text(key),
        clean(value, key),
      ]),
    );
  }

  function* rows(db, sql, params = []) {
    const statement = db.prepare(sql, params);
    try {
      while (statement.step()) yield statement.get();
    } finally {
      statement.free();
    }
  }
  function json(db, raw) {
    // JSON.parse alone discards conflicting keys in settings and metadata.
    const value = JSON.parse(text(raw));
    if (raw !== "{}" && raw !== "[]") {
      const conflict = db.exec(
        "SELECT 1 FROM json_tree(?) WHERE typeof(key)='text' " +
          "GROUP BY parent, key HAVING count(*) > 1 LIMIT 1",
        [raw],
      );
      need(!conflict.length);
    }
    return value;
  }

  // All table/field names below are fixed here, never sourced from the copy.
  function columns(db, table, required) {
    const [[type, sql]] = rows(
      db,
      "SELECT type,sql FROM sqlite_master WHERE name=?",
      [table],
    );
    need(type === "table" && /^\s*CREATE TABLE\b/i.test(sql));
    const names = new Set();
    for (const row of rows(db, "PRAGMA table_xinfo(" + table + ")")) {
      need(row[6] === 0);
      names.add(row[1]);
    }
    need(required.every((field) => names.has(field)));
    return names;
  }

  // Read UTF-8 by length. sql.js can otherwise truncate TEXT at embedded NULs
  // and turn two different IDs into an apparent match.
  function* select(db, table, fields, suffix, params) {
    const decoder = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true });
    const selectList = fields.map((field) =>
      field === "archived" || field === "position"
        ? field
        : "CASE WHEN typeof(" +
          field +
          ")='text' THEN CAST(" +
          field +
          " AS BLOB) ELSE " +
          field +
          " END",
    );
    for (const row of rows(
      db,
      "SELECT " + selectList.join(",") + " FROM " + table + suffix,
      params,
    )) {
      yield Object.fromEntries(
        fields.map((field, i) => [
          field,
          row[i] instanceof Uint8Array ? decoder.decode(row[i]) : row[i],
        ]),
      );
    }
  }

  function project(id, name, paths, meta) {
    record(meta);
    const rootPaths = strings(paths);
    need(new Set(rootPaths).size === rootPaths.length);
    const linked =
      meta.linked === true ||
      [
        "chatGptBacking",
        "retiredChatGptBacking",
        "chatGptBackingCreation",
      ].some((key) => meta[key] != null || meta["codex." + key] != null) ||
      rootPaths.some((path) =>
        /(?:^|[\\/])\.chatgpt-projects(?:[\\/]|$)/i.test(path),
      );
    const item = { id: text(id), name: text(name, true), rootPaths, linked };
    if (Object.hasOwn(meta, "hostId") && meta.hostId !== "local")
      item.hostId = "other";
    if (meta.deleted || meta.deletedAt || meta.inactive || meta.retired)
      item.inactive = true;
    return item;
  }

  function desktop(db) {
    columns(db, "settings", ["scope", "key", "value"]);
    const out = {};
    for (const { key, value } of select(
      db,
      "settings",
      ["key", "value"],
      " WHERE scope COLLATE BINARY='global' AND key COLLATE BINARY IN (?,?,?,?,?)",
      keys,
    )) {
      need(keys.includes(key) && !Object.hasOwn(out, key));
      const data = json(db, value);
      if (key === projects) {
        out[key] = mapValues(data, (p, id) => {
          need(record(p).id === id);
          return project(id, p.name, p.rootPaths, p);
        });
      } else if (key === assignments) {
        out[key] = mapValues(data, (v) => {
          if (v === null) return null;
          const item =
            text(record(v).projectKind) === "local"
              ? { projectKind: "local", projectId: text(v.projectId) }
              : { projectKind: "other", projectId: null };
          if (Object.hasOwn(v, "hostId") && v.hostId !== "local")
            item.hostId = "other";
          return item;
        });
      } else if (key === free) {
        out[key] = strings(data);
        need(new Set(out[key]).size === out[key].length);
      } else if (key === hosts) {
        out[key] = mapValues(data, (value) =>
          text(value) === "local" ? "local" : "other",
        );
      } else {
        let n = 0;
        const groups = (out[key] = {});
        for (const [host, pairs] of Object.entries(record(data))) {
          if (host === "local" || host.startsWith("local:")) {
            groups["local:" + ++n] = mapValues(pairs, (value) => text(value));
          }
        }
      }
    }
    need([projects, assignments, free].some((key) => Object.hasOwn(out, key)));
    return out;
  }

  function child(db, source) {
    if (source == null) return false;
    const token = text(source, true).trim();
    if (token.startsWith("{")) {
      return Object.keys(record(json(db, token))).some((key) =>
        /^(sub_?agent|internal)$/i.test(key),
      );
    }
    return /^(sub_?agent|internal:|(?:guardian|guardian_review|memory_consolidation|tui_side_chat)$)/i.test(
      token.replace(/^"+|"+$/g, ""),
    );
  }

  // Opt-in display only. Keep titles out of the snapshot and avoid fetching
  // oversized values into JS. Invalid titles must not hide valid memberships.
  function readTitles(db, titles) {
    const decoder = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true });
    for (const [key, bytes] of rows(
      db,
      "SELECT CAST(id AS BLOB), CAST(title AS BLOB) FROM threads " +
        "WHERE typeof(title)='text' AND length(CAST(title AS BLOB)) BETWEEN 1 AND 4096",
    )) {
      let name;
      try {
        name = decoder.decode(bytes).trim();
      } catch {
        continue;
      }
      if (name && !name.includes("\0")) titles.set(decoder.decode(key), name);
    }
  }

  function server(db, titles) {
    const fields = ["id", "cwd", "project_id"];
    const available = columns(db, "threads", fields);
    for (const key of [
      "creator_account_id",
      "creator_user_id",
      "archived",
      "source",
      "thread_source",
      "attached_thread_parent_id",
    ]) {
      if (available.has(key)) fields.push(key);
    }
    const names = columns(db, "projects", ["id", "name"]);
    const rootFields = ["project_id", "path", "position"];
    columns(db, "project_roots", rootFields);
    const roots = new Map(),
      catalog = new Map();
    for (const row of select(
      db,
      "project_roots",
      rootFields,
      " ORDER BY project_id,position",
    )) {
      const id = text(row.project_id);
      const group = roots.get(id) || { paths: [], positions: new Set() };
      need(
        Number.isSafeInteger(row.position) &&
          !group.positions.has(row.position),
      );
      group.positions.add(row.position);
      group.paths.push(text(row.path));
      roots.set(id, group);
    }
    const projectFields = names.has("metadata")
      ? ["id", "name", "metadata"]
      : ["id", "name"];
    for (const p of select(db, "projects", projectFields, " ORDER BY id")) {
      need(!catalog.has(p.id));
      const meta = names.has("metadata") ? json(db, p.metadata) : {};
      catalog.set(
        p.id,
        project(p.id, p.name, roots.get(p.id)?.paths || [], meta),
      );
      roots.delete(p.id);
    }
    need(!roots.size);
    const owners = new Map(),
      threads = new Map();
    for (const row of select(db, "threads", fields, " ORDER BY id")) {
      const id = text(row.id);
      need(!threads.has(id));
      const identifiers = [row.creator_account_id, row.creator_user_id];
      let owner = null;
      if (identifiers.some(Boolean)) {
        for (const value of identifiers) if (value != null) text(value, true);
        const pair = JSON.stringify(identifiers);
        if (!owners.has(pair)) owners.set(pair, String(owners.size + 1));
        owner = owners.get(pair);
      }
      // Retain distinct anonymized groups so ProjectCheck blocks mixed profiles.
      const archived = available.has("archived") ? row.archived : 0;
      need(archived === 0 || archived === 1);
      threads.set(id, {
        id,
        cwd: text(row.cwd, true),
        projectId: row.project_id === null ? null : text(row.project_id),
        archived: !!archived,
        owner,
        child:
          !!row.attached_thread_parent_id ||
          child(db, row.source) ||
          child(db, row.thread_source),
      });
    }
    if (titles && owners.size <= 1 && available.has("title"))
      readTitles(db, titles);
    const result = {
      projects: [...catalog.values()],
      threads: [...threads.values()],
    };
    // Older databases omit this column. Keep the per-thread booleans for
    // older snapshot readers, but distinguish unknown coverage from zero.
    if (!available.has("archived")) result.archiveAvailable = false;
    return result;
  }

  function read(SQL, kind, bytes, titleMap = null) {
    const titles = titleMap instanceof Map ? titleMap : null;
    titles?.clear();
    try {
      need(kind === "desktop" || kind === "server");
      need(bytes instanceof Uint8Array && bytes.length >= 512);
      const header = new DataView(bytes.buffer, bytes.byteOffset, 100);
      need(
        String.fromCharCode(...bytes.subarray(0, 16)) === "SQLite format 3\0",
      );
      const size = header.getUint16(16) === 1 ? 65536 : header.getUint16(16);
      need(size >= 512 && !(size & (size - 1)) && bytes.length % size === 0);
      if (
        header.getUint32(24) === header.getUint32(92) &&
        header.getUint32(28)
      ) {
        need(header.getUint32(28) === bytes.length / size);
      }
      // sql.js opens its own in-memory copy, including clean WAL-mode databases.
      const db = new SQL.Database(bytes);
      try {
        db.run("PRAGMA trusted_schema=OFF");
        db.run("PRAGMA query_only=ON");
        need(db.exec("PRAGMA encoding")[0].values[0][0] === "UTF-8");
        return kind === "desktop" ? desktop(db) : server(db, titles);
      } finally {
        db.close();
      }
    } catch {
      titles?.clear();
      throw new Error("Unable to read this SQLite copy.");
    }
  }
  return { read };
})();
if (typeof module !== "undefined") module.exports = SQLiteRead;
