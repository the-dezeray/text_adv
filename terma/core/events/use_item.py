"""use_item.py — consume a healing item from the player's inventory."""
from terma.util.logger import logger, event_logger
from terma.ui.options import ui_text_panel, Option
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from terma.core.core import Core
    from terma.objects.player import Player

# Item types (items.yaml) that can be consumed for their heal_amount
CONSUMABLE_TYPES = {"consumable", "potion"}


def _norm(name) -> str:
    return str(name or "").lower().replace(" ", "_")


def is_consumable(item) -> bool:
    return getattr(item, "type", None) in CONSUMABLE_TYPES


def find_consumable(player: "Player", item_name: str = None):
    """First consumable in the inventory, optionally matching ``item_name``.

    Matching is forgiving: ``heal_potion`` matches an item named
    ``"heal potion"`` and vice versa.
    """
    wanted = _norm(item_name) if item_name else None
    for item in player.inventory.items:
        if not is_consumable(item):
            continue
        if wanted and _norm(item.name) != wanted:
            continue
        return item
    return None


def consume_item(player: "Player", item_name: str = None):
    """Consume one matching consumable and heal the player.

    Returns ``(item, healed)``:
    - ``(None, 0)`` — no matching consumable in the inventory.
    - ``(item, 0)`` — found, but already at full HP; item is *not* consumed.
    - ``(item, healed)`` — item consumed (amount decremented, or removed
      when its last charge is used), HP restored by ``healed``.
    """
    item = find_consumable(player, item_name)
    if item is None:
        return None, 0
    if player.hp >= player.max_hp:
        return item, 0

    healed = min(item.heal_amount, player.max_hp - player.hp)
    if item.amount and item.amount > 1:
        item.amount -= 1
    else:
        player.inventory.items.remove(item)
    player.modify_attribute("hp", healed, f"used {item.name}")
    logger.info(f"use_item(): consumed {item.name}, +{healed} HP")
    return item, healed


@event_logger
def use_item(core: "Core", item: str = None, item_name: str = None,
             on_use=None, on_fail=None) -> None:
    """Use a consumable from the inventory (callable from story YAML).

    ``use_item(item='heal_potion', core=core)`` — with no item named, the
    first consumable carried is used. Fails gracefully (no HP change, item
    kept) when the player has none, or is already at full HP.
    """
    if core is None:
        raise ValueError("Core is None")

    name = item_name or item
    found, healed = consume_item(core.player, name)

    core.console.clear_display()
    if found is None:
        logger.info(f"use_item(): no consumable matching '{name}'")
        label = f"a {name}" if name else "a usable item"
        core.console.print(ui_text_panel(
            text=f"You have no {label} to use."))
        if on_fail:
            on_fail()
    elif healed == 0:
        logger.info(f"use_item(): {found.name} not used, already at full HP")
        core.console.print(ui_text_panel(
            text=(f"You are already at full health — "
                  f"[yellow]{found.name}[/yellow] kept for later.")))
        if on_fail:
            on_fail()
    else:
        core.console.print(ui_text_panel(
            text=(f"You use [yellow]{found.name}[/yellow]. "
                  f"[green]+{healed} HP[/green]\n"
                  f"HP: {core.player.hp}/{core.player.max_hp}")))
        if on_use:
            on_use()

    core.console.print(
        Option(text="Proceed", func=lambda: core.goto_next(), next_node=core.next_node))
