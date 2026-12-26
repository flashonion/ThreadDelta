"""Run paired-store recovery against a real disposable Codex app-server.

Linux, libseccomp, Node 22+, Python 3 and a compatible Codex CLI are required.
All accounts, transcripts and Desktop settings in this lab are synthetic.
The CLI builds its own server database. No Windows client is launched.
"""

from contextlib import closing, contextmanager
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import uuid

from codex_sandbox import _check as _check_server, _fake_rollout, _server

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import project_snapshot as ps
import recovery_audit as audit


def _check(condition, message):
    if not condition:
        raise AssertionError(message)


def _audit(x, target, restored):
    """Check a separate ID list without opening a ThreadDelta batch record."""
    def files():
        return [(p.read_bytes(), p.stat().st_mtime_ns) for p in (x.server, x.desktop)]

    before = files()
    dest, = audit.targets(x.home)
    _check(dest["target"] == target, "Wrong destination in the read-only check")
    args = x.home, target, dest["server"], dest["roots"]
    result = audit.check(*args, "\n".join(x.ids))
    _check(result["fileCheck"] and result["total"] == 39 and result["extras"] == 0 and
           result["counts"]["verified" if restored else "detached"] == 39, "Independent ID check disagrees")
    if restored:
        other = audit.check(*args, "\n".join(x.ids[:-1] + x.controls[:1]))
        _check(other["counts"]["verified"] == 38 and other["counts"]["detached"] == other["extras"] == 1
               and other["rows"][-1] == dict(id=x.controls[0], status="detached"),
               "Equal totals hid a different membership")
    _check(before == files(), "Read-only check changed a database")
    print("Independent ID audit passed after " + ("restore and substitution check." if restored else "undo."))


def _read_chat(rpc, tid, expected):
    """Read the body as well as the listing. Every disposable transcript is unique."""
    row = rpc("thread/read", threadId=tid, includeTurns=True)["thread"]
    messages = [part["text"] for turn in row["turns"] for item in turn["items"]
                if item["type"] == "userMessage" for part in item["content"] if part["type"] == "text"]
    _check(row["id"] == tid and row["projectId"] == expected,
           "Wrong thread association after restarting the server")
    _check(messages == ["Synthetic record " + tid], "The chat body is missing or belongs to another ID")


def _standalone(path):
    # The stopped CLI can leave committed data in the WAL. Ask SQLite to
    # checkpoint this test database instead of removing any sidecars.
    with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)) as db:
        status = db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        _check(status[0] == 0, "Lab database still busy")
        _check(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)],
               "Lab database integrity check failed")
    ps.check_sidecars(path)


def _browser_check(js, data):
    script = """
        const P = require('./src/projects.js');
        const {before, current, plan} = JSON.parse(require('fs').readFileSync(0,'utf8'));
        const b = P.read(current);
    """
    output = subprocess.run(["node", "-e", script + js], text=True, check=True,
                            input=json.dumps(data), cwd=ROOT, stdout=subprocess.PIPE)
    return json.loads(output.stdout)


