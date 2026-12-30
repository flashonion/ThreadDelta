"""Review local Codex memberships, optionally against an earlier private snapshot."""
import argparse
from collections import Counter
import json
import unicodedata
from pathlib import Path

import project_snapshot as ps
import recovery as core
import recovery_audit as audit
import recovery_check
import recovery_home
import recovery_members as members
import recovery_review as review
import recovery_store as store
from recovery_store import require


_ORDER = ("project_missing", "lost", "missing", "conflict", "sidebar_order_missing",
          "sidebar_order_duplicate", "sidebar_order_unreadable", "retired_provisioning",
          "retained_identity_retired", "retained_identity", "provisioning_unreadable", "roots_changed", "moved", "name_collision",
          "unpaired_desktop", "unpaired_server", "desktop_only", "server_only",
          "incomplete", "pending", "unknown", "unsupported")
_RANK = {code: i for i, code in enumerate(_ORDER)}


def _label(group):
    return "  ·  ".join([group["name"], *group["roots"]]).strip(" ·")


def _same_names(groups):
    """One reminder per display name with distinct sets of local folders."""
    names = {}
    for group in groups:
        if not group["activeLocal"]:
            continue
        name = unicodedata.normalize("NFC", group["name"].strip().casefold())
        if not name:
            continue
        try:
            key = frozenset(store.roots(group["roots"]))
        except (store.RecoveryError, ps.SnapshotError):
            continue
        names.setdefault(name, {}).setdefault(key, group)
    for folders in names.values():
        if len(folders) > 1:
            first, *others = folders.values()
            yield first, "   |   ".join(_label(group) for group in others)


def _history(path):
    """Keep Desktop and server identities separate, including for single-store exports."""
    raw = core._read(path)
    if "format" in raw:
        require("desktop" in raw and "server" in raw, "Select an earlier project snapshot.")
    return review._history_records(raw, comparison=True)


def _retired_ids(home, eligible):
    """Recognize direct, small JSON records only. Return no cloud/account identifiers."""
    found = set()
    if not eligible:
        return found, False
    folder = Path(home) / "project-chatgpt-provisioning"
    incomplete = False
    try:
        if not recovery_home._ordinary(folder, directory=True):
            return found, True
    except FileNotFoundError:
        return found, False
    except OSError:
        return found, True
    try:
        for i, path in enumerate(folder.iterdir()):
            if i >= 4096:
                incomplete = True
                break
            if path.suffix.lower() not in ("", ".json"):
                continue
            try:
                if not recovery_home._ordinary(path) or path.stat().st_size > 65536:
                    incomplete = True
                    continue
                with path.open("rb") as stream:
                    raw = stream.read(65537)
                if len(raw) > 65536:
                    incomplete = True
                    continue
                record = ps.decode(raw)
                if not isinstance(record, dict):
                    incomplete = True
                    continue
                if record.get("state") != "retired":
                    continue
                key = record.get("localProjectId")
                cloud = record.get("projectId")
                if not (isinstance(key, str) and key.strip() and isinstance(cloud, str) and cloud.strip()):
                    incomplete = True
                elif key in eligible:
                    found.add(key)
            except (OSError, ValueError, RecursionError):
                incomplete = True
    except OSError:
        incomplete = True
    return found, incomplete


