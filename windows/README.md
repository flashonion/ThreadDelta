# Build the standalone Windows assistant

Use PowerShell 7 on Windows x64, a clean Python 3.12 x64 environment with Tk, and the complete source tree. The CI job uses the same commands. From the repository root, run

```powershell
python -B -m unittest discover -s tests -p "test_*.py" -v
python -B recovery_gui.py --self-test
./windows/build.ps1
```

The script checks the pinned wheel hashes and uses PyInstaller to build a single GUI executable. The output is unsigned. The Python distribution supplies its own license. The Tcl and Tk notices are verbatim copies from [Tcl 8.6.15](https://github.com/tcltk/tcl/blob/core-8-6-15/license.terms) and [Tk 8.6.15](https://github.com/tcltk/tk/blob/core-8-6-15/license.terms).

The build copies the EXE alone to a new folder and runs `--self-test` with only Windows system directories on PATH. This verifies the bundled interpreter, Tk, SQLite, discovery, selection, search, preview, project browsing and search, independent ID checks, recheck and undo with both an existing destination and a missing project. The test creates two temporary databases and an earlier JSON backup. It requires a graphical session. It does not start Codex. Success returns exit code 0.

Find the executable and checksum under `dist`. A different build environment can produce different bytes. The published checksum identifies the specific release download.


## Windows integration test

In a separate CI step, [tests/windows_lab.py](../tests/windows_lab.py) runs with a pinned, SHA-256 verified [Codex CLI 0.180.0](https://github.com/openai/codex/releases/tag/rust-v0.180.0) on a disposable GitHub-hosted runner. That CLI is a test dependency only. The released EXE never downloads or launches Codex.

The test uses a temporary Unicode path and two unselected controls. It checks the existing-project route, then drives the Chinese Tk controls for compatibility, selection, rebuilding, reopening, verification and undo. It supplies file-picker and confirmation answers programmatically. The read-only browser checks 39 project members and two unassigned chats with no ID list. On a fresh launch, the independent check compares 39 IDs with one substitution and displays the mismatch. The real app-server reads the 41 synthetic message bodies and memberships after each restart. Signed-in Desktop sync is outside this test.

[The multi-project test](../tests/multiproject_lab.py) creates 23 temporary projects. It rebuilds three, checks their 176 memberships and 118 controls, then undoes one batch in isolation. After both restarts, it reads all 294 synthetic messages through the app-server.

The workflow also runs the JavaScript engine tests and checks that the single-file HTML matches its sources before publishing both downloads and their SHA-256 checksums.
