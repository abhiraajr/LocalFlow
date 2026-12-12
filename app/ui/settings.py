"""Settings window."""
from __future__ import annotations

import logging
import sys
import winreg

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
                               QLabel, QVBoxLayout)

from app import __version__
from app.audio.recorder import Recorder
from app.core.settings_manager import SettingsManager

log = logging.getLogger(__name__)

MODELS = ["base.en", "small.en", "large-v3-turbo", "distil-large-v3", "tiny.en", "small"]
LANGS = [("English", "en"), ("Auto-detect (multilingual models)", "auto")]
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

STYLE = """
QDialog { background: #10131A; color: #F4F6FA; }
QLabel { color: #F4F6FA; font: 10pt 'Segoe UI'; }
QLabel#muted { color: #929BAA; }
QComboBox, QCheckBox { color: #F4F6FA; font: 10pt 'Segoe UI'; }
QComboBox { background: #191E28; border: 1px solid #2A3140; border-radius: 8px; padding: 6px 10px; }
QComboBox QAbstractItemView { background: #191E28; color: #F4F6FA; selection-background-color: #70AFFF; }
QPushButton { background: #191E28; color: #F4F6FA; border: 1px solid #2A3140; border-radius: 8px; padding: 6px 16px; }
QPushButton:default { background: #70AFFF; color: #10131A; border: none; }
"""


def startup_command() -> str:
    pyw = sys.executable.replace("python.exe", "pythonw.exe")
    import os
    main = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "main.py"))
    return f'"{pyw}" "{main}"'


def set_launch_at_startup(enabled: bool) -> None:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if enabled:
            winreg.SetValueEx(k, "LocalFlow", 0, winreg.REG_SZ, startup_command())
        else:
            try:
                winreg.DeleteValue(k, "LocalFlow")
            except FileNotFoundError:
                pass


class SettingsWindow(QDialog):
    def __init__(self, manager: SettingsManager, on_saved) -> None:
        super().__init__()
        self.manager, self.on_saved = manager, on_saved
        s = manager.settings
        self.setWindowTitle("LocalFlow Settings")
        self.setStyleSheet(STYLE)
        self.setMinimumWidth(460)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)
        form.setSpacing(12)
        hk = QLabel(s.hotkey)
        form.addRow("Push-to-talk", hk)

        self.mic = QComboBox()
        self.mic.addItem("System default", None)
        for idx, name in Recorder.list_input_devices():
            self.mic.addItem(name, idx)
        i = self.mic.findData(s.microphone)
        self.mic.setCurrentIndex(max(0, i))
        form.addRow("Microphone", self.mic)

        self.model = QComboBox()
        self.model.addItems(MODELS)
        self.model.setCurrentText(s.model)
        form.addRow("Model", self.model)

        self.lang = QComboBox()
        for label, code in LANGS:
            self.lang.addItem(label, code)
        self.lang.setCurrentIndex(max(0, self.lang.findData(s.language)))
        form.addRow("Language", self.lang)

        self.startup = QCheckBox("Launch at Windows startup")
        self.startup.setChecked(s.launch_at_startup)
        self.sound = QCheckBox("Sound feedback")
        self.sound.setChecked(s.sound_feedback)
        self.clip = QCheckBox("Restore clipboard after pasting")
        self.clip.setChecked(s.restore_clipboard)
        for cb in (self.startup, self.sound, self.clip):
            form.addRow("", cb)

        ver = QLabel(f"LocalFlow v{__version__} · 100% local · CPU int8")
        ver.setObjectName("muted")

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)

        title = QLabel("<span style='font-size:16pt;font-weight:600'>LocalFlow</span>")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.addWidget(title)
        lay.addLayout(form)
        lay.addWidget(ver)
        lay.addWidget(buttons)

    def _save(self) -> None:
        s = self.manager.settings
        model_changed = (s.model != self.model.currentText() or s.language != self.lang.currentData())
        s.microphone = self.mic.currentData()
        s.model = self.model.currentText()
        s.language = self.lang.currentData()
        s.sound_feedback = self.sound.isChecked()
        s.restore_clipboard = self.clip.isChecked()
        if s.launch_at_startup != self.startup.isChecked():
            try:
                set_launch_at_startup(self.startup.isChecked())
                s.launch_at_startup = self.startup.isChecked()
            except OSError:
                log.exception("Could not change startup setting")
        self.manager.save()
        self.on_saved(model_changed)
        self.accept()
