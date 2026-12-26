import logging
import tkinter as tk

from time import perf_counter

logger = logging.getLogger(__name__)

class FrameManager:
    "Registers, creates and manages application frames on demand"

    def __init__(self, container, controller):
        self.container = container
        self.controller = controller

        self.registry: dict[str, type[tk.Frame]] = {}
        self.instances: dict[str, tk.Frame] = {}

        self.current_frame_name: str | None = None

    def register(self, frame_class: type[tk.Frame]):
        """Registers frame class without instantiating"""
        self.registry[frame_class.__name__] = frame_class

    def register_many(self, *frame_classes):
        for frame_class in frame_classes:
            self.register(frame_class)

    def get_frame(self, name: str) -> tk.Frame:
        if name not in self.instances:
            self.instances[name] = self._create_frame(name)

        return self.instances[name]

    def _create_frame(self, name: str) -> tk.Frame:
        if name not in self.registry:
            raise KeyError(f"Frame '{name}' not registered")

        debug_enabled = logger.isEnabledFor(logging.DEBUG)
        if debug_enabled:
            start = perf_counter()

        frame_class = self.registry[name]
        frame = frame_class(self.container, self.controller)
        frame.grid(row=0, column=0, sticky="nsew")

        if debug_enabled:
            elapsed = (perf_counter() - start) * 1000
            logger.debug("Frame %s initialized in %.2f ms", name, elapsed)

        return frame

    def show_frame(self, name: str):
        frame = self.get_frame(name)
        frame.tkraise()
        self.current_frame_name = name

    def is_initialized(self, name: str) -> bool:
        return name in self.instances

    def get_initialized_frames(self):
        return tuple(self.instances.values())