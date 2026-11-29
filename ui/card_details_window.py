import tkinter as tk

from config import CARD_WIDTH, CARD_HEIGHT
from database.queries import get_card_details
from utils.screen_utils import center_screen
from ui.link_markers import LinkMarkers

class CardDetailsWindow(tk.Toplevel):
    WINDOW_WIDTH = 560
    CONTENT_PADDING = 12

    def __init__(self, controller, card_id: int):
        """Controls window that is displayed when "show cards details" button is pressed. Since the button is disabled when
        there's no TCG correspondence, no need to check here if card exists in the API or not."""
        super().__init__(controller)
        self.withdraw()

        self.controller = controller
        self.card_id = card_id
        self.tk_image = None
        self.image_handler = controller.image_handler
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self.resizable(False, False)

        self.name_label = tk.Label(
            self,
            font=("Arial", 16, "bold"),
            wraplength=self.WINDOW_WIDTH - 2 * self.CONTENT_PADDING,
            justify="center"
        )

        self.name_label.pack(pady=(10, 6), padx=self.CONTENT_PADDING, fill="x")

        self.subtitle_label = tk.Label(self, font=("Tahoma", 11))
        self.subtitle_label.pack(pady=(0, 6))

        img_container = tk.Frame(self, width=CARD_WIDTH, height=CARD_HEIGHT)
        img_container.pack(pady=(0, 8))
        img_container.pack_propagate(False)

        self.image_label = tk.Label(img_container, text="", anchor="center")
        self.image_label.pack(fill="both", expand=True)

        self.card_info_frame = tk.Frame(self)
        self.card_info_frame.pack(fill="x", padx=self.CONTENT_PADDING, pady=(4, 10))

        self.card_id_label = tk.Label(self.card_info_frame, font=("Tahoma", 10), fg="#666666")
        self.card_id_label.pack(side="left")

        self.copy_id_button = tk.Button(
            self.card_info_frame,
            font=("Tahoma", 10),
            command=self.copy_card_id,
            cursor="hand2"
        )

        self.copy_id_button.pack(side="right")

        self.type_label = tk.Label(self, font=("Tahoma", 11, "bold"), anchor="w", justify="left")
        self.type_label.pack(fill="x", padx=self.CONTENT_PADDING, pady=(0,4))

        self.pendulum_label = tk.Label(self, font=("Tahoma", 11, "bold"), fg="#245a9b", justify="center")

        self.description_label = tk.Label(
            self,
            wraplength=self.WINDOW_WIDTH - 2 * self.CONTENT_PADDING,
            justify="left",
            anchor="w",
            font=("Tahoma", 12)
        )

        self.description_label.pack(padx=self.CONTENT_PADDING, pady=(0, 12), fill="x")

        self.copy_description_button = tk.Button(
            self,
            text=self.controller.t("copy_description"),
            font=("Tahoma", 11),
            command=self.copy_description,
            cursor="hand2"
        )

        self.copy_description_button.pack(anchor="e", padx=self.CONTENT_PADDING, pady=(0,10))

        self.stats_label = tk.Label(self, font=("Arial", 12, "bold"), anchor="e", justify="right")
        self.stats_label.pack(fill="x", padx=self.CONTENT_PADDING, pady=(0,10))

        self.link_markers_widget = LinkMarkers(self)

        self._copy_after_ids = {}
        self.refresh_ui()
        center_screen(self, width=self.WINDOW_WIDTH)
        self.deiconify()

    def _format_type_line(self, card_type, race):

        if (not card_type or "Spell" in card_type or "Trap" in card_type or "Skill Card" in card_type):
            return ""

        subtype = card_type.replace("Monster", "").strip()

        parts = []

        if race:
            parts.append(self.controller.t(race))

        if subtype:
            parts.append(self.controller.t(subtype))

        return f"[{'/'.join(parts)}]"

    def _format_stats(self, card_type: str, atk: int | None, defense: int | None, linkval = None) -> str:
        """Format stats according to card type."""
        # Magic/Trap/Skill cards don't have ATK or DEF
        # Link cards don't have DEF
        # Some Egyptian Gods cards have ??? as ATK and DEF, this is already normalized when seeding cards

        if not card_type:
            return ""

        is_spell = "Spell" in card_type
        is_trap = "Trap" in card_type
        is_link = "Link" in card_type
        is_skill = "Skill Card" in card_type

        if is_spell or is_trap or is_skill:
            return ""

        atk_text = "???" if atk is None else str(atk)

        if is_link:
            return f"ATK: {atk_text} | LINK-{linkval}" if linkval else f"ATK: {atk_text}"

        def_text = "???" if defense is None else str(defense)
        return f"ATK: {atk_text} | DEF: {def_text}"

    def refresh_ui(self):
        lang = self.controller.current_language
        row = get_card_details(self.card_id, lang)

        (
            card_id,
            name,
            description,
            card_type,
            readable_type,
            race,
            attribute,
            atk,
            defense,
            level,
            scale,
            linkval,
            linkmarkers
        ) = row

        self.title(name)

        self.name_label.config(text=name)

        subtitle = self._format_subtitle(attribute, level, card_type, race)
        self.subtitle_label.config(text=subtitle)

        self.image_label.config(image="")
        self.image_handler.load_async(
            self,
            card_id,
            self._on_image_loaded
        )

        self.card_id_label.config(text=f"ID: {self.formatted_card_id}")
        self.copy_id_button.config(text=self.controller.t("copy_id"))

        type_line = self._format_type_line(card_type, race)
        if type_line:
            self.type_label.config(text=type_line)

            self.type_label.pack(before=self.description_label, fill="x", padx=self.CONTENT_PADDING, pady=(0,4))
        else:
            self.type_label.pack_forget()

        self.description_label.config(text=description)
        self.copy_description_button.config(text=self.controller.t("copy_description"))

        stats = self._format_stats(card_type, atk, defense, linkval)
        if stats:
            self.stats_label.config(text=stats)
            self.stats_label.pack(fill="x", padx=self.CONTENT_PADDING, pady=(0,10))
        else:
            self.stats_label.pack_forget()

        self._update_pendulum_scale(card_type, scale)
        self._update_link_markers(card_type, linkmarkers)

    def _format_subtitle(self, attribute, level, card_type, race):
        parts = []

        if attribute:
            parts.append(self.controller.t(attribute))

        if level is not None and "Link" not in card_type:
            if "XYZ" in card_type.upper():
                parts.append(f"{self.controller.t('rank')}: {level}")
            else:
                parts.append(f"{level}⭐")

        if "Spell" in card_type or "Trap" in card_type or "Skill Card" in card_type:
            parts.append(self.controller.t(card_type))
            if race:
                parts.append(self.controller.t(race)) #Continuous, quick-play, etc.

        return " | ".join(parts)

    @property
    def formatted_card_id(self) -> str:
        return f"{self.card_id:08d}" #For cards with 0 on the start

    def _on_image_loaded(self, card_id, tk_img):
        if not self.winfo_exists():
            return

        if card_id != self.card_id:
            return

        if tk_img is None:
            tk_img = self.image_handler.get_placeholder(CARD_WIDTH, CARD_HEIGHT)

        self.tk_image = tk_img
        self.image_label.config(image=self.tk_image, text="")

    def _on_close(self):
        for after_id in self._copy_after_ids.values():
            self.after_cancel(after_id)

        self._copy_after_ids.clear()
        self.tk_image = None
        self.destroy()

    def _copy_to_clipboard(self, value: str, button: tk.Button, copied_key: str, original_key: str) -> None:
        """Reuses for ID and description. The key indicates what's copied"""
        if not value:
            return

        self.clipboard_clear()
        self.clipboard_append(value)

        button.config(text=self.controller.t(copied_key), state="disabled")

        previous_after_id = self._copy_after_ids.pop(button, None)
        if previous_after_id is not None:
            self.after_cancel(previous_after_id)

        self._copy_after_ids[button] = self.after(2000, lambda: self._restore_copy_button(button, original_key))

    def _restore_copy_button(self, button: tk.Button, original_key: str) -> None:
        self._copy_after_ids.pop(button, None)

        if not button.winfo_exists():
            return

        button.config(text=self.controller.t(original_key), state="normal")

    def copy_description(self) -> None:

        self._copy_to_clipboard(
            value=self.description_label.cget("text"),
            button=self.copy_description_button,
            copied_key="description_copied",
            original_key="copy_description",
        )

    def copy_card_id(self) -> None:
        self._copy_to_clipboard(
            value=self.formatted_card_id,
            button=self.copy_id_button,
            copied_key="id_copied",
            original_key="copy_id"
        )

    def _update_pendulum_scale(self, card_type, scale):
        if "Pendulum" not in card_type or scale is None:
            self.pendulum_label.pack_forget()
            return

        self.pendulum_label.config(text=f"{self.controller.t('pendulum_scale')}: {scale}")
        self.pendulum_label.pack(before=self.description_label, fill="x", padx=self.CONTENT_PADDING, pady=(0 ,8))

    def _update_link_markers(self, card_type: str, linkmarkers: str | None) -> None:
        if not card_type or "Link" not in card_type:
            self.link_markers_widget.pack_forget()
            return

        markers = [marker.strip() for marker in (linkmarkers or "").split(",") if marker.strip()]
        self.link_markers_widget.set_markers(markers)
        self.link_markers_widget.pack(before=self.type_label, pady=(4, 8))
