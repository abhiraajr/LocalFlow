"""Floating, non-activating pill at the bottom-center of the screen."""
from __future__ import annotations

import ctypes
import math
import random
import time
from typing import Callable

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication, QWidget

BG = QColor("#10131A")
BG2 = QColor("#191E28")
ACCENT = QColor("#70AFFF")
TEXT = QColor("#F4F6FA")
TEXT2 = QColor("#929BAA")
ERR = QColor("#FF7A7A")
OK = QColor("#6EE7A8")

GWL_EXSTYLE = -20
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_TRANSPARENT = 0x00000020
WS_EX_LAYERED = 0x00080000

N_BARS = 28


class Overlay(QWidget):
    def __init__(self, level_source: Callable[[], float]) -> None:
        super().__init__(None)
        self.level_source = level_source
        self.state = "hidden"
        self.message = ""
        self.levels = [0.0] * N_BARS
        self.t0 = time.time()
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
            | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.NoFocus)
        self.resize(300, 56)
        self.timer = QTimer(self, interval=33, timeout=self._tick)
        self.hide_timer = QTimer(self, singleShot=True, timeout=self._hide)

    # --- Win32: never take focus, click-through ---
    def showEvent(self, e):  # noqa: N802
        super().showEvent(e)
        hwnd = int(self.winId())
        u = ctypes.windll.user32
        style = u.GetWindowLongW(hwnd, GWL_EXSTYLE)
        u.SetWindowLongW(hwnd, GWL_EXSTYLE, style | WS_EX_NOACTIVATE | WS_EX_TOPMOST
                         | WS_EX_TOOLWINDOW | WS_EX_TRANSPARENT | WS_EX_LAYERED)

    def _place(self) -> None:
        scr = QApplication.primaryScreen().availableGeometry()
        self.move(scr.center().x() - self.width() // 2, scr.bottom() - self.height() - 48)

    def set_state(self, state: str, message: str = "", hide_after_ms: int = 0) -> None:
        self.state = state
        self.message = message
        self.hide_timer.stop()
        if state == "hidden":
            self._hide()
            return
        if state == "recording":
            self.levels = [0.0] * N_BARS
        self._place()
        if not self.isVisible():
            self.show()
        self.timer.start()
        if hide_after_ms:
            self.hide_timer.start(hide_after_ms)
        self.update()

    def _hide(self) -> None:
        self.state = "hidden"
        self.timer.stop()
        self.hide()

    def _tick(self) -> None:
        if self.state == "recording":
            lvl = self.level_source()
            self.levels = self.levels[1:] + [max(0.04, min(1.0, lvl * (0.85 + random.random() * 0.3)))]
        self.update()

    def paintEvent(self, _e):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        path = QPainterPath()
        path.addRoundedRect(r, r.height() / 2, r.height() / 2)
        p.fillPath(path, BG)
        p.setPen(QPen(QColor(255, 255, 255, 28), 1))
        p.drawPath(path)

        h = r.height()
        cy = r.center().y()
        t = time.time() - self.t0

        # status dot
        dot_color = {"recording": ACCENT, "processing": ACCENT, "success": OK, "error": ERR}.get(self.state, TEXT2)
        pulse = 0.6 + 0.4 * math.sin(t * 6) if self.state == "recording" else 1.0
        c = QColor(dot_color)
        c.setAlphaF(pulse)
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawEllipse(QRectF(r.left() + 20, cy - 4, 8, 8))

        font = QFont("Segoe UI", 10)
        font.setWeight(QFont.DemiBold)
        p.setFont(font)
        p.setPen(TEXT)
        label = {"recording": "Listening", "processing": "Transcribing",
                 "success": "Inserted", "error": "Error", "loading": "Loading model"}.get(self.state, "")
        p.drawText(QRectF(r.left() + 36, r.top(), 110, h), Qt.AlignVCenter | Qt.AlignLeft, label)

        area = QRectF(r.left() + 140, r.top() + 12, r.width() - 160, h - 24)
        if self.state == "recording":
            bw = area.width() / N_BARS
            p.setBrush(ACCENT)
            for i, lv in enumerate(self.levels):
                bh = max(3.0, lv * area.height())
                x = area.left() + i * bw + bw * 0.2
                p.drawRoundedRect(QRectF(x, cy - bh / 2, bw * 0.6, bh), bw * 0.3, bw * 0.3)
        elif self.state in ("processing", "loading"):
            for i in range(3):
                a = 0.3 + 0.7 * max(0.0, math.sin(t * 5 - i * 0.7))
                col = QColor(ACCENT)
                col.setAlphaF(a)
                p.setBrush(col)
                p.drawEllipse(QRectF(area.center().x() - 22 + i * 18, cy - 4, 8, 8))
        elif self.message:
            p.setPen(TEXT2 if self.state != "error" else ERR)
            p.setFont(QFont("Segoe UI", 9))
            p.drawText(area.adjusted(-10, -12, 10, 12), Qt.AlignVCenter | Qt.AlignRight,
                       p.fontMetrics().elidedText(self.message, Qt.ElideRight, int(area.width() + 20)))
        p.end()
