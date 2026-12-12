"""Soft UI sounds, synthesised once in memory (no files, no harsh PC-speaker beeps)."""
from __future__ import annotations

import io
import logging
import math
import threading
import wave
import winsound

import numpy as np

log = logging.getLogger(__name__)
SR = 44100
VOLUME = 0.16  # quiet on purpose


def _tone(freqs: list[float], dur: float, gap: float = 0.0) -> bytes:
    """Gentle bell-like notes: sine + soft 2nd harmonic, fast attack, smooth exponential decay."""
    parts = []
    for i, f in enumerate(freqs):
        n = int(SR * dur)
        t = np.arange(n) / SR
        env = (1 - np.exp(-t / 0.006)) * np.exp(-t / (dur / 3.2))
        note = np.sin(2 * math.pi * f * t) + 0.18 * np.sin(2 * math.pi * 2 * f * t)
        parts.append(note * env)
        if gap and i < len(freqs) - 1:
            parts.append(np.zeros(int(SR * gap)))
    sig = np.concatenate(parts)
    # overlap-free sum then fade the last 10 ms to avoid clicks
    fade = min(len(sig), int(SR * 0.01))
    sig[-fade:] *= np.linspace(1, 0, fade)
    pcm = (sig / max(1e-9, np.max(np.abs(sig))) * VOLUME * 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


START = _tone([587.33, 880.0], 0.09, 0.015)   # D5 -> A5, rising
STOP = _tone([880.0, 659.25], 0.09, 0.015)    # A5 -> E5, falling
CANCEL = _tone([440.0], 0.12)


def play(sound: bytes) -> None:
    def run() -> None:
        try:
            winsound.PlaySound(sound, winsound.SND_MEMORY | winsound.SND_NODEFAULT)
        except Exception:
            log.exception("Could not play sound")
    threading.Thread(target=run, daemon=True).start()
