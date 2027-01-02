"""Build the single native desktop application with PyInstaller.

PyInstaller embeds native Python extensions for the host operating system.
Run this script separately on Windows, macOS and Linux when producing release
artifacts for all three platforms.
"""

from __future__ import annotations

import argparse
import os
import platform
import sys
import sysconfig
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def platform_name():
    return {
        "Windows": "Windows",
        "Darwin": "macOS",
        "Linux": "Linux",
    }.get(platform.system(), platform.system())


def _remove_macos_duplicate_launcher(output: Path, name: str) -> None:
    """Keep the app bundle as the only macOS launcher in the archive."""
    if platform.system() != "Darwin":
        return
    bundle = output / f"{name}.app"
    root_launcher = output / name
    if bundle.is_dir() and root_launcher.is_file():
        root_launcher.unlink()


def build(*, onefile=False, clean=False, console=False, dist_root=None):
    try:
        from PyInstaller.__main__ import run
    except ImportError as exc:
        raise RuntimeError(
            "未安装 PyInstaller，请运行 python -m pip install -e '.[packaging]'"
        ) from exc

    name = "IdeaAutoCollector"
    output = Path(dist_root) if dist_root else ROOT / "dist" / f"{name}-{platform_name()}"
    work = ROOT / "build" / f"pyinstaller-{platform_name()}"
    spec = ROOT / "build" / "pyinstaller-spec"
    output.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    spec.mkdir(parents=True, exist_ok=True)
    args = [
        "--noconfirm",
        "--name",
        name,
        "--paths",
        str(ROOT),
        "--distpath",
        str(output),
        "--workpath",
        str(work),
        "--specpath",
        str(spec),
        "--icon",
        str(ROOT / "idea_collector" / "static" / "brand.png"),
        "--add-data",
        f"{ROOT / 'idea_collector' / 'static'}{os.pathsep}idea_collector/static",
        "--add-data",
        f"{ROOT / 'idea_collector' / 'examples.json'}{os.pathsep}idea_collector",
        "--hidden-import",
        {
            "Windows": "pystray._win32",
            "Darwin": "pystray._darwin",
            "Linux": "pystray._xorg",
        }.get(platform.system(), "pystray"),
        "--windowed" if not console else "--console",
        "--onefile" if onefile else "--onedir",
        # The window entry owns both the dashboard and the system tray. Keeping
        # one entry point means every release archive has one executable and
        # closing the window can hide it without starting a second process.
        str(ROOT / "window_entry.py"),
    ]
    if clean:
        args.insert(1, "--clean")
    if platform.system() == "Windows" and (
        sysconfig.get_platform() == "win-arm64" or sys.version_info >= (3, 14)
    ):
        import PySide6

        qt = Path(PySide6.__file__).parent
        # QtQml's hook collects the QML import, but not the native WebView2
        # plugin or the QtWebView QML module. Include both for local Python
        # 3.14 builds, which use WebView2 to avoid Qt WebEngine startup crashes.
        args[1:1] = [
            "--hidden-import", "PySide6.QtQuick",
            "--hidden-import", "PySide6.QtQml",
            "--hidden-import", "PySide6.QtWebView",
            "--add-data",
            f"{ROOT / 'idea_collector' / 'windows_webview.qml'}{os.pathsep}idea_collector",
            "--add-data",
            f"{qt / 'qml' / 'QtWebView'}{os.pathsep}PySide6/qml/QtWebView",
            "--add-binary",
            f"{qt / 'plugins' / 'webview' / 'qtwebview_webview2.dll'}{os.pathsep}PySide6/plugins/webview",
        ]
    run(args)
    _remove_macos_duplicate_launcher(output, name)
    return output


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build Idea Auto Collector desktop packages")
    parser.add_argument(
        "--onefile",
        action="store_true",
        help="生成单文件版本，默认生成更易诊断的目录版本",
    )
    parser.add_argument("--clean", action="store_true", help="清理 PyInstaller 缓存")
    parser.add_argument(
        "--console",
        action="store_true",
        help="保留控制台窗口，适合排查托盘启动问题",
    )
    parser.add_argument("--dist-root", type=Path, help="自定义输出目录")
    args = parser.parse_args(argv)
    try:
        output = build(
            onefile=args.onefile,
            clean=args.clean,
            console=args.console,
            dist_root=args.dist_root,
        )
    except (OSError, RuntimeError) as exc:
        print(f"Build failed: {exc}", file=sys.stderr)
        return 1
    print(f"Built {platform_name()} package: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
