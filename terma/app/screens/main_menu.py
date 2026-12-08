"""Main menu screen."""

from __future__ import annotations

from textual import on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Container
from textual.screen import Screen
from textual.widgets import Footer, OptionList, Static
from textual.widgets.option_list import Option


class MainMenuScreen(Screen[None]):
    """New Game / Continue / Settings / About / Quit."""

    BINDINGS = [Binding("escape", "back", "Back")]

    OPTIONS = [
        ("new", "New Game"),
        ("continue", "Continue"),
        ("settings", "Settings"),
        ("about", "About"),
        ("quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        with Container(id="menu-box"):
            yield Static("TERMA", id="menu-heading")
            yield Static("What will you do?", id="menu-subheading")
            yield OptionList(
                *[Option(label, id=option_id) for option_id, label in self.OPTIONS],
                id="main-menu",
            )
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#main-menu", OptionList).focus()

    def on_screen_resume(self) -> None:
        self.query_one("#main-menu", OptionList).focus()

    @on(OptionList.OptionSelected, "#main-menu")
    def on_menu_selected(self, event: OptionList.OptionSelected) -> None:
        event.stop()
        match event.option.id:
            case "new":
                self.app.start_new_game()
            case "continue":
                self.app.continue_game()
            case "settings":
                self.app.notify("Settings arrive in a later phase.", title="Settings")
            case "about":
                self.app.show_about()
            case "quit":
                self.app.exit()

    def action_back(self) -> None:
        self.app.pop_screen()
