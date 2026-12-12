"""Wires hotkey -> recorder -> transcriber -> paste, plus overlay/tray/settings."""
from __future__ import annotations

import logging
import os
import wave

import numpy as np

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from app.audio.recorder import SAMPLE_RATE, Recorder
from app.core.settings_manager import SettingsManager
from app.core.worker import run_job
from app.speech.transcriber import Transcriber
from app.system import windows as w
from app.system.hotkeys import PushToTalk
from app.system.text_insertion import insert_text
from app.ui import sounds
from app.ui.overlay import Overlay
from app.ui.settings import SettingsWindow
from app.ui.tray import Tray

log = logging.getLogger(__name__)
MIN_SECONDS = 0.35


def load_wav_16k(path: str) -> np.ndarray:
    with wave.open(path) as wf:
        sr, ch = wf.getframerate(), wf.getnchannels()
        a = np.frombuffer(wf.readframes(wf.getnframes()), np.int16).astype(np.float32) / 32768
    a = a.reshape(-1, ch)[:, 0]
    return np.interp(np.arange(0, len(a), sr / SAMPLE_RATE), np.arange(len(a)), a).astype(np.float32)


class Controller(QObject):
    # hotkey thread -> UI thread
    sig_press = Signal()
    sig_release = Signal()
    sig_cancel = Signal()

    def __init__(self, app: QApplication, icon: QIcon) -> None:
        super().__init__()
        self.app = app
        self.sm = SettingsManager()
        self.recorder = Recorder()
        self.transcriber = Transcriber(self.sm.settings.model, self.sm.settings.language)
        self.overlay = Overlay(lambda: self.recorder.level)
        self.tray = Tray(icon, self.open_settings, self.quit)
        self.tray.show()
        self.settings_win: SettingsWindow | None = None
        self.target_hwnd: int | None = None
        self.busy = False
        self._jobs: set = set()

        self.sig_press.connect(self.start_recording)
        self.sig_release.connect(self.stop_recording)
        self.sig_cancel.connect(self.cancel_recording)
        self.hotkey = PushToTalk(self.sig_press.emit, self.sig_release.emit, self.sig_cancel.emit)
        self.hotkey.start()
        self.load_model()

    # --- jobs ---
    def _run(self, fn, ok, fail) -> None:
        job = run_job(fn, ok, fail)
        self._jobs.add(job)
        job.signals.done.connect(lambda *_: self._jobs.discard(job))
        job.signals.failed.connect(lambda *_: self._jobs.discard(job))

    def load_model(self) -> None:
        self.tray.setToolTip("LocalFlow — loading model…")
        self._run(self.transcriber.load,
                  lambda _: self.tray.setToolTip("LocalFlow — hold Left Win + Ctrl, or double-tap Ctrl"),
                  lambda e: self.tray.showMessage("LocalFlow", f"Model failed to load: {e}"))

    # --- dictation ---
    def start_recording(self) -> None:
        if self.busy or self.recorder.is_recording:
            return
        hwnd = w.get_foreground()
        self.target_hwnd = None if w.is_own_window(hwnd) else hwnd
        try:
            self.recorder.start(self.sm.settings.microphone)
        except Exception as e:
            log.exception("Mic start failed")
            self.overlay.set_state("error", f"Microphone: {e}", 3000)
            return
        if self.sm.settings.sound_feedback:
            sounds.play(sounds.START)
        self.overlay.set_state("recording", latched=self.hotkey._mode == "latched")

    def cancel_recording(self) -> None:
        if not self.recorder.is_recording:
            return
        self.recorder.stop()
        if self.sm.settings.sound_feedback:
            sounds.play(sounds.CANCEL)
        self.overlay.set_state("error", "Cancelled", 900)
        log.info("Recording cancelled")

    def stop_recording(self) -> None:
        if not self.recorder.is_recording:
            return
        audio = self.recorder.stop()
        test_wav = os.environ.get("LOCALFLOW_TEST_WAV")  # automated tests only
        if test_wav:
            audio = load_wav_16k(test_wav)
        if self.sm.settings.sound_feedback:
            sounds.play(sounds.STOP)
        if len(audio) < MIN_SECONDS * SAMPLE_RATE:
            self.overlay.set_state("error", "Too short — hold longer", 1200)
            return
        self.busy = True
        self.overlay.set_state("processing" if self.transcriber.ready else "loading")
        target, restore = self.target_hwnd, self.sm.settings.restore_clipboard

        def work() -> str:
            text = self.transcriber.transcribe(audio)
            log.info("Transcript: %r", text)
            if text:
                insert_text(text + " ", target, restore)
            return text

        self._run(work, self._done, self._fail)

    def _done(self, text: str) -> None:
        self.busy = False
        if text:
            self.overlay.set_state("success", text, 650)
        else:
            self.overlay.set_state("error", "No speech detected", 1400)

    def _fail(self, err: str) -> None:
        self.busy = False
        self.overlay.set_state("error", err, 3500)

    # --- ui ---
    def open_settings(self) -> None:
        self.settings_win = SettingsWindow(self.sm, self._settings_saved)
        self.settings_win.show()
        self.settings_win.raise_()
        self.settings_win.activateWindow()

    def _settings_saved(self, model_changed: bool) -> None:
        if model_changed:
            self.transcriber = Transcriber(self.sm.settings.model, self.sm.settings.language)
            self.load_model()

    def quit(self) -> None:
        self.hotkey.stop()
        if self.recorder.is_recording:
            self.recorder.stop()
        self.tray.hide()
        self.app.quit()
