"""Global hotkeys, foreground window tracking and clipboard editing (Win32)."""

import ctypes
import logging
import os
from collections.abc import Callable
from ctypes import wintypes
from dataclasses import dataclass

from PySide6.QtCore import QMimeData
from PySide6.QtGui import QClipboard

from voiceflow.core.exceptions import ConfigurationError, ExternalEditorError

log = logging.getLogger(__name__)

WM_HOTKEY = 0x0312
VK_CONTROL, VK_MENU, VK_SHIFT, VK_LWIN, VK_RWIN = 0x11, 0x12, 0x10, 0x5B, 0x5C
VK_DELETE, VK_ESCAPE, VK_C, VK_V, VK_Z = 0x2E, 0x1B, 0x43, 0x56, 0x5A

_MODIFIERS = {"alt": 0x1, "ctrl": 0x2, "shift": 0x4, "win": 0x8}
_MOD_NOREPEAT = 0x4000
_KEYS = {"space": 0x20, "escape": VK_ESCAPE, "esc": VK_ESCAPE}
_KEYS |= {f"f{n}": 0x6F + n for n in range(1, 13)}

# Ctrl+C in these interrupts the running program, and Enter runs what is pasted.
_TERMINALS = {
    "alacritty.exe",
    "cmd.exe",
    "conhost.exe",
    "mintty.exe",
    "powershell.exe",
    "pwsh.exe",
    "putty.exe",
    "wezterm-gui.exe",
    "windowsterminal.exe",
}
_NO_HISTORY = (
    'application/x-qt-windows-mime;value="ExcludeClipboardContentFromMonitorProcessing"'
)


def parse_hotkey(spec: str) -> tuple[int, int]:
    """'ctrl+alt+space' -> (modifier flags, virtual key code)."""
    *modifiers, key = [part.strip().lower() for part in spec.split("+")]
    flags = 0
    for name in modifiers:
        if name not in _MODIFIERS:
            raise ConfigurationError(f"Unknown modifier in hotkey: {spec}")
        flags |= _MODIFIERS[name]
    if key in _KEYS:
        code = _KEYS[key]
    elif len(key) == 1 and key.isascii() and key.isalnum():
        code = ord(key.upper())
    else:
        raise ConfigurationError(f"Unknown key in hotkey: {spec}")
    return flags, code


def _user32():
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.RegisterHotKey.argtypes = [
        wintypes.HWND,
        ctypes.c_int,
        wintypes.UINT,
        wintypes.UINT,
    ]
    user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.GetWindowThreadProcessId.argtypes = [
        wintypes.HWND,
        ctypes.POINTER(wintypes.DWORD),
    ]
    user32.GetAsyncKeyState.restype = ctypes.c_short
    user32.GetClipboardSequenceNumber.restype = wintypes.DWORD
    return user32


def register_hotkey(hwnd: int, hotkey_id: int, spec: str) -> bool:
    flags, code = parse_hotkey(spec)
    return bool(
        _user32().RegisterHotKey(hwnd, hotkey_id, flags | _MOD_NOREPEAT, code)
    )


def unregister_hotkey(hwnd: int, hotkey_id: int) -> None:
    _user32().UnregisterHotKey(hwnd, hotkey_id)


def hotkey_from_message(address: int) -> int | None:
    message = wintypes.MSG.from_address(address)
    return int(message.wParam) if message.message == WM_HOTKEY else None


@dataclass(frozen=True, slots=True)
class TargetWindow:
    hwnd: int
    pid: int
    process_name: str

    @property
    def is_own(self) -> bool:
        return self.pid == os.getpid()

    @property
    def is_terminal(self) -> bool:
        return self.process_name in _TERMINALS


