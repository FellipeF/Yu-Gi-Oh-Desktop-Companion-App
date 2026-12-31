import tkinter as tk

from frames.duelist_details_frame import DuelistDetailsFrame
from utils.screen_utils import center_screen

class DuelistDetailsWindow(tk.Toplevel):
    def __init__(self, controller, duelist_id, duelist_key):
        super().__init__(controller)

        self.withdraw()
        self.controller = controller
        width = 1200
        height = 900
        self.title(controller.t(duelist_key))
        self.minsize(800,800)
        self.resizable(False, False)

        content = DuelistDetailsFrame(self, controller)
        content.pack(fill="both", expand=True)
        content.set_duelist(duelist_id, duelist_key)

        self.update_idletasks()
        center_screen(self, width, height)
        self.deiconify()
        self.focus()