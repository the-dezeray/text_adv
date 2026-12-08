"""TermA Textual application."""

from __future__ import annotations

import argparse

from textual.app import App
from textual.binding import Binding

from terma.app.screens.about import AboutScreen
from terma.app.screens.story import StoryScreen
from terma.app.screens.title import TitleScreen
from terma.game.session import DEFAULT_STORY, GameSession

HELP_TEXT = (
    "Enter / Space  choose    Esc  back    q  quit    Ctrl+P  command palette"
)


class TermAApp(App[None]):
    """Top-level application: title -> menu -> story."""

    CSS_PATH = "app.tcss"
    TITLE = "TermA"
    SUB_TITLE = "a text adventure"
    ENABLE_COMMAND_PALETTE = True

    BINDINGS = [
        Binding("ctrl+q", "quit", "Quit"),
        Binding("q", "quit", "Quit"),
        Binding("f1", "help", "Help"),
    ]

    def __init__(self, story_file: str = DEFAULT_STORY) -> None:
        super().__init__()
        self.story_file = story_file

    def on_mount(self) -> None:
        self.push_screen(TitleScreen())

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
    args = parser.parse_args(argv)
    TermAApp(story_file=args.story).run()


if __name__ == "__main__":
    main()
