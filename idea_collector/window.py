"""Native dashboard window. Import Qt only in the GUI process."""

from __future__ import annotations

import argparse
import os
import platform
import sys
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path

from .paths import DATABASE


def _use_webview2():
    """Use WebView2 only when the Qt WebEngine widget is unavailable.

    The QWidget WebEngine backend is the stable path for Windows x64.  ARM64
    wheels may ship Qt WebView2 without Qt WebEngine, so that architecture
    keeps the QML fallback.  The environment override remains useful for
    diagnostics and for machines that have a broken WebEngine installation.
    """
    if sys.platform != "win32":
        return False
    mode = os.environ.get("IDEA_COLLECTOR_WEBVIEW", "").strip().lower()
    if mode in {"webview2", "webview"}:
        return True
    if mode in {"webengine", "chromium"}:
        return False
    # PyInstaller's import finder does not always expose a hidden-imported
    # Qt module through ``find_spec``.  The x64 release explicitly bundles
    # QtWebEngine, so prefer it when running frozen.  ARM64 builds use the
    # QtWebView2 QML fallback because their wheel does not ship WebEngine.
    if getattr(sys, "frozen", False):
        return platform.machine().lower() in {"arm64", "aarch64"}
    return find_spec("PySide6.QtWebEngineWidgets") is None


def _install_tray_close_behavior(window, on_close=None):
    """Turn the native close button into a hide action while tray mode is alive."""
    from PySide6.QtCore import QEvent, QObject

    class TrayCloseFilter(QObject):
        def eventFilter(self, watched, event):
            if event.type() == QEvent.Type.Close and not getattr(
                watched, "_tray_allow_close", False
            ):
                event.ignore()
                watched.hide()
                if on_close is not None:
                    on_close()
                return True
            return super().eventFilter(watched, event)

    close_filter = TrayCloseFilter(window)
    window._tray_close_filter = close_filter
    window._tray_allow_close = False
    window.installEventFilter(close_filter)
    return close_filter


def _install_system_tray(app, window, splash):
    """Keep the dashboard and its tray icon in one native process."""
    from PySide6.QtGui import QAction, QIcon
    from PySide6.QtWidgets import QMenu, QSystemTrayIcon

    if not QSystemTrayIcon.isSystemTrayAvailable():
        return None

    from .tray import tray_language
    from .paths import STATIC

    labels = tray_language()
    tray = QSystemTrayIcon(QIcon(str(STATIC / "brand.svg")), window)
    tray.setToolTip("Idea Auto Collector")
    menu = QMenu(window)
    open_action = QAction(labels.tray_open, menu)
    quit_action = QAction(labels.tray_quit, menu)
    menu.addAction(open_action)
    menu.addSeparator()
    menu.addAction(quit_action)
    tray.setContextMenu(menu)

    def show_window():
        if window.isMinimized():
            window.showNormal()
        elif not window.isVisible():
            window.show()
        window.raise_()
        window.activateWindow()

    def quit_app():
        window._tray_allow_close = True
        tray.hide()
        splash.close()
        window.close()
        app.quit()

    open_action.triggered.connect(show_window)
    quit_action.triggered.connect(quit_app)

    def activated(reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
            QSystemTrayIcon.ActivationReason.MiddleClick,
        ):
            show_window()

    tray.activated.connect(activated)
    tray.show()
    window._tray_allow_close = False
    window._system_tray = tray
    window._tray_close_filter = _install_tray_close_behavior(
        window, on_close=lambda: _dismiss_splash(splash)
    )
    return tray


def _dismiss_splash(splash):
    """Stop the intro timer without invoking QApplication.quit()."""
    timer = getattr(splash, "_timer", None)
    if timer is not None:
        timer.stop()
    splash.hide()


def _webengine_view(window, splash, url):
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QColor, QDesktopServices
    from PySide6.QtWebEngineCore import (
        QWebEnginePage,
        QWebEngineProfile,
        QWebEngineScript,
    )
    from PySide6.QtWebEngineWidgets import QWebEngineView

    home = QUrl(url)

    def external(target):
        if target.scheme() in ("https", "http") or (
            target.scheme() == "obsidian" and target.host() == "open"
            and not target.path() and target.query().startswith("path=")
        ):
            QDesktopServices.openUrl(target)

    class DashboardPage(QWebEnginePage):
        def javaScriptConsoleMessage(self, level, message, line, source):
            if sys.platform == "win32" and message.startswith("iac-theme:"):
                window.set_theme(message[10:])
                return
            if message.startswith("iac-settled:"):
                splash.complete(message.partition(":")[2])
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

    view = QWebEngineView(window)
    profile = QWebEngineProfile.defaultProfile()
    if profile.isOffTheRecord():
        # Qt's private default forgets onboarding, language and theme on every exit.
        # Keep local storage separate for each dashboard without caching API replies.
        from .paths import DATA

        name = f"dashboard-{home.port()}"
        profile = QWebEngineProfile(name, window)
        profile.setPersistentStoragePath(str(DATA / "WebEngine" / name))
        profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.MemoryHttpCache)
        profile.setPersistentCookiesPolicy(
            QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies
        )
    page = DashboardPage(profile, view)
    page.setBackgroundColor(QColor("#f7fcfb"))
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
                    console.info("iac-settled:" + document.documentElement.lang);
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
    view.setUrl(home)
    return view


