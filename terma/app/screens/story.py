"""Story screen: location, narration, choices, status."""

from __future__ import annotations

from rich.errors import MarkupError
from rich.text import Text
from textual import on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import Footer, OptionList, Static

from terma.app.widgets.choice_list import ChoiceList
from terma.app.widgets.status import StatusBar
from terma.game.session import GameSession


class StoryScreen(Screen[None]):
    """Renders the current story node and handles choice selection."""

    BINDINGS = [
        Binding("escape", "menu", "Menu"),
        Binding("i", "inventory", "Inventory"),
    ]

    def __init__(self, session: GameSession) -> None:
        super().__init__()
        self.session = session

    def compose(self) -> ComposeResult:
        yield Static(id="story-header")
        yield Static(id="narration")
        with Vertical(id="choices-panel"):
            yield Static("WHAT DO YOU DO?", id="choices-title")
            yield ChoiceList(id="choices")
        yield StatusBar(id="status")
        yield Footer()

    def on_mount(self) -> None:
        self.render_node()

    # -- rendering -----------------------------------------------------

    def render_node(self) -> None:
        node = self.session.node
        header = self.query_one("#story-header", Static)
        narration = self.query_one("#narration", Static)
        status = self.query_one("#status", StatusBar)

        if node is None:
            header.update(Text("Story unavailable", style="bold #f85149"))
            narration.update(
                Text(
                    "The story could not be loaded. Check the YAML file in "
                    "terma/assets/stories.",
                    style="#8b949e",
                )
            )
            self.query_one("#choices", ChoiceList).set_choices([])
            status.update_status(self.session.player)
            return

        header.update(
            Text.assemble(
                ("◆ ", "#d9a441"),
                (self.session.location, "bold #e6edf3"),
                ("    ", ""),
                (self.session.story_name, "#8b949e"),
            )
        )
        narration.update(self._markup(node.text or ""))
        choices = self.query_one("#choices", ChoiceList)
        choices.set_choices(self.session.choices)
        status.update_status(self.session.player, self.session.location)
        narration.scroll_home(animate=False)
        if self.session.choices:
            choices.focus()

    @staticmethod
    def _markup(text: str) -> Text:
        """Story text uses Rich markup; fall back to plain text if malformed."""
        try:
            return Text.from_markup(text)
        except MarkupError:
            return Text(text)

    # -- events --------------------------------------------------------

    @on(OptionList.OptionSelected, "#choices")
    def on_choice_selected(self, event: OptionList.OptionSelected) -> None:
        event.stop()
        if event.option.id is None:
            return
        node = self.session.choose(int(event.option.id))
        if node is None:
            self.query_one("#choices", ChoiceList).set_choices([])
            self.app.notify(
                "This path ends here. Press Esc to return to the menu.",
                title="The End",
            )
            return
        self.render_node()

    def action_menu(self) -> None:
        self.app.pop_screen()

    def action_inventory(self) -> None:
        items = [item.name for item in self.session.player.inventory.items]
        summary = ", ".join(items) if items else "empty"
        self.app.notify(f"Inventory: {summary}", title="Inventory")
