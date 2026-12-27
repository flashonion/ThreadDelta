"""Rebuild the offline checker after npm ci --prefix web --ignore-scripts."""
from pathlib import Path
import subprocess

base = Path(__file__).resolve().parent
src = base / "src"
assets = base / "web" / "node_modules" / "sql.js"


def read(file):
    return file.read_text(encoding="utf-8")


def replace(html, marker, data):
    if html.count(marker) != 1:
        raise ValueError("Unexpected template marker " + marker)
    return html.replace(marker, data)


def build():
    html = read(src / "index.tpl")
    for marker, file in [("<!--PROJECTVIEW-->", "projects.tpl"), ("<!--CURRENTVIEW-->", "current.tpl"), ("/*PROJECTSTYLE*/", "projects.css")]:
        html = replace(html, marker, read(src / file))
    for name in ("engine", "app", "projects", "project-batch", "copy", "batch-ui", "current", "current-ui", "project-ui"):
        html = replace(html, "/*" + name.upper() + "*/", read(src / (name + ".js")))
    # Include the complete license and authors in every distributed HTML file.
    if not assets.is_dir():
        raise SystemExit("Run npm ci --prefix web --ignore-scripts before building.")
    notices = read(assets / "LICENSE") + "\n\n" + read(assets / "AUTHORS")
    worker = "\n".join((read(assets / "dist/sql-wasm.js"), read(src / "sqlite-read.js"),
                        read(src / "sqlite-worker.js")))
    if "</script" in worker.lower() or "-->" in notices:
        raise ValueError("Cannot embed this dependency in HTML")
    html = replace(html, "<!--SQLNOTICE-->", "<!-- sql.js\n" + notices + "\n-->")
    html = replace(html, "/*SQLWORKER*/", worker)
    packed = subprocess.check_output(["node", "web/pack.cjs"], cwd=base).decode("ascii")
    html = replace(html, "/*SQLWASM*/", packed)
    (base / "ThreadDelta.html").write_bytes(html.encode("utf-8"))


if __name__ == "__main__":
    build()