class _RecoveryLab:
    target = "replacement-local"

    def __init__(self, base, binary=None):
        self.binary = binary or shutil.which("codex") or "/opt/codex/bin/codex"
        self.home = base / ".codex"
        self.repo = base / "repository"
        other = base / "unrelated"
        self.checklist = base / "thread-delta-private-checklist.json"
        self.server = self.home / "state_5.sqlite"
        self.desktop = self.home / ".codex-global-state.sqlite"
        self.ids = [str(uuid.uuid4()) for _ in range(39)]
        self.controls = [str(uuid.uuid4()) for _ in range(2)]
        for folder in (self.home, self.repo, other, base / "tmp"):
            folder.mkdir()
        files = [_fake_rollout(base, tid, self.repo) for tid in self.ids]
        files += [_fake_rollout(base, tid, other) for tid in self.controls]
        self.originals = {path: path.read_bytes() for path in files}

        with _server(self.binary, base, self.repo) as rpc:
            old = self._create(rpc, "Original")
            rpc("thread/list", limit=100)
            for tid in self.ids:
                rpc("thread/metadata/update", threadId=tid, projectId=old)
            _check_server(rpc, self.ids, self.controls, old)
            # Only the disposable project created above is removed.
            rpc("project/delete", projectId=old)
            _check_server(rpc, [], self.ids + self.controls, None)
            self.server_id = self._create(rpc, "Replacement")
            _check(self.server_id != old, "Expected a fresh project ID")
            _check_server(rpc, [], self.ids + self.controls, self.server_id)

        _standalone(self.server)
        self._desktop_fixture()
        self.protected = self._protected_metadata()
        self._save_checklist()
        self.initial_state = ps.snapshot(self.home)

    def _create(self, rpc, name):
        return rpc("project/create", name=name, roots=[{"path": str(self.repo)}],
                   idempotencyKey=name)["project"]["id"]

    def _desktop_fixture(self):
        all_ids = self.ids + self.controls
        state = {
            ps.PROJECTS: {self.target: {"id": self.target, "name": "Replacement",
                                        "rootPaths": [str(self.repo)],
                                        "createdAt": 1000000, "updatedAt": 1000000}},
            ps.MAPPING: {"local:" + str(self.home): {self.target: self.server_id}},
            ps.HOSTS: {tid: "local" for tid in all_ids},
            ps.ASSIGNMENTS: {},
            ps.PROJECTLESS: all_ids,
            "project-order": [self.target],
            "unrelated": {"sentinel": "preserve"},
        }
        with closing(sqlite3.connect(self.desktop)) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA user_version=1")
            db.execute("""CREATE TABLE settings (
                scope TEXT, key TEXT, value TEXT, PRIMARY KEY (scope, key)
            ) WITHOUT ROWID""")
            db.executemany("INSERT INTO settings VALUES ('global', ?, ?)",
                           [(k, json.dumps(v)) for k, v in state.items()])
            db.execute("INSERT INTO settings VALUES ('other', ?, ?)",
                       (ps.ASSIGNMENTS, '{"sentinel":"another scope"}'))
            db.commit()
        _standalone(self.desktop)
        self.sentinels = self._sentinels()

    def _sentinels(self):
        with ps.offline_db(self.desktop) as db:
            return [tuple(r) for r in db.execute(
                "SELECT * FROM settings WHERE scope != 'global' OR key NOT IN (?,?) "
                "ORDER BY scope, key", (ps.ASSIGNMENTS, ps.PROJECTLESS))]

    def _protected_metadata(self):
        # Preserve every column for both controls, and all fields except
        # project_id for each reviewed thread.
        with ps.offline_db(self.server) as db:
            records = {}
            for row in db.execute("SELECT * FROM threads"):
                item = dict(row)
                if item["id"] in self.ids:
                    item.pop("project_id")
                records[item["id"]] = item
            projects = [tuple(r) for r in db.execute("SELECT * FROM projects ORDER BY id")]
            roots = [tuple(r) for r in db.execute(
                "SELECT * FROM project_roots ORDER BY project_id, position")]
            return records, projects, roots

    def _save_checklist(self):
        # Simulate reviewing the 18 known fixture IDs suggested by directory.
        previous = {
            ps.PROJECTS: {"original-local": {"id": "original-local", "name": "Original",
                                              "rootPaths": [str(self.repo)],
                                              "chatGptBacking": {"id": "retired-test-link"}}},
            ps.ASSIGNMENTS: {tid: {"projectKind": "local", "projectId": "original-local"}
                             for tid in self.ids[:21]},
        }
        result = _browser_check("""
            const a = P.read(before), source = a.catalog[0];
            const rows = P.review(a, b, source);
            const selected = new Set(rows.filter(P.selectable).map(row=>row.id));
            console.log(JSON.stringify({plan:P.plan(source,rows,selected),
                                        counts:P.totals(rows).counts}));
        """, {"before": previous, "current": ps.snapshot(self.home)})
        _check(result["counts"] == {"prior": 21, "hint": 18, "excluded": 2},
               "Wrong evidence classification")
        plan = result["plan"]
        _check(sorted(e["id"] for e in plan["entries"]) == sorted(self.ids),
               "The browser plan must include exactly the intended 39 IDs")
        self.checklist.write_text(json.dumps(plan), encoding="utf-8")

    def check_after(self, restored):
        """Restart the local server, then read and verify both stores."""
        members = self.ids if restored else []
        free = self.controls if restored else self.ids + self.controls
        with _server(self.binary, self.home.parent, self.repo) as rpc:
            _check_server(rpc, members, free, self.server_id)
            for tid in self.ids + self.controls:
                _read_chat(rpc, tid, self.server_id if tid in members else None)
        _standalone(self.server)
        _standalone(self.desktop)
        _audit(self, self.target, restored)
        raw = ps.snapshot(self.home)
        desktop = raw["desktop"]
        _check(sorted(desktop[ps.PROJECTLESS]) == sorted(free), "Wrong projectless IDs")
        assignments = {tid: {"projectKind": "local", "projectId": self.target} for tid in members}
        _check(desktop[ps.ASSIGNMENTS] == assignments, "Wrong Desktop assignments")
        _check(self._sentinels() == self.sentinels, "An unrelated setting changed")
        _check(self._protected_metadata() == self.protected, "Unrelated server metadata changed")
        _check(all(p.read_bytes() == data for p, data in self.originals.items()),
               "Transcript contents changed")
        _check(set((self.home / "sessions").rglob("*.jsonl")) == set(self.originals),
               "Unexpected transcript added or removed")
        counts = _browser_check("""
            const result = P.verify(plan, b, b.catalog[0]);
            console.log(JSON.stringify(P.totals(result).counts));
        """, {"current": raw, "plan": json.loads(self.checklist.read_text(encoding="utf-8"))})
        expected = {"verified" if restored else "detached": 39}
        _check(counts == expected, "ThreadDelta restart verification disagrees")


