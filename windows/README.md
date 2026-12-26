# Build the standalone Windows assistant

Use PowerShell 7 on Windows x64, a clean Python 3.12 x64 environment with Tk, and the complete source tree. The CI job uses the same commands. From the repository root, run

```powershell
python -B -m unittest discover -s tests -p "test_recovery*.py" -v
python -B recovery_gui.py --self-test
./windows/build.ps1
```

The script checks the pinned wheel hashes and uses PyInstaller to build a single GUI executable. The output is unsigned. The Python distribution supplies its own license. The Tcl and Tk notices are verbatim copies from [Tcl 8.6.15](https://github.com/tcltk/tcl/blob/core-8-6-15/license.terms) and [Tk 8.6.15](https://github.com/tcltk/tk/blob/core-8-6-15/license.terms).

The build copies the EXE alone to a new folder and runs `--self-test` with only Windows system directories on PATH. This verifies the bundled interpreter, Tk, SQLite, discovery, selection, search, preview, recheck and undo with both an existing destination and a missing project. The test creates two temporary databases and an earlier JSON backup. It requires a graphical session. It does not start Codex. Success returns exit code 0.

Find the executable and checksum under `dist`. A different build environment can produce different bytes. The published checksum identifies the specific release download.
