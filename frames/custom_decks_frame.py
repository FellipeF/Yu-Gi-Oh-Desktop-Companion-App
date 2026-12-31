import tkinter as tk
import json
import zipfile
import re

from tkinter import ttk, simpledialog, messagebox, filedialog
from tkinter.scrolledtext import ScrolledText
from utils.screen_utils import center_screen

from database.queries import (
    get_all_user_decks,
    create_user_deck,
    delete_user_deck,
    update_user_deck_used_flag,
    add_cards_bulk_import, rename_user_deck, get_user_deck_by_id, get_cards_by_user_deck, update_user_deck_notes
)
from utils.treeview_tooltip import TreeviewTooltip
from utils.search_bar import SearchBar

class CustomDecksFrame(tk.Frame):
    def __init__(self, parent, controller):
        """A frame containing a tree that shows all the users imported/created decks, cards quantity and status.
        Allows to import, export, rename, delete and select a deck to edit its contents."""
        super().__init__(parent)

        self.controller = controller
        self.selected_deck_id = None
        self.current_column = None
        self.all_decks = []
        self.search_var = tk.StringVar()
        self.search_placeholder_active = True
        self.sort_column = "name"
        self.sort_reverse = False

        self.title_label = tk.Label(self, font=("Arial", 14))
        self.title_label.pack(pady=10)

        self.tree_style = ttk.Style()
        self.tree_style.configure(
            "Custom.Treeview",
            font=("Tahoma", 12),
            rowheight=28
        )
        self.tree_style.configure(
            "Custom.Treeview.Heading",
            rowheight=26,
            font=("Tahoma", 12, "bold")
        )

        self._create_toolbar()

        table_container = tk.Frame(self)
        table_container.pack(fill="both", expand=True, padx=10, pady=10)

        columns = ("name", "total_cards", "used", "edit", "rename", "notes")
        self.tree = ttk.Treeview(
            table_container,
            columns=columns,
            show="headings",
            height=15,
            style="Custom.Treeview",
            selectmode="extended",
        )

        self.tooltip = TreeviewTooltip(self.tree, {
            "#4": self.controller.t("edit"),
            "#5": self.controller.t("rename_deck"),
        })

        self.tree.heading(
            "name",
            text=self.controller.t("deck_name"),
            command=lambda: self.sort_by_column("name")
        )
        self.tree.heading(
            "total_cards",
            text=self.controller.t("total_cards"),
            command=lambda: self.sort_by_column("total_cards")
        )

        self.tree.heading("used", text=self.controller.t("used"), command=lambda: self.sort_by_column("used"))
        self.tree.heading("edit", text="")
        self.tree.heading("rename", text="")
        self.tree.heading("notes", text="")

        self.tree.column("name", width=360, anchor="w")
        self.tree.column("total_cards", width=130, anchor="center")
        self.tree.column("used", width=80, anchor="center")
        self.tree.column("edit", width=28, stretch=False, anchor="center")
        self.tree.column("rename", width=28, stretch=False, anchor="center")
        self.tree.column("notes", width=32, stretch=False, anchor="center")

        self.tree.tag_configure("even", background="#eaeaea")
        self.tree.tag_configure("odd", background="#ffffff")

        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.on_deck_select)
        self.tree.bind("<Double-1>", self.open_selected_deck)
        self.tree.bind("<Button-1>", self.on_tree_click)
        self.tree.bind("<Motion>", self.on_motion_cursor, add="+") # So that cursor + tooltip both work together
        self.tree.bind("<Shift-Button-1>", self.on_shift_click) # Using custom anchor so Shift + Click works properly
        self.tree.bind("<Control-Button-1>", self.on_ctrl_click)
        self.tree.bind("<Delete>", self.on_delete_key)
        self.tree.bind("<F2>", self.on_f2_key)

        self.tree_scroll = ttk.Scrollbar(table_container, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=self.tree_scroll.set)

        self.refresh_ui()

    def _create_toolbar(self):
        toolbar = tk.Frame(self)
        toolbar.pack(fill="x", padx=10, pady=(0, 5))

        self.search_bar = SearchBar(
            toolbar,
            textvariable=self.search_var,
            placeholder=self.controller.t("search_decks"),
            on_change=self.filter_decks,
            width=40
        )
        self.search_bar.pack(side="left")

        actions_frame = tk.Frame(toolbar)
        actions_frame.pack(side="right")

        self.new_button = tk.Button(
            actions_frame,
            text="➕",
            font=("Segoe UI Emoji", 12),
            command=self.create_new_deck,
            cursor="hand2"
        )
        self.new_button.pack(side="left", padx=3)

        self.import_button = tk.Button(
            actions_frame,
            text="📥",
            font=("Segoe UI Emoji", 12),
            command=self.import_deck,
            cursor="hand2"
        )
        self.import_button.pack(side="left", padx=3)

        self.export_button = tk.Button(
            actions_frame,
            text="📤",
            font=("Segoe UI Emoji", 12),
            command=self.export_deck,
            cursor="hand2"
        )
        self.export_button.pack(side="left", padx=3)

        self.delete_button = tk.Button(
            actions_frame,
            text="🗑️",
            font=("Segoe UI Emoji", 12),
            command=self.delete_selected_deck,
            cursor="hand2"
        )
        self.delete_button.pack(side="left", padx=3)

        self.add_tooltip(self.new_button, self.controller.t("new_deck"))
        self.add_tooltip(self.import_button, self.controller.t("import_deck"))
        self.add_tooltip(self.export_button, self.controller.t("export_deck"))
        self.add_tooltip(self.delete_button, self.controller.t("delete_deck"))

    def get_visible_decks(self):
        search_text = self.search_bar.get_text().lower()

        if not search_text:
            return self.all_decks.copy()

        return [deck for deck in self.all_decks if search_text in deck[1].lower()]

    def sort_by_column(self, column):
        if self.sort_column == column:
            self.sort_reverse = not self.sort_reverse
        else:
            self.sort_column = column
            self.sort_reverse = False

        self.render_current_decks()

    def sort_decks(self, decks):
        if self.sort_column == "name":
            return sorted(decks, key=lambda deck: deck[1].casefold(), reverse=self.sort_reverse)

        if self.sort_column == "total_cards":
            return sorted(decks, key=lambda deck: (deck[3], deck[4]), reverse=self.sort_reverse)

        if self.sort_column == "used":
            return sorted(decks, key=lambda deck: deck[2], reverse=self.sort_reverse)

        return decks

    def render_current_decks(self):
        decks = self.get_visible_decks()
        decks = self.sort_decks(decks)
        self.render_decks(decks)

    def add_tooltip(self, widget, text):
        def enter(e):
            widget.tooltip = tk.Toplevel(widget)
            widget.tooltip.wm_overrideredirect(True)
            widget.tooltip.wm_geometry(f"+{e.x_root + 10}+{e.y_root + 10}")

            label = tk.Label(
                widget.tooltip,
                text=text,
                bg="#ffffe0",
                relief="solid",
                borderwidth=1,
                font=("Tahoma", 9),
                padx=6,
                pady=3
            )
            label.pack()

        def leave(e):
            if hasattr(widget, "tooltip"):
                widget.tooltip.destroy()

        widget.bind("<Enter>", enter)
        widget.bind("<Leave>", leave)

    def on_motion_cursor(self, event):
        column = self.tree.identify_column(event.x)

        if column in ("#4", "#5", "#6"):
            self.tree.config(cursor="hand2")
        else:
            self.tree.config(cursor="")

    def on_shift_click(self, event):
        item_id = self.tree.identify_row(event.y)

        if not item_id:
            return "break"

        children = list(self.tree.get_children())

        if not self.selected_deck_id:
            self.tree.selection_set(item_id)
            self.selected_deck_id = int(item_id)
            return "break"

        start_item = str(self.selected_deck_id)

        if start_item not in children or item_id not in children:
            return "break"

        start_index = children.index(start_item)
        end_index = children.index(item_id)

        if start_index > end_index:
            start_index, end_index = end_index, start_index

        items_to_select = children[start_index:end_index + 1]

        self.tree.selection_set(items_to_select)
        self.tree.focus(item_id)

        return "break"

    def on_ctrl_click(self, event):
        item_id = self.tree.identify_row(event.y)

        if not item_id:
            return "break"

        current_selection = set(self.tree.selection())

        if item_id in current_selection: # Clicked again?
            current_selection.remove(item_id)
        else:
            current_selection.add(item_id)

        self.tree.selection_set(list(current_selection))
        self.tree.focus(item_id)
        self.selected_deck_id = int(item_id)

        return "break"

    def on_delete_key(self, event=None):
        if not self.tree.selection():
            return "break"

        self.delete_selected_deck()
        return "break"

    def on_f2_key(self, event=None):
        selection = self.tree.selection()
        if not selection:
            return "break"

        self.selected_deck_id = int(selection[0])
        self.rename_selected_deck()
        return "break"

    def update_scroll_visibility(self):
        """Hide scrollbar when all items fit in the tree."""
        first, last = self.tree.yview()

        if first <= 0.0 and last >= 1.0:
            if self.tree_scroll.winfo_ismapped():
                self.tree_scroll.pack_forget()
        else:
            if not self.tree_scroll.winfo_ismapped():
                self.tree_scroll.pack(side="right", fill="y")

    def render_decks(self, decks):
        self.tree.delete(*self.tree.get_children())
        self.selected_deck_id = None

        for index, (deck_id, deck_name, is_used, main_count, extra_count) in enumerate(decks):
            used_text = "✅" if is_used else "⬜"
            tag = "even" if index % 2 == 0 else "odd"

            self.tree.insert(
                "",
                tk.END,
                iid=str(deck_id),
                values=(
                    deck_name,
                    f"{main_count} / {extra_count}",
                    used_text,
                    "✏️",
                    "📝",
                    "📓",
                ),
                tags=(tag,)
            )

        self.after(50, self.update_scroll_visibility)

    def refresh_ui(self):
        self.title_label.config(text=self.controller.t("custom_decks"))
        self.search_bar.placeholder = self.controller.t("search_decks")

        if self.search_bar.placeholder_active:
            self.search_bar.set_placeholder()

        self.tree.heading(
            "name",
            text=self.controller.t("deck_name"),
            command=lambda: self.sort_by_column("name")
        )

        self.tree.heading(
            "total_cards",
            text=self.controller.t("total_cards"),
            command=lambda: self.sort_by_column("total_cards")
        )

        self.tree.heading("used",text=self.controller.t("used"),command=lambda: self.sort_by_column("used"))

        self.tooltip.tooltips = {
            "#4": self.controller.t("edit"),
            "#5": self.controller.t("rename_deck"),
            "#6": self.controller.t("deck_notes"),
        }

        self.add_tooltip(self.new_button, self.controller.t("new_deck"))
        self.add_tooltip(self.import_button, self.controller.t("import_deck"))
        self.add_tooltip(self.export_button, self.controller.t("export_deck"))
        self.add_tooltip(self.delete_button, self.controller.t("delete_deck"))

        # For the used column
        self.load_user_decks()

    def load_user_decks(self):
        """Loads all the user decks into Treeview"""
        self.all_decks = get_all_user_decks()
        self.render_current_decks()

    def filter_decks(self, event=None):
        self.render_current_decks()

    def on_tree_click(self, event):
        """Toggles checkbox when clicking the used column"""
        self.tree.focus_set()

        if event.state & 0x0001: # When Shift is being pressed, ignore this to do the on_shift_click method instead
            return

        if event.state & 0x0004: # CTRL key
            return

        region = self.tree.identify("region", event.x, event.y)
        column = self.tree.identify_column(event.x)
        item_id = self.tree.identify_row(event.y)

        if region != "cell" or not item_id:
            return

        self.selected_deck_id = int(item_id)
        self.tree.selection_set(item_id)
        self.tree.focus(item_id)

        if column == "#3":
            self.selected_deck_id = int(item_id)
            self.toggle_used_selected_deck()
            return "break"

        elif column == "#4":
            self.open_selected_deck()
            return "break"

        elif column == "#5":
            self.rename_selected_deck()
            return "break"

        elif column == "#6":
            self.open_deck_notes()
            return "break"

    def on_deck_select(self, event=None):
        selection = self.tree.selection()

        if not selection:
            self.selected_deck_id = None
            return

        self.selected_deck_id = int(selection[0])

    def request_deck_name(self, title_key: str, prompt_key: str = "enter_deck_name", initial_value: str = "") -> str | None:
        deck_name = simpledialog.askstring(
            self.controller.t(title_key),
            self.controller.t(prompt_key),
            initialvalue=initial_value,
            parent=self
        )

        if deck_name is None:
            return None

        deck_name = deck_name.strip()
        if not deck_name:
            messagebox.showwarning(self.controller.t(title_key), self.controller.t("empty_deck_name"), parent=self)
            return None

        return deck_name

    def select_deck(self, deck_id: int) -> None:
        item_id = str(deck_id)
        if not self.tree.exists(item_id):
            return

        self.tree.selection_set(item_id)
        self.tree.focus(item_id)
        self.tree.see(item_id)

        self.selected_deck_id = deck_id

    def create_new_deck(self):
        deck_name = self.request_deck_name("new_deck")

        if deck_name is None:
            return

        try:
            new_deck_id = create_user_deck(deck_name)
            self.load_user_decks()
            self.select_deck(new_deck_id)
        except Exception as e:
            self.treat_exception(e)

    def toggle_used_selected_deck(self):
        if not self.selected_deck_id:
            return

        item_id = str(self.selected_deck_id)
        item = self.tree.item(item_id)

        current_used_text = item["values"][2]
        current_used = current_used_text == "✅"
        new_used = not current_used

        deck_name = item["values"][0]
        if new_used:
            confirm_message = self.controller.t("confirm_mark_deck_as_used").format(deck_name=deck_name)
        else:
            confirm_message = self.controller.t("confirm_mark_deck_as_unused").format(deck_name=deck_name)

        confirmed = messagebox.askyesno(self.controller.t("confirm_operation"), confirm_message, parent=self)

        if not confirmed:
            return

        try:
            deck_id = self.selected_deck_id
            update_user_deck_used_flag(deck_id, new_used)
            self.load_user_decks()
            self.select_deck(deck_id)
        except Exception as e:
            self.treat_exception(e)

    def delete_selected_deck(self):
        selection = self.tree.selection()

        if not selection:
            return

        count = len(selection)

        confirm_message = (
            self.controller.t("confirm_delete_deck")
            if count == 1
            else self.controller.t("confirm_delete_decks").format(count=count)
        )

        confirm = messagebox.askyesno(
            self.controller.t("deck_remover"),
            confirm_message
        )

        if not confirm:
            return

        try:
            for item_id in selection:
                delete_user_deck(int(item_id))

            self.load_user_decks()
            self.selected_deck_id = None
            self.update_scroll_visibility()

        except Exception as e:
            self.treat_exception(e)

    def rename_selected_deck(self):
        if self.selected_deck_id is None:
            return

        deck_id = self.selected_deck_id
        item_id = str(deck_id)

        if not self.tree.exists(item_id):
            return

        item = self.tree.item(item_id)
        current_name = item["values"][0]

        new_name = self.request_deck_name(title_key="rename_deck", initial_value=current_name)

        if new_name is None or new_name == current_name:
            return

        try:
            rename_user_deck(deck_id, new_name)
            self.load_user_decks()
            self.select_deck(deck_id)

        except Exception as e:
            self.treat_exception(e)

    def open_deck_notes(self):
        if not self.selected_deck_id:
            return

        deck_id = self.selected_deck_id
        deck = get_user_deck_by_id(deck_id)

        if not deck:
            return

        _deck_id, deck_name, is_used, notes = deck

        title = self.controller.t("deck_notes").format(deck_name=deck_name)

        window = tk.Toplevel(self)
        window.withdraw()

        window.title(title)
        window.transient(self)

        # Doing a container and scrollbar made it quite invisible, leaving it as ScrolledText instead
        text_widget = ScrolledText(window, wrap="word", font=("Tahoma", 11), undo=True)
        text_widget.pack(fill="both", expand=True,padx=12, pady=(12,6))

        if notes:
            text_widget.insert("1.0", notes)

        text_widget.edit_modified(False) # Text was loaded, but it shouldn't count as a modification
        was_modified = False

        def handle_modified(event=None):
            nonlocal was_modified

            if not text_widget.edit_modified():
                return

            was_modified = True
            # Adding visual highlight to show user the notes were changed
            window.title(f"* {title}")

            text_widget.edit_modified(False)

        def save_notes(close_after_save = False):
            nonlocal was_modified

            notes_text = text_widget.get("1.0", "end-1c")

            try:
                update_user_deck_notes(deck_id, notes_text)
                was_modified = False
                window.title(title)
                text_widget.edit_modified(False)

                if close_after_save:
                    window.destroy()

                return True

            except Exception as e:
                self.treat_exception(e)
                return False

        def on_close():
            if not was_modified:
                window.destroy()
                return

            answer = messagebox.askyesnocancel(
                self.controller.t("unsaved_changes"),
                self.controller.t("save_before_closing"),
                parent=window
            )

            if answer is None:
                return

            if answer:
                save_notes(close_after_save=True)

            else:
                window.destroy()

        text_widget.bind("<<Modified>>", handle_modified)
        text_widget.edit_modified(False)

        buttons_frame = tk.Frame(window)
        buttons_frame.pack(fill="x", padx=12, pady=(6, 12))

        save_button = tk.Button(buttons_frame, text=self.controller.t("save"), command=save_notes)
        save_button.pack(side="right", padx=(5,0))

        cancel_button = tk.Button(buttons_frame, text=self.controller.t("cancel"), command=on_close)
        cancel_button.pack(side="right")

        window.protocol("WM_DELETE_WINDOW", on_close)
        window.bind("<Control-s>", lambda event: save_notes())
        center_screen(window, 600, 420)
        window.deiconify()
        window.grab_set()
        text_widget.focus_set()

    def open_selected_deck(self, event=None):
        if not self.selected_deck_id:
            return

        self.controller.current_user_deck_id = self.selected_deck_id
        editor = self.controller.get_frame("CustomDeckEditorFrame")
        editor.load_user_deck()
        self.controller.show_frame("CustomDeckEditorFrame")

    def build_deck_import_data(self, data, suggested_name = None):
        if not isinstance(data, dict):
            raise ValueError(self.controller.t("invalid_deck_file"))

        notes = data.get("notes", "") # Since old decks didn't have this, use empty when importing

        required_fields = ["duelist", "deck_name", "cards"]

        if not all(field in data for field in required_fields):
            raise ValueError(self.controller.t("invalid_deck_file"))

        cards = data.get("cards")
        deck_name_from_file = data.get("deck_name")
        duelist_name = data.get("duelist")

        # If cards list is empty, return
        if not isinstance(cards, list) or not cards:
            raise ValueError(self.controller.t("invalid_deck_file"))

        # Card Validation
        for card in cards:
            if not isinstance(card, dict):
                raise ValueError(self.controller.t("invalid_card_entry"))

            if "name" not in card or "quantity" not in card:
                raise ValueError(self.controller.t("invalid_card_entry"))

            card_name = card.get("name")
            quantity = card.get("quantity")

            if not isinstance(card_name, str) or not card_name.strip():
                raise ValueError(self.controller.t("invalid_card_entry"))

            if not isinstance(quantity, int) or quantity <= 0:
                raise ValueError(self.controller.t("invalid_card_entry"))

        if not suggested_name:
            suggested_name = deck_name_from_file

            if duelist_name and deck_name_from_file:
                suggested_name = f"{duelist_name} - {deck_name_from_file}"

        if not suggested_name or not suggested_name.strip():
            raise ValueError(self.controller.t("invalid_deck_file"))

        suggested_name = suggested_name.strip()
        new_deck_id = create_user_deck(suggested_name)
        add_cards_bulk_import(new_deck_id, cards)
        update_user_deck_notes(new_deck_id, notes)

        return new_deck_id

    def import_deck(self):
        """Import JSON File and check if it's in the right formatting"""
        file_paths = filedialog.askopenfilenames(
            title=self.controller.t("import_deck"),
            filetypes=[
                ("Deck files", "*.json *.zip"),
                ("JSON files", "*.json"),
                ("ZIP files", "*.zip"),
            ]
        )

        # Cancel was pressed
        if not file_paths:
            return

        new_deck_id = None
        created_decks_ids = [] # For transaction control

        try:
            for file_path in file_paths:
                if file_path.lower().endswith(".json"):
                    with open(file_path, "r", encoding="utf-8") as f:
                        data = json.load(f)

                    suggested_name = data.get("deck_name", self.controller.t("imported_deck"))

                    new_deck_name = simpledialog.askstring(
                        self.controller.t("deck_importer"),
                        self.controller.t("enter_imported_deck_name"),
                        initialvalue=suggested_name,
                        parent=self
                    )

                    if not new_deck_name:
                        return

                    new_deck_id = self.build_deck_import_data(data, new_deck_name.strip())
                    created_decks_ids.append(new_deck_id)

                elif file_path.lower().endswith(".zip"):
                    imported_count = 0
                    last_deck_id = None

                    with zipfile.ZipFile(file_path, "r") as zip_file:
                        for filename in zip_file.namelist():
                            if not filename.lower().endswith(".json"):
                                continue

                            with zip_file.open(filename) as f:
                                data = json.loads(f.read().decode("utf-8"))

                            last_deck_id = self.build_deck_import_data(data)
                            created_decks_ids.append(last_deck_id)
                            imported_count +=1

                    if imported_count == 0:
                        messagebox.showerror(
                            self.controller.t("error"),
                            self.controller.t("invalid_deck_file")
                        )
                        return

                    new_deck_id = last_deck_id

                self.load_user_decks()

                if new_deck_id:
                    self.tree.selection_set(str(new_deck_id))
                    self.tree.focus(str(new_deck_id))
                    self.tree.see(str(new_deck_id))
                    self.selected_deck_id = new_deck_id

                if len(created_decks_ids) == 1:
                    messagebox.showinfo(
                        self.controller.t("deck_importer"),
                        self.controller.t("deck_import_success")
                    )
                else:
                    messagebox.showinfo(
                        self.controller.t("deck_importer"),
                        f"{len(created_decks_ids)} {self.controller.t('decks_import_success')}"
                    )

        except Exception as e:
            for deck_id in reversed(created_decks_ids): # Rollback
                try:
                    delete_user_deck(deck_id)
                except Exception:
                    pass

            self.load_user_decks()
            self.treat_exception(e)

    def safe_filename(self, name):
        """Replaces invalid characters for the OS file structure"""
        name = re.sub(r'[\\/*?:"<>|]', "_", name)
        return name.strip().lower().replace(" ", "_")

    def build_deck_export_data(self, deck_id):
        deck = get_user_deck_by_id(deck_id)

        if not deck:
            return None

        _deck_id, deck_name, is_used, notes = deck

        cards = get_cards_by_user_deck(deck_id, self.controller.current_language)

        export_data = {
            "duelist": "Duelist",
            "deck_name": deck_name,
            "notes": notes or "",
            "cards": []
        }

        for card_id, card_name, quantity, *_ in cards:
            export_data["cards"].append({
                "id": card_id,
                "name": card_name,
                "quantity": quantity
            })

        return deck_name, export_data

    def export_deck(self):
        """Export selected deck to a JSON file."""
        selected_items = self.tree.selection()

        if not selected_items:
            messagebox.showwarning(
                self.controller.t("deck_exporter"),
                self.controller.t("no_decks_to_export")
            )
            return

        if len(selected_items) == 1:
            deck_id = int(selected_items[0])
            result = self.build_deck_export_data(deck_id)

            if not result:
                messagebox.showerror(
                    self.controller.t("error"),
                    self.controller.t("deck_not_found")
                )
                return

            deck_name, export_data = result
            default_filename = f"{self.safe_filename(deck_name)}.json"

            file_path = filedialog.asksaveasfilename(
                defaultextension=".json",
                filetypes=[("JSON files", "*.json")],
                initialfile=default_filename,
                title=self.controller.t("deck_exporter")
            )

            if not file_path:
                return

            try:
                with open(file_path, "w", encoding="utf-8") as f:
                    json.dump(export_data, f, ensure_ascii=False, indent=4)

                messagebox.showinfo(
                    self.controller.t("deck_exporter"),
                    self.controller.t("deck_export_success").format(path=file_path)
                )

            except Exception as e:
                messagebox.showerror(
                    self.controller.t("deck_exporter"),
                    self.controller.t("deck_export_fail").format(error=str(e))
                )

            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".zip",
            filetypes=[("ZIP files", "*.zip")],
            initialfile="custom_decks_export.zip",
            title=self.controller.t("export_deck")
        )

        if not file_path:
            return

        try:
            exported_count = 0

            with zipfile.ZipFile(file_path, "w", zipfile.ZIP_DEFLATED) as zip_file:
                for item_id in selected_items:
                    deck_id = int(item_id)
                    result = self.build_deck_export_data(deck_id)

                    if not result:
                        continue

                    deck_name, export_data = result
                    filename = f"{self.safe_filename(deck_name)}.json"

                    zip_file.writestr(filename, json.dumps(export_data, ensure_ascii=False, indent=4))

                    exported_count +=1

            messagebox.showinfo(
                self.controller.t("deck_exporter"),
                f"{exported_count} {self.controller.t('decks_export_success')}\n{file_path}"
            )

        except Exception as e:
            messagebox.showerror(
                self.controller.t("deck_exporter"),
                self.controller.t("deck_export_fail").format(error=str(e))
            )

    def return_home_screen(self):
        # This refresh_ui is here to avoid newly added decks not showing up on the count
        self.controller.get_frame("HomeFrame").refresh_ui()
        self.controller.show_frame("HomeFrame")

    def treat_exception(self, e):
        """Exceptions when creating decks.
        Also reports to the user when UNIQUE Constraint for deck name is being violated."""
        error_msg = str(e).lower()
        if "unique" in error_msg:
            messagebox.showerror(
                self.controller.t("error"),
                self.controller.t("deck_name_already_exists")
            )
        else:
            messagebox.showerror(
                self.controller.t("error"),
                self.controller.t("deck_import_failed").format(error=str(error_msg))
            )