"""Read-only candidate selection for the standalone recovery assistant.

The historical snapshot supplies evidence only. Neither obsolete project IDs nor
old cloud links are used to register a project. Preview and apply still validate
the selected IDs against the current profile.
"""
from collections import defaultdict

import project_snapshot as ps
import recovery as core
import recovery_store as store
import recovery_rebuild as create
from recovery_store import require, RecoveryError


def _indexed(rows):
    require(isinstance(rows, list))
    out = {}
    for item in rows:
        key = ps.string(ps.record(item)["id"])
        require(key not in out, "Duplicate IDs in the historical snapshot.")
        out[key] = item
    return out


def _baseline(path):
    return _history_records(core._read(path))


def _history_records(raw, *, comparison=False):
    require("demo" not in raw, "Use an earlier project snapshot, not a sample or checklist.")
    if "format" in raw:
        require(raw["format"] == "ThreadDelta/projects-1", "Select an earlier project snapshot.")
        desk = {} if raw["desktop"] is None else ps.record(raw["desktop"])
        server = {} if raw["server"] is None else ps.record(raw["server"])
    else:
        desk, server = raw, {}
    clean = ps.desktop_data(desk) if desk else {}
    projects = clean.get(ps.PROJECTS, {})
    native = _indexed(server.get("projects", []))
    threads = _indexed(server.get("threads", []))
    owners = set()
    foreign = set(ps.strings(clean.get(ps.PROJECTLESS, [])))
    for tid, row in threads.items():
        if row.get("owner") is not None:
            owners.add(ps.string(row["owner"]))
        if row["projectId"] is not None:
            ps.string(row["projectId"])
        if row["child"] is not False:
            foreign.add(tid)
    require(len(owners) <= 1, "Mixed account identities in the historical snapshot.")
    foreign.update(tid for tid, value in clean.get(ps.HOSTS, {}).items() if value != "local")
    assignments = {}
    for tid, link in clean.get(ps.ASSIGNMENTS, {}).items():
        if link is None:
            continue
        if link["projectKind"] == "local":
            assignments[tid] = link["projectId"]
        if link["projectKind"] != "local" or desk[ps.ASSIGNMENTS][tid].get("hostId", "local") != "local":
            foreign.add(tid)

    # Explicit, one-to-one mappings are the only way to combine two historical
    # catalogs. Never join Desktop and server projects by display name or path.
    forward, reverse = defaultdict(list), defaultdict(list)
    for pairs in clean.get(ps.MAPPING, {}).values():
        for local, sid in pairs.items():
            forward[local].append(sid)
            reverse[sid].append(local)
    catalog = []
    for key, item in projects.items():
        if desk[ps.PROJECTS][key].get("hostId", "local") != "local":
            continue
        links = forward[key]
        sid = links[0] if links else None
        require(not links or (len(links) == 1 and reverse[sid] == [key]),
                "Ambiguous historical project mapping. Try an earlier backup.")
        if sid in native:
            if native[sid].get("hostId", "local") != "local":
                continue
            require(store.roots(native[sid]["rootPaths"]) == store.roots(item["rootPaths"]),
                    "Earlier Desktop and server folders disagree.")
        catalog.append((key, sid, item))
    for sid, item in native.items():
        # A dangling mapping is not an entry in the earlier Desktop catalog.
        # Keep this evidence in health reports without widening recovery.
        dangling = comparison and not any(key in projects for key in reverse.get(sid, ()))
        if (sid not in reverse or dangling) and item.get("hostId", "local") == "local":
            catalog.append((None, sid, item))
    require(catalog or (comparison and (ps.PROJECTS in desk or "projects" in server)),
            "No original projects in this snapshot. Choose a backup from before the loss.")
    # Keep a single index even for large profiles with many projects.
    by_local, by_server = defaultdict(set), defaultdict(set)
    assigned = set(assignments)
    for tid, local in assignments.items():
        by_local[local].add(tid)
    for tid, row in threads.items():
        sid = row["projectId"]
        if sid is not None:
            assigned.add(tid)
            by_server[sid].add(tid)
            if tid in assignments and forward.get(assignments[tid]) != [sid]:
                foreign.add(tid)
    old = []
    for did, sid, item in catalog:
        original = dict(id=item["id"], name=ps.string(item["name"], allow_empty=True),
                        rootPaths=ps.strings(item["rootPaths"]))
        old.append(dict(original=original, knownServer=sid, prior=by_local[did] | by_server[sid],
                        conflicts=foreign, assigned=assigned))
        if comparison:
            old[-1]["knownDesktop"] = did
            if desk and server:
                # A paired baseline is strong evidence only where both stores agreed.
                foreign.update(by_local[did] ^ by_server[sid])
    if comparison:
        unseen = assigned.difference(*(entry["prior"] for entry in old))
        if unseen:
            old.append(dict(original=dict(name="", rootPaths=[]), knownServer=None,
                            knownDesktop=None, prior=unseen, conflicts=unseen))
    return old


