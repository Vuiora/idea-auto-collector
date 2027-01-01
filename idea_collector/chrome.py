"""Windows desktop chrome. Only imported by the GUI process."""

import ctypes
from ctypes import wintypes

from PySide6.QtCore import QPoint, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QHBoxLayout,
    QMainWindow,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .paths import STATIC

# Left highlight, background, divider, foreground, secondary, hover
THEMES = {
    "dark": ("#192231", "#101620", "#26303e", "#eef3fa", "#acbbcf", "#293443"),
    "dimmed": ("#343d48", "#272d33", "#444c56", "#e4eaf1", "#b3becd", "#404954"),
    "light": ("#fff6ee", "#f7f9fc", "#dae1e9", "#202933", "#55677c", "#e3e8ef"),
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
        # Windows 11 rounded corners. Older versions ignore this attribute.
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            ctypes.c_void_p(int(self.winId())), 33, ctypes.byref(ctypes.c_int(2)), 4
        )

    def set_title(self, title):
        self.bar.section = (
            title.removesuffix(" · Idea Auto Collector") if " · " in title else ""
        )
        self.setWindowTitle(title if self.bar.section else "Idea Auto Collector")
        self.bar.update()

    def set_theme(self, name):
        self.bar.colors = THEMES.get(name, THEMES["dark"])
        self.bar.update()

    def changeEvent(self, event):
        super().changeEvent(event)
        if hasattr(self, "bar") and event.type() == event.Type.WindowStateChange:
            label = "Restore" if self.isMaximized() else "Maximize"
            self.bar.zoom.setToolTip(label)
            self.bar.zoom.setAccessibleName(label)
            self.bar.zoom.update()

    def nativeEvent(self, event_type, message):
        msg = wintypes.MSG.from_address(int(message))
        if msg.message == 0x84 and not self.isMaximized():  # WM_NCHITTEST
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
