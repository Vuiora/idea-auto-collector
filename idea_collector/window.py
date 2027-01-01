"""Native dashboard window. Import Qt only in the GUI process."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .paths import DATABASE


def show_window(url, control=None):
    from PySide6.QtCore import QTimer, QUrl
    from PySide6.QtGui import QDesktopServices, QIcon
    from PySide6.QtWebEngineCore import QWebEnginePage
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWidgets import QApplication, QMainWindow

    from .paths import STATIC

    app = QApplication(["IdeaAutoCollectorWindow"])
    app.setApplicationName("Idea Auto Collector")
    app.setWindowIcon(QIcon(str(STATIC / "radar.svg")))
    home = QUrl(url)

    def external(target):
        if target.scheme() in ("https", "http"):
            QDesktopServices.openUrl(target)

    class DashboardPage(QWebEnginePage):
        def acceptNavigationRequest(self, target, kind, main_frame):
            if (target.scheme(), target.host(), target.port()) == (
                home.scheme(),
                home.host(),
                home.port(),
            ):
                return True
            if main_frame and kind == self.NavigationType.NavigationTypeLinkClicked:
                external(target)
            return False

        def new_tab(self, request):
            target = request.requestedUrl()
            if target.toString().startswith(url):
                self.setUrl(target)
            elif request.isUserInitiated():
                external(target)

    window = QMainWindow()
    window.setWindowTitle("Idea Auto Collector · 灵感收集器")
    area = app.primaryScreen().availableGeometry()
    window.resize(min(1400, area.width()), min(900, area.height() - 40))
    view = QWebEngineView(window)
    page = DashboardPage(view)
    page.newWindowRequested.connect(page.new_tab)
    view.setPage(page)
    window.setCentralWidget(view)
    view.setUrl(home)
    window.show()
    if control is not None:

        def check_tray():
            if not control.is_dir():
                window.close()
            elif (control / "focus").exists():
                (control / "focus").unlink(missing_ok=True)
                if window.isMinimized():
                    window.showNormal()
                window.raise_()
                window.activateWindow()

        timer = QTimer(window)
        timer.timeout.connect(check_tray)
        timer.start(250)
    return app.exec()


def window_main(argv=None):
    parser = argparse.ArgumentParser(description="Idea Auto Collector · 灵感收集器")
    parser.add_argument("--db", type=Path, default=DATABASE)
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--tray-control", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535:
        parser.error("端口应在 0 到 65535 之间")
    if args.tray_control is not None:
        return show_window(f"http://127.0.0.1:{args.port}/", args.tray_control)
    from .tray import dashboard

    with dashboard(args.db, args.port) as url:
        return show_window(url)


if __name__ == "__main__":
    sys.exit(window_main())