@core.public
def scan(home, baseline=None):
    history = _history(baseline) if baseline is not None else []
    report = members.browse(home, _identities=True)
    findings = []

    def add(code, tid="", group=None, other=""):
        findings.append(dict(code=code, id=tid, project=group["name"] if group else "",
                             roots=group["roots"] if group else [], other=other))

    # A disagreement can make a chat appear under two projects. Count the
    # discrepancy once while preserving both names and directories for review.
    desktop, server, current, rival = {}, {}, {}, {}
    if report["migrationIncomplete"]:
        add("incomplete")
    if report.get("sidebarOrderUnreadable"):
        add("sidebar_order_unreadable")
    for group in report["projects"]:
        if "desktopId" in group:
            desktop[group["desktopId"]] = group
        if "serverId" in group:
            server[group["serverId"]] = group
        if group["kind"] in ("desktop", "server"):
            add("unpaired_" + group["kind"], group=group)
        if group.get("sidebarOrder"):
            add(group["sidebarOrder"], group=group)
        for row in group["rows"]:
            tid = row["id"]
            if tid in current:
                rival[tid] = _label(group)
            else:
                current[tid] = (row, group)

    # Names can draw attention to a folder mix-up. They never establish a
    # membership, identify a restore target or change the flagged chat count.
    for first, others in _same_names(desktop.values()):
        add("name_collision", group=first, other=others)

    eligible = {key for key, group in desktop.items() if group.get("activeUnlinkedPair")}
    retained = report.get("retainedIdentity", [])
    retired, incomplete = _retired_ids(home, eligible | {pair["desktopId"] for pair in retained})
    for key in sorted(retired & eligible):
        add("retired_provisioning", group=desktop[key])
    for pair in retained:
        did, sid = pair["desktopId"], pair["serverId"]
        code = "retained_identity_retired" if did in retired else "retained_identity"
        add(code, group=dict(name=did, roots=[]), other=sid)
    if incomplete:
        add("provisioning_unreadable")

    expected, uncertain = {}, set()
    for old in history:
        project = old["original"]
        did, sid = old["knownDesktop"], old["knownServer"]
        earlier = dict(name=project["name"], roots=project["rootPaths"])
        left, right = desktop.get(did), server.get(sid)
        found = left or right
        if did is None and sid is None:
            # Unresolvable earlier assignment, with no project ID to look up.
            uncertain.update(old["prior"])
        elif not found:
            add("project_missing", group=earlier)
        else:
            # Compare paths only *after* matching the original project IDs.
            for group in [found] + ([right] if right and right is not found else []):
                if not _same_roots(earlier["roots"], group["roots"]):
                    add("roots_changed", group=earlier, other=_label(group))
                    break
        for tid in old["prior"]:
            if tid in expected or tid in old["conflicts"]:
                uncertain.add(tid)
            expected[tid] = (earlier, did, sid)

    unchanged = 0
    for tid in sorted(current.keys() | expected.keys()):
        row, group = current.get(tid, (None, None))
        previous, did, sid = expected.get(tid, (None, None, None))
        if row and row["pending"]:
            add("pending", tid, group if group["name"] else previous)
        status = row["status"] if row else "missing"
        if status == "blocked":
            add("unsupported", tid, group)
        elif status not in ("unassigned", "both"):
            add(status, tid, group if group and group["name"] else previous, rival.get(tid, ""))
        elif previous:
            if tid in uncertain:
                add("unknown", tid, previous)
            elif row["pending"]:
                # Wait for a pending change before deciding that history was lost.
                continue
            elif status == "unassigned":
                add("lost", tid, previous)
            else:
                same = [group[k] == key for k, key in (("desktopId", did), ("serverId", sid))
                        if key is not None]
                if all(same):
                    unchanged += 1
                elif any(same):
                    add("unknown", tid, previous, _label(group))
                else:
                    add("moved", tid, previous, _label(group))

    findings.sort(key=lambda r: (_RANK[r["code"]], r["project"].casefold(), r["id"]))
    summary = dict(compared=baseline is not None, desktop=report["desktop"], server=report["server"],
                   paired=report["paired"], total=len(current), expected=len(expected), unchanged=unchanged,
                   overlap=len(current.keys() & expected.keys()),
                   affected=len({r["id"] for r in findings if r["id"]}),
                   counts=dict(Counter(r["code"] for r in findings)))
    return dict(summary=summary, findings=findings)


def _same_roots(before, after):
    if before == after:
        return True
    try:
        return store.roots(before) == store.roots(after)
    except (store.RecoveryError, ps.SnapshotError):
        return False


@core.public
def save(home, output):
    """Write a new title-free projects-1 file outside the profile, never a database."""
    home = audit._profile(home)
    output = Path(output).absolute()
    require(output.suffix.lower() == ".json", "Choose a new JSON file.")
    require(recovery_home.eligible_folder(output.parent) and not output.parent.resolve().is_relative_to(home),
            "Save the baseline in a separate local folder outside the Codex profile.")
    # Validate a stable, closed pair across the entire export. Do not retain a
    # file if the input checks fail when the read-only context closes.
    with recovery_check._inspect_databases(home) as db:
        store.thread_rows(db, [])
        snapshot = ps.snapshot(home, global_state=home / store.DESKTOP, state=home / store.SERVER)
        review._history_records(snapshot, comparison=True)
    return core._save_snapshot(snapshot, output)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("home", type=Path, help="Closed Codex profile with both stores")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--compare", type=Path, help="Earlier projects-1 snapshot or legacy Desktop JSON")
    action.add_argument("--save", type=Path, help="Create a private baseline outside the profile")
    parser.add_argument("--details", action="store_true", help="Include private names, folders and chat IDs")
    args = parser.parse_args(argv)
    if args.details and args.save:
        parser.error("--details cannot be combined with --save")
    try:
        home = args.home.absolute()
        if args.save:
            save(home, args.save)
            print("Private baseline saved. Keep the project names, IDs and paths local.")
            return
        result = scan(home, args.compare)
    except store.RecoveryError as exc:
        parser.exit(1, str(exc) + "\n")
    print(json.dumps(result if args.details else result["summary"], indent=2))


if __name__ == "__main__":
    main()
