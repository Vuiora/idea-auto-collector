"""Windows desktop chrome. Only imported by the GUI process."""

import ctypes
import sys
from ctypes import wintypes

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRegion,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QHBoxLayout,
    QMainWindow,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .paths import STATIC

DWMWA_NCRENDERING_POLICY = 2
DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWA_BORDER_COLOR = 34
DWMWCP_ROUND = 2
DWMNCRP_ENABLED = 2

# Left highlight, background, divider, foreground, secondary, hover
THEMES = {
    "dark": ("#103138", "#0b181e", "#293f49", "#e8f6f5", "#aec8ca", "#1c343e"),
    "dimmed": ("#25454b", "#1e3037", "#42585f", "#e4f0ef", "#b9cfd0", "#334a51"),
    "light": ("#dcf8f0", "#f7fcfb", "#cfe0df", "#10343d", "#45656c", "#eaf5f3"),
}


class CaptionButton(QToolButton):
    def __init__(self, bar, action, callback):
        super().__init__(bar)
        self.action = action
        self.setFixedSize(46, 40)
        self.setFocusPolicy(Qt.TabFocus)
        self.setAccessibleName(action)
        self.setToolTip(action)
        self.clicked.connect(callback)

    def paintEvent(self, event):
        colors = self.parentWidget().colors
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        ink = colors[3] if self.window().isActiveWindow() else colors[4]
        if self.underMouse() or self.hasFocus() or self.isDown():
            close = self.action == "Close"
            bg = QColor("#d93242" if close else colors[5])
            p.setPen(Qt.NoPen)
            p.setBrush(bg.darker(110) if self.isDown() else bg)
            p.drawRoundedRect(self.rect().adjusted(3, 5, -3, -5), 6, 6)
            if close:
                ink = "#ffffff"
        p.setPen(QPen(QColor(ink), 1.15))
        p.translate(23, 20)
        if self.action == "Close":
            p.drawLine(-5, -5, 5, 5)
            p.drawLine(-5, 5, 5, -5)
        elif self.action == "Minimize":
            p.drawLine(-5, 0, 5, 0)
        elif self.window().isMaximized():
            p.drawRoundedRect(QRectF(-5, -3, 8, 8), 1, 1)
            p.drawPolyline(
                [
                    QPoint(-3, -4),
                    QPoint(-3, -5),
                    QPoint(5, -5),
                    QPoint(5, 3),
                    QPoint(4, 3),
                ]
            )
        else:
            p.drawRoundedRect(QRectF(-5, -5, 10, 10), 1.3, 1.3)


class TitleBar(QWidget):
    def __init__(self, window):
        super().__init__(window)
        self.colors = THEMES["dark"]
        self.section = ""
        self.mark = QSvgRenderer(str(STATIC / "brand.svg"))
        self.setFixedHeight(40)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 4, 0)
        layout.setSpacing(0)
        layout.addStretch()
        layout.addWidget(CaptionButton(self, "Minimize", window.showMinimized))
        self.zoom = CaptionButton(self, "Maximize", self.toggle)
        layout.addWidget(self.zoom)
        layout.addWidget(CaptionButton(self, "Close", window.close))

    def toggle(self):
        w = self.window()
        w.showNormal() if w.isMaximized() else w.showMaximized()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.toggle()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.window().windowHandle().startSystemMove()

    def paintEvent(self, event):
        start, base, line, fg, muted, _ = self.colors
        p = QPainter(self)
        gradient = QLinearGradient(0, 0, 460, 0)
        gradient.setColorAt(0, QColor(start))
        gradient.setColorAt(1, QColor(base))
        p.fillRect(self.rect(), gradient)
        p.fillRect(0, 39, self.width(), 1, QColor(line))
        if not self.window().isActiveWindow():
            p.setOpacity(0.74)
        self.mark.render(p, QRectF(15, 9, 22, 22))
        font = QFont("Segoe UI")
        font.setPixelSize(13)
        font.setWeight(QFont.DemiBold)
        p.setFont(font)
        p.setPen(QColor(fg))
        brand = "Idea Auto Collector"
        p.drawText(46, 0, 200, 39, Qt.AlignVCenter, brand)
        x = 46 + p.fontMetrics().horizontalAdvance(brand) + 15
        room = self.width() - x - 168
        if self.section and room > 48:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QPen(QColor(muted), 1.2))
            p.drawPolyline([QPoint(x, 16), QPoint(x + 4, 20), QPoint(x, 24)])
            font.setWeight(QFont.Normal)
            p.setFont(font)
            text = p.fontMetrics().elidedText(self.section, Qt.ElideRight, room)
            p.drawText(x + 18, 0, room, 39, Qt.AlignVCenter, text)


class DesktopWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self._rounded_by_dwm = None
        self._restore_geometry = None
        self.setWindowFlag(Qt.FramelessWindowHint)
        self.setWindowFlag(Qt.WindowMaximizeButtonHint)
        self.setMinimumSize(380, 300)
        self.bar = TitleBar(self)
        content = QWidget(self)
        self.stack = QVBoxLayout(content)
        self.stack.setContentsMargins(0, 0, 0, 0)
        self.stack.setSpacing(0)
        self.stack.addWidget(self.bar)
        self.setCentralWidget(content)
        pixmap = QPixmap(64, 64)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        self.bar.mark.render(painter)
        painter.end()
        self.setWindowIcon(QIcon(pixmap))

    def _set_dwm_attribute(self, attribute, value):
        """Use the API result to detect support for each frame attribute."""
        if sys.platform != "win32":
            return False
        try:
            set_attribute = ctypes.windll.dwmapi.DwmSetWindowAttribute
        except (AttributeError, OSError):
            return False
        data = ctypes.c_uint32(value)
        hwnd = ctypes.c_void_p(int(self.winId()))
        return (
            set_attribute(hwnd, attribute, ctypes.byref(data), ctypes.sizeof(data)) == 0
        )

    def _set_dwm_border(self):
        rgb = QColor(self.bar.colors[2])
        colorref = (rgb.blue() << 16) | (rgb.green() << 8) | rgb.red()
        self._set_dwm_attribute(DWMWA_BORDER_COLOR, colorref)

    def _update_legacy_round_mask(self):
        if self._rounded_by_dwm is not False:
            return
        if self.isMaximized() or self.isFullScreen():
            self.clearMask()
            return
        # Qt scales the region from logical pixels when moving between screens.
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), 10, 10)
        self.setMask(QRegion(path.toFillPolygon().toPolygon()))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_legacy_round_mask()

    def showEvent(self, event):
        super().showEvent(event)
        # A custom window region prevents DWM from rounding the frame.
        if self._rounded_by_dwm is False:
            self.clearMask()
        self._rounded_by_dwm = self._set_dwm_attribute(
            DWMWA_WINDOW_CORNER_PREFERENCE, DWMWCP_ROUND
        )
        if self._rounded_by_dwm:
            self._set_dwm_attribute(DWMWA_NCRENDERING_POLICY, DWMNCRP_ENABLED)
            self._set_dwm_border()
        else:
            self._update_legacy_round_mask()

    def set_title(self, title):
        self.bar.section = (
            title.removesuffix(" · Idea Auto Collector") if " · " in title else ""
        )
        self.setWindowTitle(title if self.bar.section else "Idea Auto Collector")
        self.bar.update()

    def set_theme(self, name):
        self.bar.colors = THEMES.get(name, THEMES["dark"])
        if self._rounded_by_dwm:
            self._set_dwm_border()
        self.bar.update()

    def changeEvent(self, event):
        super().changeEvent(event)
        if hasattr(self, "bar") and event.type() == event.Type.WindowStateChange:
            label = "Restore" if self.isMaximized() else "Maximize"
            self.bar.zoom.setToolTip(label)
            self.bar.zoom.setAccessibleName(label)
            self.bar.zoom.update()
            self._update_legacy_round_mask()

    def _check_restore_position(self, previous):
        # A frameless window can receive the left/top taskbar offset twice.
        # Leave intentional moves (including drag-to-restore) alone.
        # The QWidget may still have its maximized metrics until the next paint.
        handle = self.windowHandle()
        if handle is None or not self.isVisible():
            return
        screen = handle.screen()
        offset = screen.availableGeometry().topLeft() - screen.geometry().topLeft()
        if not offset.isNull() and handle.geometry() == previous.translated(offset):
            handle.setPosition(previous.topLeft())

    def nativeEvent(self, event_type, message):
        msg = wintypes.MSG.from_address(int(message))
        if msg.message == 0x05:  # WM_SIZE precedes Qt's geometry update.
            if msg.wParam == 2 and self._restore_geometry is None:  # SIZE_MAXIMIZED
                self._restore_geometry = self.geometry()
            elif (
                msg.wParam == 0 and self._restore_geometry is not None
            ):  # SIZE_RESTORED
                previous, self._restore_geometry = self._restore_geometry, None
                QTimer.singleShot(
                    0, self, lambda: self._check_restore_position(previous)
                )
        if msg.message == 0x84 and not (
            self.isMaximized() or self.isFullScreen()
        ):  # WM_NCHITTEST
            rect = wintypes.RECT()
            ctypes.windll.user32.GetWindowRect(
                ctypes.c_void_p(msg.hWnd), ctypes.byref(rect)
            )
            x = ctypes.c_short(msg.lParam).value
            y = ctypes.c_short(msg.lParam >> 16).value
            edge = round(5 * self.devicePixelRatioF())
            col = 0 if x < rect.left + edge else 2 if x >= rect.right - edge else 1
            row = 0 if y < rect.top + edge else 2 if y >= rect.bottom - edge else 1
            # HTTOPLEFT through HTBOTTOMRIGHT, leaving the client area to Qt.
            hit = ((13, 12, 14), (10, 0, 11), (16, 15, 17))[row][col]
            if hit:
                return True, hit
        return super().nativeEvent(event_type, message)
