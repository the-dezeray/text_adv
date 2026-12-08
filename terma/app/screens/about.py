"""About modal."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Container
from textual.screen import ModalScreen
from textual.widgets import Static

from terma.app import __version__


class AboutScreen(ModalScreen[None]):
    BINDINGS = [
        Binding("escape", "dismiss_about", "Close"),
        Binding("enter", "dismiss_about", "Close"),
    ]

    CSS = """
    AboutScreen {
        align: center middle;
    }

    #about-box {
        width: 62;
        height: auto;
        padding: 1 2;
        border: round #d9a441;
        background: #11161d;
    }
    """

    def compose(self) -> ComposeResult:
        with Container(id="about-box"):
            yield Static("TERMA", id="about-title")
            yield Static(f"version {__version__}", id="about-version")
            yield Static(
                "A small terminal text adventure.\n\n"
                "Built with Textual. Story data lives in terma/assets/stories.",
                id="about-body",
            )
            yield Static("Press Esc to close", id="about-hint")

    def action_dismiss_about(self) -> None:
        self.dismiss()
