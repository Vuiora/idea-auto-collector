"""Draw the homepage's idea → repositories and papers → board intro without a web engine."""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QByteArray, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetricsF,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtSvg import QSvgRenderer

from .paths import STATIC

WIDTH, HEIGHT = 900, 536
INK, TEXT, LINE = "#10343d", "#45656c", "#cfe0df"
MINT, LILAC = "#22bfa4", "#9380e8"
GREEN, PURPLE = "#006d60", "#6452b0"
PROJECTS = ("release-radar", "pulse-mail", "repo-lens", "idea-shelf")
PAPERS = (("版本摘要生成", "Release summaries"), ("更新信号研究", "Update signals"))
STAGES = (
    ("待评估", "To assess", "#818894"),
    ("调研中", "Researching", "#2495c2"),
    ("验证中", "Validating", LILAC),
    ("已采纳", "Adopted", "#07977f"),
)
ICONS = {
    "idea": (
        "white",
        "M9 18h6m-5 3.5h4M8 15c0-2-3-3-3-7a7 7 0 0 1 14 0c0 4-3 5-3 7ZM12 15v-4m-2-2 2 2 2-2",
    ),
    "paper": (PURPLE, "M6 3h8l5 5v13H5V3Zm8 0v6h5M8 13h8m-8 4h5"),
    "github": (
        GREEN,
        "M9 22v-3c-4 1-4-2-6-2m12 5v-4c0-1.2-.4-2-1-2.4 3.2-.4 6.4-1.6 6.4-6.2 0-1.4-.5-2.5-1.5-3.5.3-1 .3-2.5-.1-3.7-1.4.1-2.8.8-4.1 1.6a12 12 0 0 0-5.5 0C8 3 6.5 2.3 5.2 2.2c-.4 1.2-.4 2.7-.1 3.7-1 1-1.5 2.1-1.5 3.5 0 4.6 3.2 5.8 6.4 6.2-.6.4-1 1.2-1 2.4v1",
    ),
}


def ramp(ms, start, duration):
    return min(1, max(0, (ms - start) / duration))


def glide(t):
    return t * t * (3 - 2 * t)


@lru_cache(maxsize=32)
def font(size, bold=False):
    face = QFont()
    face.setFamilies(
        [
            "Segoe UI",
            "Microsoft YaHei UI",
            "PingFang SC",
            "Noto Sans CJK SC",
            "sans-serif",
        ]
    )
    face.setHintingPreference(QFont.PreferNoHinting)
    face.setPixelSize(size)
    if bold:
        face.setWeight(QFont.DemiBold)
        face.setLetterSpacing(QFont.AbsoluteSpacing, -size * 0.02)
    return face


def label(p, rect, text, size, color=INK, bold=False, align=Qt.AlignLeft):
    p.setFont(font(size, bold))
    p.setPen(QColor(color))
    p.drawText(rect, align | Qt.AlignVCenter, text)


def panel(p, rect, radius=12, fill="#ffffff", edge=LINE):
    p.setPen(QPen(QColor(edge), 1) if edge else Qt.NoPen)
    p.setBrush(QColor(fill) if isinstance(fill, str) else fill)
    p.drawRoundedRect(rect, radius, radius)


def beam(rect, colors):
    gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
    for i, color in enumerate(colors):
        gradient.setColorAt(i / (len(colors) - 1), QColor(color))
    return gradient


def trace(p, path, start, end, color, width, spark=False):
    """Reveal a section of a cubic curve. Qt 6.7 lacks QPainterPath.trimmed."""
    if end <= start:
        return
    segment = QPainterPath(path.pointAtPercent(start))
    for i in range(1, 41):
        segment.lineTo(path.pointAtPercent(start + (end - start) * i / 40))
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(color), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPath(segment)
    if spark and end < 1:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color))
        p.drawEllipse(segment.currentPosition(), 3.8, 3.8)


