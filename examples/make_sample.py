"""Generate two synthetic folder trees for an offline ThreadDelta comparison."""

import argparse
import json
from pathlib import Path


def line(data):
    """Use fixed UTF-8 bytes and LF endings on every operating system."""
    return (json.dumps(data, separators=(",", ":")) + "\n").encode("utf-8")


def write_new(path, data):
    with path.open("xb") as stream:
        stream.write(data)


def sample(folder, number, label="alpha", extra=False):
    uid = f"de170000-0000-4000-8000-{number:012d}"
    name = f"rollout-2026-12-01T10-10-10-{uid}.jsonl"
    data = line({
        "timestamp": "2026-12-01T10:10:10Z",
        "type": "session_meta",
        "payload": {"id": uid, "cwd": "/synthetic/example"},
    })
    data += line({"type": "sample", "label": label})
    if extra:
        data += line({"type": "sample", "label": "extra"})
    write_new(folder / name, data)


def generate(root):
    root.mkdir(exist_ok=False)
    for side in ("A", "B"):
        active = root / side / "sessions"
        archive = root / side / "archived_sessions"
        active.mkdir(parents=True)
        archive.mkdir()
        for number in range(1, 104):
            sample(active, number)
        # ID 104 changes without changing file size. IDs 105 and 106 trade places.
        sample(active, 104, label="alpha" if side == "A" else "bravo")
        sample(active, 105 if side == "A" else 106)
        write_new(active / "unsupported.jsonl", line({"sample": "unrecognized name"}))

        sample(archive, 107, extra=side == "B")
        sample(archive, 108, extra=side == "A")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", metavar="OUTPUT", type=Path,
                        help="a new directory under an existing parent")
    args = parser.parse_args()
    try:
        generate(args.output)
    except FileExistsError as error:
        parser.error(f"Refusing to overwrite {error.filename}. Choose a new output path.")
    except OSError as error:
        parser.error(str(error))
    print(f"Created {args.output}. Compare A/sessions with B/sessions, then the archives.")


if __name__ == "__main__":
    main()