def _current(db, home, data, ids, titles, unavailable=None):
    # Reuse the same profile-wide mixed-owner check as the write path. Do
    # per-row child checks below so one child does not hide all valid rows.
    store.thread_rows(db, [])
    columns = store.table(db, "main", "threads", ())
    fields = ["id", "cwd", "source", "archived", "project_id"]
    fields += [k for k in ("thread_source", "attached_thread_parent_id", "rollout_path") if k in columns]
    if titles and "title" in columns:
        fields.append("title")
    current = {}
    ids = sorted(ids)
    for start in range(0, len(ids), 400):
        chunk = ids[start:start + 400]
        marks = ",".join("?" for _ in chunk)
        for row in db.execute(f"SELECT {','.join(fields)} FROM main.threads WHERE id IN ({marks})", chunk):
            require(row["id"] not in current)
            current[row["id"]] = dict(row)
    blocked = set()
    for key, value in store.settings(db, ids).items():
        if key == store.MIGRATION or key.startswith(store.OWNER_MIGRATION):
            marker = store.local_mapping(value, home)
            blocked.update(ps.strings(marker.get("pendingThreadAssignmentIds", [])))
        elif key.startswith(store.WORKSPACE) and ps.record(value).get("pendingCoreUpdate"):
            blocked.add(key[len(store.WORKSPACE):])
    claims = {}
    for tid, row in current.items():
        if (not core.ID.fullmatch(tid) or data.get(ps.HOSTS, {}).get(tid, "local") != "local"
                or row.get("attached_thread_parent_id") or row["archived"] not in (0, 1)
                or any(ps.child_or_internal(row.get(k)) for k in ("source", "thread_source"))):
            blocked.add(tid)
        if tid not in blocked and "rollout_path" in row:
            try:
                claims[tid] = store.rollout_identity(home, tid, row["rollout_path"])[0]
            except RecoveryError:
                blocked.add(tid)
                if unavailable is not None:
                    unavailable.add(tid)
    shared = store.shared_files(db, claims)
    blocked.update(shared)
    if unavailable is not None:
        unavailable.update(shared)
    return current, blocked


def _targets(db, home, data):
    out = []
    for key, item in data[ps.PROJECTS].items():
        plan = dict(original=dict(rootPaths=ps.record(item).get("rootPaths")), entries=[])
        try:
            out.append(core._match(db, home, plan, data, key))
        except (RecoveryError, ps.SnapshotError):
            # An unrelated unregistered, retired or linked project is never a
            # destination. Its folders still block overlapping directory hints.
            continue
    require(out, "Create an unlinked local project in Desktop for the original folders, then quit Codex.")
    return out


def _review(db, old, all_old, dest, data, current, blocked):
    prior = old["prior"]
    excluded = blocked | old["conflicts"]
    paths = store.roots(dest["roots"])
    rivals = [store.norm(p) for other in all_old if other is not old
              for p in other["original"]["rootPaths"]]
    rivals.extend(store.norm(p) for did, item in data[ps.PROJECTS].items() if did != dest["target"]
                  for p in ps.strings(item["rootPaths"]))
    rivals.extend(store.norm(r[0]) for r in db.execute(
        "SELECT path FROM project_roots WHERE project_id != ?", (dest["server"],)))
    free = set(data[ps.PROJECTLESS])
    kept = 0
    entries = []
    for tid, row in current.items():
        if tid in excluded or (tid not in prior and tid in old["assigned"]):
            continue
        link = data.get(ps.ASSIGNMENTS, {}).get(tid)
        if link is not None or row["project_id"] is not None or tid not in free:
            if (tid in prior and tid not in free and isinstance(link, dict)
                    and link.get("projectKind") == "local" and link.get("hostId", "local") == "local"
                    and link.get("projectId") == dest["target"] and row["project_id"] == dest["server"]):
                kept += 1
            continue
        cwd = ps.string(row["cwd"], allow_empty=True)
        if tid not in prior and (not core._under(cwd, paths) or core._under(cwd, rivals)):
            continue
        entries.append(dict(id=tid, evidence="prior" if tid in prior else "hint",
                            cwd=cwd, title=ps.string(row.get("title") or "", allow_empty=True),
                            archived=bool(row["archived"])))
    entries.sort(key=lambda e: (e["evidence"] != "prior", e["id"]))
    missing = len(prior.difference(current))
    rejected = len(prior) - missing - kept - sum(e["evidence"] == "prior" for e in entries)
    return dict(dest, original=old["original"], entries=entries, missing=missing, blocked=rejected, kept=kept)


