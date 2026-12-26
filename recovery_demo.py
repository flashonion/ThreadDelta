"""Run a complete recovery rehearsal on a new disposable SQLite profile."""
from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3
import tempfile
import uuid

import recovery_store as store
import project_snapshot as ps


@contextmanager
def sample_profile(missing=False):
    """Own every path. No user paths are accepted by the rehearsal."""
    with tempfile.TemporaryDirectory(prefix="threaddelta-demo-") as temp:
        base = Path(temp).resolve()
        home, root = base / "Test profile 数据", base / "Atlas"
        home.mkdir()
        root.mkdir()
        ids = [str(uuid.uuid4()) for _ in range(41)]
        chosen, controls = ids[:39], ids[39:]
        target, server = "demo-desktop", "demo-server"
        state = {
            ps.PROJECTS: {target: dict(id=target, name="Atlas", rootPaths=[str(root)])},
            ps.ASSIGNMENTS: {},
            ps.PROJECTLESS: ids,
            ps.MAPPING: {"local:" + str(home): {target: server}},
        }
        if missing:
            state[ps.PROJECTS] = {}
            state[ps.MAPPING] = {"local:" + str(home): {}}
            state["project-order"] = []
        with closing(sqlite3.connect(home / store.DESKTOP)) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA user_version=1")
            db.execute("CREATE TABLE settings(scope TEXT, key TEXT, value TEXT, PRIMARY KEY(scope,key)) WITHOUT ROWID")
            db.executemany("INSERT INTO settings VALUES('global',?,?)",
                           [(key, store.encode(value)) for key, value in state.items()])
            db.commit()
        with closing(sqlite3.connect(home / store.SERVER)) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE projects(id TEXT PRIMARY KEY, name TEXT NOT NULL, metadata TEXT NOT NULL DEFAULT '{}',
                                      position INTEGER NOT NULL, created_at_ms INTEGER NOT NULL, updated_at_ms INTEGER NOT NULL);
                CREATE TABLE project_roots(project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                                           position INTEGER NOT NULL, path TEXT NOT NULL, PRIMARY KEY(project_id,position));
                CREATE TABLE project_idempotency_keys(key TEXT PRIMARY KEY, project_id TEXT NOT NULL,
                                                      created_at_ms INTEGER NOT NULL);
                CREATE TABLE threads(id TEXT PRIMARY KEY, project_id TEXT REFERENCES projects(id),
                                     cwd TEXT, source TEXT, archived INTEGER);
            """)
            if not missing:
                db.execute("INSERT INTO projects VALUES(?,'Atlas','{}',0,1,1)", (server,))
                db.execute("INSERT INTO project_roots VALUES(?,0,?)", (server, str(root)))
            db.executemany("INSERT INTO threads VALUES(?,NULL,?,'cli',0)",
                           [(key, str(root if key in chosen else base)) for key in ids])
            db.commit()
        file = base / "review.json"
        plan = dict(format="ThreadDelta/review-1", demo=False,
                    original=dict(id="old", name="Atlas", rootPaths=[str(root)]),
                    entries=[dict(id=key, evidence="prior" if i < 21 else "hint")
                             for i, key in enumerate(chosen)])
        file.write_text(store.encode(plan), encoding="utf-8")
        old = base / "original.json.bak"
        old.write_text(store.encode({
            ps.PROJECTS: {"old": dict(plan["original"], chatGptBacking={"id": "retired"})},
            ps.ASSIGNMENTS: {key: dict(projectKind="local", projectId="old") for key in chosen[:21]},
        }), encoding="utf-8")
        yield home, file, old, chosen, controls


def rehearsal():
    import recovery as core
    import recovery_review as review
    with sample_profile(missing=True) as (home, _, old, chosen, controls):
        before = ps.snapshot(home)
        proposed, = core.scan(home, old, rebuild=True)
        plan = review.make_plan(proposed, chosen)
        choice, = core.preview(home, plan)
        target = choice["target"]
        result = core.apply(home, plan, target, choice["token"])
        folder = Path(result["folder"])
        store.require(ps.snapshot(folder) == before, "Rehearsal backup mismatch.")
        checked = core.verify(home, folder)
        store.require(checked["verified"] == len(chosen), "Rehearsal verification failed.")
        after = ps.snapshot(home)
        store.require(after["desktop"][ps.PROJECTLESS] == controls and
                      set(after["desktop"][ps.ASSIGNMENTS]) == set(chosen) and
                      {r["id"] for r in after["server"]["threads"] if r["projectId"] is None} == set(controls),
                      "Unexpected change to control chats.")
        core.undo(home, folder)
        final = ps.snapshot(home)
        store.require(final["server"]["threads"] == before["server"]["threads"] and
                      final["desktop"][ps.ASSIGNMENTS] == {} and
                      final["desktop"][ps.PROJECTLESS] == before["desktop"][ps.PROJECTLESS] and
                      list(final["desktop"][ps.PROJECTS]) == [target] and
                      final["server"]["projects"] == after["server"]["projects"] and
                      core.verify(home, folder)["status"] == "reverted",
                      "Rehearsal undo mismatch.")
        return dict(verified=checked["verified"], controls=len(controls), undone=result["changed"])


if __name__ == "__main__":
    print(rehearsal())