def _webview2_view(window, splash, url):
    """Windows ARM64 PySide wheels provide the Qt WebView QML plugin only."""
    from PySide6.QtCore import QUrl
    from PySide6.QtWidgets import QWidget

    QQuickView = import_module("PySide6.QtQuick").QQuickView
    view = QQuickView()
    view.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
    view.setSource(QUrl.fromLocalFile(str(Path(__file__).with_name("windows_webview.qml"))))
    root = view.rootObject()
    if root is None:
        raise RuntimeError("\n".join(error.toString() for error in view.errors()))
    container = QWidget.createWindowContainer(view, window)
    window.stack.addWidget(container)
    root.ready.connect(splash.complete)
    root.captionChanged.connect(lambda: window.set_title(root.property("caption")))
    root.themeNameChanged.connect(lambda: window.set_theme(root.property("themeName")))
    root.setProperty("dashboard", url)
    container.setFocus()
    return view


def _tray_callback(app, window, splash, control):
    focus = control / "focus"
    pending = False

    def check_tray():
        nonlocal pending
        if not control.is_dir():
            pending = False
            splash.close()
            window._tray_allow_close = True
            window.close()
            app.quit()
            return
        if focus.exists():
            focus.unlink(missing_ok=True)
            pending = True
            if splash.isVisible():
                splash.raise_()
                return
        # Both surfaces are visible during the fade. Activate only after handoff.
        if not pending or splash.isVisible():
            return
        pending = False
        if window.isMinimized():
            window.showNormal()
        elif not window.isVisible():
            window.show()
        window.raise_()
        window.activateWindow()

    return check_tray


def show_window(url, control=None):
    from PySide6.QtCore import QCoreApplication, QTimer, Qt
    from PySide6.QtGui import QCursor, QIcon
    from PySide6.QtWidgets import QApplication, QMainWindow

    from .paths import DATA, STATIC
    from .startup import StartupSplash

    webview2 = _use_webview2()
    if webview2:
        os.environ["QT_WEBVIEW_PLUGIN"] = "webview2"
        os.environ.setdefault("WEBVIEW2_USER_DATA_FOLDER", str(DATA / "WebView2"))
    elif sys.platform == "win32":
        # Qt WebEngine can create its Chromium page and title while its GPU
        # surface stays white on some Windows drivers and virtual displays.
        # Force software compositing before QApplication initializes Qt.
        os.environ.setdefault(
            "QTWEBENGINE_CHROMIUM_FLAGS",
            "--disable-gpu --disable-gpu-compositing --disable-gpu-rasterization --disable-features=VizDisplayCompositor --no-sandbox",
        )
        os.environ.setdefault("QT_OPENGL", "software")
        QCoreApplication.setAttribute(
            Qt.ApplicationAttribute.AA_UseSoftwareOpenGL, True
        )
    app = QApplication(["IdeaAutoCollectorWindow"])
    app.setApplicationName("Idea Auto Collector")
    app.setWindowIcon(QIcon(str(STATIC / "brand.svg")))
    if sys.platform == "win32":
        from .chrome import DesktopWindow

        window = DesktopWindow()
        # QWebEngineView is a native child surface on Windows.  Window-level
        # opacity animation can leave that surface white after the splash
        # fades, so keep the dashboard opaque while the splash animates.
        window._disable_opacity_fade = not webview2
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
    splash.show()
    # Paint the native launch surface before importing the embedded browser.
    app.processEvents()
    # Keep the view alive for the lifetime of the GUI event loop.
    window.dashboard_view = (_webview2_view if webview2 else _webengine_view)(window, splash, url)
    # The legacy tray launcher owns its own pystray icon. New single-binary
    # builds leave control unset and use the Qt tray icon in this process.
    tray = None if control is not None else _install_system_tray(app, window, splash)
    if tray is not None:
        # Closing the dashboard hides it. The tray menu remains available to
        # restore the same native window or quit the application explicitly.
        app.setQuitOnLastWindowClosed(False)
    elif control is not None:
        # Legacy tray launchers still request hide-on-close even when Qt has no
        # system tray host available. Their parent process remains the fallback.
        app.setQuitOnLastWindowClosed(False)
        _install_tray_close_behavior(window, on_close=lambda: _dismiss_splash(splash))
    splash.start()
    if control is not None:
        # Keep compatibility with the old tray launcher while all new builds
        # use the single-process system tray above.
        timer = QTimer(window)
        timer.timeout.connect(_tray_callback(app, window, splash, control))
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
