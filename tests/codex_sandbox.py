"""Exercise Codex project loss and reassignment in a throwaway offline home.

Linux integration test with libseccomp and the Codex CLI. No account, model,
turn request or real project is used. The test never writes to the state DB.
Snapshots with invented data can be retained with --export NEW_DIRECTORY.
"""

import argparse
import ctypes
from datetime import datetime, timezone
import errno
import json
import os
from pathlib import Path
import queue
import select
import threading
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import uuid
from contextlib import closing, contextmanager


def _block_network():
    # Fail closed. Apply to the child and all of its descendants before exec.
    lib = ctypes.CDLL("libseccomp.so.2")
    u32, ptr, integer = ctypes.c_uint32, ctypes.c_void_p, ctypes.c_int
    lib.seccomp_init.argtypes = [u32]
    lib.seccomp_init.restype = ptr
    lib.seccomp_rule_add.argtypes = [ptr, u32, integer, ctypes.c_uint]
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_load.argtypes = [ptr]
    ctx = lib.seccomp_init(0x7FFF0000)  # SCMP_ACT_ALLOW
    if not ctx:
        raise RuntimeError("seccomp_init failed")
    deny = 0x50000 | errno.EPERM  # SCMP_ACT_ERRNO
    for syscall in (b"socket", b"connect", b"sendto", b"sendmmsg"):
        number = lib.seccomp_syscall_resolve_name(syscall)
        if number < 0 or lib.seccomp_rule_add(ctx, deny, number, 0):
            raise RuntimeError("Could not install network restrictions")
    if lib.seccomp_load(ctx):
        raise RuntimeError("Could not activate network restrictions")


def _windows_lines(stream):
    # Windows select() cannot wait on anonymous pipes.
    lines = queue.Queue()

    def pump():
        for line in stream:
            lines.put(line)
        lines.put(b"")

    threading.Thread(target=pump, daemon=True).start()

    def read(method):
        try:
            return lines.get(timeout=20)
        except queue.Empty as exc:
            raise TimeoutError(method) from exc
    return read


