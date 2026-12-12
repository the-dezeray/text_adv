"""Inventory: a keyboard-driven pack list with a description pane."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal, VerticalScroll
from textual.screen import Screen
from textual.widgets import Static

from terma.app.media import images_enabled, item_image_source
from terma.app.theme import (
    DIM,
    FAINT,
    GREEN,
    TEXT,
    clip,
    hints,
)
from terma.app.widgets.picture import Icon
from terma.app.widgets.status import StatusBar
from terma.game.session import GameSession


def _item_effects(item) -> list[str]:
    effects = getattr(item, "effects", None) or []
    return [
        effect.value if hasattr(effect, "value") else str(effect) for effect in effects
    ]


def _item_kind(item) -> str:
    return str(getattr(item, "type", None) or "item")


def _item_quantity(item) -> int:
    return max(1, int(getattr(item, "amount", 0) or 1))


class InventoryScreen(Screen[None]):
    """Show the pack, inspect details, use consumables, or drop items."""

    BINDINGS = [
        Binding("escape", "close", "Close"),
        Binding("i", "close", "Close"),
        Binding("up", "previous", "Previous", show=False),
        Binding("k", "previous", "Previous", show=False),
        Binding("down", "next", "Next", show=False),
        Binding("j", "next", "Next", show=False),
        Binding("enter", "use", "Use"),
        Binding("space", "use", "Use", show=False),
        Binding("u", "use", "Use", show=False),
        Binding("d", "drop", "Drop"),
        Binding("pageup", "scroll_up", "Scroll up", show=False),
        Binding("pagedown", "scroll_down", "Scroll down", show=False),
    ]

    def __init__(self, session: GameSession) -> None:
        super().__init__()
        self.session = session
        self._selected = 0
        self._feedback = ""
        self._loaded = False

    def compose(self) -> ComposeResult:
        with Container(id="inventory-stage", classes="stage reading document"):
            yield Static(id="inventory-header")
            with VerticalScroll(id="inventory-scroll"):
                yield Static(id="inventory-list")
            with Horizontal(id="inventory-detail-row"):
                yield Icon(id="inventory-icon")
                yield Static(id="inventory-detail")
            yield Static(id="inventory-feedback")
            yield StatusBar(id="inventory-status")
            yield Static(
                hints(
                    ("↑↓", "move"),
                    ("↵", "use"),
                    ("d", "drop"),
                    ("esc", "back"),
                ),
                id="inventory-keys",
            )

    def on_mount(self) -> None:
        self._apply_preferences()
        self._loaded = True
        self._refresh_view()

    def on_screen_resume(self) -> None:
        self._apply_preferences()
        self._refresh_view()

    def on_resize(self) -> None:
        if self._loaded:
            self._refresh_view()

    def _apply_preferences(self) -> None:
        keys = self.query_one("#inventory-keys", Static)
        keys.display = bool(self.app.settings.get("key_hints", True))

    # -- rendering -----------------------------------------------------

    @property
    def _items(self) -> list:
        return list(self.session.player.inventory.items)

    def _selected_item(self):
        items = self._items
        if not items or self._selected < 0:
            return None
        return items[min(self._selected, len(items) - 1)]

    def _refresh_view(self) -> None:
        items = self._items
        if items:
            self._selected = max(0, min(self._selected, len(items) - 1))
        else:
            self._selected = -1

        header = self.query_one("#inventory-header", Static)
        list_widget = self.query_one("#inventory-list", Static)
        detail = self.query_one("#inventory-detail", Static)
        feedback = self.query_one("#inventory-feedback", Static)
        status = self.query_one("#inventory-status", StatusBar)
        keys = self.query_one("#inventory-keys", Static)
        icon = self.query_one("#inventory-icon", Icon)
        if self._content_width() >= 44:
            keys.update(
                hints(
                    ("↑↓", "move"),
                    ("↵", "use"),
                    ("d", "drop"),
                    ("esc", "back"),
                )
            )
        else:
            keys.update(hints(("↑↓", "move"), ("↵", "use"), ("esc", "back")))

        count = f"{len(items)} item" + ("" if len(items) == 1 else "s")
        header.update(
            Text.assemble(
                (":: ", FAINT),
                ("inventory", f"bold {GREEN}"),
                (f"   {count}", DIM),
            )
        )

        if not items:
            list_widget.update(Text("your pack is empty.", style=DIM))
            detail.update("")
            icon.set_source(None)
        else:
            item = items[self._selected]
            list_widget.update(self._list_text(items))
            detail.update(self._detail_text(item))
            source, kind = item_image_source(item)
            icon.set_source(
                source,
                kind=kind,
                enabled=images_enabled(self.app.settings)
                and self._content_width() >= 44,
            )

        feedback.update(Text(clip(self._feedback, self._content_width()), style=DIM))
        status.update_status(self.session.player)

    def _list_text(self, items: list) -> Text:
        width = self._content_width()
        if width >= 60:
            name_w, kind_w = 20, 10
        elif width >= 44:
            name_w, kind_w = 16, 9
        else:
            name_w, kind_w = max(10, width - 2), 0
        meta_w = max(
            0,
            width - 2 - name_w - (kind_w + 1 if kind_w else 0) - 1,
        )

        rows = Text()
        for index, item in enumerate(items):
            if index:
                rows.append("\n")
            selected = index == self._selected
            style = f"bold {GREEN}" if selected else TEXT
            marker = "> " if selected else "  "
            name = clip(str(getattr(item, "name", "?")), name_w)
            kind = clip(_item_kind(item), kind_w)
            meta = self._meta(item)
            rows.append(marker, style=style)
            rows.append(f"{name:<{name_w}}", style=style)
            if kind_w:
                rows.append(f" {kind:<{kind_w}}", style=DIM if not selected else GREEN)
            if meta_w:
                rows.append(
                    f" {clip(meta, meta_w)}", style=DIM if not selected else style
                )
        return rows

    def _meta(self, item) -> str:
        parts: list[str] = []
        if _item_kind(item) == "weapon":
            parts.append(f"dmg {getattr(item, 'damage', 0)}")
            parts.append(f"def {getattr(item, 'defence', 0)}")
            if getattr(item, "crit", 0):
                parts.append(f"crit {item.crit}%")
        heal = int(getattr(item, "heal_amount", 0) or 0)
        if heal:
            parts.append(f"heal {heal}")
        effects = [
            effect for effect in _item_effects(item) if not (heal and effect == "heal")
        ]
        if effects:
            parts.append(", ".join(effects))
        quantity = _item_quantity(item)
        if quantity > 1:
            parts.append(f"x{quantity}")
        return clip("  ".join(parts), 34)

    def _detail_text(self, item) -> Text:
        text = Text()
        name = str(getattr(item, "name", "?"))
        kind = _item_kind(item)
        quantity = _item_quantity(item)
        rarity = getattr(item, "rarity", None)

        text.append(name, style=f"bold {TEXT}")
        meta = [kind]
        if rarity is not None:
            meta.append(f"rarity {rarity}")
        if quantity > 1:
            meta.append(f"x{quantity}")
        text.append(f"\n{' · '.join(meta)}", style=DIM)

        description = str(getattr(item, "description", "") or "").strip()
        if description:
            text.append("\n")
            text.append(description, style=TEXT)

        effects = _item_effects(item)
        if effects:
            text.append("\n")
            text.append("effects  ", style=DIM)
            text.append(", ".join(effects), style=TEXT)
        return text

    def _content_width(self) -> int:
        panel = self.query_one("#inventory-scroll", VerticalScroll)
        width = panel.content_region.width
        return width if width > 10 else 74

    # -- actions -------------------------------------------------------

    def _move(self, delta: int) -> None:
        items = self._items
        if not items:
            return
        self._selected = (self._selected + delta) % len(items)
        self._feedback = ""
        self._refresh_view()

    def action_previous(self) -> None:
        self._move(-1)

    def action_next(self) -> None:
        self._move(1)

    def action_use(self) -> None:
        item = self._selected_item()
        if item is None:
            return
        heal = int(getattr(item, "heal_amount", 0) or 0)
        player = self.session.player
        if heal and player.hp >= player.max_hp:
            self._feedback = f"{item.name} not used: already at full health"
        elif heal:
            gained = min(heal, max(0, player.max_hp - player.hp))
            player.hp = min(player.max_hp, player.hp + heal)
            self._consume(item)
            self._feedback = f"used {item.name}: +{gained} hp"
        elif _item_kind(item) == "weapon":
            self._feedback = f"{item.name} is a weapon; it belongs in combat"
        else:
            self._feedback = f"{item.name} has no use here"
        self._refresh_view()

    def action_drop(self) -> None:
        item = self._selected_item()
        if item is None:
            return
        self._consume(item)
        self._feedback = f"dropped {item.name}"
        self._refresh_view()

    def _consume(self, item) -> None:
        amount = int(getattr(item, "amount", 0) or 0)
        if amount > 1:
            item.amount = amount - 1
        else:
            self.session.player.inventory.items.remove(item)

    def action_scroll_up(self) -> None:
        self.query_one("#inventory-scroll", VerticalScroll).scroll_page_up(
            animate=False
        )

    def action_scroll_down(self) -> None:
        self.query_one("#inventory-scroll", VerticalScroll).scroll_page_down(
            animate=False
        )

    def action_close(self) -> None:
        self.app.pop_screen()
