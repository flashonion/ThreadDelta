@echo off
setlocal
pushd "%~dp0" || exit /b 1
where py >nul 2>nul
if errorlevel 1 (
    python -B -E -s recovery_gui.py
) else (
    py -3 -B -E -s recovery_gui.py
)
if errorlevel 1 (
    echo ThreadDelta requires Python 3.11 or newer with Tcl/Tk. See RECOVERY.md.
    pause
    popd
    exit /b 1
)
popd
