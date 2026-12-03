"""
Keep grid text geometry predictable with an expiring, memory-only cache.
"""

from collections import OrderedDict
from collections.abc import Callable
from time import monotonic

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Pango", "1.0")
from gi.repository import Gtk, Pango


MEASUREMENT_CACHE_LIMIT = 2048
MEASUREMENT_CACHE_SECONDS = 120
GRID_NAME_LINES = 2
MINIMUM_TEXT_WIDTH = 96


class GridMeasurementCache:
    """
    Retain a bounded set of text heights without writing filenames to disk.
    """

    def __init__(self) -> None:
        self._entries: OrderedDict[tuple, tuple[float, int]] = OrderedDict()

    def prune(self) -> None:
        now = monotonic()
        for key, (expires, _height) in tuple(self._entries.items()):
            if expires <= now:
                del self._entries[key]

    def clear(self) -> None:
        self._entries.clear()

    def height(self, key: tuple, measure: Callable[[], int]) -> int:
        now = monotonic()
        entry = self._entries.get(key)
        if entry is not None and entry[0] > now:
            self._entries.move_to_end(key)
            return entry[1]
        height = measure()
        self._entries[key] = (now + MEASUREMENT_CACHE_SECONDS, height)
        self._entries.move_to_end(key)
        while len(self._entries) > MEASUREMENT_CACHE_LIMIT:
            self._entries.popitem(last=False)
        return height


class GridNameLabel(Gtk.Label):
    """
    Reserve all name lines, or measure an unabridged name at its actual width.
    """

    def __init__(self, cache: GridMeasurementCache) -> None:
        super().__init__(
            wrap=True,
            wrap_mode=Pango.WrapMode.WORD_CHAR,
            justify=Gtk.Justification.CENTER,
        )
        self._measurement_cache = cache
        self.text_width = MINIMUM_TEXT_WIDTH
        self.full_names = False
        self.set_yalign(0)

    def configure(self, icon_size: int, full_names: bool) -> None:
        self.text_width = max(MINIMUM_TEXT_WIDTH, icon_size)
        self.full_names = full_names
        self.set_lines(-1 if full_names else GRID_NAME_LINES)
        self.set_ellipsize(Pango.EllipsizeMode.NONE if full_names else Pango.EllipsizeMode.END)
        self.queue_resize()

    def do_measure(self, orientation, for_size):
        if orientation == Gtk.Orientation.HORIZONTAL:
            return self.text_width, self.text_width, -1, -1
        width = max(1, for_size if for_size >= 0 else self.text_width)
        context = self.get_pango_context()
        # A fixed-mode entry contains no filename. Full-name entries expire
        # and include font/context state so a theme or scale change is safe.
        text = self.get_text() if self.full_names else "\n".join(["Ag"] * GRID_NAME_LINES)
        key = (
            text, self.full_names, width, context.get_serial(),
            context.get_font_description().to_string(), self.get_scale_factor(),
            str(context.get_language()),
        )

        def measure() -> int:
            layout = self.create_pango_layout(text)
            layout.set_width(width * Pango.SCALE)
            layout.set_wrap(Pango.WrapMode.WORD_CHAR)
            return layout.get_pixel_size()[1]

        height = self._measurement_cache.height(key, measure)
        return height, height, -1, -1
