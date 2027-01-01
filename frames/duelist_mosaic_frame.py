import logging
import tkinter as tk

from dataclasses import dataclass
from PIL import Image, ImageTk
from time import perf_counter

from utils.search_bar import SearchBar

logger = logging.getLogger(__name__)

@dataclass(frozen=True)
class NavigationItem:
    key: str
    img_path: str
    target_frame: str
    display_count: int | None = None #How many Duel Spirits are there

class DuelistMosaicFrame(tk.Frame):
    COLUMNS = 4
    DUELISTS_PER_PAGE = 8
    CELL_WIDTH = 240
    CELL_HEIGHT = 335
    IMAGE_WIDTH = 210
    IMAGE_HEIGHT = 240
    IMAGE_MAX_SIZE = (210, 210)
    IMAGE_BACKGROUND = (235, 235, 235, 255)
    CELL_BACKGROUND = "#dcdcdc"
    CELL_BORDER_COLOR = "#b0b0b0"

    def __init__(
        self,
        parent,
        controller,
        title_key,
        search_placeholder_key,
        duelists_per_page=DUELISTS_PER_PAGE
    ):
        super().__init__(parent)

        self.controller = controller

        self.title_key = title_key
        self.search_placeholder_key = search_placeholder_key

        self.all_duelists = [] # From database
        self.duelists = [] # Final visible mosaic (DB + Navigation)

        self.search_var = tk.StringVar(master=self)
        self.last_search_text = ""

        self.current_page = 0
        self.duelists_per_page = duelists_per_page

        self._create_header()
        self._create_mosaic_container()
        self._create_footer()

    def _create_header(self):
        self.header_container = tk.Frame(self)
        self.header_container.pack(fill="x", padx=10, pady=(10, 5))

        self.title_label = tk.Label(self.header_container, font=("Arial", 16))
        self.title_label.pack(pady=(0, 10))

        self.top_bar = tk.Frame(self.header_container)
        self.top_bar.pack(fill="x")

        self.search_container = tk.Frame(self.top_bar)
        self.search_container.pack(side="left", anchor="w")

        self.search_bar = SearchBar(
            self.search_container,
            textvariable=self.search_var,
            placeholder=self.controller.t(
                self.search_placeholder_key
            ),
            on_change=self.filter_duelists,
            width=25
        )

        self.search_bar.pack(side="left")

    def _create_mosaic_container(self):
        self.container = tk.Frame(self, width=self.controller.app_width, height=505)

        self.container.pack(fill="both", expand=True)

        self.container.pack_propagate(False)

        for column in range(self.COLUMNS):
            self.container.columnconfigure(column, weight=1, uniform="col")

    def _create_footer(self):
        self.footer = tk.Frame(self)
        self.footer.pack(side="bottom", fill="x", pady=(5, 12))

        pagination_frame = tk.Frame(self.footer)
        pagination_frame.pack(anchor="center")

        self.prev_button = tk.Button(
            pagination_frame,
            text="←",
            font=("Tahoma", 12),
            width=4,
            cursor="hand2",
            command=self.prev_page
        )
        self.prev_button.pack(side="left", padx=8)

        self.page_label = tk.Label(
            pagination_frame,
            text="0 / 0",
            font=("Tahoma", 12, "bold"),
            width=10,
            anchor="center",
        )
        self.page_label.pack(side="left")

        self.next_button = tk.Button(
            pagination_frame,
            text="→",
            font=("Tahoma", 12),
            width=4,
            cursor="hand2",
            command=self.next_page
        )
        self.next_button.pack(side="left", padx=8)

    def load_duelists(self):
        """
        Must be implemented by the child frame.
        Should return:
            (id, key, img_path, media, deck_count)
        """
        raise NotImplementedError

    def get_navigation_duelists(self):
        """
        Returns virtual navigation items.

        Child frames can override this method when they need
        virtual entries such as Duel Monsters or Other Duelists.
        """

        return []

    def filter_real_duelists(self, duelists):
        """
        Hook for child frames that need additional filtering.

        DuelistsFrame, for example, overrides this method
        to filter by anime/media.
        """
        return duelists

    def on_duelist_click(self, duelist_id, duelist_key):
        """Must be implemented by the child frame."""
        raise NotImplementedError

    def reload_duelists(self):
        self.all_duelists = self.load_duelists()
        self.filter_duelists(force_refresh=True)

    def is_navigation_duelist(self, duelist):
        return isinstance(duelist, NavigationItem)

    def get_duelist_key(self, duelist):
        if self.is_navigation_duelist(duelist):
            return duelist.key

        return duelist[1]

    def get_duelist_image_path(self, duelist):
        if self.is_navigation_duelist(duelist):
            return duelist.img_path

        return duelist[2]

    def get_duelist_display_count(self, duelist):
        if self.is_navigation_duelist(duelist):
            return duelist.display_count # If duelist, return deck qty. If other, return qty of duelists inside

        return duelist[4]

    def filter_duelists(self, event=None, reset_page=False, force_refresh=False):
        search_text = self.search_bar.get_text().casefold()

        search_changed = (search_text != self.last_search_text)

        # Prevents app reloading when it triggered an out of focus because of a duelist decks window being created
        if not search_changed and not reset_page and not force_refresh:
            return

        self.last_search_text = search_text

        real_duelists = self.all_duelists.copy()
        real_duelists = self.filter_real_duelists(real_duelists)

        navigation_duelists = (self.get_navigation_duelists())
        duelists = (real_duelists + navigation_duelists)

        if search_text:
            duelists = [duelist
                        for duelist in duelists
                        if search_text in self.controller.t(self.get_duelist_key(duelist))
                        .casefold()
                        ]

        self.duelists = duelists

        if search_changed or reset_page:
            self.current_page = 0

        self.sort_duelists()
        self.render_page()

    def sort_duelists(self):
        self.duelists.sort(
            key=lambda duelist:
            self.controller.t(self.get_duelist_key(duelist)).casefold()
        )

    def render_page(self):
        debug_enabled = logger.isEnabledFor(logging.DEBUG)
        if debug_enabled:
            start_time = perf_counter()

        for widget in self.container.winfo_children():
            widget.destroy()

        total_pages = self.get_total_pages()
        self.current_page = max(0, min(self.current_page, total_pages - 1))

        start = self.current_page * self.duelists_per_page
        end = start + self.duelists_per_page

        page_duelists = self.duelists[start:end]

        if not page_duelists:
            self._render_empty_state()
        else:
            for index, duelist in enumerate(page_duelists):
                row, col = divmod(index, 4)
                self.render_duelist(duelist,row,col)

        self.update_pagination()

        if debug_enabled:
            elapsed = (perf_counter() - start_time) * 1000
            logger.debug(
                "%s | Page %d | %d duelists rendered in %.2f ms",
                type(self).__name__,
                self.current_page + 1,
                len(page_duelists),
                elapsed
            )

    def _load_duelist_image(self, img_path: str) -> ImageTk.PhotoImage:
        debug_enabled = logger.isEnabledFor(logging.DEBUG)

        if debug_enabled:
            start = perf_counter()

        with Image.open(img_path) as source:
            img = source.convert("RGBA")

        img.thumbnail((self.IMAGE_MAX_SIZE), Image.LANCZOS)

        background = Image.new("RGBA",(self.IMAGE_WIDTH, self.IMAGE_HEIGHT),self.IMAGE_BACKGROUND)

        x = (self.IMAGE_WIDTH - img.width) // 2
        y = (self.IMAGE_HEIGHT - img.height) // 2

        background.paste(img, (x,y), img)
        tk_img = ImageTk.PhotoImage(background, master=self)

        if debug_enabled:
            elapsed = (perf_counter() - start) * 1000
            logger.debug("Duelist image '%s' loaded in %.2f ms", img_path, elapsed)

        return tk_img

    def render_duelist(self,duelist,row,col):

        duelist_key = self.get_duelist_key(duelist)
        img_path = self.get_duelist_image_path(duelist)
        display_count = self.get_duelist_display_count(duelist)

        tk_img = self._load_duelist_image(img_path)

        cell = tk.Frame(
            self.container,
            width=self.CELL_WIDTH,
            height=self.CELL_HEIGHT,
            bg=self.CELL_BACKGROUND,
            highlightbackground=self.CELL_BORDER_COLOR,
            highlightthickness=1,
            cursor="hand2"
        )
        cell.grid(row=row,column=col, padx=25,pady=10,sticky="n")
        cell.grid_propagate(False)

        duelist_button = tk.Button(
            cell,
            image=tk_img,
            command=lambda d = duelist: self.handle_duelist_click(d),
            cursor="hand2"
        )

        duelist_button.image = tk_img
        duelist_button.pack()

        display_name = self.controller.t(duelist_key)
        if display_count is not None:
            label_text = (f"{display_name}\n"
                          f"({display_count})")
        else:
            label_text = display_name

        name_label = tk.Label(
            cell,
            text=label_text,
            font=("Arial", 15),
            wraplength=self.CELL_WIDTH - 20,
            height=4,
            justify="center",
            cursor="hand2"
        )
        name_label.pack(fill="x")

        def on_click(event):
            self.handle_duelist_click(duelist)

        cell.bind("<Button-1>", on_click)
        name_label.bind("<Button-1>", on_click)

    def handle_duelist_click(self, duelist):
        if self.is_navigation_duelist(duelist):
            self.controller.show_frame(duelist.target_frame)
            return

        duelist_id = duelist[0]
        duelist_key = duelist[1]

        self.on_duelist_click(duelist_id, duelist_key)

    def get_total_pages(self):
        if not self.duelists:
            return 1

        return(len(self.duelists) + self.duelists_per_page - 1) // self.duelists_per_page

    def update_pagination(self):
        total_pages = self.get_total_pages()
        if self.duelists:
            page_text = f"{self.current_page + 1} / {total_pages}"
        else:
            page_text = "0 / 0"

        self.page_label.config(text=page_text)

        state = "normal" if total_pages > 1 else "disabled"

        self.prev_button.config(state=state)
        self.next_button.config(state=state)

    def next_page(self):
        total_pages = self.get_total_pages()
        if total_pages <= 1:
            return

        self.current_page = (self.current_page + 1) % total_pages
        self.render_page()

    def prev_page(self):
        total_pages = self.get_total_pages()
        if total_pages <= 1:
            return

        self.current_page = (self.current_page - 1) % total_pages
        self.render_page()

    def _render_empty_state(self):
        empty_label = tk.Label(
            self.container,
            text=self.controller.t("no_duelist_found"),
            font=("Tahoma", 14),
            fg="#666666",
        )
        empty_label.grid(row=0, column=0, columnspan=self.COLUMNS, pady=40)

    def refresh_ui(self):
        self.title_label.config(text=self.controller.t(self.title_key))

        self.search_bar.placeholder = (self.controller.t(self.search_placeholder_key))

        if self.search_bar.placeholder_active:
            self.search_bar.set_placeholder()

        self.filter_duelists(force_refresh=True)