"""Main menu: stable left-aligned rows inside the narrow stage."""

from __future__ import annotations

from textual import on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Container
from textual.screen import Screen
from textual.widgets import OptionList, Static
from textual.widgets.option_list import Option

from terma.app.brand import WORDMARK
from terma.app.theme import hints


class MainMenuScreen(Screen[None]):
    """continue / new game / settings / about us / leave."""

    BINDINGS = [Binding("escape", "back", "Back")]

    OPTIONS = [
        ("continue", "continue"),
        ("new", "new game"),
        ("settings", "settings"),
        ("about", "about us"),
        ("quit", "leave"),
    ]

    def compose(self) -> ComposeResult:
        with Container(id="menu-stage", classes="stage narrow"):
            yield Static(WORDMARK, id="menu-heading")
            yield Static("main menu", id="menu-subheading")
            yield OptionList(
                *[
                    Option(f"{'> ' if index == 0 else '  '}{label}", id=option_id)
                    for index, (option_id, label) in enumerate(self.OPTIONS)
                ],
                id="main-menu",
            )
            yield Static(
                hints(("↑↓", "move"), ("↵", "choose"), ("esc", "back")),
                id="menu-keys",
            )

    def on_mount(self) -> None:
        self._apply_preferences()
        self._focus_menu()

    def on_screen_resume(self) -> None:
        self._apply_preferences()
        self._focus_menu()

    def _apply_preferences(self) -> None:
        keys = self.query_one("#menu-keys", Static)
        keys.display = bool(self.app.settings.get("key_hints", True))

    def _focus_menu(self) -> None:
        menu = self.query_one("#main-menu", OptionList)
        menu.highlighted = 0
        menu.focus()
        self.call_after_refresh(self._refresh_prompts)

    def _refresh_prompts(self) -> None:
        """Move the terminal cursor without shifting the labels."""
        menu = self.query_one("#main-menu", OptionList)
        highlighted = menu.highlighted or 0
        for index, (_, label) in enumerate(self.OPTIONS):
            marker = "> " if index == highlighted else "  "
            menu.replace_option_prompt_at_index(index, f"{marker}{label}")

    @on(OptionList.OptionHighlighted, "#main-menu")
    def on_menu_highlighted(self, event: OptionList.OptionHighlighted) -> None:
        event.stop()
        self._refresh_prompts()

    @on(OptionList.OptionSelected, "#main-menu")
    def on_menu_selected(self, event: OptionList.OptionSelected) -> None:
        event.stop()
        match event.option.id:
            case "new":
                self.app.start_new_game()
            case "continue":
                self.app.continue_game()
            case "settings":
                self.app.show_settings()
            case "about":
                self.app.show_about()
            case "quit":
                self.app.exit()

    def action_back(self) -> None:
        self.app.pop_screen()
