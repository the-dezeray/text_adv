"""About modal, in the same restrained terminal voice."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Container
from textual.screen import ModalScreen
from textual.widgets import Static

from terma.app import __version__
from terma.app.theme import hints


class AboutScreen(ModalScreen[None]):
    BINDINGS = [
        Binding("escape", "dismiss_about", "Close"),
        Binding("enter", "dismiss_about", "Close"),
    ]

    def compose(self) -> ComposeResult:
        with Container(id="about-stage", classes="stage narrow"):
            yield Static("TERMA", id="about-heading")
            yield Static(f"v{__version__}  a text adventure", id="about-version")
            yield Static(
                "A small terminal text adventure.\n\n"
                "Built with Textual. Story data lives in "
                "terma/assets/stories.",
                id="about-body",
            )
            yield Static(hints(("esc", "close")), id="about-hint")

    def action_dismiss_about(self) -> None:
        self.dismiss()
