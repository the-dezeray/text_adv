"""Image asset resolution and rendering for the Textual UI.

Native Sixel/TGP output is used when the terminal supports it; otherwise the
image is drawn as ``rich-pixels`` block art. This module deliberately has no
Textual imports. The UI layer uses ``terma.app.widgets.picture.Picture``,
which calls into these helpers.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

from terma.util.logger import logger
from terma.util.paths import asset

IMAGE_ROOT = asset("images")
IMAGE_EXTENSIONS = (".png", ".webp", ".jpg", ".jpeg", ".gif", ".bmp")
IMAGE_DIRS = ("story", "enemies", "items", "weapons", "ui")
DISABLED_VALUES = {"0", "off", "false", "no", "none"}

# Renderers that draw block glyphs rather than native terminal pixels.
BLOCK_BACKENDS = {"blocks", "richpixels", "halfcell", "unicode"}
NATIVE_BACKENDS = {"native", "auto", "tgp", "kitty", "sixel"}

# Resolved once by ``configure_image_backend`` before Textual starts, because
# the terminal probe must own stdin. ``None`` means "use rich-pixels blocks".
_native_renderer: object | None = None
_native_name: str | None = None


def configured_backend() -> str:
    """Return the backend chosen at startup (``blocks`` when native is off)."""
    return _native_name or "blocks"


def configure_image_backend(settings: dict[str, Any] | None = None) -> str:
    """Probe the terminal for native graphics support, once, before Textual runs.

    ``textual-image`` performs a real Kitty/Sixel capability query instead of
    guessing from ``TERM_PROGRAM``. The result is cached in this module for
    the session.

    Returns the selected backend name: ``off``, ``blocks``, ``sixel`` or
    ``tgp``.
    """
    global _native_renderer, _native_name
    _native_renderer = None
    _native_name = None

    if not images_enabled(settings):
        return "off"

    requested = _requested_backend(settings)
    if requested in BLOCK_BACKENDS:
        return "blocks"

    try:
        from textual_image import renderable as native
    except Exception as error:  # pragma: no cover - optional dependency
        logger.info("Native image backend unavailable: %s", error)
        return "blocks"

    selected = _select_native(native, requested)
    if selected is None:
        logger.info("No native graphics protocol detected; using block art")
        return "blocks"

    _native_renderer, _native_name = selected
    logger.info("Image backend: %s", _native_name)
    return _native_name


def _requested_backend(settings: dict[str, Any] | None) -> str:
    env = os.environ.get("TERMA_IMAGE_BACKEND", "").strip().lower()
    stored = str((settings or {}).get("image_backend", "auto")).strip().lower()
    value = env or stored or "auto"
    return value if value in NATIVE_BACKENDS | BLOCK_BACKENDS else "auto"


def _select_native(native: object, requested: str) -> tuple[object, str] | None:
    """Map a backend request to a textual-image renderable class."""
    sixel = getattr(native, "SixelImage", None)
    tgp = getattr(native, "TGPImage", None)
    auto = getattr(native, "Image", None)

    if requested == "sixel":
        return (sixel, "sixel") if sixel is not None else None
    if requested in {"tgp", "kitty"}:
        return (tgp, "tgp") if tgp is not None else None
    if requested == "native":
        # Prefer whatever textual-image auto-detected.
        if auto is sixel or auto is tgp:
            return (auto, "sixel" if auto is sixel else "tgp")
        return None
    # auto: only upgrade when a real graphics protocol was detected.
    if auto is sixel:
        return sixel, "sixel"
    if auto is tgp:
        return tgp, "tgp"
    return None


def native_backend_name() -> str | None:
    """Return ``sixel``/``tgp`` when native rendering is active."""
    return _native_name


def images_enabled(settings: dict[str, Any] | None = None) -> bool:
    """Return whether image rendering is enabled for this session.

    ``TERMA_IMAGES=off`` is the runtime override used by ``--no-images`` and
    headless tests. ``settings["show_images"]`` is the persisted preference.
    """
    if os.environ.get("TERMA_IMAGES", "").strip().lower() in DISABLED_VALUES:
        return False
    if settings is not None and not bool(settings.get("show_images", True)):
        return False
    return True


def _with_extensions(name: str) -> list[Path]:
    path = Path(name)
    if path.suffix:
        return [path]
    return [path.with_suffix(extension) for extension in IMAGE_EXTENSIONS]


def _within_root(path: Path) -> bool:
    try:
        path.resolve().relative_to(IMAGE_ROOT.resolve())
    except (OSError, ValueError):
        return False
    return True


def resolve_image(source: object, *, kind: str | None = None) -> Path | None:
    """Resolve an image id or asset-relative path to a real file.

    Resolution order:

    1. an explicit path relative to ``assets/images`` (e.g. ``story/awakening``)
    2. the kind directory (``items``, ``weapons``, ``story`` ...)
    3. the images root
    4. the other image directories

    Files outside ``assets/images`` are rejected so story data cannot escape
    the asset tree.
    """
    if source is None:
        return None

    text = str(source).strip()
    if not text:
        return None

    raw = Path(text)
    if raw.is_absolute():
        candidates = [raw]
    else:
        names = _with_extensions(text)
        candidates = []
        if raw.parent != Path("."):
            candidates.extend(IMAGE_ROOT / name for name in names)

        directories: list[str] = []
        if kind:
            directories.append(kind)
        directories.extend(
            directory for directory in IMAGE_DIRS if directory != kind
        )

        for directory in directories:
            for name in names:
                candidates.append(IMAGE_ROOT / directory / name)
        candidates.extend(IMAGE_ROOT / name for name in names)

        # A source like ``story/awakening`` may also be looked up by basename
        # in the kind directory if the explicit path is absent.
        if raw.parent != Path(".") and kind:
            candidates.extend(IMAGE_ROOT / kind / name.name for name in names)

    seen: set[Path] = set()
    for candidate in candidates:
        try:
            resolved = candidate.resolve()
        except OSError:
            continue
        if resolved in seen:
            continue
        seen.add(resolved)
        if not resolved.is_file():
            continue
        if not _within_root(resolved):
            logger.warning("Refusing image outside assets/images: %s", resolved)
            continue
        return resolved
    return None


def fit_cells(path: Path, max_width: int, max_height: int) -> tuple[int, int] | None:
    """Fit an image to a cell box while preserving its visual aspect ratio.

    A terminal cell is roughly twice as tall as it is wide, so an image of
    ``W x H`` pixels fits a cell box of ``w x h`` when ``w / (h * 2) == W / H``.
    """
    try:
        from PIL import Image

        with Image.open(path) as image:
            pixel_width, pixel_height = image.size
    except Exception as error:  # pragma: no cover - defensive
        logger.warning("Could not read image %s: %s", path, error)
        return None

    if pixel_width <= 0 or pixel_height <= 0:
        return None

    max_width = max(1, int(max_width))
    max_height = max(1, int(max_height))
    scale = min(max_width / pixel_width, (max_height * 2) / pixel_height)
    width = max(1, min(max_width, int(round(pixel_width * scale))))
    height = max(1, min(max_height, int(round(pixel_height * scale / 2))))
    return width, height


@lru_cache(maxsize=64)
def _render_cached(
    path: str, mtime_ns: int, cell_width: int, cell_height: int
) -> object | None:
    """Render and cache a block-art image. ``mtime_ns`` invalidates changes.

    ``rich-pixels`` always resizes with nearest-neighbour, which is right for
    pixel-art sprites but turns detailed art into aliased noise when it is
    downscaled many times. Pre-scale large images with LANCZOS instead, then
    hand the already-sized image to ``rich-pixels`` so it does not resize
    again.
    """
    try:
        from PIL import Image
        from rich_pixels import Pixels

        # Half-cell rendering consumes two image rows per text row.
        target = (max(1, cell_width), max(2, cell_height * 2))
        with Image.open(path) as source:
            image = source.convert("RGBA")
            scale = min(image.width / target[0], image.height / target[1])
            resample = (
                Image.Resampling.LANCZOS
                if scale >= 2
                else Image.Resampling.NEAREST
            )
            image = image.resize(target, resample)
        return Pixels.from_image(image)
    except Exception as error:  # pragma: no cover - defensive
        logger.warning("Could not render image %s: %s", path, error)
        return None


def render_pixels(path: Path, cells: tuple[int, int]) -> object | None:
    """Render a resolved image to a ``rich_pixels.Pixels`` object."""
    try:
        mtime_ns = path.stat().st_mtime_ns
    except OSError as error:
        logger.warning("Could not stat image %s: %s", path, error)
        return None
    return _render_cached(str(path), mtime_ns, cells[0], cells[1])


def render_native(path: Path, cells: tuple[int, int]) -> object | None:
    """Render with the detected Sixel/TGP protocol, or return ``None``."""
    if _native_renderer is None:
        return None
    try:
        return _native_renderer(  # type: ignore[operator]
            str(path),
            width=max(1, cells[0]),
            height=max(1, cells[1]),
        )
    except Exception as error:  # pragma: no cover - terminal specific
        logger.warning("Native image render failed for %s: %s", path, error)
        return None


def render_picture(
    path: Path, cells: tuple[int, int], *, native: bool = True
) -> object | None:
    """Render using native graphics when available, else block art."""
    if native:
        rendered = render_native(path, cells)
        if rendered is not None:
            return rendered
    return render_pixels(path, cells)


def render_image(
    source: object,
    *,
    kind: str | None = None,
    cells: tuple[int, int] | None = None,
    max_width: int = 40,
    max_height: int = 12,
) -> tuple[object, tuple[int, int]] | None:
    """Resolve and render an image, returning ``(pixels, cells)``."""
    path = resolve_image(source, kind=kind)
    if path is None:
        return None

    target = cells or fit_cells(path, max_width, max_height)
    if target is None:
        return None

    pixels = render_picture(path, target)
    if pixels is None:
        return None
    return pixels, target


def item_image_source(item: object) -> tuple[object | None, str | None]:
    """Return ``(source, kind)`` for an item or weapon."""
    source = getattr(item, "img", None) or getattr(item, "image", None)
    if not source:
        return None, None
    kind = "weapons" if getattr(item, "type", None) == "weapon" else "items"
    return source, kind


def clear_cache() -> None:
    """Clear rendered-image cache (used by tests and settings changes)."""
    _render_cached.cache_clear()


def reset_image_backend() -> None:
    """Forget the backend chosen at startup (used by tests)."""
    global _native_renderer, _native_name
    _native_renderer = None
    _native_name = None
