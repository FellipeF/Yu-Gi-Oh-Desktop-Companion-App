import tkinter as tk

from utils.resource_path import resource_path

def center_screen (window: tk.Tk | tk.Toplevel, width: int | None = None, height: int | None = None) -> None:
    window.update_idletasks()

    if width is None:
        width = window.winfo_reqwidth()

    if height is None:
        height = window.winfo_reqheight()

    screen_width = window.winfo_screenwidth()
    screen_height = window.winfo_screenheight()

    x = max (0, (screen_width - width) // 2)
    y = max (0, (screen_height - height) // 2)

    window.geometry(f"{width}x{height}+{x}+{y}")

def set_window_icon(window: tk.Misc, default: bool = False) -> None:
    icon_path = resource_path("icon.ico")

    if default:
        window.iconbitmap(default=icon_path)
    else:
        window.iconbitmap(icon_path)