import tkinter as tk

class LinkMarkers(tk.Frame):
    DIRECTIONS = {
        "Top-Left": (0, 0, "↖"),
        "Top": (0, 1, "↑"),
        "Top-Right": (0, 2, "↗"),
        "Left": (1, 0, "←"),
        "Right": (1, 2, "→"),
        "Bottom-Left": (2, 0, "↙"),
        "Bottom": (2, 1, "↓"),
        "Bottom-Right": (2, 2, "↘")
    }

    def __init__(self, parent):
        super().__init__(parent)
        self.marker_labels = {}

        for direction, (row, column, arrow) in self.DIRECTIONS.items():
            label = tk.Label(self, text=arrow, font=("Segoe UI Symbol", 16, "bold"), fg="#b0b0b0", width=2)
            label.grid(row=row, column=column)
            self.marker_labels[direction] = label

        self.center_label = tk.Label(self, text="LINK", font=("Arial", 9, "bold"), fg="#ffffff", bg="#245a9b")
        self.center_label.grid(row=1, column=1, sticky="nsew")

    def set_markers(self, markers):
        active_markers = set(markers or [])

        for direction, label in self.marker_labels.items():
            label.config(fg="#dc2626" if direction in active_markers else "#b0b0b0")