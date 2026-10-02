"""investigate.py — examine a target; chance to find items, lore, or traps."""
import random
from terma.util.logger import logger, event_logger
from terma.ui.options import ui_text_panel, Option
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from terma.core.core import Core

# Possible discovery outcomes when investigating
_LORE_FRAGMENTS: list[str] = [
    "Scratched into the wall: [dim]'They took the others at dawn.'[/dim]",
    "A faded map fragment shows a passage behind the east wall.",
    "Dried blood traces a path toward the northern corridor.",
    "You find a hidden inscription: [dim italic]'Trust the shadow, not the light.'[/dim italic]",
    "An old journal page mentions a [yellow]hidden cache[/yellow] nearby.",
]

# Low-value items that can be found during investigation
_FINDABLE_ITEMS: list[str] = ["juice", "water", "heal_potion"]


def _discovery_chance(luck: int) -> float:
    """Scale discovery chance from 25 % (luck 0) to 75 % (luck 20+)."""
    ratio = min(luck, 20) / 20
    return 0.25 + ratio * 0.50


@event_logger
def investigate(core: "Core", target: str = "", on_find=None, on_empty=None) -> None:
    """Investigate a target location for items or information.

    Success is influenced by the player's luck stat.  A successful roll may
    yield a consumable item or a piece of lore.  A failed roll finds nothing.
    """
    if core is None:
        raise ValueError("Core is None")

    luck   = core.player.luck
    chance = _discovery_chance(luck)
    roll   = random.random()
    found  = roll <= chance

    label = target or "the area"
    core.console.clear_display()

    if found:
        # 40 % item, 60 % lore
        if random.random() < 0.40:
            from terma.objects.item import ItemFactory
            item_name = random.choice(_FINDABLE_ITEMS)
            item = ItemFactory.generate(item_name)
            if item:
                core.player.inventory.add(item)
                msg = f"\U000F1178 While searching {label} you find a [yellow]{item.name}[/yellow] and pocket it."
            else:
                msg = f"\U000F02D0 You search {label} carefully but find nothing useful."
        else:
            lore = random.choice(_LORE_FRAGMENTS)
            msg = f"\U000F0349 You examine {label} closely.\n{lore}"

        logger.info(f"investigate(): found something in '{label}' (roll {roll:.2f} <= {chance:.2f})")
        core.console.print(ui_text_panel(text=msg))
        if on_find:
            on_find()
    else:
        logger.info(f"investigate(): nothing found in '{label}' (roll {roll:.2f} > {chance:.2f})")
        core.console.print(
            ui_text_panel(text=f"\U000F02D0 You search {label} thoroughly but find nothing.")
        )
        if on_empty:
            on_empty()

    core.console.print(Option(text="Proceed", func=lambda: core.goto_next(), next_node=core.next_node))