def backdrop(dpr):
    # Rasterize the dot field and stationary glows once at the screen's pixel density.
    pixmap = QPixmap(round(WIDTH * dpr), round(HEIGHT * dpr))
    pixmap.setDevicePixelRatio(dpr)
    pixmap.fill(Qt.transparent)
    with QPainter(pixmap) as p:
        p.setRenderHint(QPainter.Antialiasing)
        frame = QPainterPath()
        frame.addRoundedRect(QRectF(1, 1, WIDTH - 2, HEIGHT - 2), 20, 20)
        p.fillPath(frame, QColor("#f7fcfb"))
        p.setClipPath(frame)
        for x, color in ((203, "#c6f7eb"), (695, "#e1e4fc"), (450, "#ffffff")):
            glow = QRadialGradient(x, 280 if x != 450 else 125, 350)
            glow.setColorAt(0, QColor(color))
            glow.setColorAt(1, Qt.transparent)
            p.fillPath(frame, glow)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(103, 153, 162, 46))
        for x in range(30, WIDTH, 21):
            for y in range(24, HEIGHT, 21):
                p.drawEllipse(QPointF(x, y), 0.8, 0.8)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor("#b7d6d5"), 1.5))
        p.drawPath(frame)
    return pixmap


class LaunchArt:
    """The six examples are illustrations only and never touch the user's database."""

    def __init__(self, dpr, chinese):
        self.background = backdrop(dpr)
        self.zh = chinese
        self.mark = QSvgRenderer(str(STATIC / "brand.svg"))
        self.icons = {}
        for key, (color, path) in ICONS.items():
            svg = (
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
                f'fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" '
                f'stroke-linejoin="round"><path d="{path}"/></svg>'
            )
            self.icons[key] = QSvgRenderer(QByteArray(svg.encode()))

    def text(self, zh, en):
        return zh if self.zh else en

    def brand(self, p, ms):
        title = "Idea Auto Collector"
        face = font(46, True)
        width = QFontMetricsF(face).horizontalAdvance(title) + 81
        slide = glide(ramp(ms, 1120, 770))
        if ms < 1260:
            for side, color in ((-1, MINT), (1, LILAC)):
                edge = 450 + side * width / 2
                for i in range(-2, 3):
                    delay = abs(i) * 52
                    y = 268 + i * 47
                    path = QPainterPath(QPointF(450 + side * 450, y))
                    path.cubicTo(
                        450 + side * 342,
                        y,
                        edge + side * 75,
                        268 + i * 5,
                        edge,
                        268 + i * 5,
                    )
                    p.setOpacity(1 - abs(i) * 0.25)
                    trace(
                        p,
                        path,
                        ramp(ms, delay + 775, 365),
                        ramp(ms, delay, 410),
                        color,
                        1.3 if i else 2.4,
                    )
        p.save()
        p.setOpacity(1)
        p.translate((450 - width / 2) * (1 - slide) + 25 * slide, 268 - 229 * slide)
        scale = 1 - 0.61 * slide
        p.scale(scale, scale)
        p.setOpacity(0.1 + 0.9 * glide(ramp(ms, 145, 390)))
        self.mark.render(p, QRectF(3, -32, 64, 64))
        p.setOpacity(1)
        sweep = glide(ramp(ms, 265, 800)) * (width + 95)
        gradient = QLinearGradient(sweep - 158, 0, sweep + 62, -25)
        for stop, color in (
            (0, INK),
            (0.52, "#087f82"),
            (0.76, MINT),
            (0.84, "#b9f4f3"),
            (0.9, "#96a5e3"),
            (1, "#cbdddf"),
        ):
            gradient.setColorAt(stop, QColor(color))
        p.setPen(QPen(QBrush(gradient), 1))
        p.setFont(face)
        p.drawText(QRectF(76, -38, width, 73), Qt.AlignLeft | Qt.AlignVCenter, title)
        p.restore()
        p.setOpacity(1)

    def bulb(self, p, x, y, size):
        rect = QRectF(x, y, size, size)
        panel(p, rect, size * 0.28, beam(rect, ("#43e0ba", "#069f91", "#147a9b")), None)
        inset = size * 0.19
        self.icons["idea"].render(p, rect.adjusted(inset, inset, -inset, -inset))

    def sources(self, p, ms, title):
        fade = 1 - glide(ramp(ms, 3680, 450))
        p.save()
        for i, (x, name, key, color, ink, count) in enumerate(
            (
                (
                    268,
                    "GitHub",
                    "github",
                    MINT,
                    GREEN,
                    self.text("4 个项目", "4 projects"),
                ),
                (
                    632,
                    "Crossref",
                    "paper",
                    LILAC,
                    PURPLE,
                    self.text("2 篇论文", "2 papers"),
                ),
            )
        ):
            path = QPainterPath(QPointF(450, 163))
            path.cubicTo(450, 215, x, 186, x, 235)
            p.setOpacity(fade)
            trace(p, path, 0, glide(ramp(ms, 1830 + i * 85, 600)), color, 2.3, True)
            t = glide(ramp(ms, 2230 + i * 110, 350))
            p.setOpacity(t * fade)
            y = 235 + 9 * (1 - t)
            panel(p, QRectF(x - 100, y, 200, 44), 22)
            self.icons[key].render(p, QRectF(x - 86, y + 12, 20, 20))
            label(p, QRectF(x - 58, y, 77, 44), name, 17, ink, True)
            count_rect = QRectF(x + 12, y + 8, 80, 28)
            panel(p, count_rect, 14, "#edeaff" if i else "#dcf9ee", None)
            label(p, count_rect, count, 13, ink, True, Qt.AlignHCenter)
        t = glide(ramp(ms, 1440, 435))
        p.setOpacity(t * fade)
        w = 288 if self.zh else 337
        x = (WIDTH - w) / 2
        y = 87 + (1 - t) * 32
        panel(p, QRectF(x, y + 5, w, 78), 22, "#151e8880", None)
        panel(p, QRectF(x, y, w, 78), 22, "#ffffff", "#a6dfd5")
        self.bulb(p, x + 14, y + 14, 50)
        label(
            p,
            QRectF(x + 79, y + 10, w - 82, 22),
            self.text("我的灵感", "My idea"),
            13,
            GREEN,
        )
        label(p, QRectF(x + 78, y + 29, w - 81, 37), title, 23, INK, True)
        p.restore()

    def board(self, p, ms, title):
        p.save()
        p.setOpacity(glide(ramp(ms, 3900, 615)))
        rect = QRectF(58, 105, 784, 317)
        panel(p, rect.translated(0, 6), 16, "#10164565", None)
        panel(p, rect, 16, beam(rect, ("#e8f6f2", "#eef5f8", "#f2f1fa")), "#adcacb")
        panel(p, QRectF(59, 106, 782, 55), 15, "#ffffff", None)
        self.bulb(p, 77, 119, 29)
        label(p, QRectF(117, 105, 420, 56), title, 17, INK, True)
        label(
            p,
            QRectF(516, 105, 305, 56),
            self.text("示例数据", "Sample data"),
            13,
            TEXT,
            False,
            Qt.AlignRight,
        )
        for i, (zh, en, color) in enumerate(STAGES):
            x = 74 + 191 * i
            dot = QRectF(x + 2, 181, 11, 11)
            p.setPen(QPen(QColor(color), 1.5, Qt.SolidLine if i else Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(dot)
            if i:
                p.setBrush(QColor(color))
                p.setPen(Qt.NoPen)
                p.drawPie(dot, 90 * 16, -(i + 1) * 90 * 16)
            label(p, QRectF(x + 21, 167, 146, 38), self.text(zh, en), 14, INK, True)
            label(
                p,
                QRectF(x + 154, 167, 18, 38),
                "1" if i % 2 else "2",
                13,
                TEXT,
                False,
                Qt.AlignRight,
            )
        label(
            p,
            QRectF(78, 378, 690, 40),
            self.text("4 个项目     2 篇论文", "4 projects     2 papers"),
            13,
            TEXT,
        )
        p.restore()

    def cards(self, p, ms):
        titles = (*PROJECTS, *(self.text(*paper) for paper in PAPERS))
        for i, title in enumerate(titles):
            paper = i >= 4
            col = (i - 4) * 2 if paper else i
            icon = self.icons["paper" if paper else "github"]
            x, y = 74 + 191 * col, 309 if paper else 209
            start = 3730 + i * 80
            show = glide(ramp(ms, 2500 + (i % 2 if paper else i) * 115, 330))
            fold = glide(ramp(ms, start, 320))
            fly = glide(ramp(ms, start + 210, 590))
            open_card = glide(ramp(ms, start + 720, 305))
            if not show:
                continue
            p.save()
            if open_card < 1:
                cx = 632 if paper else 184 + 168 * (i % 2)
                cy = 324 + 58 * (i % 2 if paper else i // 2) + 13 * (1 - show)
                p.translate(cx + (x + 21 - cx) * fly, cy + (y + 23 - cy) * fly)
                p.setOpacity(show * (1 - open_card))
                w = (225 if paper else 155) * (1 - fold) + 44 * fold
                size = 1 - 0.31 * fly
                p.scale(size, size)
                panel(
                    p,
                    QRectF(-w / 2, -22, w, 44),
                    11 + 11 * fold,
                    "#ffffff",
                    "#d3cbf2" if paper else "#addece",
                )
                extent = QFontMetricsF(font(15, True)).horizontalAdvance(title)
                left = -(extent + 28) / 2
                icon.render(p, QRectF(left * (1 - fold) - 10 * fold, -10, 20, 20))
                p.setOpacity(show * (1 - ramp(ms, start, 125)))
                label(p, QRectF(left + 28, -22, 196, 44), title, 15, INK, True)
            p.restore()
            if open_card:
                p.save()
                p.setOpacity(open_card)
                p.translate(x + 21, y + 23)
                s = 0.58 + 0.42 * open_card
                p.scale(s, s)
                panel(p, QRectF(-21, -23, 179, 62 if paper else 89), 10)
                icon.render(p, QRectF(-9, -9, 18, 18))
                label(p, QRectF(14, -16, 144, 32), title, 14, INK, True)
                if paper:
                    label(
                        p,
                        QRectF(-7, 12, 160, 23),
                        self.text("论文", "Paper") + "  ·  Crossref",
                        12,
                        PURPLE,
                    )
                else:
                    detail = (
                        ("汇总仓库的版本更新", "Group new releases"),
                        ("每周发送邮件摘要", "Send weekly digests"),
                        ("按最近活动筛选仓库", "Rank by recent activity"),
                        ("记录值得跟进的项目", "Save a project shortlist"),
                    )[i]
                    label(p, QRectF(-7, 11, 159, 24), self.text(*detail), 12, TEXT)
                    label(
                        p,
                        QRectF(-7, 34, 159, 24),
                        ("Python", "JavaScript", "Go", "TypeScript")[i],
                        13,
                        TEXT,
                    )
                    label(
                        p,
                        QRectF(58, 34, 86, 24),
                        "★  " + ("3.5k", "990", "898", "318")[i],
                        13,
                        TEXT,
                        False,
                        Qt.AlignRight,
                    )
                p.restore()

    def draw(self, p, ms):
        p.drawPixmap(0, 0, self.background)
        self.brand(p, ms)
        if ms < 1230:
            return
        title = self.text("GitHub 版本周报", "Weekly release digest")
        if ms < 4130:
            self.sources(p, ms, title)
        if ms >= 3900:
            self.board(p, ms, title)
        self.cards(p, ms)
        for start, end, zh, en in (
            (1230, 2310, "记下灵感", "Capture an idea"),
            (2310, 3960, "关联项目和论文", "Link projects and papers"),
            (3960, 6350, "汇入 Kanban 看板", "Bring them into Kanban"),
        ):
            if start <= ms < end:
                p.setOpacity(min(ramp(ms, start, 255), ramp(end - ms, 0, 225)))
                label(
                    p,
                    QRectF(0, 452, WIDTH, 32),
                    self.text(zh, en),
                    17,
                    TEXT,
                    True,
                    Qt.AlignHCenter,
                )
        p.setOpacity(1)
        panel(p, QRectF(382, 493, 136, 3), 1.5, "#dceae9", None)
        track = QRectF(382, 493, 136 * ramp(ms, 1230, 4230), 3)
        panel(p, track, 1.5, beam(track, (MINT, "#1299b1", LILAC)), None)
