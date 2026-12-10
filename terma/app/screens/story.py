"""Story screen: a centred reading column with left-justified prose."""

from __future__ import annotations

import textwrap

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Container, VerticalScroll
from textual.screen import Screen
from textual.widgets import Static

from terma.app.theme import DIM, FAINT, GREEN, STORY_WIDTH, TEXT, hints, story_text
from terma.app.widgets.status import StatusBar
from terma.game.session import GameSession

END_TEXT = "(the path ends here - esc for the menu)"


class StoryScreen(Screen[None]):
    """Narration and choices in one narrow, keyboard-driven document.

    The stage is centred with empty margins, but every line inside it is
    left-aligned. Choices are text rows, not panels.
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
        with Container(id="story-stage", classes="stage reading"):
            yield Static(id="story-header")
            with VerticalScroll(id="story-panel"):
                yield Static(id="story-narration")
                yield Static(id="story-choices")
            yield StatusBar(id="story-status")
            yield Static(
                hints(
                    ("↑↓", "move"),
                    ("↵", "choose"),
                    ("esc", "menu"),
                    ("i", "inventory"),
                ),
                id="story-keys",
            )

    def on_mount(self) -> None:
        self._render_node()

    # -- rendering -----------------------------------------------------

    def _render_node(self, reset: bool = True) -> None:
        node = self.session.node
        header = self.query_one("#story-header", Static)
        narration = self.query_one("#story-narration", Static)
        choices_widget = self.query_one("#story-choices", Static)
        status = self.query_one("#story-status", StatusBar)
        keys = self.query_one("#story-keys", Static)

        if node is None:
            header.update(Text("story unavailable", style=f"bold {DIM}"))
            narration.update(Text("Could not load the story YAML.", style=DIM))
            choices_widget.update("")
            status.update_status(self.session.player)
            keys.update(self._key_hints())
            return

        header.update(
            Text.assemble(
                (":: ", FAINT),
                (self.session.location, f"bold {GREEN}"),
            )
        )
        narration.update(story_text(self.session.narration))

        choices = self.session.choices
        if reset:
            self._selected = 0
        if not choices:
            self._selected = -1
            choices_widget.update(Text(END_TEXT, style=DIM))
        else:
            self._selected = max(0, min(self._selected, len(choices) - 1))
            choices_widget.update(self._choice_rows(choices))

        status.update_status(self.session.player)
        keys.update(self._key_hints())
        self._loaded = True
        if reset:
            self.call_after_refresh(self._scroll_home)
        else:
            self.call_after_refresh(self._reveal_choices)

    def _choice_rows(self, choices: list[str]) -> Text:
        """Render choices as stable text rows with a hanging indent."""
        wrap_width = max(12, self._content_width() - 2)
        rows = Text()
        for index, label in enumerate(choices):
            if index:
                rows.append("\n")
            selected = index == self._selected
            style = f"bold {GREEN}" if selected else TEXT
            marker = "> " if selected else "  "
            lines = textwrap.wrap(
                label,
                width=wrap_width,
                subsequent_indent="  ",
                break_long_words=True,
                break_on_hyphens=False,
            ) or [label]
            rows.append(marker, style=style)
            rows.append(lines[0], style=style)
            for continuation in lines[1:]:
                rows.append("\n")
                rows.append(continuation, style=style)
        return rows

    def _content_width(self) -> int:
        panel = self.query_one("#story-panel", VerticalScroll)
        width = panel.content_region.width
        return width if width > 10 else STORY_WIDTH

    def _key_hints(self) -> Text:
        width = self._content_width()
        if width >= 52:
            return hints(
                ("↑↓", "move"),
                ("↵", "choose"),
                ("esc", "menu"),
                ("i", "inventory"),
            )
        if width >= 34:
            return hints(("↑↓", "move"), ("↵", "choose"), ("esc", "menu"))
        return hints(("↑↓", "move"), ("↵", "choose"))

    # -- scrolling -----------------------------------------------------

    def _scroll_home(self) -> None:
        self.query_one("#story-panel", VerticalScroll).scroll_home(animate=False)

    def _reveal_choices(self) -> None:
        panel = self.query_one("#story-panel", VerticalScroll)
        if panel.max_scroll_y > 0:
            panel.scroll_to_widget(
                self.query_one("#story-choices", Static),
                animate=False,
                force=False,
            )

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
            self.query_one("#story-choices", Static).update(Text(END_TEXT, style=DIM))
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
