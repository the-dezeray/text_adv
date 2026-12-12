"""Presentation settings, persisted alongside the rest of the game config."""

from __future__ import annotations

from typing import Any

from terma.util.file_handler import load_yaml_file, write_yaml_file
from terma.util.logger import logger
from terma.util.paths import asset

CONFIG_FILE = asset("config", "config.yaml")

READING_WIDTHS = (60, 68, 76, 84)
IMAGE_BACKENDS = ("auto", "blocks", "native")
_IMAGE_BACKEND_VALUES = {"auto", "blocks", "native", "tgp", "sixel"}

DEFAULT_SETTINGS: dict[str, Any] = {
    "mute": False,
    "volume": 1.0,
    "music_volume": 0.5,
    "vim_keys": True,
    "reading_width": 76,
    "key_hints": True,
    "show_images": True,
    "image_backend": "auto",
}


def _image_backend(value: Any) -> str:
    text = str(value).strip().lower()
    return text if text in _IMAGE_BACKEND_VALUES else str(DEFAULT_SETTINGS["image_backend"])


def _clamp_volume(value: Any, default: float = 1.0) -> float:
    try:
        volume = float(value)
    except (TypeError, ValueError):
        return default
    # The legacy config used 1 for 100 %, so values in [0, 1] are fractions.
    return max(0.0, min(1.0, volume))


def _nearest_width(value: Any) -> int:
    try:
        width = int(value)
    except (TypeError, ValueError):
        return int(DEFAULT_SETTINGS["reading_width"])
    return min(READING_WIDTHS, key=lambda candidate: abs(candidate - width))


def _load_config() -> dict[str, Any]:
    try:
        config = load_yaml_file(CONFIG_FILE)
    except Exception as error:  # pragma: no cover - defensive
        logger.error(f"Could not read settings: {error}")
        return {}
    return config or {}


def load_settings() -> dict[str, Any]:
    """Read settings, falling back to safe defaults for older configs."""
    config = _load_config()
    stored = config.get("settings") or {}
    vim = config.get("vim") or {}
    return {
        "mute": bool(stored.get("mute", DEFAULT_SETTINGS["mute"])),
        "volume": _clamp_volume(
            stored.get("volume", DEFAULT_SETTINGS["volume"]),
            DEFAULT_SETTINGS["volume"],
        ),
        "music_volume": _clamp_volume(
            stored.get("music_volume", DEFAULT_SETTINGS["music_volume"]),
            DEFAULT_SETTINGS["music_volume"],
        ),
        "vim_keys": bool(
            stored.get("vim_keys", vim.get("enabled", DEFAULT_SETTINGS["vim_keys"]))
        ),
        "reading_width": _nearest_width(
            stored.get("reading_width", DEFAULT_SETTINGS["reading_width"])
        ),
        "key_hints": bool(stored.get("key_hints", DEFAULT_SETTINGS["key_hints"])),
        "show_images": bool(
            stored.get("show_images", DEFAULT_SETTINGS["show_images"])
        ),
        "image_backend": _image_backend(
            stored.get("image_backend", DEFAULT_SETTINGS["image_backend"])
        ),
    }


def save_settings(settings: dict[str, Any]) -> None:
    """Merge presentation settings back into the game config."""
    config = _load_config()
    stored = dict(config.get("settings") or {})
    stored.update(
        {
            "mute": bool(settings.get("mute", DEFAULT_SETTINGS["mute"])),
            "volume": _clamp_volume(
                settings.get("volume", DEFAULT_SETTINGS["volume"]),
                DEFAULT_SETTINGS["volume"],
            ),
            "music_volume": _clamp_volume(
                settings.get("music_volume", DEFAULT_SETTINGS["music_volume"]),
                DEFAULT_SETTINGS["music_volume"],
            ),
            "vim_keys": bool(settings.get("vim_keys", DEFAULT_SETTINGS["vim_keys"])),
            "reading_width": _nearest_width(
                settings.get("reading_width", DEFAULT_SETTINGS["reading_width"])
            ),
            "key_hints": bool(settings.get("key_hints", DEFAULT_SETTINGS["key_hints"])),
            "show_images": bool(
                settings.get("show_images", DEFAULT_SETTINGS["show_images"])
            ),
            "image_backend": _image_backend(
                settings.get("image_backend", DEFAULT_SETTINGS["image_backend"])
            ),
        }
    )
    config["settings"] = stored
    # Keep the legacy vim block honest so older code sees the same value.
    vim = dict(config.get("vim") or {})
    vim["enabled"] = stored["vim_keys"]
    config["vim"] = vim
    write_yaml_file(str(CONFIG_FILE), config)


def reset_settings() -> dict[str, Any]:
    return dict(DEFAULT_SETTINGS)
