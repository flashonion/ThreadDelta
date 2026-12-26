"""End-to-end test. SQLite states are real. Desktop markers are synthetic.

Linux + libseccomp + Codex CLI + Node 22+. Never uses a live Codex home.
"""
import json
from pathlib import Path
import subprocess
import sys

from codex_sandbox import run_scenario

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from project_snapshot import snapshot


def check(source, **data):
    process = subprocess.run(
        ["node", "-e", """
        const PC = require('./src/projects.js');
        const { before, after, saved } = JSON.parse(require('fs').readFileSync(0, 'utf8'));
        const b = PC.read(after);
        """ + source], cwd=ROOT, check=True, input=json.dumps(data),
        text=True, stdout=subprocess.PIPE,
    )
    return json.loads(process.stdout)


def desktop(facts, local, server, members, free):
    # No Windows Desktop is available in this test. Keep that boundary explicit.
    return {
        "local-projects": {
            local: {"id": local, "name": local, "rootPaths": [facts["root"]]}
        } if local else {},
        "thread-project-assignments": {
            tid: {"projectKind": "local", "projectId": local} for tid in members
        },
        "projectless-thread-ids": free,
        "app-server-project-id-by-legacy-project-id-by-host": {
            "local:1": {local: server} if local else {}
        },
    }


def exercise():
    stored = {}

    def checkpoint(stage, path, facts):
        ids, extra = facts["ids"], facts["controls"]
        pack = snapshot(path.parent, state=path)
        if stage in ("early", "before"):
            members = ids[:21] if stage == "early" else ids
            pack["desktop"] = desktop(facts, "old-local", facts["old"], members,
                                      [] if stage == "early" else extra)
            stored[stage] = pack
        elif stage in ("detached", "replacement"):
            pack["desktop"] = desktop(facts, "new-local" if facts["new"] else None,
                                      facts["new"], [], ids + extra)
            for name, expected in [("early", 21), ("before", 39)]:
                result = check("""
                  const a=PC.read(before), p=a.catalog[0], rows=PC.review(a,b,p);
                  // Simulate a user approving the independently known synthetic IDs.
                  const chosen = new Set(rows.filter(PC.selectable).map(x=>x.id));
                  console.log(JSON.stringify({totals:PC.totals(rows),plan:PC.plan(p,rows,chosen)}));
                """, before=stored[name], after=pack)
                counts = result["totals"]["counts"]
                print(stage, name, counts)
                assert counts.get("prior", 0) == expected
                assert counts.get("hint", 0) == 39 - expected
                assert counts["excluded"] == 2
                assert {entry["id"] for entry in result["plan"]["entries"]} == set(ids)
                if name == "early":
                    stored["plan"] = result["plan"]
            if stage == "replacement":
                stored["stale"] = pack["desktop"]
                return [entry["id"] for entry in stored["plan"]["entries"]]
        elif stage == "restart":
            def verify(d):
                result = check("""
                  const rows=PC.verify(saved,b,b.catalog[0]);
                  console.log(JSON.stringify(PC.totals(rows).counts));
                """, saved=stored["plan"], after=dict(pack, desktop=d))
                return result

            assert verify(None) == {"blocked": 39}
            assert verify(stored["stale"]) == {"blocked": 39}
            final = desktop(facts, "new-local", facts["new"], ids, extra)
            assert verify(final) == {"verified": 39}
            # False positive guard: old total is identical but a control has replaced one ID.
            final["thread-project-assignments"][extra[0]] = final["thread-project-assignments"].pop(ids[0])
            assert verify(final) == {"verified": 38, "blocked": 1}
            print("Desktop overlay (synthetic): absent 0/39, stale 0/39, aligned 39/39, swapped 38/39.")

    run_scenario(checkpoint)


if __name__ == "__main__":
    exercise()
