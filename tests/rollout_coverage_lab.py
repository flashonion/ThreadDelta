"""Exercise the counts-only checker on a real disposable Linux app-server.

All transcripts are synthetic. This constructs a sparse diagnostic copy;
it does not delete source files or attempt to reproduce a sandbox reset.
"""
from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import uuid

from codex_sandbox import _fake_rollout, _server

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import rollout_coverage as coverage


def run():
    if sys.platform != "linux":
        raise RuntimeError("Use the network-isolated Linux lab.")
    binary = shutil.which("codex") or "/opt/codex/bin/codex"
    with tempfile.TemporaryDirectory(prefix="td-coverage-") as folder:
        base = Path(folder).resolve()
        original, repo, full, sparse = (
            base / ".codex", base / "repo", base / "full copy", base / "sparse copy")
        for place in (original, repo, full, sparse, base / "tmp"):
            place.mkdir()
        ids = [str(uuid.uuid4()) for _ in range(228)]
        for tid in ids:
            _fake_rollout(base, tid, repo)
        with _server(binary, base, repo) as rpc:
            rpc("thread/list", limit=100)
            for tid in ids[:158]:
                rpc("thread/archive", threadId=tid)
        with closing(sqlite3.connect((original / "state_5.sqlite").as_uri() + "?mode=ro", uri=True)) as db:
            rows = db.execute("SELECT id,rollout_path,archived FROM threads").fetchall()
            assert {row[0] for row in rows} == set(ids)
            assert sum(row[2] for row in rows) == 158
            for target in (full, sparse):
                with closing(sqlite3.connect(target / "state_5.sqlite")) as out:
                    db.backup(out)
                    assert out.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        control = ids[-1]
        for tid, raw, archived in rows:
            source = Path(raw)
            relative = source.relative_to(original)
            for target in (full, sparse) if tid == control else (full,):
                dest = target / relative
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, dest)
        db_before = (sparse / "state_5.sqlite").read_bytes()
        complete = coverage.scan(full, original)
        missing = coverage.scan(sparse, original)
        assert complete["counts"]["presentAtIndexedPath"] == 228
        assert missing["counts"]["presentAtIndexedPath"] == 1
        assert missing["counts"]["absentAtIndexedPath"] == 227
        assert missing["byArchive"]["archived"]["absentAtIndexedPath"] == 158
        assert missing["byArchive"]["active"]["absentAtIndexedPath"] == 69
        assert (sparse / "state_5.sqlite").read_bytes() == db_before
        assert all(Path(row[1]).is_file() for row in rows)
        print(json.dumps(dict(full=complete, sparse=missing), indent=2))


if __name__ == "__main__":
    run()
