"""Shop: buy from a small stock, or sell what is in the pack."""

from __future__ import annotations

from dataclasses import dataclass

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal, VerticalScroll
from textual.screen import Screen
from textual.widgets import Static

from terma.app.media import images_enabled, item_image_source
from terma.app.theme import DIM, FAINT, GREEN, TEXT, clip, hints
from terma.app.widgets.picture import Icon
from terma.game.session import GameSession
from terma.objects.item import ItemFactory
from terma.objects.weapon import WeaponFactory


@dataclass
class ShopEntry:
    item: object
    price: int


def price_of(item) -> int:
    """Price a weapon or consumable from its stats and rarity."""
    rarity = max(1, int(getattr(item, "rarity", 0) or 1))
    if getattr(item, "type", None) == "weapon":
        value = (getattr(item, "damage", 0) + getattr(item, "defence", 0)) * rarity
    else:
        value = 5 * rarity + int(getattr(item, "heal_amount", 0) or 0)
    return max(1, value)


def sell_price_of(item) -> int:
    return max(1, price_of(item) // 2)


def _roll_stock(level: str, count: int) -> list[ShopEntry]:
    weapons = WeaponFactory.generate_randomly(level, max(1, count))
    items = ItemFactory.generate_randomly("potion", level, max(1, count // 2))
    return [ShopEntry(item, price_of(item)) for item in [*weapons, *items]]


class ShopScreen(Screen[None]):
    """A two-mode (buy / sell) terminal shop."""

    BINDINGS = [
        Binding("escape", "close", "Leave"),
        Binding("tab", "toggle_mode", "Buy / sell"),
        Binding("up", "previous", "Previous", show=False),
        Binding("k", "previous", "Previous", show=False),
        Binding("down", "next", "Next", show=False),
        Binding("j", "next", "Next", show=False),
        Binding("enter", "trade", "Trade"),
        Binding("space", "trade", "Trade", show=False),
        Binding("pageup", "scroll_up", "Scroll up", show=False),
        Binding("pagedown", "scroll_down", "Scroll down", show=False),
    ]

    def __init__(
        self,
        session: GameSession,
        level: str = "low",
        count: int = 2,
        stock: list[ShopEntry] | None = None,
    ) -> None:
        super().__init__()
        self.session = session
        self._mode = "buy"
        self._selected = 0
        self._feedback = ""
        self._stock = stock if stock is not None else _roll_stock(level, count)
        self._loaded = False

    def compose(self) -> ComposeResult:
        with Container(id="shop-stage", classes="stage reading document"):
            yield Static(id="shop-header")
            yield Static(id="shop-mode")
            with VerticalScroll(id="shop-scroll"):
                yield Static(id="shop-list")
            with Horizontal(id="shop-detail-row"):
                yield Icon(id="shop-icon")
                yield Static(id="shop-detail")
            yield Static(id="shop-feedback")
            yield Static(
                hints(
                    ("↑↓", "move"),
                    ("tab", "buy/sell"),
                    ("↵", "trade"),
                    ("esc", "leave"),
                ),
                id="shop-keys",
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
        keys = self.query_one("#shop-keys", Static)
        keys.display = bool(self.app.settings.get("key_hints", True))

    # -- data ----------------------------------------------------------

    @property
    def _entries(self) -> list[tuple[object, int]]:
        if self._mode == "buy":
            return [(entry.item, entry.price) for entry in self._stock]
        return [
            (item, sell_price_of(item)) for item in self.session.player.inventory.items
        ]

    def _selected_entry(self) -> tuple[object, int] | None:
        entries = self._entries
        if not entries or self._selected < 0:
            return None
        return entries[min(self._selected, len(entries) - 1)]

    def _content_width(self) -> int:
        panel = self.query_one("#shop-scroll", VerticalScroll)
        width = panel.content_region.width
        return width if width > 10 else 74

    # -- rendering -----------------------------------------------------

    def _refresh_view(self) -> None:
        entries = self._entries
        if entries:
            self._selected = max(0, min(self._selected, len(entries) - 1))
        else:
            self._selected = -1

        header = self.query_one("#shop-header", Static)
        mode = self.query_one("#shop-mode", Static)
        list_widget = self.query_one("#shop-list", Static)
        detail = self.query_one("#shop-detail", Static)
        feedback = self.query_one("#shop-feedback", Static)
        keys = self.query_one("#shop-keys", Static)
        icon = self.query_one("#shop-icon", Icon)
        if self._content_width() >= 44:
            keys.update(
                hints(
                    ("↑↓", "move"),
                    ("tab", "buy/sell"),
                    ("↵", "trade"),
                    ("esc", "leave"),
                )
            )
        else:
            keys.update(hints(("↑↓", "move"), ("↵", "trade"), ("esc", "leave")))

        header.update(
            Text.assemble(
                (":: ", FAINT),
                ("shop", f"bold {GREEN}"),
                ("   a quiet stall", DIM),
            )
        )
        mode.update(self._mode_text())

        if not entries:
            empty = (
                "the shelves are bare."
                if self._mode == "buy"
                else "nothing in your pack to sell."
            )
            list_widget.update(Text(empty, style=DIM))
            detail.update("")
            icon.set_source(None)
        else:
            entry = entries[self._selected]
            list_widget.update(self._list_text(entries))
            detail.update(self._detail_text(entry))
            source, kind = item_image_source(entry[0])
            icon.set_source(
                source,
                kind=kind,
                enabled=images_enabled(self.app.settings)
                and self._content_width() >= 44,
            )

        feedback.update(Text(clip(self._feedback, self._content_width()), style=DIM))

    def _mode_text(self) -> Text:
        cash = self.session.player.cash
        line = Text()
        line.append("you have ", style=DIM)
        line.append(f"{cash} gold", style=GREEN)
        line.append("     ", style=FAINT)
        line.append("buy", style=f"bold {GREEN}" if self._mode == "buy" else DIM)
        line.append(" / ", style=FAINT)
        line.append("sell", style=f"bold {GREEN}" if self._mode == "sell" else DIM)
        return line

    def _list_text(self, entries: list[tuple[object, int]]) -> Text:
        width = self._content_width()
        price_w = 5
        if width >= 68:
            name_w, kind_w = 20, 10
            meta_w = max(0, width - 2 - name_w - kind_w - 2 - price_w - 1)
        elif width >= 52:
            name_w, kind_w = 16, 8
            meta_w = max(0, width - 2 - name_w - kind_w - 2 - price_w - 1)
        else:
            name_w, kind_w = max(10, width - 2 - price_w - 1), 0
            meta_w = 0

        rows = Text()
        for index, (item, price) in enumerate(entries):
            if index:
                rows.append("\n")
            selected = index == self._selected
            style = f"bold {GREEN}" if selected else TEXT
            marker = "> " if selected else "  "
            name = clip(str(getattr(item, "name", "?")), name_w)
            kind = clip(str(getattr(item, "type", "item")), kind_w)
            meta = self._meta(item)
            rows.append(marker, style=style)
            rows.append(f"{name:<{name_w}}", style=style)
            if kind_w:
                rows.append(f" {kind:<{kind_w}}", style=DIM if not selected else GREEN)
            if meta_w:
                rows.append(
                    f" {clip(meta, meta_w):<{meta_w}}",
                    style=DIM if not selected else style,
                )
            rows.append(f" {price:>{price_w - 1}}g", style=GREEN if selected else DIM)
        return rows

    def _meta(self, item) -> str:
        parts: list[str] = []
        if getattr(item, "type", None) == "weapon":
            parts.append(f"dmg {getattr(item, 'damage', 0)}")
            parts.append(f"def {getattr(item, 'defence', 0)}")
        heal = int(getattr(item, "heal_amount", 0) or 0)
        if heal:
            parts.append(f"heal {heal}")
        effects = [
            effect
            for effect in (getattr(item, "effects", None) or [])
            if not (
                heal
                and (effect.value if hasattr(effect, "value") else str(effect))
                == "heal"
            )
        ]
        if effects:
            parts.append(
                ", ".join(
                    effect.value if hasattr(effect, "value") else str(effect)
                    for effect in effects
                )
            )
        quantity = max(1, int(getattr(item, "amount", 0) or 1))
        if quantity > 1:
            parts.append(f"x{quantity}")
        return clip("  ".join(parts), 26)

    def _detail_text(self, entry: tuple[object, int]) -> Text:
        item, price = entry
        text = Text()
        text.append(str(getattr(item, "name", "?")), style=f"bold {TEXT}")
        if self._mode == "buy":
            affordable = self.session.player.cash >= price
            text.append(f"\nprice {price} gold", style=GREEN if affordable else DIM)
            if not affordable:
                text.append("  not enough gold", style=DIM)
        else:
            text.append(f"\nsells for {price} gold", style=GREEN)

        description = str(getattr(item, "description", "") or "").strip()
        if description:
            text.append("\n")
            text.append(description, style=TEXT)

        effects = getattr(item, "effects", None) or []
        if effects:
            text.append("\n")
            text.append("effects  ", style=DIM)
            text.append(
                ", ".join(
                    effect.value if hasattr(effect, "value") else str(effect)
                    for effect in effects
                ),
                style=TEXT,
            )
        return text

    # -- actions -------------------------------------------------------

    def _move(self, delta: int) -> None:
        entries = self._entries
        if not entries:
            return
        self._selected = (self._selected + delta) % len(entries)
        self._feedback = ""
        self._refresh_view()

    def action_previous(self) -> None:
        self._move(-1)

    def action_next(self) -> None:
        self._move(1)

    def action_toggle_mode(self) -> None:
        self._mode = "sell" if self._mode == "buy" else "buy"
        self._selected = 0
        self._feedback = ""
        self._refresh_view()

    def action_trade(self) -> None:
        entry = self._selected_entry()
        if entry is None:
            return
        item, price = entry
        player = self.session.player
        if self._mode == "buy":
            if player.cash < price:
                self._feedback = f"not enough gold: {item.name} costs {price}g"
                self._refresh_view()
                return
            player.cash -= price
            player.inventory.add(item)
            self._stock = [entry for entry in self._stock if entry.item is not item]
            self._feedback = f"bought {item.name} for {price}g"
        else:
            player.cash += price
            amount = int(getattr(item, "amount", 0) or 0)
            if amount > 1:
                item.amount = amount - 1
            else:
                player.inventory.items.remove(item)
            self._feedback = f"sold {item.name} for {price}g"
        self._refresh_view()

    def action_scroll_up(self) -> None:
        self.query_one("#shop-scroll", VerticalScroll).scroll_page_up(animate=False)

    def action_scroll_down(self) -> None:
        self.query_one("#shop-scroll", VerticalScroll).scroll_page_down(animate=False)

    def action_close(self) -> None:
        self.app.pop_screen()
