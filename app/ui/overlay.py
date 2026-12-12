"""Compact floating pill (white on black), non-activating and click-through.

The window has a fixed size; the pill is painted centred inside it so it can animate
open (circle -> pill, with a slight overshoot) and closed without resizing the window.
"""
from __future__ import annotations

import ctypes
import math
import random
import time
from typing import Callable

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (QColor, QFont, QFontMetrics, QLinearGradient, QPainter,
                           QPainterPath, QPen)
from PySide6.QtWidgets import QApplication, QWidget

PILL_BG = QColor(8, 8, 10, 238)
WHITE = QColor(255, 255, 255)
DIM = QColor(255, 255, 255, 110)
ERR = QColor("#FF6B6B")

GWL_EXSTYLE = -20
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_TRANSPARENT = 0x00000020
WS_EX_LAYERED = 0x00080000

N_BARS = 11
PILL_H = 34
BASE_W = 112      # recording / processing width
WIN_W, WIN_H = 320, 64
OPEN_MS = 260
CLOSE_MS = 160


def ease_out_back(t: float) -> float:
    c1 = 1.4
    c3 = c1 + 1
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def ease_in(t: float) -> float:
    return t * t


class Overlay(QWidget):
    def __init__(self, level_source: Callable[[], float]) -> None:
        super().__init__(None)
        self.level_source = level_source
        self.state = "hidden"
        self.message = ""
        self.latched = False
        self.levels = [0.0] * N_BARS
        self.smooth = [0.0] * N_BARS
        self.t0 = time.time()
        self.anim_start = 0.0
        self.closing = False
        self.target_w = BASE_W
        self.cur_w = float(PILL_H)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                            | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.NoFocus)
        self.resize(WIN_W, WIN_H)
        self.font_ = QFont("Segoe UI", 9)
        self.font_.setWeight(QFont.Medium)
        self.timer = QTimer(self, interval=16, timeout=self._tick)
        self.hide_timer = QTimer(self, singleShot=True, timeout=self._start_close)

    def showEvent(self, e):  # noqa: N802
        super().showEvent(e)
        hwnd = int(self.winId())
        u = ctypes.windll.user32
        style = u.GetWindowLongW(hwnd, GWL_EXSTYLE)
        u.SetWindowLongW(hwnd, GWL_EXSTYLE, style | WS_EX_NOACTIVATE | WS_EX_TOPMOST
                         | WS_EX_TOOLWINDOW | WS_EX_TRANSPARENT | WS_EX_LAYERED)

    def _place(self) -> None:
        scr = QApplication.primaryScreen().availableGeometry()
        self.move(scr.center().x() - WIN_W // 2, scr.bottom() - WIN_H - 28)

    def _width_for(self, state: str, message: str) -> float:
        if state in ("recording", "processing", "loading"):
            return BASE_W + (14 if self.latched and state == "recording" else 0)
        if state == "success":
            return PILL_H + 10
        fm = QFontMetrics(self.font_)
        return min(WIN_W - 8, max(BASE_W, fm.horizontalAdvance(message) + 52))

    def set_state(self, state: str, message: str = "", hide_after_ms: int = 0,
                  latched: bool = False) -> None:
        self.hide_timer.stop()
        if state == "hidden":
            self._start_close()
            return
        self.latched = latched if state == "recording" else self.latched
        was_hidden = self.state == "hidden" or not self.isVisible() or self.closing
        self.state, self.message = state, message
        if state == "recording":
            self.levels = [0.0] * N_BARS
            self.smooth = [0.0] * N_BARS
        self.target_w = self._width_for(state, message)
        self.closing = False
        if was_hidden:
            self.cur_w = float(PILL_H)
            self.anim_start = time.time()
            self._place()
            self.show()
        self.timer.start()
        if hide_after_ms:
            self.hide_timer.start(hide_after_ms)
        self.update()

    def _start_close(self) -> None:
        if not self.isVisible():
            self.state = "hidden"
            return
        self.closing = True
        self.anim_start = time.time()

    def _tick(self) -> None:
        now = time.time()
        if self.closing and (now - self.anim_start) * 1000 >= CLOSE_MS:
            self.closing = False
            self.state = "hidden"
            self.timer.stop()
            self.hide()
            return
        # width follows target smoothly (state changes morph the pill)
        self.cur_w += (self.target_w - self.cur_w) * 0.22
        if self.state == "recording":
            lvl = self.level_source()
            self.levels = self.levels[1:] + [min(1.0, lvl * (0.8 + random.random() * 0.4))]
            self.smooth = [s + (l - s) * 0.35 for s, l in zip(self.smooth, self.levels)]
        self.update()

    # --- painting ---
    def paintEvent(self, _e):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        now = time.time()
        el = (now - self.anim_start) * 1000
        if self.closing:
            k = 1 - ease_in(min(1.0, el / CLOSE_MS))
            scale, alpha = 0.85 + 0.15 * k, k
        else:
            t = min(1.0, el / OPEN_MS)
            scale, alpha = 0.6 + 0.4 * ease_out_back(t), min(1.0, t * 2.2)
        p.setOpacity(max(0.0, alpha))

        cx, cy = WIN_W / 2, WIN_H / 2
        w_ = max(PILL_H, self.cur_w) * scale
        h_ = PILL_H * scale
        r = QRectF(cx - w_ / 2, cy - h_ / 2, w_, h_)
        path = QPainterPath()
        path.addRoundedRect(r, h_ / 2, h_ / 2)
        p.fillPath(path, PILL_BG)
        # glassy top sheen + hairline border
        sheen = QLinearGradient(r.topLeft(), r.bottomLeft())
        sheen.setColorAt(0, QColor(255, 255, 255, 34))
        sheen.setColorAt(0.5, QColor(255, 255, 255, 6))
        sheen.setColorAt(1, QColor(255, 255, 255, 0))
        p.fillPath(path, sheen)
        p.setPen(QPen(QColor(255, 255, 255, 40), 1))
        p.drawPath(path)
        p.setPen(Qt.NoPen)

        t = now - self.t0
        inner = r.adjusted(h_ * 0.45, 0, -h_ * 0.45, 0)
        p.save()
        p.setClipPath(path)
        if self.state == "recording":
            self._paint_bars(p, inner, cy, scale)
            if self.latched:  # small pulsing dot = hands-free mode
                a = 0.55 + 0.45 * math.sin(t * 4)
                c = QColor(WHITE)
                c.setAlphaF(a)
                p.setBrush(c)
                p.drawEllipse(QPointF(inner.right() - 2, cy), 3 * scale, 3 * scale)
        elif self.state in ("processing", "loading"):
            self._paint_shimmer(p, inner, cy, t, scale)
        elif self.state == "success":
            pen = QPen(WHITE, 2.2 * scale, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            p.setPen(pen)
            s = 6 * scale
            chk = QPainterPath(QPointF(cx - s, cy))
            chk.lineTo(cx - s * 0.3, cy + s * 0.7)
            chk.lineTo(cx + s, cy - s * 0.7)
            p.drawPath(chk)
        elif self.message:
            p.setPen(ERR if self.state == "error" else WHITE)
            p.setFont(self.font_)
            p.drawText(r, Qt.AlignCenter,
                       p.fontMetrics().elidedText(self.message, Qt.ElideRight, int(r.width() - 28)))
        p.restore()
        p.end()

    def _paint_bars(self, p: QPainter, area: QRectF, cy: float, scale: float) -> None:
        span = area.width() - (14 * scale if self.latched else 0)
        bw = span / N_BARS
        maxh = PILL_H * scale * 0.58
        p.setBrush(WHITE)
        for i, lv in enumerate(self.smooth):
            # taper the edges so the waveform looks centred and soft
            edge = math.sin(math.pi * (i + 0.5) / N_BARS) ** 0.6
            bh = max(3.0 * scale, lv * maxh * edge)
            x = area.left() + i * bw + bw * 0.3
            p.drawRoundedRect(QRectF(x, cy - bh / 2, bw * 0.4, bh), bw * 0.2, bw * 0.2)

    def _paint_shimmer(self, p: QPainter, area: QRectF, cy: float, t: float, scale: float) -> None:
        bw = area.width() / N_BARS
        for i in range(N_BARS):
            ph = t * 6 - i * 0.55
            a = 0.25 + 0.75 * max(0.0, math.sin(ph)) ** 2
            bh = 3 * scale + 6 * scale * max(0.0, math.sin(ph)) ** 2
            c = QColor(WHITE)
            c.setAlphaF(a)
            p.setBrush(c)
            x = area.left() + i * bw + bw * 0.3
            p.drawRoundedRect(QRectF(x, cy - bh / 2, bw * 0.4, bh), bw * 0.2, bw * 0.2)
