"""One-shot, keyboard-skippable desktop launch animation."""

from __future__ import annotations

from PySide6.QtCore import QElapsedTimer, QLocale, Qt, QTimer
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QApplication, QPushButton, QStyle, QWidget

from .launch_art import HEIGHT, WIDTH, LaunchArt, glide, ramp


def _reduced_motion():
    hints = QApplication.styleHints()
    if hasattr(hints, "accessibility") and hasattr(Qt, "MotionPreference"):
        return (
            hints.accessibility().motionPreference()
            == Qt.MotionPreference.ReducedMotion
        )
    return not QApplication.style().styleHint(QStyle.SH_Widget_Animate)


class StartupSplash(QWidget):
    """Load the workspace concurrently. A slow or failed load must not trap the user."""

    # Keep the launch mark visible long enough to establish the product identity,
    # while handing the board off quickly once its state is ready.  The previous
    # 5.46 second intro made a healthy local startup look stalled.
    INTRO_MS = 1600
    FADE_MS = 180
    TIMEOUT_MS = 3200
    REDUCED_TIMEOUT_MS = 2500
    FRAME_MS = 33

    def __init__(self, window):
        super().__init__(window, Qt.SplashScreen | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("Idea Auto Collector")
        area = window.screen().availableGeometry()
        self._scale = min(1, area.width() * 0.94 / WIDTH, area.height() * 0.92 / HEIGHT)
        self.setFixedSize(round(WIDTH * self._scale), round(HEIGHT * self._scale))
        self.move(area.center() - self.rect().center())
        self._window = window
        self._reduced = _reduced_motion()
        self._ready = False
        self._finished = False
        self._fade_start = None
        self._clock = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.PreciseTimer)
        self._timer.timeout.connect(self._tick)
        self._art = LaunchArt(
            self.devicePixelRatioF(), QLocale.system().language() == QLocale.Chinese
        )
        self._skip = QPushButton(self)
        self._skip.setGeometry(self.width() - 125, 17, 104, 36)
        self._skip.setCursor(Qt.PointingHandCursor)
        self._skip.setStyleSheet("""
            QPushButton { color: #45656c; background: #ffffff; border: 1px solid #cfe0df;
                          border-radius: 18px; font-size: 13px; padding: 0 6px; }
            QPushButton:hover, QPushButton:focus { color: #006d60; background: #e1f4f0;
                                                  border-color: #72cbbd; }
        """)
        self._skip.clicked.connect(self.skip)
        self._update_label()

    def _update_label(self):
        self._skip.setText(self._art.text("跳过动画", "Skip intro"))
        self._skip.setToolTip(self._art.text("按 Esc 跳过", "Press Esc to skip"))

    def start(self):
        if self._finished:
            return
        self._clock.start()
        # A 30 FPS refresh is sufficient for the launch artwork and avoids
        # keeping the software-rendered desktop client busy at 60 FPS.
        self._timer.start(self.REDUCED_TIMEOUT_MS if self._reduced else self.FRAME_MS)
        self._tick()

    def complete(self, language=""):
        if self._ready or self._finished:
            return
        self._ready = True
        if language:
            self._art.zh = language.lower().startswith("zh")
            self._update_label()
        if self._timer.isActive():
            self._tick()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.skip()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        # Closing the launch window cancels this process, while Skip opens the board.
        if not self._finished:
            self._finished = True
            self._timer.stop()
            self._art = None
            QTimer.singleShot(0, QApplication.quit)
        super().closeEvent(event)

    def skip(self):
        if self._finished:
            return
        self._finished = True
        self._timer.stop()
        if self._fade_start is not None:
            self._window.setWindowOpacity(1)
        self._window.show()
        self.hide()
        self._art = None

    def _tick(self):
        if self._finished:
            return
        now = self._clock.elapsed()
        if self._fade_start is None:
            if self._reduced:
                if self._ready or now >= self.REDUCED_TIMEOUT_MS:
                    self.skip()
                return
            if now < self.INTRO_MS or (not self._ready and now < self.TIMEOUT_MS):
                if now <= self.INTRO_MS:
                    self.update()
                return
            # Wayland compositors may ignore window opacity entirely.
            if QApplication.platformName().startswith("wayland"):
                self.skip()
                return
            self._fade_start = now
            if not getattr(self._window, "_disable_opacity_fade", False):
                self._window.setWindowOpacity(0)
            self._window.show()
        t = ramp(now, self._fade_start, self.FADE_MS)
        if not getattr(self._window, "_disable_opacity_fade", False):
            self._window.setWindowOpacity(glide(t))
        self.setWindowOpacity(1 - t * t)
        if t >= 1:
            self.skip()

    def paintEvent(self, event):
        if self._finished:
            return
        elapsed = self._clock.elapsed() if self._clock.isValid() else 0
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setRenderHint(QPainter.SmoothPixmapTransform)
            painter.scale(self._scale, self._scale)
            self._art.draw(
                painter, 1090 if self._reduced else min(elapsed, self.INTRO_MS)
            )
