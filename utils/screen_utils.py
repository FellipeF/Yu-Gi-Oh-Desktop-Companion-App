import ctypes
import tkinter as tk
import sys

from ctypes import wintypes

from utils.resource_path import resource_path

def center_screen (window, width: int | None = None, height: int | None = None) -> None:
    window.update_idletasks()
    if width is None:
        width = window.winfo_reqwidth()
    if height is None:
        height = window.winfo_reqheight()

    left, top, right, bottom = get_screen_work_area(window)
    work_width = right - left
    work_height = bottom - top

    x = left + max(0, (work_width - width) // 2)
    y = top + max(0, (work_height - height) // 2)

    window.geometry(f"{width}x{height}+{x}+{y}")

def set_window_icon(window: tk.Misc, default: bool = False) -> None:
    icon_path = resource_path("icon.ico")

    if default:
        window.iconbitmap(default=icon_path)
    else:
        window.iconbitmap(icon_path)

def get_screen_work_area(window) -> tuple[int, int, int, int]:
    """Excludes windows taskbar by returning the usable area on screen"""
    if sys.platform == "win32":
        SPI_GETWORKAREA = 0x0030
        rect = wintypes.RECT()
        success = ctypes.windll.user32.SystemParametersInfoW(SPI_GETWORKAREA, 0 ,ctypes.byref(rect), 0)

        if success:
            return (rect.left, rect.top, rect.right, rect.bottom)

        return (0, 0, window.winfo_screenwidth(), window.winfo_screenheight())