@contextmanager
def lab():
    """Create a new, isolated home for this test only."""
    if sys.platform != "linux":
        raise RuntimeError("Recovery lab requires Linux and libseccomp")
    with tempfile.TemporaryDirectory(prefix="td-recovery-") as directory:
        yield _RecoveryLab(Path(directory).resolve())


def exercise():
    import recovery as core

    with lab() as x:
        choices = core.preview(x.home, x.checklist)
        _check(len(choices) == 1 and choices[0]["target"] == x.target,
               "Expected exactly the replacement project")
        print("Prepared 21 historical assignments and 18 reviewed directory matches.")
        result = core.apply(x.home, x.checklist, choices[0]["target"], choices[0]["token"])
        _check(result["status"] == "restored" and result["verified"] == result["total"] == 39,
               "Restore did not verify all reviewed IDs")
        folder = Path(result["folder"])
        _check(ps.snapshot(folder) == x.initial_state, "The backup lacks the original assignments")
        x.check_after(restored=True)
        current = core.verify(x.home, folder)
        _check(current["status"] == "restored" and current["verified"] == 39,
               "Restore did not survive server restart")
        print("Restored 39/39 after app-server restart and simulated Desktop recheck.")
        choice = core.preview(x.home, x.checklist)[0]
        repeated = core.apply(x.home, x.checklist, choice["target"], choice["token"])
        _check(repeated["status"] == "unchanged", "Second apply should make no changes")
        result = core.undo(x.home, folder)
        _check(result["status"] == "reverted", "Undo failed")
        x.check_after(restored=False)
        _check(ps.snapshot(folder) == x.initial_state, "The original backup changed during undo")
        print("Repeated apply was a no-op. Undo persisted across another restart.")
        print("2 control chats, unrelated settings and 41 transcripts stayed unchanged.")


if __name__ == "__main__":
    exercise()
