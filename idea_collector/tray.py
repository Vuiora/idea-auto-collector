"""Cross-platform system-tray launcher for the local dashboard.

The dashboard itself is an HTTP application. Tray mode keeps that service
running in the background and opens the local dashboard in the default browser
when the tray icon's default action is activated, including a double click on
Windows.
"""

from __future__ import annotations

import argparse
import sys
import threading
import webbrowser
from pathlib import Path

from .app import make_server
from .deployment import AlreadyRunning, verify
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


def _open(url):
    webbrowser.open_new(url)


def run(*, port=8766, db=None, open_on_start=False):
    """Run the dashboard and tray icon until the user selects Quit."""
    try:
        import pystray
    except ImportError as exc:
        raise RuntimeError(
            "托盘模式需要安装桌面依赖，请运行 python -m pip install -e '.[desktop]'"
        ) from exc

    store = Radar(Path(db) if db else DATABASE)
    server = None
    server_thread = None
    try:
        try:
            server = make_server(store, port, fallback=True)
            url = f"http://127.0.0.1:{server.server_port}/"
            server_thread = threading.Thread(
                target=server.serve_forever,
                kwargs={"poll_interval": 0.2},
                name="idea-auto-collector-server",
                daemon=True,
            )
            server_thread.start()
        except AlreadyRunning as exc:
            url = verify(exc.info)["url"]

        if open_on_start:
            _open(url)

        def open_item(_icon, _item):
            _open(url)

        def quit_item(icon, _item):
            icon.stop()
            if server is not None:
                server.shutdown()

        menu = pystray.Menu(
            pystray.MenuItem("打开灵感收集器", open_item, default=True),
            pystray.MenuItem("退出", quit_item),
        )
        icon = pystray.Icon(
            "idea-auto-collector",
            _icon_image(),
            "灵感收集器",
            menu=menu,
        )
        icon.run()
    finally:
        if server is not None:
            server.server_close()
            if server_thread is not None:
                server_thread.join(timeout=5)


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
