"""TermA Textual application."""

from __future__ import annotations

import argparse
import os
from collections.abc import Iterable

from textual.app import App, SystemCommand
from textual.binding import Binding
from textual.screen import Screen

from terma.app import media
from terma.app.screens.about import AboutScreen
from terma.app.screens.inventory import InventoryScreen
from terma.app.screens.settings import SettingsScreen
from terma.app.screens.shop import ShopScreen
from terma.app.screens.story import StoryScreen
from terma.app.screens.title import TitleScreen
from terma.app.settings import load_settings, save_settings
from terma.app.theme import PALETTE
from terma.core.sound_player import SoundPlayer
from terma.game.session import DEFAULT_STORY, GameSession
from terma.util.paths import asset

HELP_TEXT = (
    "enter / space  choose    esc  back    i  inventory    s  settings    "
    "?  keys    ctrl+p  command palette    q  quit"
)


class TermAApp(App[None]):
    """Top-level application: title -> menu -> story."""

    CSS_PATH = "app.tcss"
    TITLE = "TermA"
    SUB_TITLE = "a text adventure"
    ENABLE_COMMAND_PALETTE = True

    # Temporary switch while iterating on the UI. Set back to True to let the
    # mute/volume settings drive the sound player again.
    AUDIO_ENABLED = False

    BINDINGS = [
        Binding("ctrl+q", "quit", "Quit"),
        Binding("q", "quit", "Quit"),
        Binding("question_mark", "help", "Keys"),
        Binding("f1", "help", "Keys"),
    ]

    def __init__(self, story_file: str = DEFAULT_STORY) -> None:
        super().__init__()
        self.story_file = story_file
        self.settings = load_settings()
        self.audio = SoundPlayer(
            enable=False,
            music_volume=float(self.settings.get("music_volume", 0.5)),
            effects_volume=float(self.settings.get("volume", 1.0)),
        )
        self._register_audio_assets()

    def get_css_variables(self) -> dict[str, str]:
        """Expose the Python palette to the stylesheet."""
        variables = super().get_css_variables()
        variables.update(PALETTE)
        return variables

    def get_system_commands(self, screen: Screen) -> Iterable[SystemCommand]:
        """Add game commands to the keyboard command palette."""
        yield from super().get_system_commands(screen)
        yield SystemCommand(
            "Settings", "Change sound, width, and key preferences", self.show_settings
        )
        if isinstance(screen, StoryScreen):
            yield SystemCommand(
                "Inventory",
                "Inspect, use, or drop items",
                lambda: self.show_inventory(screen.session),
            )
            yield SystemCommand(
                "Shop",
                "Browse a local stall (buy or sell)",
                lambda: self.show_shop(screen.session),
            )

    def write_settings(self) -> None:
        save_settings(self.settings)

    def on_mount(self) -> None:
        self.apply_audio_settings()
        self.push_screen(TitleScreen())

    def on_unmount(self) -> None:
        self.audio.close()

    # -- audio ---------------------------------------------------------

    def _register_audio_assets(self) -> None:
        """Expose every bundled mp3 by filename stem (without extension)."""
        for path in sorted(asset("sound", "effects").glob("*.mp3")):
            self.audio.load_sound_effect(path.stem, path)
        for path in sorted(asset("sound", "tracks").glob("*.mp3")):
            self.audio.load_music_track(path.stem, path)

    def apply_audio_settings(self) -> None:
        """Push the persisted mute/volume settings into the sound player."""
        self.audio.effects_volume = float(self.settings.get("volume", 1.0))
        self.audio.music_volume = float(self.settings.get("music_volume", 0.5))

        enable = (
            self.AUDIO_ENABLED
            and not self.settings.get("mute", False)
            and not self.is_headless
        )
        self.audio.set_enabled(enable)
        if enable:
            self.audio.play_music("intro")

    def play_sound_effect(self, name: str) -> None:
        self.audio.play_sound_effect(name)

    # -- navigation ----------------------------------------------------

    def start_new_game(self) -> None:
        session = GameSession(self.story_file)
        if session.start_new() is None:
            self.notify(
                f"Could not load story '{self.story_file}'.",
                title="Story error",
                severity="error",
            )
            return
        self.push_screen(StoryScreen(session))

    def continue_game(self) -> None:
        session = GameSession(self.story_file)
        if session.resume_latest() is None:
            self.notify("No saved games found.", title="Continue", severity="warning")
            return
        self.push_screen(StoryScreen(session))

    def show_about(self) -> None:
        self.push_screen(AboutScreen())

    def show_settings(self) -> None:
        self.push_screen(SettingsScreen())

    def show_inventory(self, session: GameSession) -> None:
        self.push_screen(InventoryScreen(session))

    def show_shop(
        self, session: GameSession, level: str = "low", count: int = 2
    ) -> None:
        self.push_screen(ShopScreen(session, level=level, count=count))

    def show_help(self) -> None:
        self.notify(HELP_TEXT, title="Keys", timeout=6)

    def action_help(self) -> None:
        self.show_help()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="terma", description="TermA text adventure")
    parser.add_argument(
        "--story",
        default=DEFAULT_STORY,
        help=f"story YAML file in terma/assets/stories (default: {DEFAULT_STORY})",
    )
    parser.add_argument(
        "--no-images",
        action="store_true",
        help="disable icons and illustrations for this session",
    )
    parser.add_argument(
        "--image-backend",
        choices=("auto", "blocks", "native", "tgp", "sixel"),
        default=None,
        help="override the image renderer (default: auto)",
    )
    args = parser.parse_args(argv)
    if args.no_images:
        os.environ["TERMA_IMAGES"] = "off"
    if args.image_backend:
        os.environ["TERMA_IMAGE_BACKEND"] = args.image_backend

    app = TermAApp(story_file=args.story)
    # The terminal probe must run before Textual takes ownership of stdin.
    media.configure_image_backend(app.settings)
    app.run()


if __name__ == "__main__":
    main()
