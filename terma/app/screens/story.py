"""Story screen: a centred reading column with left-justified prose."""

from __future__ import annotations

import re
import textwrap

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Container, VerticalScroll
from textual.screen import Screen
from textual.widgets import Static

from terma.app.media import images_enabled
from terma.app.theme import DIM, FAINT, GREEN, STORY_WIDTH, TEXT, hints, story_text
from terma.app.widgets.picture import Picture
from terma.app.widgets.status import StatusBar
from terma.game.session import GameSession

END_TEXT = "(the path ends here - esc for the menu)"

SHOP_CALL_RE = re.compile(r"shop\s*\((?P<args>[^)]*)", re.IGNORECASE)
LEVEL_RE = re.compile(r"level\s*=\s*['\"](?P<level>[^'\"]+)['\"]")
COUNT_RE = re.compile(r"count\s*=\s*(?P<count>\d+)")


def _shop_request(function: object) -> tuple[str, int] | None:
    """Recognise the story event ``shop(level=..., count=...)``."""
    if not function:
        return None
    match = SHOP_CALL_RE.search(str(function))
    if match is None:
        return None
    args = match.group("args")
    level_match = LEVEL_RE.search(args)
    count_match = COUNT_RE.search(args)
    return (
        level_match.group("level") if level_match else "low",
        int(count_match.group("count")) if count_match else 2,
    )


class StoryScreen(Screen[None]):
    """Narration and choices in one narrow, keyboard-driven document.

    The stage is centred with empty margins, but every line inside it is
    left-aligned. Choices are text rows, not panels.
    """

    BINDINGS = [
        Binding("escape", "menu", "Menu"),
        Binding("i", "inventory", "Inventory"),
        Binding("s", "settings", "Settings"),
        Binding("up", "previous_choice", "Previous", show=False),
        Binding("k", "previous_choice_vim", "Previous", show=False),
        Binding("down", "next_choice", "Next", show=False),
        Binding("j", "next_choice_vim", "Next", show=False),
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
                yield Picture(id="story-image", max_height=18)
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
        self._apply_preferences()
        self._render_node()

    def on_screen_resume(self) -> None:
        self._apply_preferences()
        if self._loaded:
            self._render_node(reset=False)

    def _apply_preferences(self) -> None:
        stage = self.query_one("#story-stage")
        stage.styles.width = int(self.app.settings.get("reading_width", STORY_WIDTH))
        keys = self.query_one("#story-keys", Static)
        keys.display = bool(self.app.settings.get("key_hints", True))

    # -- rendering -----------------------------------------------------

    def _render_node(self, reset: bool = True) -> None:
        node = self.session.node
        header = self.query_one("#story-header", Static)
        narration = self.query_one("#story-narration", Static)
        choices_widget = self.query_one("#story-choices", Static)
        status = self.query_one("#story-status", StatusBar)
        keys = self.query_one("#story-keys", Static)
        image = self.query_one("#story-image", Picture)

        if node is None:
            header.update(Text("story unavailable", style=f"bold {DIM}"))
            narration.update(Text("Could not load the story YAML.", style=DIM))
            choices_widget.update("")
            image.set_source(None)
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
        image.set_source(
            self.session.image,
            kind="story",
            alt=self.session.image_alt,
            enabled=images_enabled(self.app.settings),
        )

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
                ("s", "settings"),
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

    def action_previous_choice_vim(self) -> None:
        if self.app.settings.get("vim_keys", True):
            self._move(-1)

    def action_next_choice_vim(self) -> None:
        if self.app.settings.get("vim_keys", True):
            self._move(1)

    def action_select_choice(self) -> None:
        if self._selected < 0:
            return
        index = self._selected
        current = self.session.node
        function = None
        sound = None
        if current is not None and 0 <= index < len(current.choices):
            choice = current.choices[index]
            function = choice.get("function")
            sound = choice.get("sound")

        node = self.session.choose(index)
        if sound:
            self.app.play_sound_effect(str(sound))
        if node is None:
            self.query_one("#story-choices", Static).update(Text(END_TEXT, style=DIM))
            self._selected = -1
            return
        self._render_node()

        request = _shop_request(function)
        if request is not None:
            level, count = request
            self.app.show_shop(self.session, level=level, count=count)

    def action_scroll_up(self) -> None:
        self.query_one("#story-panel", VerticalScroll).scroll_page_up(animate=False)

    def action_scroll_down(self) -> None:
        self.query_one("#story-panel", VerticalScroll).scroll_page_down(animate=False)

    def action_menu(self) -> None:
        self.app.pop_screen()

    def action_inventory(self) -> None:
        self.app.show_inventory(self.session)

    def action_settings(self) -> None:
        self.app.show_settings()

    # -- resize --------------------------------------------------------

    def on_resize(self) -> None:
        if self._loaded:
            self._render_node(reset=False)
