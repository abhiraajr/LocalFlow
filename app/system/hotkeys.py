"""Push-to-talk hotkey: hold Left Win + Ctrl to record, release either to stop. Esc cancels.

Uses a pynput low-level keyboard hook and reads raw VK codes in win32_event_filter.
Injected events (our own Ctrl+V and mask key) are ignored.
"""
from __future__ import annotations

import logging
import os
from typing import Callable

from pynput import keyboard

from . import windows as w

log = logging.getLogger(__name__)

WM_KEYDOWN, WM_KEYUP, WM_SYSKEYDOWN, WM_SYSKEYUP = 0x100, 0x101, 0x104, 0x105
LLKHF_INJECTED = 0x10
VK_ESCAPE = 0x1B
# Testing only: accept synthetic key events so automated tests can drive the hotkey.
ACCEPT_INJECTED = os.environ.get("LOCALFLOW_ACCEPT_INJECTED") == "1"
CTRL_VKS = {w.VK_LCONTROL, w.VK_RCONTROL, w.VK_CONTROL}


class PushToTalk:
    def __init__(self, on_press: Callable[[], None], on_release: Callable[[], None],
                 on_cancel: Callable[[], None]) -> None:
        self.on_press, self.on_release, self.on_cancel = on_press, on_release, on_cancel
        self._win = False
        self._ctrl = False
        self._active = False
        self._armed = True  # after Esc, wait for full release before re-triggering
        self._listener: keyboard.Listener | None = None

    def start(self) -> None:
        self._listener = keyboard.Listener(win32_event_filter=self._filter)
        self._listener.daemon = True
        self._listener.start()
        log.info("Push-to-talk hook installed (hold Left Win + Ctrl)")

    def stop(self) -> None:
        if self._listener:
            self._listener.stop()

    def _filter(self, msg, data) -> bool:
        try:
            if data.flags & LLKHF_INJECTED and not (ACCEPT_INJECTED and data.vkCode in (w.VK_LWIN, *CTRL_VKS) and not getattr(self, '_pasting', False)):
                return True
            vk = data.vkCode
            down = msg in (WM_KEYDOWN, WM_SYSKEYDOWN)
            up = msg in (WM_KEYUP, WM_SYSKEYUP)
            if vk == w.VK_LWIN:
                self._win = down if (down or up) else self._win
            elif vk in CTRL_VKS:
                self._ctrl = down if (down or up) else self._ctrl
            elif vk == VK_ESCAPE and down and self._active:
                self._active = False
                self._armed = False
                self.on_cancel()
                return True

            if not (self._win and self._ctrl):
                self._armed = True
            if self._armed and not self._active and self._win and self._ctrl:
                self._active = True
                # Inject a harmless key while Win is down so releasing Win does not open Start.
                w.tap(w.VK_MASK)
                self.on_press()
            elif self._active and not (self._win and self._ctrl):
                self._active = False
                if vk == w.VK_LWIN and up:
                    w.tap(w.VK_MASK)
                self.on_release()
        except Exception:
            log.exception("hotkey filter error")
        return True
