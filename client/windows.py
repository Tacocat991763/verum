# SPDX-License-Identifier: AGPL-3.0-only
"""What the recorder needs from Windows. See kde.py for the interface.

The only hook is a mouse hook, so no key press is ever seen. No window title is
read and no program name is stored.
"""
import ctypes
import threading
import time
from ctypes import wintypes

from capture import IDLE_MS, categorize

WH_MOUSE_LL = 14
WM_MOUSEMOVE = 0x0200
WHEEL = (0x020A, 0x020E)  # vertical and horizontal, touchpads included
QUERY_LIMITED_INFORMATION = 0x1000


class LastInput(ctypes.Structure):
    _fields_ = [("size", wintypes.UINT), ("time", wintypes.DWORD)]


class Watcher:
    def __init__(self, tool_apps):
        self.tool_apps = tool_apps
        self.moved = self.scrolled = False
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        # Handles and pointers are 64-bit, so their types have to be spelled out.
        self.user32.GetForegroundWindow.restype = wintypes.HWND
        self.user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        self.kernel32.OpenProcess.restype = wintypes.HANDLE
        self.kernel32.QueryFullProcessImageNameW.argtypes = [
            wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
        self.kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        self.kernel32.GetTickCount.restype = wintypes.DWORD
        threading.Thread(target=self.hook, daemon=True).start()
        self.description = "the Windows recorder"

    def hook(self):
        """Its own thread, because a hook only runs while messages are being read."""
        handler_type = ctypes.WINFUNCTYPE(wintypes.LPARAM, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
        self.user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
        self.user32.CallNextHookEx.restype = wintypes.LPARAM
        self.user32.SetWindowsHookExW.argtypes = [ctypes.c_int, handler_type, wintypes.HINSTANCE, wintypes.DWORD]
        self.user32.SetWindowsHookExW.restype = wintypes.HHOOK

        def on_mouse(code, message, data):
            if code >= 0:
                if message == WM_MOUSEMOVE:
                    self.moved = True
                elif message in WHEEL:
                    self.moved = self.scrolled = True
            return self.user32.CallNextHookEx(None, code, message, data)

        self.handler = handler_type(on_mouse)  # kept, or it is garbage collected
        if not self.user32.SetWindowsHookExW(WH_MOUSE_LL, self.handler, None, 0):
            print("Cannot watch the mouse. Scrolling will be missed.")
            return
        message = wintypes.MSG()
        while self.user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            pass

    @property
    def front(self):
        window = self.user32.GetForegroundWindow()
        if not window:
            return "unknown"
        pid = wintypes.DWORD()
        self.user32.GetWindowThreadProcessId(window, ctypes.byref(pid))
        process = self.kernel32.OpenProcess(QUERY_LIMITED_INFORMATION, False, pid.value)
        if not process:
            return "unknown"  # such as a program run as administrator
        try:
            name, size = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
            if not self.kernel32.QueryFullProcessImageNameW(process, 0, name, ctypes.byref(size)):
                return "unknown"
            return categorize(name.value.rsplit("\\", 1)[-1], self.tool_apps)
        finally:
            self.kernel32.CloseHandle(process)

    @property
    def active(self):
        last = LastInput(ctypes.sizeof(LastInput), 0)
        if not self.user32.GetLastInputInfo(ctypes.byref(last)):
            return True
        return (self.kernel32.GetTickCount() - last.time) & 0xFFFFFFFF < IDLE_MS

    def wait(self, timeout):
        time.sleep(timeout)
        moved, scrolled = self.moved, self.scrolled
        self.moved = self.scrolled = False
        return moved, scrolled

    def refresh(self):
        pass

    def close(self):
        pass  # the hook goes with the process
