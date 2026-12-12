"""Settings: a short, keyboard-editable list that persists to config.yaml."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Container
from textual.screen import Screen
from textual.widgets import Static

from terma.app.settings import IMAGE_BACKENDS, READING_WIDTHS, reset_settings
from terma.app.theme import DIM, FAINT, GREEN, TEXT, clip, hints

ROWS = (
    ("mute", "sound"),
    ("volume", "effects volume"),
    ("music_volume", "music volume"),
    ("reading_width", "reading width"),
    ("vim_keys", "vim keys"),
    ("key_hints", "key hints"),
    ("show_images", "images"),
    ("image_backend", "image renderer"),
)

DESCRIPTIONS = {
    "mute": "mute or enable audio cues.",
    "volume": "sound effect level; use left / right to adjust.",
    "music_volume": "background music level; use left / right to adjust.",
    "reading_width": "width of the story column; use left / right to adjust.",
    "vim_keys": "j / k move the cursor when this is on.",
    "key_hints": "show the dim key legend at the bottom of screens.",
    "show_images": "show item icons and story illustrations when available.",
    "image_backend": "auto picks native graphics when the terminal supports it; restart to apply.",
}


class SettingsScreen(Screen[None]):
    """Small settings list; every change is written back to disk."""

    BINDINGS = [
        Binding("escape", "close", "Close"),
        Binding("up", "previous", "Previous", show=False),
        Binding("k", "previous", "Previous", show=False),
        Binding("down", "next", "Next", show=False),
        Binding("j", "next", "Next", show=False),
        Binding("left", "decrease", "Decrease", show=False),
        Binding("h", "decrease", "Decrease", show=False),
        Binding("right", "increase", "Increase", show=False),
        Binding("l", "increase", "Increase", show=False),
        Binding("enter", "activate", "Change"),
        Binding("space", "activate", "Change", show=False),
        Binding("r", "reset", "Reset"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._selected = 0
        self._feedback = ""
        self._loaded = False

    def compose(self) -> ComposeResult:
        with Container(id="settings-stage", classes="stage narrow document"):
            yield Static(id="settings-header")
            yield Static(id="settings-list")
            yield Static(id="settings-detail")
            yield Static(id="settings-feedback")
            yield Static(
                hints(
                    ("↑↓", "move"),
                    ("←→", "adjust"),
                    ("r", "reset"),
                    ("esc", "back"),
                ),
                id="settings-keys",
            )

    def on_mount(self) -> None:
        self._loaded = True
        self._refresh_view()

    def on_resize(self) -> None:
        if self._loaded:
            self._refresh_view()

    # -- data ----------------------------------------------------------

    @property
    def _settings(self) -> dict:
        return self.app.settings

    def _value(self, key: str) -> str:
        if key == "mute":
            return "off" if self._settings.get("mute") else "on"
        if key == "volume":
            return f"{round(float(self._settings.get('volume', 1.0)) * 100)}%"
        if key == "music_volume":
            return f"{round(float(self._settings.get('music_volume', 0.5)) * 100)}%"
        if key == "reading_width":
            return str(self._settings.get("reading_width", 76))
        if key == "vim_keys":
            return "on" if self._settings.get("vim_keys", True) else "off"
        if key == "show_images":
            return "on" if self._settings.get("show_images", True) else "off"
        if key == "image_backend":
            stored = str(self._settings.get("image_backend", "auto"))
            return "native" if stored in {"tgp", "sixel", "native"} else stored
        return "on" if self._settings.get("key_hints", True) else "off"

    def _value_style(self, key: str) -> str:
        if key in {"volume", "music_volume", "reading_width", "image_backend"}:
            return TEXT
        value = self._value(key)
        return GREEN if value == "on" else DIM

    # -- rendering -----------------------------------------------------

    def _refresh_view(self) -> None:
        header = self.query_one("#settings-header", Static)
        listing = self.query_one("#settings-list", Static)
        detail = self.query_one("#settings-detail", Static)
        feedback = self.query_one("#settings-feedback", Static)
        keys = self.query_one("#settings-keys", Static)
        keys.display = bool(self.app.settings.get("key_hints", True))
        width = self.query_one("#settings-stage").content_region.width or 52
        if width >= 44:
            keys.update(
                hints(
                    ("↑↓", "move"),
                    ("←→", "adjust"),
                    ("r", "reset"),
                    ("esc", "back"),
                )
            )
        elif width >= 32:
            keys.update(hints(("↑↓", "move"), ("←→", "adjust"), ("esc", "back")))
        else:
            keys.update(hints(("↑↓", "move"), ("←→", "adjust")))

        header.update(
            Text.assemble(
                (":: ", FAINT),
                ("settings", f"bold {GREEN}"),
                ("   changes save immediately", DIM),
            )
        )

        rows = Text()
        for index, (key, label) in enumerate(ROWS):
            if index:
                rows.append("\n")
            selected = index == self._selected
            rows.append("> " if selected else "  ", style=GREEN if selected else FAINT)
            rows.append(f"{label:<18}", style=f"bold {GREEN}" if selected else TEXT)
            rows.append(self._value(key), style=self._value_style(key))

        listing.update(rows)
        key = ROWS[self._selected][0]
        detail.update(Text(DESCRIPTIONS[key], style=DIM))
        feedback.update(Text(clip(self._feedback, 48), style=DIM))

    # -- actions -------------------------------------------------------

    def action_previous(self) -> None:
        self._selected = (self._selected - 1) % len(ROWS)
        self._feedback = ""
        self._refresh_view()

    def action_next(self) -> None:
        self._selected = (self._selected + 1) % len(ROWS)
        self._feedback = ""
        self._refresh_view()

    def action_decrease(self) -> None:
        self._adjust(-1)

    def action_increase(self) -> None:
        self._adjust(1)

    def action_adjust(self, delta: int) -> None:
        self._adjust(delta)

    def _adjust(self, delta: int) -> None:
        key = ROWS[self._selected][0]
        settings = dict(self._settings)
        if key in {"mute", "vim_keys", "key_hints", "show_images"}:
            settings[key] = not bool(settings.get(key, False))
        elif key in {"volume", "music_volume"}:
            current = float(settings.get(key, 1.0 if key == "volume" else 0.5))
            settings[key] = max(0.0, min(1.0, round(current + delta * 0.1, 1)))
        elif key == "reading_width":
            widths = list(READING_WIDTHS)
            current = settings.get("reading_width", 76)
            index = widths.index(current) if current in widths else 2
            settings["reading_width"] = widths[(index + delta) % len(widths)]
        elif key == "image_backend":
            current = str(settings.get("image_backend", "auto"))
            if current in {"tgp", "sixel"}:
                current = "native"
            index = (
                IMAGE_BACKENDS.index(current)
                if current in IMAGE_BACKENDS
                else 0
            )
            settings["image_backend"] = IMAGE_BACKENDS[
                (index + delta) % len(IMAGE_BACKENDS)
            ]
            self._commit(settings, message="saved; restart to apply")
            return
        self._commit(settings)

    def action_activate(self) -> None:
        self._adjust(1)

    def action_reset(self) -> None:
        self._commit(reset_settings(), message="settings reset")

    def _commit(self, settings: dict, message: str = "saved") -> None:
        self.app.settings.update(settings)
        self.app.write_settings()
        self.app.apply_audio_settings()
        self._feedback = message
        self._refresh_view()

    def action_close(self) -> None:
        self.app.pop_screen()
