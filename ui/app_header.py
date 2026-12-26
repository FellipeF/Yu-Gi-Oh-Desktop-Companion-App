import tkinter as tk

class AppHeader(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)

        self.controller = controller

        self._create_home_button()
        self._create_language_menu()
        self._create_action_buttons()

    def _create_home_button(self):
        self.left_header = tk.Frame(self)
        self.left_header.pack(side="left")

        self.home_container = tk.Frame(self.left_header, width=44, height=36)
        self.home_container.pack(side="left", padx=(4, 2))
        self.home_container.pack_propagate(False)

        self.home_button = tk.Button(
            self.home_container,
            text="⌂",
            font=("Segoe UI Symbol", 17),
            width=2,
            padx=2,
            pady=0,
            cursor="hand2",
            command=self.controller.go_back,
            relief="flat",
            bd=0,
            highlightthickness=0
        )

    def _create_language_menu(self):
        self.language_var = tk.StringVar(master=self, value=self.controller.current_language)

        self.language_frame = tk.Frame(self.left_header, bd=0, padx=4, pady=0)
        self.language_label = tk.Label(self.language_frame, font=("Segoe UI", 10), text=self.controller.t("language"))
        self.language_label.pack(side="left", padx=(0, 5))

        self.language_menu = tk.OptionMenu(self.language_frame,
                                           self.language_var,
                                           "en", "pt",
                                           command=
                                           self.controller.change_language
                                           )

        self.language_menu.config(
            font=("Segoe UI", 10),
            width=3,
            relief="flat",
            highlightthickness=0,
            bd=0,
            indicatoron=True
        )

        self.language_menu.pack(side="left")

    def _create_action_buttons(self):
        self.whats_new_button = tk.Button(self, text=self.controller.t("whats_new"), command=self.controller.show_whats_new)
        self.whats_new_button.pack(side="right", padx=10)

        self.docs_button = tk.Button(self, text=self.controller.t("read_docs"), command=self.controller.open_docs)
        self.docs_button.pack(side="right", padx=10)

    def show_language_menu(self):
        self.language_frame.pack(side="left", padx=(2,0), pady=3)

    def set_language(self, language):
        self.language_var.set(language)

    def set_language_enabled(self, enabled: bool):
        self.language_menu.config(state="normal" if enabled else "disabled")

    def set_whats_new_enabled(self, enabled: bool):
        self.whats_new_button.config(state="normal" if enabled else "disabled")

    def update_navigation(self, frame_name):
        if frame_name in ("HomeFrame", "LoadingFrame"):
            self.home_button.pack_forget()
            return

        if not self.home_button.winfo_manager():
            self.home_button.pack(fill="both", expand=True)

    def refresh_ui(self):
        self.language_label.config(text=self.controller.t("language"))
        self.docs_button.config(text=self.controller.t("read_docs"))
        self.whats_new_button.config(text=self.controller.t("whats_new"))