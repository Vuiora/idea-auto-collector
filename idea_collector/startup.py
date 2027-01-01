"""One-shot desktop launch animation. Only loaded by the window process."""

from __future__ import annotations

import math

from PySide6.QtCore import QElapsedTimer, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QStyle, QWidget

from .paths import STATIC

# Delays and offsets in the logo's 40 x 40 coordinate system.
PIECES = (
    ("core", 0, 0, 8),
    ("left", 60, -12, 4),
    ("right", 90, 12, 4),
    ("crown", 125, 0, -9),
)
# Slanted orbits echo the dashboard's project radar.
ORBITS = (
    (119, 37, -19, 2.9, 0.83, "#ff9956"),
    (99, 47, 23, 5.0, -0.68, "#7abbff"),
    (83, 56, -42, 1.7, 0.58, "#63d9c2"),
)


def _ease(fraction):
    return 1 - (1 - min(1, max(0, fraction))) ** 3


def _reduced_motion():
    hints = QApplication.styleHints()
    if hasattr(hints, "accessibility") and hasattr(Qt, "MotionPreference"):
        return (
            hints.accessibility().motionPreference()
            == Qt.MotionPreference.ReducedMotion
        )
    return not QApplication.style().styleHint(QStyle.SH_Widget_Animate)


class StartupSplash(QWidget):
    """Show the mark while state loads, then crossfade once into the dashboard."""

    INTRO_MS = 670
    FADE_MS = 210
    TIMEOUT_MS = 2500

    def __init__(self, window):
        super().__init__(window, Qt.SplashScreen | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("Idea Auto Collector")
        self.setFixedSize(512, 308)
        self.move(window.screen().availableGeometry().center() - self.rect().center())
        self._window = window
        self._mark = QSvgRenderer(str(STATIC / "brand.svg"), self)
        self._reduced = _reduced_motion()
        self._ready = False
        self._fade_start = None
        self._clock = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.PreciseTimer)
        self._timer.timeout.connect(self._tick)

    def start(self):
        self._clock.start()
        self._timer.start(self.TIMEOUT_MS if self._reduced else 16)

    def complete(self):
        if not self._ready:
            self._ready = True
            if self._timer.isActive():
                self._tick()

    def _tick(self):
        now = self._clock.elapsed()
        if self._fade_start is None:
            if now < self.TIMEOUT_MS and not (
                self._ready and (self._reduced or now >= self.INTRO_MS)
            ):
                self.update()
                return
            self._fade_start = now
            # Wayland compositors may ignore window opacity entirely.
            if self._reduced or QApplication.platformName().startswith("wayland"):
                self._timer.stop()
                self._window.show()
                self.hide()
                return
            self._window.setWindowOpacity(0)
            self._window.show()
        t = (now - self._fade_start) / self.FADE_MS
        self._window.setWindowOpacity(_ease(t))
        self.setWindowOpacity(1 - min(1, t * t))
        if t >= 1:
            self._timer.stop()
            self.hide()
        else:
            self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        elapsed = self._clock.elapsed() if self._clock.isValid() else 0
        self.draw_frame(p, self.INTRO_MS if self._reduced else elapsed)

    def draw_frame(self, p, ms):
        frame = QRectF(1, 1, 510, 306)
        clip = QPainterPath()
        clip.addRoundedRect(frame, 18, 18)
        bg = QLinearGradient(frame.topLeft(), frame.bottomRight())
        bg.setColorAt(0, QColor("#172435"))
        bg.setColorAt(0.55, QColor("#101722"))
        bg.setColorAt(1, QColor("#0c121c"))
        p.fillPath(clip, bg)
        p.setPen(QPen(QColor("#344257"), 1))
        p.drawPath(clip)
        p.setClipPath(clip)
        p.translate(256, 114)
        p.setPen(Qt.NoPen)
        for x in range(-15, 16):
            for y in range(-6, 7):
                alpha = int(33 * (1 - (x / 16) ** 2 - (y / 7) ** 2))
                if alpha > 0:
                    p.setBrush(QColor(140, 173, 213, alpha))
                    p.drawEllipse(QPointF(x * 16, y * 16), 0.75, 0.75)
        glow = QRadialGradient(0, 0, 99)
        glow.setColorAt(0, QColor(255, 135, 58, 50))
        glow.setColorAt(1, Qt.transparent)
        p.setBrush(glow)
        p.drawEllipse(QPointF(), 99, 99)
        for rx, ry, tilt, start, speed, color in ORBITS:
            p.save()
            p.rotate(tilt)
            p.setOpacity(0.36 + 0.64 * _ease(ms / 480))
            p.setBrush(Qt.NoBrush)
            ink = QColor(color)
            ink.setAlpha(47)
            p.setPen(QPen(ink, 0.85))
            p.drawEllipse(QPointF(), rx, ry)
            angle = start + speed * (ms / 1000 + 1.22 * _ease(ms / 780))
            pos = QPointF(rx * math.cos(angle), ry * math.sin(angle))
            for i in range(1, 19):
                a = angle - i * speed * 0.038
                prev = QPointF(rx * math.cos(a), ry * math.sin(a))
                ink.setAlpha((19 - i) * 9)
                p.setPen(QPen(ink, 1.25, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(pos, prev)
                pos = prev
            p.setPen(Qt.NoPen)
            dot = QPointF(rx * math.cos(angle), ry * math.sin(angle))
            ink.setAlpha(35)
            p.setBrush(ink)
            p.drawEllipse(dot, 6, 6)
            p.setBrush(QColor(color))
            p.drawEllipse(dot, 2.6, 2.6)
            p.restore()

        p.save()
        p.scale(1.7, 1.7)
        for name, delay, dx, dy in PIECES:
            t = _ease((ms - delay) / 375)
            p.setOpacity(0.38 + 0.62 * t)
            rect = self._mark.boundsOnElement(name).translated(
                dx * (1 - t) - 20, dy * (1 - t) - 20
            )
            self._mark.render(p, name, rect)
        p.restore()

        title = _ease((ms - 85) / 375)
        p.setOpacity(0.72 + 0.28 * title)
        font = QFont("Segoe UI")
        font.setPixelSize(25)
        font.setWeight(QFont.DemiBold)
        font.setLetterSpacing(QFont.AbsoluteSpacing, -0.55)
        p.setFont(font)
        p.setPen(QColor("#f3f6fb"))
        p.drawText(
            QRectF(-250, 87 + 4 * (1 - title), 500, 38),
            Qt.AlignCenter,
            "Idea Auto Collector",
        )
        p.setPen(Qt.NoPen)
        track = QRectF(-60, 145, 120, 2.5)
        p.setBrush(QColor("#2c3849"))
        p.drawRoundedRect(track, 1.25, 1.25)
        x = -100 + 200 * ((ms / 815) % 1)
        beam = QLinearGradient(x - 40, 0, x + 40, 0)
        for offset, color in ((0, "#2c3849"), (0.5, "#ff9d58"), (1, "#2c3849")):
            beam.setColorAt(offset, QColor(color))
        p.setBrush(beam)
        p.drawRoundedRect(track, 1.25, 1.25)
