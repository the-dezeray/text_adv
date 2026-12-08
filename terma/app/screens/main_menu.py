"""Main menu screen, styled like the old Rich menu."""

from __future__ import annotations

from textual import on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Container
from textual.screen import Screen
from textual.widgets import Footer, OptionList, Static
from textual.widgets.option_list import Option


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
        with Container(id="menu-box"):
            yield Static("TERMA", id="menu-heading")
            yield Static("main menu", id="menu-subheading")
            yield OptionList(
                *[Option(label, id=option_id) for option_id, label in self.OPTIONS],
                id="main-menu",
            )
        yield Footer()

    def on_mount(self) -> None:
        menu = self.query_one("#main-menu", OptionList)
        menu.highlighted = 0
        menu.focus()
        self.call_after_refresh(self._refresh_prompts)

    def on_screen_resume(self) -> None:
        menu = self.query_one("#main-menu", OptionList)
        menu.highlighted = 0
        menu.focus()
        self.call_after_refresh(self._refresh_prompts)

    def _refresh_prompts(self) -> None:
        """Old Rich menus centred each item and marked the selection with '>'."""
        menu = self.query_one("#main-menu", OptionList)
        highlighted = menu.highlighted or 0
        inner = max(12, menu.scrollable_content_region.width - 2)
        for index, (_, label) in enumerate(self.OPTIONS):
            prefix = "> " if index == highlighted else "  "
            item = f"{prefix}{label}"
            padding = " " * max(0, (inner - len(item)) // 2)
            menu.replace_option_prompt_at_index(index, f"{padding}{item}")

    def on_resize(self) -> None:
        self.call_after_refresh(self._refresh_prompts)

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
                self.app.notify("Settings arrive in a later phase.", title="settings")
            case "about":
                self.app.show_about()
            case "quit":
                self.app.exit()

    def action_back(self) -> None:
        self.app.pop_screen()
