"""Microphone capture with sounddevice (16 kHz mono float32)."""
from __future__ import annotations

import logging
import threading

import numpy as np
import sounddevice as sd

log = logging.getLogger(__name__)

SAMPLE_RATE = 16000


class Recorder:
    def __init__(self) -> None:
        self._chunks: list[np.ndarray] = []
        self._stream: sd.InputStream | None = None
        self._lock = threading.Lock()
        self.level: float = 0.0  # latest RMS, roughly 0..1, read by the overlay

    @staticmethod
    def list_input_devices() -> list[tuple[int, str]]:
        out = []
        try:
            hostapis = sd.query_hostapis()
            for i, d in enumerate(sd.query_devices()):
                if d["max_input_channels"] > 0:
                    api = hostapis[d["hostapi"]]["name"]
                    out.append((i, f"{d['name']} ({api})"))
        except Exception:
            log.exception("Could not list audio devices")
        return out

    @property
    def is_recording(self) -> bool:
        return self._stream is not None

    def start(self, device: int | None = None) -> None:
        if self._stream is not None:
            return
        with self._lock:
            self._chunks = []
        self.level = 0.0

        def callback(indata, frames, time_info, status):  # audio thread
            if status:
                log.debug("audio status: %s", status)
            mono = indata[:, 0].copy()
            with self._lock:
                self._chunks.append(mono)
            rms = float(np.sqrt(np.mean(mono * mono)) if len(mono) else 0.0)
            self.level = min(1.0, rms * 12)

        # Raises sd.PortAudioError if no mic / permission denied; caller handles it.
        self._stream = sd.InputStream(
            samplerate=SAMPLE_RATE, channels=1, dtype="float32",
            device=device, callback=callback, blocksize=800,
        )
        self._stream.start()
        log.info("Recording started (device=%s)", device)

    def stop(self) -> np.ndarray:
        stream, self._stream = self._stream, None
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception:
                log.exception("Error closing audio stream")
        with self._lock:
            audio = np.concatenate(self._chunks) if self._chunks else np.zeros(0, np.float32)
            self._chunks = []
        self.level = 0.0
        peak = float(np.max(np.abs(audio))) if len(audio) else 0.0
        log.info("Recording stopped: %.2fs, peak amplitude %.3f", len(audio) / SAMPLE_RATE, peak)
        return audio
