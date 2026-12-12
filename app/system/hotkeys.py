"""Global dictation hotkeys (low-level keyboard hook via pynput, raw VK codes).

- Push-to-talk: hold Left Win + Ctrl to record, release either key to stop.
- Hands-free: double-tap Ctrl (alone) to start, tap Ctrl once more to stop.
- Esc cancels while recording.

Injected events (our own Ctrl+V and mask key) are ignored.
"""
from __future__ import annotations

import logging
import os
import time
from typing import Callable

from pynput import keyboard

from . import windows as w

log = logging.getLogger(__name__)

WM_KEYDOWN, WM_KEYUP, WM_SYSKEYDOWN, WM_SYSKEYUP = 0x100, 0x101, 0x104, 0x105
LLKHF_INJECTED = 0x10
VK_ESCAPE = 0x1B
# Testing only: accept synthetic Win/Ctrl events so automated tests can drive the hotkey.
ACCEPT_INJECTED = os.environ.get("LOCALFLOW_ACCEPT_INJECTED") == "1"
CTRL_VKS = {w.VK_LCONTROL, w.VK_RCONTROL, w.VK_CONTROL}

TAP_MAX_S = 0.30       # a Ctrl press shorter than this, with no other key, is a "tap"
DOUBLE_TAP_GAP_S = 0.40  # max time between the two taps


class PushToTalk:
    def __init__(self, on_press: Callable[[], None], on_release: Callable[[], None],
                 on_cancel: Callable[[], None]) -> None:
        self.on_press, self.on_release, self.on_cancel = on_press, on_release, on_cancel
        self._win = False
        self._ctrl = False
        self._mode: str | None = None  # None | "hold" | "latched"
        self._armed = True  # after Esc/stop, wait for Win+Ctrl to be released before re-triggering
        self._ctrl_down_at = 0.0
        self._ctrl_clean = False  # no other key pressed during this Ctrl press
        self._last_tap_at = 0.0
        self._listener: keyboard.Listener | None = None

    def start(self) -> None:
        self._listener = keyboard.Listener(win32_event_filter=self._filter)
        self._listener.daemon = True
        self._listener.start()
        log.info("Hotkeys installed: hold Left Win + Ctrl, or double-tap Ctrl to latch")

    def stop(self) -> None:
        if self._listener:
            self._listener.stop()

    # --- helpers ---
    def _begin(self, mode: str) -> None:
        self._mode = mode
        self.on_press()

    def _end(self) -> None:
        self._mode = None
        self.on_release()

    def _filter(self, msg, data) -> bool:
        try:
            vk = data.vkCode
            if data.flags & LLKHF_INJECTED and not (ACCEPT_INJECTED and vk in (w.VK_LWIN, *CTRL_VKS)):
                return True
            down = msg in (WM_KEYDOWN, WM_SYSKEYDOWN)
            up = msg in (WM_KEYUP, WM_SYSKEYUP)
            now = time.monotonic()

            if vk == w.VK_LWIN:
                self._win = down
                self._ctrl_clean = False
            elif vk in CTRL_VKS:
                if down and not self._ctrl:  # first down (ignore auto-repeat)
                    self._ctrl_down_at = now
                    self._ctrl_clean = not self._win
                self._ctrl = down
                if up and self._ctrl_clean and now - self._ctrl_down_at < TAP_MAX_S:
                    self._on_ctrl_tap(now)
            else:
                if down:
                    self._ctrl_clean = False
                    self._last_tap_at = 0.0  # any other key breaks a double-tap
                if vk == VK_ESCAPE and down and self._mode:
                    self._mode = None
                    self._armed = False
                    self.on_cancel()
                    return True

            combo = self._win and self._ctrl
            if not combo:
                self._armed = True
            if combo and self._armed:
                if self._mode is None:
                    # Inject a harmless key while Win is down so releasing Win does not open Start.
                    w.tap(w.VK_MASK)
                    self._begin("hold")
                elif self._mode == "latched":
                    w.tap(w.VK_MASK)
                    self._armed = False
                    self._end()
            elif self._mode == "hold" and not combo:
                if vk == w.VK_LWIN and up:
                    w.tap(w.VK_MASK)
                self._end()
        except Exception:
            log.exception("hotkey filter error")
        return True

    def _on_ctrl_tap(self, now: float) -> None:
        if self._mode == "latched":
            self._last_tap_at = 0.0
            self._end()
        elif self._mode is None:
            if now - self._last_tap_at < DOUBLE_TAP_GAP_S:
                self._last_tap_at = 0.0
                self._begin("latched")
            else:
                self._last_tap_at = now