@contextmanager
def _server(binary, home, repo):
    data = str(home / ".codex")
    env = dict(HOME=str(home), CODEX_HOME=data, CODEX_SQLITE_HOME=data,
               XDG_CONFIG_HOME=str(home / ".config"), TMPDIR=str(home / "tmp"),
               PATH="/usr/bin:/bin", RUST_LOG="error")
    args = [binary, "app-server", "--stdio", "--disable", "plugins",
            "-c", "analytics.enabled=false", "-c", "feedback.enabled=false",
            "-c", "check_for_update_on_startup=false"]
    guard = _block_network
    if sys.platform == "win32":
        # Disposable GitHub-hosted runner only, with no user profile or API keys.
        if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted":
            raise RuntimeError("Use the Windows integration job")
        guard = None
        env.update(USERPROFILE=str(home), TEMP=str(home / "tmp"), TMP=str(home / "tmp"),
                   LOCALAPPDATA=str(home / "AppData" / "Local"), APPDATA=str(home / "AppData" / "Roaming"),
                   SystemRoot=os.environ["SystemRoot"], PATH=str(Path(os.environ["SystemRoot"]) / "System32"))
    with subprocess.Popen(args, cwd=repo, env=env, preexec_fn=guard,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        read = _windows_lines(proc.stdout) if sys.platform == "win32" else None
        pending = b""
        sequence = 0

        def rpc(method, **params):
            nonlocal pending, sequence
            sequence += 1
            request = dict(method=method, params=params)
            if method != "initialized":
                request["id"] = sequence
            proc.stdin.write((json.dumps(request) + "\n").encode())
            proc.stdin.flush()
            if method == "initialized":
                return
            while True:
                while b"\n" not in pending:
                    if read is None and not select.select([proc.stdout], [], [], 12)[0]:
                        raise TimeoutError(method)
                    block = read(method) if read else os.read(proc.stdout.fileno(), 65536)
                    if not block:
                        raise RuntimeError("App-server exited during " + method)
                    pending += block
                line, pending = pending.split(b"\n", 1)
                message = json.loads(line)
                if message.get("id") == sequence:
                    if "error" in message:
                        raise RuntimeError((method, message["error"]))
                    return message["result"]

        try:
            hello = rpc("initialize", clientInfo=dict(name="threaddelta", version="0.3"),
                        capabilities=dict(experimentalApi=True))
            if not Path(hello["codexHome"]).samefile(data):
                raise RuntimeError("Unexpected Codex home")
            rpc("initialized")
            yield rpc
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                raise
        if proc.returncode:
            raise RuntimeError("App-server stopped with status %d" % proc.returncode)


def _fake_rollout(home, thread_id, cwd):
    now = datetime.now(timezone.utc)
    date = now.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    folder = home / ".codex" / "sessions" / now.strftime("%Y/%m/%d")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / ("rollout-%s-%s.jsonl" % (now.strftime("%Y-%m-%dT%H-%M-%S"), thread_id))
    meta = dict(id=thread_id, timestamp=date, cwd=str(cwd), source="cli",
                originator="codex_cli_rs", cli_version="0.172.0-alpha.2", model_provider="openai")
    event = dict(type="user_message", message="Synthetic record " + thread_id, images=[],
                 local_images=[], text_elements=[])
    rows = [dict(timestamp=date, type="session_meta", payload=meta),
            dict(timestamp=date, type="event_msg", payload=event)]
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


def _check(rpc, members, unassigned, project):
    listed = rpc("thread/list", limit=100, useStateDbOnly=True)
    expected = {key: project for key in members}
    expected.update({key: None for key in unassigned})
    if {x["id"]: x["projectId"] for x in listed["data"]} != expected or listed["nextCursor"]:
        raise AssertionError("Unexpected thread IDs or memberships")
    projects = rpc("project/list")
    if [x["id"] for x in projects["data"]] != ([project] if project else []):
        raise AssertionError("Unexpected project registration")


def run_scenario(checkpoint=None):
    """Call checkpoint(stage, sqlite_file, facts) after clean shutdown.

    A callback may return IDs at 'replacement'. Only the exact 39 invented
    IDs are accepted. No other data from the callback is sent to Codex.
    """
    if sys.platform != "linux":
        raise RuntimeError("This offline integration test requires Linux and libseccomp")
    binary = shutil.which("codex") or "/opt/codex/bin/codex"
    with tempfile.TemporaryDirectory(prefix="td-") as folder:
        base = Path(folder).resolve()
        home = base / "home"
        repo, other = home / "repo", home / "unrelated"
        for path in (repo, other, home / ".codex", home / "tmp"):
            path.mkdir(parents=True)
        ids = [str(uuid.uuid4()) for _ in range(39)]
        controls = [str(uuid.uuid4()) for _ in range(2)]
        old = new = None

        def save(stage):
            dest = base / (stage + ".sqlite")
            source = (home / ".codex" / "state_5.sqlite").as_uri() + "?mode=ro"
            with closing(sqlite3.connect(source, uri=True)) as db, closing(sqlite3.connect(dest)) as out:
                db.backup(out)
                if out.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise AssertionError("Snapshot integrity failure")
            if checkpoint:
                facts = dict(old=old, new=new, ids=ids[:], controls=controls[:], root=str(repo))
                return checkpoint(stage, dest, facts)

        def create(rpc, key):
            return rpc("project/create", name=key, roots=[dict(path=str(repo))],
                       idempotencyKey=key)["project"]["id"]

        def assign(rpc, selected, project):
            for item in selected:
                result = rpc("thread/metadata/update", threadId=item, projectId=project)
                if result["thread"]["projectId"] != project:
                    raise AssertionError("Assignment failed")

        files = [_fake_rollout(home, item, repo) for item in ids[:21]]
        with _server(binary, home, repo) as rpc:
            old = create(rpc, "Original")
            rpc("thread/list", limit=100)
            assign(rpc, ids[:21], old)
            _check(rpc, ids[:21], [], old)
        save("early")

        files.extend(_fake_rollout(home, item, repo) for item in ids[21:])
        files.extend(_fake_rollout(home, item, other) for item in controls)
        originals = [p.read_bytes() for p in files]
        with _server(binary, home, repo) as rpc:
            rpc("thread/list", limit=100)
            assign(rpc, ids[21:], old)
            _check(rpc, ids, controls, old)
        save("before")

        with _server(binary, home, repo) as rpc:
            # Only the project this test created inside its isolated home.
            rpc("project/delete", projectId=old)
            _check(rpc, [], ids + controls, None)
        save("detached")

        with _server(binary, home, repo) as rpc:
            new = create(rpc, "Replacement")
            if old == new:
                raise AssertionError("Project ID did not change")
            _check(rpc, [], ids + controls, new)
        selected = save("replacement")
        selected = ids if selected is None else list(selected)
        if sorted(selected) != sorted(ids):
            raise AssertionError("Selection must match all and only the 39 synthetic threads")

        with _server(binary, home, repo) as rpc:
            _check(rpc, [], ids + controls, new)
            assign(rpc, selected, new)
            _check(rpc, ids, controls, new)
        with _server(binary, home, repo) as rpc:
            _check(rpc, ids, controls, new)
            for item in (ids[0], ids[-1]):
                if rpc("thread/read", threadId=item, includeTurns=False)["thread"]["projectId"] != new:
                    raise AssertionError("Thread read after restart disagreed")
        save("restart")
        if [p.read_bytes() for p in files] != originals:
            raise AssertionError("A transcript changed")
        print("Persisted 39/39 memberships after restart. 2 controls unassigned. 41 files unchanged.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path, metavar="NEW_DIRECTORY")
    target = parser.parse_args().export
    if target:
        target.mkdir(mode=0o700, exist_ok=False)

    def export(stage, snapshot, facts):
        shutil.copyfile(snapshot, target / snapshot.name)
        if stage == "restart":
            (target / "facts.json").write_text(json.dumps(facts, indent=2), encoding="utf-8")

    run_scenario(export if target else None)
