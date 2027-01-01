"""Keep the dashboard running independently of the native window."""

from __future__ import annotations

import argparse
import locale
import os
import subprocess
import sys
import tempfile
import threading
import webbrowser
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

from .app import make_server
from .deployment import AlreadyRunning, verify
from .locales import LANGUAGES, require_language
from .store import DATABASE, Radar


def _icon_image():
    """Create the tray image without requiring an external image asset."""
    from PIL import Image, ImageDraw

    image = Image.new("RGBA", (64, 64), (17, 27, 40, 255))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((2, 2, 61, 61), radius=14, fill=(24, 38, 56, 255))
    draw.line((13, 17, 32, 32, 51, 17), fill=(255, 154, 85, 255), width=3)
    draw.line((13, 47, 32, 32, 51, 47), fill=(255, 154, 85, 255), width=3)
    for x, y in ((10, 14), (47, 14), (10, 44), (47, 44)):
        draw.rounded_rectangle(
            (x, y, x + 9, y + 9),
            radius=2,
            fill=(17, 26, 39, 255),
            outline=(200, 216, 232, 255),
            width=2,
        )
    draw.ellipse(
        (24, 24, 40, 40),
        fill=(24, 38, 56, 255),
        outline=(255, 154, 85, 255),
        width=2,
    )
    draw.ellipse((29, 29, 35, 35), fill=(255, 154, 85, 255))
    return image


@contextmanager
def dashboard(db, port):
    store = Radar(Path(db) if db else DATABASE)
    try:
        server = make_server(store, port, fallback=True)
    except AlreadyRunning as exc:
        yield verify(exc.info)["url"]
        return
    with server:
        thread = threading.Thread(target=server.serve_forever, args=(0.2,), daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/"
        finally:
            server.shutdown()
            thread.join(timeout=5)


def window_command():
    if not getattr(sys, "frozen", False):
        return [sys.executable, "-m", "idea_collector.window"]
    folder = Path(sys.executable).parent
    name = "IdeaAutoCollectorWindow"
    if sys.platform == "darwin" and folder.name == "MacOS":
        return [str(folder.parents[2] / (name + ".app") / "Contents" / "MacOS" / name)]
    if folder.name == "IdeaAutoCollector" and (folder / "_internal").is_dir():
        folder = folder.parent / name
    return [str(folder / (name + Path(sys.executable).suffix))]


def tray_language():
    """Choose tray copy from the OS locale while retaining English fallback."""
    raw = " ".join(
        value for value in (
            os.environ.get("LANG"),
            os.environ.get("LC_ALL"),
            os.environ.get("LANGUAGE"),
            str(locale.getlocale()[0] or ""),
        ) if value
    ).lower()
    for marker, code in (
        (("zh", "chinese"), "zh"), (("ja", "japanese"), "ja"),
        (("ko", "korean"), "ko"), (("de", "german"), "de"),
        (("fr", "french"), "fr"), (("es", "spanish"), "es"),
        (("pt", "portuguese"), "pt"), (("ru", "russian"), "ru"),
    ):
        if any(item in raw for item in marker):
            return require_language(code)
    return LANGUAGES["en"]


def run(*, port=8766, db=None, open_on_start=False):
    """Run the dashboard and tray icon until the user selects Quit."""
    try:
        import pystray
    except ImportError as exc:
        raise RuntimeError(
            "托盘模式需要安装桌面依赖，请运行 python -m pip install -e '.[desktop]'"
        ) from exc

    child = None
    labels = tray_language()
    with dashboard(db, port) as url:
        with tempfile.TemporaryDirectory(prefix="idea-window-") as folder:

            def open_item(_icon=None, _item=None):
                nonlocal child
                # Source checkouts keep the lightweight browser behavior used
                # by the development launcher. Packaged builds use the native
                # window executable so the tray double-click opens the desktop
                # dashboard in its own window.
                if not getattr(sys, "frozen", False):
                    webbrowser.open_new(url)
                    return
                if child is not None and child.poll() is None:
                    (Path(folder) / "focus").touch()
                    return
                args = [
                    *window_command(),
                    "--port",
                    str(urlsplit(url).port),
                    "--tray-control",
                    folder,
                ]
                child = subprocess.Popen(
                    args, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                )

            menu = pystray.Menu(
                pystray.MenuItem(labels.tray_open, open_item, default=True),
                pystray.MenuItem(labels.tray_quit, lambda icon, _item=None: icon.stop()),
                pystray.MenuItem(
                    "Open in browser" if labels is LANGUAGES["en"] else "在浏览器中打开",
                    lambda _icon=None, _item=None: webbrowser.open_new(url),
                ),
            )
            icon = pystray.Icon(
                "idea-auto-collector", _icon_image(), "Idea Auto Collector", menu=menu
            )
            if open_on_start:
                open_item()
            icon.run()
        if child is not None:
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.terminate()
                child.wait(timeout=5)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Idea Auto Collector · 托盘启动器")
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--db", type=Path, default=DATABASE)
    parser.add_argument(
        "--open",
        action="store_true",
        help="启动托盘后立即打开看板，默认等待双击托盘图标",
    )
    args = parser.parse_args(argv)
    try:
        if not 0 <= args.port <= 65535:
            raise ValueError("端口应在 0 到 65535 之间")
        run(port=args.port, db=args.db, open_on_start=args.open)
    except KeyboardInterrupt:
        return 0
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"Idea Auto Collector tray: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
