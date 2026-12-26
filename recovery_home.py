"""Suggest one local Codex profile from configuration, using file metadata only."""
import os
from pathlib import Path
import stat

from recovery_store import DESKTOP, SERVER


def _local_drive(path):
    if os.name != "nt":
        return True
    # Skip UNC, device paths and mapped network drives before probing any files.
    if len(path.drive) != 2 or path.drive[1] != ":":
        return False
    if any(":" in part or part.endswith((" ", ".")) for part in path.parts[1:]):
        return False
    import ctypes
    return ctypes.windll.kernel32.GetDriveTypeW(path.anchor) in (2, 3, 6)


def _ordinary(path, directory=False):
    info = path.lstat()
    if getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        return False
    if directory:
        return stat.S_ISDIR(info.st_mode)
    return stat.S_ISREG(info.st_mode) and info.st_nlink == 1


def detect_home() -> Path | None:
    """Return an eligible folder for the picker. A failed override never falls back."""
    try:
        override = os.environ.get("CODEX_HOME")
        path = Path(override) if override is not None else Path.home() / ".codex"
        other = os.environ.get("CODEX_SQLITE_HOME")
        if other is not None and Path(other) != path:
            return None
        if not path.is_absolute() or path == path.parent or ".." in path.parts or not _local_drive(path):
            return None
        # Check parents in order so a linked ancestor never leads us to its children.
        for parent in reversed(path.parents):
            if not _ordinary(parent, directory=True):
                return None
        if not _ordinary(path, directory=True):
            return None
        for name in (DESKTOP, SERVER):
            if not _ordinary(path / name):
                return None
            for suffix in ("-wal", "-shm", "-journal"):
                try:
                    if not _ordinary(path / (name + suffix)):
                        return None
                except FileNotFoundError:
                    pass
        return path
    except (OSError, RuntimeError, ValueError):
        # Manual selection remains available for unusual setups and access errors.
        return None
