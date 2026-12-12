"""A cached image widget backed by ``rich-pixels``.

The widget re-renders only when the source or the target cell size changes, so
story redraws and key presses do not repeatedly decode images.
"""

from __future__ import annotations

from pathlib import Path

from rich.text import Text
from textual.widgets import Static

from terma.app.media import fit_cells, render_picture, resolve_image
from terma.app.theme import DIM


class Picture(Static):
    """A Static widget that renders a PNG/WebP/etc. as half-cell pixels."""

    DEFAULT_CSS = """
    Picture {
        width: auto;
        height: auto;
        display: none;
    }
    """

    def __init__(
        self,
        source: object | None = None,
        *,
        kind: str | None = None,
        cells: tuple[int, int] | None = None,
        max_width: int | None = None,
        max_height: int = 12,
        alt: str = "",
        native: bool = True,
        name: str | None = None,
        id: str | None = None,
        classes: str | None = None,
    ) -> None:
        super().__init__(name=name, id=id, classes=classes)
        self._source = source
        self._kind = kind
        self._fixed_cells = cells
        self._max_width = max_width
        self._max_height = max_height
        self._alt = alt
        self._native = native
        self._enabled = True
        self._last_key: tuple[str, int, int, int] | None = None
        self.display = False

    # -- public API ----------------------------------------------------

    def set_source(
        self,
        source: object | None,
        *,
        kind: str | None = None,
        alt: str | None = None,
        enabled: bool | None = None,
    ) -> None:
        """Point the widget at a new asset and refresh it."""
        changed = source != self._source or kind != self._kind
        self._source = source
        if kind is not None:
            self._kind = kind
        if alt is not None:
            self._alt = alt
        if enabled is not None:
            self._enabled = bool(enabled)
        if changed:
            self._last_key = None
        self._refresh_image()

    def set_enabled(self, enabled: bool) -> None:
        """Enable/disable rendering without changing the source."""
        if bool(enabled) == self._enabled:
            return
        self._enabled = bool(enabled)
        self._last_key = None
        self._refresh_image()

    # -- lifecycle -----------------------------------------------------

    def on_mount(self) -> None:
        # Layout has not necessarily assigned a content width during on_mount.
        self.call_after_refresh(self._refresh_image)

    def on_resize(self) -> None:
        self._refresh_image()

    # -- rendering -----------------------------------------------------

    def _target_cells(self, path: Path) -> tuple[int, int] | None:
        if self._fixed_cells:
            return self._fixed_cells
        width = self.content_region.width or self.size.width or self._max_width or 40
        if self._max_width:
            width = min(width, self._max_width)
        return fit_cells(path, width, self._max_height)

    def _refresh_image(self) -> None:
        if not self._enabled or not self._source:
            self._hide()
            return

        path = resolve_image(self._source, kind=self._kind)
        if path is None:
            self._show_alt()
            return

        cells = self._target_cells(path)
        if cells is None:
            self._show_alt()
            return

        try:
            mtime_ns = path.stat().st_mtime_ns
        except OSError:
            self._show_alt()
            return

        key = (str(path), mtime_ns, cells[0], cells[1])
        if key == self._last_key:
            return

        pixels = render_picture(path, cells, native=self._native)
        if pixels is None:
            self._show_alt()
            return

        self._last_key = key
        self.styles.width = cells[0]
        self.styles.height = cells[1]
        self.display = True
        self.update(pixels)

    def _hide(self) -> None:
        self._last_key = None
        self.display = False
        self.update("")

    def _show_alt(self) -> None:
        self._last_key = None
        if not self._alt:
            self._hide()
            return
        self.styles.width = "auto"
        self.styles.height = "auto"
        self.display = True
        self.update(Text(self._alt, style=DIM))


class Icon(Picture):
    """A small fixed-size item/weapon icon."""

    def __init__(
        self,
        source: object | None = None,
        *,
        kind: str | None = None,
        size: tuple[int, int] = (16, 8),
        alt: str = "",
        name: str | None = None,
        id: str | None = None,
        classes: str | None = None,
    ) -> None:
        super().__init__(
            source,
            kind=kind,
            cells=size,
            alt=alt,
            native=False,
            name=name,
            id=id,
            classes=classes,
        )
