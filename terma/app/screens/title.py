"""Title splash: a narrow terminal document, not a landing page."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Container
from textual.screen import Screen
from textual.widgets import Static

from terma.app import __version__
from terma.app.theme import GREEN, TEXT

BANNER = """\
 ▀█▀ █▀▀ █▀█ █▀▄▀█ ▄▀█
  █  ██▄ █▀▄ █ ▀ █ █▀█"""


class TitleScreen(Screen[None]):
    """Splash shown at launch; Enter opens the main menu."""

    BINDINGS = [
        Binding("enter", "begin", "Begin"),
        Binding("escape", "quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        with Container(id="title-stage", classes="stage narrow"):
            yield Static(BANNER, id="title-banner")
            yield Static("a text adventure", id="title-tagline")
            yield Static(
                Text.assemble(("enter", f"bold {GREEN}"), ("  begin", TEXT)),
                id="title-hint",
            )
            yield Static(f"v{__version__}", id="title-version")

    def action_begin(self) -> None:
        from terma.app.screens.main_menu import MainMenuScreen

        self.app.push_screen(MainMenuScreen())

    def action_quit(self) -> None:
        self.app.exit()
