"""Win32 helpers: foreground window capture/restore, key state, key injection."""
from __future__ import annotations

import ctypes
import logging
import os
import time
from ctypes import wintypes

log = logging.getLogger(__name__)

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

user32.GetForegroundWindow.restype = wintypes.HWND
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.IsWindow.argtypes = [wintypes.HWND]
user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short

VK_CONTROL, VK_LCONTROL, VK_RCONTROL = 0x11, 0xA2, 0xA3
VK_LWIN, VK_RWIN, VK_MENU, VK_SHIFT = 0x5B, 0x5C, 0x12, 0x10
VK_V = 0x56
VK_MASK = 0xE8  # unassigned VK; used to stop the Start menu opening on Win release
KEYEVENTF_KEYUP = 0x0002


def get_foreground() -> int | None:
    h = user32.GetForegroundWindow()
    return int(h) if h else None


def window_pid(hwnd: int) -> int:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def is_own_window(hwnd: int | None) -> bool:
    return bool(hwnd) and window_pid(hwnd) == os.getpid()


def window_title(hwnd: int) -> str:
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, buf, 256)
    return buf.value


def key_down(vk: int) -> bool:
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


def tap(vk: int) -> None:
    user32.keybd_event(vk, 0, 0, 0)
    user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)


def restore_foreground(hwnd: int) -> bool:
    """Bring hwnd back to the front. Returns True if it is foreground afterwards."""
    if not hwnd or not user32.IsWindow(hwnd):
        return False
    if get_foreground() == hwnd:
        return True
    fg = user32.GetForegroundWindow()
    cur_tid = kernel32.GetCurrentThreadId()
    fg_tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
    attached = False
    try:
        if fg_tid and fg_tid != cur_tid:
            attached = bool(user32.AttachThreadInput(cur_tid, fg_tid, True))
        user32.SetForegroundWindow(hwnd)
    finally:
        if attached:
            user32.AttachThreadInput(cur_tid, fg_tid, False)
    time.sleep(0.05)
    if get_foreground() != hwnd:
        # Foreground lock fallback: our process sending the last input event lets it set the
        # foreground. Use the unassigned mask key, not Alt (Alt would focus the target's menu bar).
        tap(VK_MASK)
        user32.SetForegroundWindow(hwnd)
        time.sleep(0.08)
    ok = get_foreground() == hwnd
    if not ok:
        log.warning("Could not restore focus to %s", hwnd)
    return ok


def wait_modifiers_released(timeout: float = 3.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        if not any(key_down(k) for k in (VK_LWIN, VK_RWIN, VK_CONTROL, VK_MENU, VK_SHIFT)):
            return True
        time.sleep(0.02)
    return False


def send_ctrl_v() -> None:
    user32.keybd_event(VK_CONTROL, 0, 0, 0)
    user32.keybd_event(VK_V, 0, 0, 0)
    user32.keybd_event(VK_V, 0, KEYEVENTF_KEYUP, 0)
    user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)
