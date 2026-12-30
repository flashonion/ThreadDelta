"""Batch reattachment of reviewed local Codex memberships. No chat data is replayed.

Use recovery_gui.py for interactive recovery. All mutating operations require an
offline profile. A durable intent is recorded before touching either store.
"""
import argparse
import functools
import json
from pathlib import Path
import re
import sqlite3
import sys

import project_snapshot as ps
import recovery_store as store
import recovery_rebuild as create
from recovery_store import ASSIGN, FREE, RecoveryError, require

RECEIPT = "receipt.json"
ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,127}")


def public(fn):
    @functools.wraps(fn)
    def wrapped(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except RecoveryError:
            raise
        except (OSError, sqlite3.Error, ValueError, TypeError, KeyError, AttributeError,
                OverflowError, RecursionError) as exc:
            raise RecoveryError(_message(exc)) from exc
    return wrapped


def _message(exc):
    if isinstance(exc, sqlite3.Error):
        return ("SQLite could not complete the operation. Quit Codex and its background processes, "
                "check the schema and free space, then check the batch status.")
    if isinstance(exc, ps.SnapshotError):
        return str(exc)
    if isinstance(exc, OSError):
        return "Could not access the profile, checklist or private backup directory."
    if isinstance(exc, RecoveryError):
        return str(exc)
    return "Unexpected input or database layout. Use the read-only checker to inspect the records."


def _read(path):
    path = store.regular(Path(path))
    require(path.stat().st_size <= 64 * 1024 * 1024, "File exceeds 64 MiB.")
    return ps.record(ps.decode(path.read_bytes()))


def _plan(raw):
    require(raw.get("format") == "ThreadDelta/review-1" and raw.get("demo") is False,
            "Select a real private checklist saved in Project membership. Demo data is excluded.")
    original = ps.record(raw["original"])
    store.roots(original["rootPaths"])
    entries, seen = [], set()
    require(isinstance(raw["entries"], list) and 0 < len(raw["entries"]) <= 10000,
            "Select a checklist containing 1 to 10,000 reviewed chats.")
    for row in raw["entries"]:
        key = ps.string(ps.record(row)["id"])
        require(ID.fullmatch(key) and key not in seen, "Unexpected or duplicate thread ID.")
        require(row["evidence"] in ("hint", "prior", "inventory"))
        seen.add(key)
        entries.append(dict(id=key, evidence=row["evidence"]))
    return dict(format=raw["format"], demo=False, entries=entries,
                original=dict(id=ps.string(original["id"]), name=ps.string(original["name"], allow_empty=True),
                              rootPaths=original["rootPaths"]))


def _checklist(value):
    """An in-memory selection follows the same validation as an imported plan."""
    return _plan(value if isinstance(value, dict) else _read(value))


def _under(cwd, paths):
    if not cwd or not Path(cwd).is_absolute():
        return False
    folder = Path(store.norm(cwd))
    return any(folder == Path(root) or Path(root) in folder.parents for root in paths)


def _load(db, home, plan):
    ids = [entry["id"] for entry in plan["entries"]]
    settings = store.settings(db, ids)
    rows = store.thread_rows(db, ids)
    # Keep file identities separate from the persistent membership fingerprint.
    # Receipt v1 predates this check. Normal appends to chats remain valid.
    rollouts = {key: store.rollout_identity(home, key, row.pop("rollout_path"))
                for key, row in rows.items() if "rollout_path" in row}
    require(not store.shared_files(db, {key: value[0] for key, value in rollouts.items()}),
            "Multiple threads point to the same transcript. Check the original files before continuing.")
    return settings, rows, store.digest(rollouts)


def _match(db, home, plan, data, key):
    require(key in data[ps.PROJECTS], "The selected Desktop project is missing.")
    return store.target_info(db, data, home, plan, key)


def _inspect(home, plan, data, rows, dest):
    local = dest["target"]
    assigned = data.get(ASSIGN, {})
    free = set(data[FREE])
    host = data.get(ps.HOSTS, {})
    states = {}
    for entry in plan["entries"]:
        key = entry["id"]
        row = rows[key]
        link = assigned.get(key)
        local_link = (isinstance(link, dict) and link.get("projectKind") == "local"
                      and link.get("projectId") == local and link.get("hostId", "local") == "local")
        require(host.get(key, "local") == "local",
                "A selected conversation is associated with a non-local host.")
        desk = ("free" if link is None and key in free else
                "target" if local_link and key not in free else "other")
        server = ("free" if row["project_id"] is None else
                  "target" if row["project_id"] == dest["server"] else "other")
        states[key] = (desk, server)
    # Detect any changed working folder, owner, archive state or destination
    # without writing account IDs to the receipt. Never fingerprint chat text.
    identity = store.digest([str(home), plan, dest, {
        key: [{k: v for k, v in row.items() if k != "project_id"}, host.get(key, "local")]
        for key, row in rows.items()
    }])
    return identity, states


def _hints(db, plan, dest, data, rows):
    paths = store.roots(dest["roots"])
    hints = [e for e in plan["entries"] if e["evidence"] == "hint"]
    if hints:
        competitors = []
        for other, info in data[ps.PROJECTS].items():
            if other != dest["target"]:
                competitors.extend(store.norm(p) for p in ps.strings(info["rootPaths"]))
        competitors.extend(store.norm(r[0]) for r in db.execute(
            "SELECT path FROM project_roots WHERE project_id != ?", (dest["server"],)))
        for entry in hints:
            folder = rows[entry["id"]]["cwd"]
            require(_under(folder, paths) and not _under(folder, competitors),
                    "A folder hint changed or overlaps another project. Review the checklist again.")


def _choice(db, home, plan, data, rows, rollouts, key, spec=None):
    if spec is None:
        dest = _match(db, home, plan, data, key)
    else:
        dest, _, _, _ = create.inspect(db, home, data, plan["original"], spec, initial=True, ids=rows)
        require(dest["target"] == key, "Review the proposed project again.")
        create.require_anchor(plan, rows)
    identity, states = _inspect(home, plan, data, rows, dest)
    _hints(db, plan, dest, data, rows)
    result = dict(dest, entries=[], pending=0, kept=0)
    for entry in plan["entries"]:
        pair = states[entry["id"]]
        require(pair in (("free", "free"), ("target", "target")),
                "A chat is assigned elsewhere, has no unassigned marker or disagrees across stores.")
        state = "pending" if pair[0] == "free" else "kept"
        result["entries"].append(dict(entry, state=state))
        result[state] += 1
    if spec is not None:
        require(not result["kept"])
        result["rebuild"] = True
    result["token"] = store.digest([identity, states, spec, rollouts])
    return result, dest, identity


@public
def preview(home, checklist):
    """Read-only preview. Each offered target must match both stores and every ID."""
    home = store.profile(home)
    plan = _checklist(checklist)
    with store.connect(home) as db:
        data, rows, rollouts = _load(db, home, plan)
        _history(home, [e["id"] for e in plan["entries"]])
        if isinstance(checklist, create.Selection):
            return [_choice(db, home, plan, data, rows, rollouts, checklist.spec["target"], checklist.spec)[0]]
        candidates = []
        for key, item in data[ps.PROJECTS].items():
            if item.get("rootPaths") and store.roots(item["rootPaths"]) == store.roots(plan["original"]["rootPaths"]):
                candidates.append(key)
        require(candidates, "Create a local replacement in Desktop using the original folders, then quit it.")
        choices, failures = [], []
        for key in candidates:
            try:
                choices.append(_choice(db, home, plan, data, rows, rollouts, key)[0])
            except (RecoveryError, ps.SnapshotError) as exc:
                failures.append(exc)
        if not choices:
            raise failures[0]
        return choices


def _phase(folder, receipt, phase):
    receipt = dict(receipt, phase=phase)
    store.save_json(folder / RECEIPT, dict(payload=receipt, checksum=store.digest(receipt)))
    return receipt


def _receipt(home, folder):
    folder = Path(folder).resolve(strict=True)
    require(folder.parent == home / store.VAULT and re.fullmatch("[0-9a-f]{32}", folder.name),
            "Choose this profile's private batch folder, not an individual database.")
    raw = _read(folder / RECEIPT)
    data = raw["payload"]
    require(raw["checksum"] == store.digest(data) and data["format"] == "ThreadDelta/batch-1"
            and data["home"] == str(home) and data["batch"] == folder.name,
            "Receipt changed or belongs to another profile.")
    require(_plan(data["plan"]) == data["plan"])
    keys = {e["id"] for e in data["plan"]["entries"]}
    require(set(data["changed"]) <= keys and data["changed"])
    require(type(data["sequence"]) is int and data["sequence"] > 0)
    require(data["phase"] in ("prepared", "restored", "undoing", "reverted"))
    return folder, data


def _history(home, ids, current=None):
    """Order batches using receipts under the writer reservation, never wall time."""
    vault = home / store.VAULT
    if not vault.exists():
        return 1
    require(vault.resolve() == vault and not vault.is_symlink(), "Unexpected backup directory link.")
    selected, latest = set(ids), 0
    for path in vault.iterdir():
        if not re.fullmatch("[0-9a-f]{32}", path.name) or not (path / RECEIPT).exists():
            continue
        _, previous = _receipt(home, path)
        latest = max(latest, previous["sequence"])
        if not selected.intersection(previous["changed"]):
            continue
        if current is not None:
            require(previous["sequence"] <= current["sequence"],
                    "A newer batch includes these chats. Check the more recent batch.")
        elif previous["phase"] in ("prepared", "undoing"):
            raise RecoveryError("An interrupted batch includes these chats. Recheck that batch first.", path)
    return latest + 1


def _backups(folder, receipt):
    for filename in (store.SERVER, store.DESKTOP):
        path = store.regular(folder / filename)
        ps.check_sidecars(path)
        require(store.checksum(path) == receipt["hashes"][filename],
                "Backup changed. This batch cannot be resumed or undone automatically.")


def _result(folder, data, states):
    done = sum(pair == ("target", "target") for pair in states.values())
    changed = set(data["changed"])
    reverted = all(pair == (("free", "free") if k in changed else ("target", "target"))
                   for k, pair in states.items())
    status = "restored" if done == len(states) else "reverted" if reverted else "partial"
    return dict(folder=str(folder), status=status, verified=done, total=len(states), dest=data["dest"],
                rebuild="newProject" in data,
                changed=len(changed), phase=data["phase"])


def _recheck(db, home, receipt):
    plan, target = receipt["plan"], receipt["dest"]
    data, rows, rollouts = _load(db, home, plan)
    if receipt["phase"] == "prepared" and "rollouts" in receipt:
        require(rollouts == receipt["rollouts"], "Transcript files changed. Review the original files again.")
    registered = None
    if "newProject" in receipt and receipt["phase"] == "prepared":
        dest, registered, _, _ = create.inspect(db, home, data, plan["original"], receipt["newProject"], ids=rows)
        create.require_anchor(plan, rows)
        require(set(receipt["changed"]) == set(rows))
        missing_hosts = set(rows).difference(data.get(ps.HOSTS, {}))
        require(missing_hosts == (set() if registered[0] else set(receipt["newHostIds"])),
                "Desktop host records changed during the interrupted operation.")
    else:
        dest = _match(db, home, plan, data, target["target"])
    if receipt["phase"] == "prepared":
        _hints(db, plan, dest, data, rows)
    require(dest == target, "The project registration changed. Review it before continuing.")
    identity, states = _inspect(home, plan, data, rows, dest)
    if registered is not None:
        expected = tuple("target" if present else "free" for present in registered)
        require(all(pair == expected for pair in states.values()),
                "The interrupted project and its assignments no longer agree. Inspect the batch.")
    require(identity == receipt["identity"],
            "A reviewed chat's identity, archive state or folder changed. Review it again.")
    return data, states


@public
def verify(home, folder):
    home = store.profile(home)
    folder, receipt = _receipt(home, folder)
    with store.connect(home) as db:
        _history(home, receipt["changed"], receipt)
        data, states = _recheck(db, home, receipt)
        result = _result(folder, receipt, states)
    # Memberships can still be correct when a batch can no longer be undone.
    # Hash private backups after releasing the live read transaction. Mutations
    # always repeat their own checks under the write reservation.
    if receipt["phase"] != "reverted":
        reason = _blocked(folder, receipt, data, states)
        if reason:
            result["blocked"] = reason
    return result


def _blocked(folder, receipt, data, states):
    undoing = receipt["phase"] in ("restored", "undoing")
    try:
        _allowed(receipt, states, undoing)
    except RecoveryError:
        return "memberships"
    # A resumed undo may have committed just the Desktop half already.
    if undoing and states[receipt["changed"][0]][0] == "target":
        try:
            _check_assignments(data, receipt)
        except RecoveryError:
            return "assignment"
    try:
        _backups(folder, receipt)
    except (RecoveryError, OSError, ps.SnapshotError, KeyError, TypeError):
        return "backup"
    return None


def _allowed(receipt, states, undoing):
    # Each individual SQLite store commits the complete batch. A split WAL
    # commit may leave one whole store ahead of the other, never a mix of IDs.
    changed = set(receipt["changed"])
    require(all(states[k] == ("target", "target") for k in states if k not in changed),
            "A previously correct conversation moved. No changes made.")
    seen = {states[key] for key in changed}
    require(len(seen) == 1 and "other" not in next(iter(seen)),
            "The batch differs from both expected states. New user changes are protected.")
    if undoing and receipt["phase"] == "restored":
        require(seen == {("target", "target")}, "The memberships changed after recovery. Undo stopped.")


def _check_assignments(data, receipt):
    local = {"projectKind": "local", "projectId": receipt["dest"]["target"]}
    require(all(data.get(ASSIGN, {}).get(key) == local for key in receipt["changed"]),
            "A Desktop assignment was edited after the batch. Undo stopped.")


def _write(db, data, states, receipt, undoing):
    _allowed(receipt, states, undoing)
    changed = set(receipt["changed"])
    dest = receipt["dest"]
    local = {"projectKind": "local", "projectId": dest["target"]}
    current = dict(data.get(ASSIGN, {}))
    old_free = data[FREE]
    desk, server = states[receipt["changed"][0]]
    goal = "free" if undoing else "target"
    db.set_authorizer(store._authorize)
    try:
        if server != goal:
            old, new = (dest["server"], None) if undoing else (None, dest["server"])
            for key in receipt["changed"]:
                store.update_server(db, key, old, new)
        if desk != goal:
            if undoing:
                _check_assignments(data, receipt)
                if "newProject" in receipt:
                    create.undo_hosts(db, data, receipt)
                for key in changed:
                    del current[key]
                for key in receipt["wasNull"]:
                    require(key in changed)
                    current[key] = None
                # Preserve unrelated additions, removals and reordering. Restore
                # original positions when the unaffected list is still identical.
                original = receipt["free"]
                free = (original if [x for x in original if x not in changed] == old_free else
                        old_free + [x for x in original if x in changed])
                if not current and not receipt["hadAssignments"]:
                    current = None
            else:
                for key in receipt["changed"]:
                    current[key] = local
                free = [x for x in old_free if x not in changed]
            store.update_desktop(db, ASSIGN, current, ASSIGN in data)
            store.update_desktop(db, FREE, free, True)
    finally:
        db.set_authorizer(None)


def _assert_result(db, home, folder, receipt, expected):
    _, states = _recheck(db, home, receipt)
    result = _result(folder, receipt, states)
    require(result["status"] == expected, "The post-write membership check failed.")
    for schema in ("main", "desk"):
        require([r[0] for r in db.execute(f"PRAGMA {schema}.quick_check")] == ["ok"],
                "Database consistency check failed.")
    return result


def _run(home, checklist=None, target=None, token=None, folder=None, action="apply", expected_phase=None):
    require(sys.version_info >= (3, 11), "Use Python 3.11 or later for recovery.")
    home = store.profile(home)
    received = None
    try:
        with store.connect(home, write=True) as db:
            if action == "apply":
                plan = _checklist(checklist)
                data, rows, rollouts = _load(db, home, plan)
                sequence = _history(home, [e["id"] for e in plan["entries"]])
                spec = checklist.spec if isinstance(checklist, create.Selection) else None
                choice, dest, identity = _choice(db, home, plan, data, rows, rollouts, target, spec)
                require(token == choice["token"], "Preview expired. Review this batch again.")
                if not choice["pending"]:
                    return dict(status="unchanged", folder="", verified=choice["kept"],
                                total=choice["kept"], changed=0)
                changed = [e["id"] for e in choice["entries"] if e["state"] == "pending"]
                folder = store.new_folder(home)
                hashes = store.copy_databases(home, folder)
                receipt = dict(format="ThreadDelta/batch-1", home=str(home), batch=folder.name, sequence=sequence,
                               plan=plan, dest=dest, identity=identity, changed=changed,
                               hashes=hashes, rollouts=rollouts, free=data[FREE], hadAssignments=ASSIGN in data,
                               wasNull=[k for k in changed if k in data.get(ASSIGN, {})])
                if spec is not None:
                    receipt["newProject"] = spec
                    receipt["newHostIds"] = [k for k in changed if k not in data.get(ps.HOSTS, {})]
                    receipt["hadHosts"] = ps.HOSTS in data
                receipt = _phase(folder, receipt, "prepared")
                received = folder
            else:
                folder, receipt = _receipt(home, folder)
                received = folder
                _history(home, receipt["changed"], receipt)
                if action == "resume":
                    require(receipt["phase"] == expected_phase,
                            "Batch state changed. Recheck it before resuming.")
                _backups(folder, receipt)
                allowed = {"restored"} if action == "undo" else {"prepared", "undoing"}
                require(receipt["phase"] in allowed,
                        "This operation is unavailable for the batch. Check its current status first.")
            data, states = _recheck(db, home, receipt)
            if action == "undo":
                _allowed(receipt, states, True)
                _check_assignments(data, receipt)
                receipt = _phase(folder, receipt, "undoing")
            undoing = receipt["phase"] == "undoing"
            expected = "reverted" if undoing else "restored"
            if "newProject" in receipt and not undoing:
                _allowed(receipt, states, False)
                create.register(db, home, data, receipt)
            _write(db, data, states, receipt, undoing)
            _assert_result(db, home, folder, receipt, expected)
        # Reserve both writers again while verifying the committed state and
        # publishing the final receipt. A second resume may have finished first.
        with store.connect(home, write=True) as reopened:
            require(_receipt(home, folder)[1] == receipt,
                    "Batch state changed. Recheck it before continuing.")
            result = _assert_result(reopened, home, folder, receipt, expected)
            _phase(folder, receipt, expected)
            return dict(result, phase=expected)
    except Exception as exc:
        if received:
            raise RecoveryError(_message(exc), received) from exc
        raise


@public
def apply(home, checklist, target, token):
    return _run(home, checklist=checklist, target=target, token=token)


@public
def undo(home, folder):
    return _run(home, folder=folder, action="undo")


@public
def resume(home, folder, expected_phase):
    return _run(home, folder=folder, action="resume", expected_phase=expected_phase)


@public
def export_snapshot(source, output, titles=False):
    """Create a private JSON snapshot from stable copies without any writes to the inputs."""
    output = Path(output)
    require(output.suffix.lower() == ".json", "Choose a new JSON file.")
    snapshot = ps.snapshot(Path(source), titles=titles)
    return _save_snapshot(snapshot, output)


def _save_snapshot(snapshot, output):
    text = store.encode(snapshot) + "\n"
    require(len(text) <= 64 * 1024 * 1024, "Snapshot exceeds 64 MiB. Try again without titles.")
    try:
        with open(output, "x", encoding="utf-8", newline="\n", opener=ps.private_open) as stream:
            stream.write(text)
    except FileExistsError as exc:
        raise RecoveryError("File already exists. Choose a new filename.") from exc
    return dict(file=str(output), desktop=snapshot["desktop"] is not None,
                server=snapshot["server"] is not None)


@public
def scan(home, baseline=None, titles=False, rebuild=False):
    from recovery_review import scan as find
    return find(home, baseline, titles, rebuild)


@public
def scan_folders(home, titles=False):
    from recovery_review import scan_folders as find
    return find(home, titles)


@public
def latest_batch(home):
    """Offer an unfinished operation first, then the highest sequence number."""
    home = store.profile(home)
    vault = home / store.VAULT
    require(vault.is_dir() and vault.resolve() == vault and not vault.is_symlink(),
            "No recovery folder found in this profile.")
    batches = []
    for folder in vault.iterdir():
        if re.fullmatch("[0-9a-f]{32}", folder.name) and (folder / RECEIPT).exists():
            _, data = _receipt(home, folder)
            batches.append((data["phase"] in ("prepared", "undoing"), data["sequence"], folder))
    require(batches, "No recovery batch found in this profile.")
    return max(batches)[2]


@public
def check_profile(home):
    from recovery_check import check
    return check(home)


def audit_targets(home):
    from recovery_audit import targets
    return targets(home)


def members(home, titles=False):
    from recovery_members import browse
    return browse(home, titles)


def health(home, baseline=None):
    from recovery_health import scan
    return scan(home, baseline)


def save_baseline(home, output):
    from recovery_health import save
    return save(home, output)


@public
def rehearsal():
    from recovery_demo import rehearsal as run_demo
    return run_demo()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    for name in ("preview", "apply", "verify", "resume", "undo"):
        cmd = modes.add_parser(name)
        cmd.add_argument("home", type=Path, help="Explicit Codex profile containing both SQLite files")
        cmd.add_argument("checklist" if name in ("preview", "apply") else "folder", type=Path)
        if name == "resume":
            cmd.add_argument("--expected-phase", choices=("prepared", "undoing"), required=True)
        if name == "apply":
            cmd.add_argument("--target", required=True, help="Desktop project ID from the preview")
            cmd.add_argument("--token", required=True, help="Current preview token")
        if name in ("apply", "resume", "undo"):
            cmd.add_argument("--closed", action="store_true", required=True,
                             help="Confirm that Codex and all clients are fully closed")
    args = vars(parser.parse_args(argv))
    mode = args.pop("mode")
    args.pop("closed", None)
    try:
        result = {"preview": preview, "apply": apply, "resume": resume,
                  "verify": verify, "undo": undo}[mode](**args)
        print(json.dumps(result, indent=2))
    except RecoveryError as exc:
        print(json.dumps(dict(error=str(exc), folder=exc.folder)), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