def _process_info(pid: int) -> tuple[str, bool]:
    """(executable name, is elevated). Unreadable processes count as elevated."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    ]
    advapi32.OpenProcessToken.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.HANDLE),
    ]
    advapi32.GetTokenInformation.argtypes = [
        wintypes.HANDLE,
        ctypes.c_int,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
    ]
    process = kernel32.OpenProcess(0x1000, False, pid)  # QUERY_LIMITED_INFORMATION
    if not process:
        return "", True
    try:
        buffer = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(len(buffer))
        name = ""
        if kernel32.QueryFullProcessImageNameW(process, 0, buffer, ctypes.byref(size)):
            name = os.path.basename(buffer.value).lower()
        token = wintypes.HANDLE()
        if not advapi32.OpenProcessToken(process, 0x0008, ctypes.byref(token)):
            return name, True
        try:
            elevated = wintypes.DWORD()
            returned = wintypes.DWORD()
            ok = advapi32.GetTokenInformation(
                token, 20, ctypes.byref(elevated), 4, ctypes.byref(returned)
            )
            return name, not ok or bool(elevated.value)
        finally:
            kernel32.CloseHandle(token)
    finally:
        kernel32.CloseHandle(process)


def foreground_window() -> TargetWindow:
    user32 = _user32()
    hwnd = user32.GetForegroundWindow() or 0
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return TargetWindow(int(hwnd), pid.value, _process_info(pid.value)[0])


class _KeyboardInput(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class _MouseInput(ctypes.Structure):  # sizes the union correctly
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class _InputUnion(ctypes.Union):
    _fields_ = [("ki", _KeyboardInput), ("mi", _MouseInput)]


class _Input(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _InputUnion)]


def _send_keys(*codes: int) -> None:
    """Press the keys in order, then release them in reverse."""
    events = [(code, 0) for code in codes]
    events += [(code, 0x0002) for code in reversed(codes)]  # KEYUP
    inputs = (_Input * len(events))()
    for item, (code, flags) in zip(inputs, events, strict=True):
        if code == VK_DELETE:
            flags |= 0x0001  # EXTENDEDKEY
        item.type = 1
        item.u.ki = _KeyboardInput(code, 0, flags, 0, 0)
    sent = _user32().SendInput(len(inputs), inputs, ctypes.sizeof(_Input))
    if sent != len(inputs):
        raise ExternalEditorError("Windows blocked the keystrokes.")


class ClipboardEditorAdapter:
    """Edit the selection of one specific window through the clipboard.

    Every action re-checks that the bound window still has focus.
    """

    def __init__(
        self,
        clipboard: QClipboard,
        target: TargetWindow,
        wait: Callable[[int], None],
    ) -> None:
        self._clipboard = clipboard
        self._wait = wait  # must keep the Qt event loop running
        self.target = target

    def focus(self) -> None:
        _user32().SetForegroundWindow(self.target.hwnd)
        self._wait(200)

    def _prepare(self) -> None:
        if _process_info(self.target.pid)[1]:
            raise ExternalEditorError(
                "That application runs as administrator, so it cannot be edited."
            )
        user32 = _user32()
        keys = (VK_CONTROL, VK_MENU, VK_SHIFT, VK_LWIN, VK_RWIN)
        for _ in range(60):  # wait for the hotkey to be released
            if not any(user32.GetAsyncKeyState(key) & 0x8000 for key in keys):
                break
            self._wait(50)
        else:
            raise ExternalEditorError("Release the keyboard keys and try again.")
        if foreground_window().hwnd != self.target.hwnd:
            raise ExternalEditorError(
                "The active window changed, so nothing was inserted."
            )

    def _snapshot(self) -> QMimeData:
        source = self._clipboard.mimeData()
        copy = QMimeData()
        if source is not None:
            for name in source.formats():
                copy.setData(name, source.data(name))
            if source.hasImage():
                copy.setImageData(source.imageData())
        return copy

    def _restore(self, saved: QMimeData) -> None:
        if saved.formats():
            self._clipboard.setMimeData(saved)
        else:
            self._clipboard.clear()

    def get_selected_text(self) -> str | None:
        if self.target.is_terminal:
            raise ExternalEditorError("Editing is not supported in terminals.")
        self._prepare()
        saved = self._snapshot()
        sequence = _user32().GetClipboardSequenceNumber
        before = sequence()
        _send_keys(VK_CONTROL, VK_C)
        for _ in range(20):
            self._wait(50)
            if sequence() != before:
                break
        else:
            return None
        self._wait(50)
        text = self._clipboard.text()
        self._restore(saved)
        return text.replace("\r\n", "\n") or None

    def insert_text(self, text: str) -> None:
        if self.target.is_terminal:
            text = " ".join(text.split())  # a newline would run a command
        self._prepare()
        saved = self._snapshot()
        data = QMimeData()
        data.setText(text)
        data.setData(_NO_HISTORY, b"1")
        self._clipboard.setMimeData(data)
        sequence = _user32().GetClipboardSequenceNumber
        ours = sequence()
        try:
            _send_keys(VK_CONTROL, VK_V)
            self._wait(700)  # the target reads the clipboard asynchronously
        finally:
            if sequence() == ours:  # leave anything the user copied meanwhile
                self._restore(saved)

    def replace_selection(self, text: str) -> None:
        if text:
            self.insert_text(text)
            return
        self._prepare()
        _send_keys(VK_DELETE)

    def undo(self) -> None:
        self._prepare()
        _send_keys(VK_CONTROL, VK_Z)
