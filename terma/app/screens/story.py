"""Story screen: one Rich-style document with text followed by choices."""

from __future__ import annotations

from rich.align import Align
from rich.errors import MarkupError
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import VerticalScroll
from textual.screen import Screen
from textual.widgets import Footer, Static

from terma.app.widgets.status import StatusBar
from terma.game.session import GameSession

ACCENT = "#00d75f"
DIM_ACCENT = "dim green"

END_TEXT = "(the path ends here - press Esc for the menu)"


class StoryScreen(Screen[None]):
    """Renders narration and choices together, like the old Rich UI.

    Text and choices live in one scrollable document: the narration first,
    then a highlighted option list where the selected row is boxed in green.
    """

    BINDINGS = [
        Binding("escape", "menu", "Menu"),
        Binding("i", "inventory", "Inventory"),
        Binding("up", "previous_choice", "Previous", show=False),
        Binding("k", "previous_choice", "Previous", show=False),
        Binding("down", "next_choice", "Next", show=False),
        Binding("j", "next_choice", "Next", show=False),
        Binding("enter", "select_choice", "Choose"),
        Binding("space", "select_choice", "Choose", show=False),
        Binding("pageup", "scroll_up", "Scroll up", show=False),
        Binding("pagedown", "scroll_down", "Scroll down", show=False),
    ]

    def __init__(self, session: GameSession) -> None:
        super().__init__()
        self.session = session
        self._selected = 0
        self._loaded = False

    def compose(self) -> ComposeResult:
        yield Static(id="story-header")
        with VerticalScroll(id="story-panel"):
            yield Static(id="story-doc")
        yield StatusBar(id="status")
        yield Footer()

    def on_mount(self) -> None:
        self._render_node()

    # -- rendering -----------------------------------------------------

    def _render_node(self, reset: bool = True) -> None:
        node = self.session.node
        header = self.query_one("#story-header", Static)
        doc = self.query_one("#story-doc", Static)
        status = self.query_one("#status", StatusBar)

        if node is None:
            header.update(Text("story unavailable", style="bold red"))
            doc.update(Text("Could not load the story YAML.", style="dim"))
            status.update_status(self.session.player)
            return

        header.update(
            Text.assemble(
                ("◆ ", ACCENT),
                (self.session.location, f"bold {ACCENT}"),
            )
        )

        table = Table.grid(expand=True)
        table.add_column(justify="center")
        table.add_row(Align(self._markup(self.session.narration), "center"))
        table.add_row("")

        choices = self.session.choices
        if reset:
            self._selected = 0
        if not choices:
            self._selected = -1
            table.add_row(Text(END_TEXT, style="dim"))
        else:
            self._selected = max(0, min(self._selected, len(choices) - 1))
            for index, label in enumerate(choices):
                table.add_row(Align(self._choice_row(label, index == self._selected), "center"))

        doc.update(table)
        status.update_status(self.session.player)
        self._loaded = True
        self.call_after_refresh(self._scroll_into_view, reset or not choices)

    def _choice_row(self, label: str, selected: bool):
        if selected:
            return Panel(
                Text(f"> {label}", style=f"bold {ACCENT}"),
                border_style=ACCENT,
                style=f"bold {ACCENT}",
                padding=0,
                expand=False,
            )
        return Text(f"  > {label}", style=DIM_ACCENT)

    @staticmethod
    def _markup(text: str) -> Text:
        """Story text uses Rich markup; fall back to plain text if malformed."""
        try:
            return Text.from_markup(text)
        except MarkupError:
            return Text(text)

    def _scroll_into_view(self, home: bool) -> None:
        panel = self.query_one("#story-panel", VerticalScroll)
        if home:
            panel.scroll_home(animate=False)
        elif panel.max_scroll_y > 0:
            # Choices sit at the bottom of the document.
            panel.scroll_end(animate=False)

    # -- actions -------------------------------------------------------

    def _move(self, delta: int) -> None:
        count = len(self.session.choices)
        if count == 0:
            return
        self._selected = (self._selected + delta) % count
        self._render_node(reset=False)

    def action_previous_choice(self) -> None:
        self._move(-1)

    def action_next_choice(self) -> None:
        self._move(1)

    def action_select_choice(self) -> None:
        if self._selected < 0:
            return
        index = self._selected
        node = self.session.choose(index)
        if node is None:
            self.query_one("#story-doc", Static).update(
                Text(END_TEXT, style="dim")
            )
            self._selected = -1
            return
        self._render_node()

    def action_scroll_up(self) -> None:
        self.query_one("#story-panel", VerticalScroll).scroll_page_up(animate=False)

    def action_scroll_down(self) -> None:
        self.query_one("#story-panel", VerticalScroll).scroll_page_down(animate=False)

    def action_menu(self) -> None:
        self.app.pop_screen()

    def action_inventory(self) -> None:
        items = [item.name for item in self.session.player.inventory.items]
        summary = ", ".join(items) if items else "empty"
        self.app.notify(f"Inventory: {summary}", title="Inventory")

    # -- resize --------------------------------------------------------

    def on_resize(self) -> None:
        if self._loaded:
            self._render_node(reset=False)
