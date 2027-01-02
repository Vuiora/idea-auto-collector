"""Build the tray and native window applications with PyInstaller on the current platform.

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
        str(ROOT / "tray_entry.py"),
    ]
    if clean:
        args.insert(1, "--clean")
    window_args = args.copy()
    window_args[args.index(name)] = name + "Window"
    window_args[-1] = str(ROOT / "window_entry.py")
    if sysconfig.get_platform() == "win-arm64":
        import PySide6

        qt = Path(PySide6.__file__).parent
        # QtQml's hook collects the QML import, but not the native WebView2 plugin.
        window_args[1:1] = [
            "--hidden-import", "PySide6.QtQuick",
            "--hidden-import", "PySide6.QtQml",
            "--add-data",
            f"{ROOT / 'idea_collector' / 'windows_webview.qml'};idea_collector",
            "--add-binary",
            f"{qt / 'plugins' / 'webview' / 'qtwebview_webview2.dll'};PySide6/plugins/webview",
        ]
    run(window_args)
    run(args)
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
