"""Check the single native launcher and its embedded dashboard bundle."""

from __future__ import annotations

import argparse
import os
from fnmatch import fnmatchcase
from pathlib import Path

MACHINES = {
    "Windows": {"x64": 0x8664, "arm64": 0xAA64},
    "macOS": {"x64": 0x01000007, "arm64": 0x0100000C},
    "Linux": {"x64": 62, "arm64": 183},
}


def _machine(path: Path, system: str) -> int:
    if not path.is_file():
        raise FileNotFoundError(f"Missing executable: {path}")
    if system != "Windows" and not os.access(path, os.X_OK):
        raise ValueError(f"Missing execute permission: {path}")
    with path.open("rb") as file:
        header = file.read(64)
        if len(header) == 64:
            if system == "Windows" and header.startswith(b"MZ"):
                file.seek(int.from_bytes(header[60:64], "little"))
                pe = file.read(26)
                if pe.startswith(b"PE\0\0") and pe[24:26] == b"\x0b\x02":  # PE32+
                    return int.from_bytes(pe[4:6], "little")
            if system == "Linux" and header.startswith(b"\x7fELF\x02\x01"):
                return int.from_bytes(header[18:20], "little")
            # PyInstaller targets a single native architecture on each macOS runner.
            if system == "macOS" and header.startswith(b"\xcf\xfa\xed\xfe"):
                return int.from_bytes(header[4:8], "little")
    raise ValueError(f"Invalid {system} executable header: {path}")


def _archive_entries(path: Path):
    from PyInstaller.archive.readers import ArchiveReadError, CArchiveReader

    try:
        return CArchiveReader(str(path)).toc.keys()
    except ArchiveReadError as exc:
        raise ValueError(f"Cannot read onefile archive: {path}") from exc


def _check_window(path: Path, asset: str) -> None:
    entries = {key.replace("\\", "/") for key in _archive_entries(path)}
    required = ["idea_collector/static/ideas.js"]
    if asset == "Windows-arm64":
        required += [
            "idea_collector/windows_webview.qml",
            "PySide6/plugins/webview/qtwebview_webview2.dll",
            "*/qml/QtWebView/qtwebviewquickplugin.dll",
        ]
    elif asset.startswith("Windows-"):
        required += ["PySide6/QtWebEngineWidgets*.pyd", "*/QtWebEngineProcess.exe"]
    else:
        required += ["PySide6/QtWebEngineWidgets*.so", "*/QtWebEngineProcess"]
    for pattern in required:
        if not any(fnmatchcase(entry, pattern) for entry in entries):
            raise ValueError(f"{path} is missing {pattern}")


def verify(source: Path, asset: str) -> None:
    system, arch = asset.split("-")
    expected = MACHINES[system][arch]
    name = "IdeaAutoCollector"
    paths = [source / (name + ".exe" if system == "Windows" else name)]
    if system == "macOS":
        # A windowed onefile build may be emitted as an app bundle. Treat the
        # bundle's native launcher as the single executable for verification.
        bundle = source / f"{name}.app" / "Contents" / "MacOS" / name
        if bundle.exists():
            if (source / name).exists():
                raise ValueError("archive contains duplicate macOS launchers")
            paths = [bundle]
    extras = [
        path for path in source.iterdir()
        if path.name.startswith("IdeaAutoCollectorWindow")
    ] if source.is_dir() else []
    if extras:
        raise ValueError(f"archive contains an obsolete second launcher: {extras[0]}")
    for path in paths:
        machine = _machine(path, system)
        if machine != expected:
            raise ValueError(f"{path}: expected {asset}, found machine {machine:#x}")
        _check_window(path, asset)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--asset", required=True, choices=[
        f"{system}-{arch}" for system, cpus in MACHINES.items() for arch in cpus
    ])
    args = parser.parse_args()
    try:
        verify(args.source, args.asset)
    except (OSError, ValueError, ImportError) as exc:
        parser.exit(1, f"Package verification failed: {exc}\n")
    print(f"Verified {args.asset} launchers and window components")
