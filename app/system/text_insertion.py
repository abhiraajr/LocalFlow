"""Insert text into the previously active window via clipboard + Ctrl+V."""
from __future__ import annotations

import logging
import time

import pyperclip

from . import windows as w

log = logging.getLogger(__name__)


class InsertError(Exception):
    pass


def insert_text(text: str, target_hwnd: int | None, restore_clipboard: bool = True) -> None:
    if not text:
        return
    if target_hwnd is None or w.is_own_window(target_hwnd):
        raise InsertError("No target window to paste into")

    # Never fire Ctrl+V while the user still holds Win/Ctrl (would become Win+Ctrl+V).
    if not w.wait_modifiers_released(3.0):
        log.warning("Modifiers still held after 3s; pasting anyway")

    previous = None
    if restore_clipboard:
        try:
            previous = pyperclip.paste()  # text only; non-text clipboard formats are not preserved
        except Exception:
            log.warning("Could not read existing clipboard")

    pyperclip.copy(text)
    if not w.restore_foreground(target_hwnd):
        raise InsertError(
            f"Could not refocus '{w.window_title(target_hwnd)}'. Text left on clipboard."
        )
    time.sleep(0.06)
    w.send_ctrl_v()
    log.info("Pasted %d chars into '%s'", len(text), w.window_title(target_hwnd))

    if restore_clipboard and previous is not None:
        time.sleep(0.35)  # let the target app read the clipboard first
        try:
            pyperclip.copy(previous)
        except Exception:
            log.warning("Could not restore clipboard")