@core.public
def scan(home, baseline=None, titles=False, rebuild=False):
    """Load historical candidates or just list eligible targets for a verified ID list."""
    home = store.profile(home)
    history = _baseline(baseline) if baseline is not None else None
    with store.connect(home) as db:
        data = store.settings(db, [])
        if rebuild:
            require(history, "Rebuilding requires a pre-loss project record.")
            create.schema(db)
            ids = set(data[ps.PROJECTLESS])
            for old in history:
                ids.update(old["prior"])
            rows, blocked = _current(db, home, data, ids, titles is True)
            choices, errors = [], []
            for old in history:
                if not old["prior"] or not old["original"]["rootPaths"]:
                    continue
                try:
                    spec = create.propose(db, home, data, old["original"], old["knownServer"])
                    dest, _, _, _ = create.inspect(db, home, data, old["original"], spec, initial=True)
                    entry = _review(db, old, history, dest, data, rows, blocked)
                    create.require_anchor(entry, rows)
                    choices.append(dict(entry, rebuild=True, spec=spec))
                except (RecoveryError, ps.SnapshotError) as exc:
                    errors.append(exc)
            if not choices and errors:
                raise errors[0]
            require(choices, "No missing project with documented local members in this backup.")
            return choices
        targets = _targets(db, home, data)
        if history is None:
            store.thread_rows(db, [])
            return [dict(t, original=dict(id="independent-inventory", name=t["name"], rootPaths=t["roots"]),
                         entries=[], missing=0, blocked=0, kept=0) for t in targets]
        pairs = [(old, target) for old in history for target in targets
                 if old["original"]["rootPaths"]
                 and store.roots(old["original"]["rootPaths"]) == store.roots(target["roots"])]
        require(pairs, "Create a local project for the same folders in the same order, then quit Codex.")
        ids = set(data[ps.PROJECTLESS])
        for old, _ in pairs:
            ids.update(old["prior"])
        current, blocked = _current(db, home, data, ids, titles is True)
        return [_review(db, old, history, target, data, current, blocked) for old, target in pairs]


@core.public
def scan_folders(home, titles=False):
    """Review current unassigned chats without inventing any past memberships.

    Only existing, registered local destinations are eligible. An exact folder
    match is still a hint; no historical memberships or rebuilds are inferred.
    Use the offline inspector so browsing alone does not create WAL sidecars.
    """
    from recovery_audit import _catalog, _profile
    from recovery_check import _inspect_databases

    home = _profile(home)
    with _inspect_databases(home) as db:
        data = store.settings(db, [])
        targets = _catalog(db, home, data)
        rows, blocked = _current(db, home, data, set(data[ps.PROJECTLESS]), titles is True)
        file_check = "rollout_path" in store.table(db, "main", "threads", ())
        choices = []
        for target in targets:
            current = dict(original=dict(id="current-folder-review", name=target["name"],
                                         rootPaths=target["roots"]),
                           prior=set(), conflicts=set(), assigned=set())
            choice = _review(db, current, [current], target, data, rows, blocked)
            choices.append(dict(choice, folderReview=True, fileCheck=file_check))
        return choices


@core.public
def make_plan(choice, selected_ids):
    """Only selected IDs and their evidence travel into the preview. Never include titles."""
    require(not isinstance(selected_ids, str))
    selected = list(selected_ids)
    wanted = set(selected)
    entries = [dict(id=e["id"], evidence=e["evidence"]) for e in choice["entries"] if e["id"] in wanted]
    require(len(entries) == len(selected) == len(wanted), "Choose only unique IDs shown in this review.")
    plan = core._plan(dict(format="ThreadDelta/review-1", demo=False,
                           original=choice["original"], entries=entries))
    if choice.get("rebuild"):
        create.require_anchor(plan, {e["id"]: e for e in choice["entries"]})
        return create.Selection(plan, choice["spec"])
    return plan


@core.public
def inventory(choice, text):
    """Build a plan for independently verified IDs. Preview still validates both stores."""
    entries = [dict(id=line.strip(), evidence="inventory") for line in ps.string(text).splitlines()
               if line.strip()]
    return core._plan(dict(format="ThreadDelta/review-1", demo=False, entries=entries,
                           original=dict(id="independent-inventory", name=choice["name"], rootPaths=choice["roots"])))
