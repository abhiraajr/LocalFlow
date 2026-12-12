"""Local speech-to-text via faster-whisper (CPU int8). Engine is swappable later (OpenVINO/NPU)."""
from __future__ import annotations

import logging
import re
import threading

import numpy as np

log = logging.getLogger(__name__)


class Transcriber:
    def __init__(self, model_name: str = "base.en", language: str = "en") -> None:
        self.model_name = model_name
        self.language = language
        self._model = None
        self._lock = threading.Lock()
        self.load_error: str | None = None

    @property
    def ready(self) -> bool:
        return self._model is not None

    def load(self) -> None:
        """Load once (downloads weights on first run, then cached offline)."""
        with self._lock:
            if self._model is not None:
                return
            try:
                from faster_whisper import WhisperModel
                log.info("Loading Whisper model %s (cpu/int8)...", self.model_name)
                try:  # offline first: use cached weights without touching the network
                    self._model = WhisperModel(self.model_name, device="cpu", compute_type="int8",
                                               local_files_only=True)
                except Exception:
                    log.info("Model not cached; downloading %s (one-time)", self.model_name)
                    self._model = WhisperModel(self.model_name, device="cpu", compute_type="int8")
                self.load_error = None
                log.info("Model loaded")
            except Exception as e:
                self.load_error = f"Model load failed: {e}"
                log.exception("Model load failed")
                raise

    def transcribe(self, audio: np.ndarray) -> str:
        if self._model is None:
            self.load()
        with self._lock:
            lang = None if self.language == "auto" else self.language
            segments, _info = self._model.transcribe(
                audio, language=lang, beam_size=5, vad_filter=True,
                condition_on_previous_text=False,
            )
            text = " ".join(s.text.strip() for s in segments)
        return clean_text(text)


_HALLUCINATIONS = {"thank you.", "thanks for watching!", "you", "thank you for watching.", "."}


def clean_text(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+([,.!?;:])", r"\1", text)
    if text.lower() in _HALLUCINATIONS:
        return ""
    return text
