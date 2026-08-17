from __future__ import annotations

import ctypes
import os
import subprocess
import time
from ctypes import wintypes
from pathlib import Path
from typing import Any

import psutil

MENU_KEYS = {
    "enter": 0x0D,
    "escape": 0x1B,
    "tab": 0x09,
    "space": 0x20,
    "up": 0x26,
    "down": 0x28,
    "left": 0x25,
    "right": 0x27,
    "home": 0x24,
    "end": 0x23,
    "pageup": 0x21,
    "pagedown": 0x22,
}


def _require_windows() -> Any:
    if os.name != "nt":
        raise RuntimeError("Desktop control is only available on Windows")
    return ctypes.windll.user32


def find_game_process(process_names: list[str]) -> psutil.Process | None:
    expected = {name.casefold() for name in process_names}
    for process in psutil.process_iter(["pid", "name"]):
        try:
            if (process.info.get("name") or "").casefold() in expected:
                return process
        except (psutil.AccessDenied, psutil.NoSuchProcess):
            continue
    return None


def launch_executable(executable: str, arguments: list[str]) -> int:
    if not executable:
        raise RuntimeError("game.executable is not configured")
    path = Path(executable).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Configured game executable does not exist: {path}")
    process = subprocess.Popen([str(path), *arguments], cwd=str(path.parent))
    return process.pid


def _find_window(process_id: int, title_fragments: list[str]) -> tuple[int, str] | None:
    user32 = _require_windows()
    candidates: list[tuple[int, str]] = []
    fragments = [fragment.casefold() for fragment in title_fragments if fragment]

    enum_proc_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    @enum_proc_type
    def enum_proc(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value != process_id:
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, len(buffer))
        title = buffer.value
        if not fragments or any(fragment in title.casefold() for fragment in fragments):
            candidates.append((int(hwnd), title))
        return True

    user32.EnumWindows(enum_proc, 0)
    return candidates[0] if candidates else None


def focus_process(process_id: int, title_fragments: list[str]) -> dict[str, Any]:
    user32 = _require_windows()
    window = _find_window(process_id, title_fragments)
    if not window:
        raise RuntimeError("No visible game window was found")
    hwnd, title = window
    user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    user32.SetForegroundWindow(hwnd)
    return {"window_handle": hwnd, "window_title": title}


def click_at(x: int, y: int) -> None:
    user32 = _require_windows()
    if not user32.SetCursorPos(x, y):
        raise RuntimeError("SetCursorPos failed")
    time.sleep(0.05)
    user32.mouse_event(0x0002, 0, 0, 0, 0)  # LEFTDOWN
    user32.mouse_event(0x0004, 0, 0, 0, 0)  # LEFTUP


def press_menu_key(key: str) -> None:
    user32 = _require_windows()
    normalized = key.casefold()
    if normalized not in MENU_KEYS:
        raise ValueError(f"Key is not in the menu-only allow list: {key}")
    virtual_key = MENU_KEYS[normalized]
    user32.keybd_event(virtual_key, 0, 0, 0)
    time.sleep(0.04)
    user32.keybd_event(virtual_key, 0, 0x0002, 0)  # KEYEVENTF_KEYUP


def release_menu_keys() -> None:
    if os.name != "nt":
        return
    user32 = ctypes.windll.user32
    for virtual_key in MENU_KEYS.values():
        user32.keybd_event(virtual_key, 0, 0x0002, 0)


def emergency_hotkey_pressed() -> bool:
    if os.name != "nt":
        return False
    user32 = ctypes.windll.user32

    def is_down(key: int) -> bool:
        return bool(user32.GetAsyncKeyState(key) & 0x8000)

    return is_down(0x11) and is_down(0x12) and is_down(0x7B)  # Ctrl+Alt+F12
