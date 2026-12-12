"""System tray icon."""
from __future__ import annotations

from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon


class Tray(QSystemTrayIcon):
    def __init__(self, icon: QIcon, on_settings, on_quit) -> None:
        super().__init__(icon)
        self.setToolTip("LocalFlow — hold Left Win + Ctrl to dictate")
        menu = QMenu()
        a1 = QAction("Open Settings", menu, triggered=on_settings)
        a2 = QAction("Quit", menu, triggered=on_quit)
        menu.addAction(a1)
        menu.addSeparator()
        menu.addAction(a2)
        self._menu = menu
        self.setContextMenu(menu)
        self.activated.connect(lambda r: on_settings() if r == QSystemTrayIcon.DoubleClick else None)
