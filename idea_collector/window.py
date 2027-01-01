"""Native dashboard window. Import Qt only in the GUI process."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .paths import DATABASE


def show_window(url, control=None):
    from PySide6.QtCore import QTimer, QUrl
    from PySide6.QtGui import QColor, QCursor, QDesktopServices, QIcon
    from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineScript
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWidgets import QApplication, QMainWindow

    from .paths import STATIC
    from .startup import StartupSplash

    app = QApplication(["IdeaAutoCollectorWindow"])
    app.setApplicationName("Idea Auto Collector")
    app.setWindowIcon(QIcon(str(STATIC / "brand.svg")))
    home = QUrl(url)

    def external(target):
        if target.scheme() in ("https", "http"):
            QDesktopServices.openUrl(target)

    class DashboardPage(QWebEnginePage):
        def javaScriptConsoleMessage(self, level, message, line, source):
            if sys.platform == "win32" and message.startswith("iac-theme:"):
                window.set_theme(message[10:])
                return
            if message == "iac-settled":
                splash.complete()
                return
            super().javaScriptConsoleMessage(level, message, line, source)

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

    if sys.platform == "win32":
        from .chrome import DesktopWindow

        window = DesktopWindow()
    else:
        window = QMainWindow()
    window.setWindowTitle("Idea Auto Collector · 灵感收集器")
    screen = app.screenAt(QCursor.pos()) or app.primaryScreen()
    area = screen.availableGeometry()
    window.resize(min(1400, area.width()), min(900, area.height() - 40))
    frame = window.frameGeometry()
    frame.moveCenter(area.center())
    window.move(frame.topLeft())
    splash = StartupSplash(window)
    # Paint the initial composition before WebEngine's synchronous setup.
    # Start its motion clock once the event loop can actually draw each frame.
    splash.show()
    view = QWebEngineView(window)
    page = DashboardPage(view)
    page.setBackgroundColor(QColor("#101620"))
    page.newWindowRequested.connect(page.new_tab)
    view.setPage(page)
    if sys.platform == "win32":
        window.stack.addWidget(view)
        view.setFocus()
        page.titleChanged.connect(window.set_title)
        script = QWebEngineScript()
        script.setInjectionPoint(QWebEngineScript.DocumentReady)
        script.setWorldId(QWebEngineScript.ApplicationWorld)
        script.setSourceCode("""
            const root = document.documentElement;
            root.classList.add("desktop-window");
            const sync = () => console.info("iac-theme:" + root.dataset.theme);
            new MutationObserver(sync).observe(root, {
                attributes: true, attributeFilter: ["data-theme"]
            });
            sync();
        """)
        page.scripts().insert(script)
    else:
        window.setCentralWidget(view)
    # HTML loadFinished can precede the local state response. Wait for either
    # the rendered workspace or the dashboard's own error message, once.
    script = QWebEngineScript()
    script.setInjectionPoint(QWebEngineScript.DocumentReady)
    script.setWorldId(QWebEngineScript.ApplicationWorld)
    script.setSourceCode("""
        (() => {
            const targets = [...document.querySelectorAll("#workspace, #problem")];
            const settled = () => {
                if (targets.some(node => !node.hidden)) {
                    observer.disconnect();
                    console.info("iac-settled");
                }
            };
            const observer = new MutationObserver(settled);
            for (const node of targets)
                observer.observe(node, {attributes: true, attributeFilter: ["hidden"]});
            settled();
        })();
    """)
    page.scripts().insert(script)

    def load_finished(success):
        if not success:
            splash.complete()

    page.loadFinished.connect(load_finished)
    splash.start()
    view.setUrl(home)
    if control is not None:

        def check_tray():
            if not control.is_dir():
                window.close()
                app.quit()
            elif (control / "focus").exists():
                (control / "focus").unlink(missing_ok=True)
                if not window.isVisible():
                    splash.raise_()
                    return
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
