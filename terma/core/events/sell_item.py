"""sell_item.py — sell an item from the player's inventory."""
from terma.util.logger import logger, event_logger
from terma.ui.options import ui_text_panel, Option
from typing import TYPE_CHECKING

from terma.core.events.shop import generate_price, generate_item_price

if TYPE_CHECKING:
    from terma.core.core import Core


def _norm(name) -> str:
    return str(name or "").strip().lower().replace(" ", "_")


def find_sellable(player, item_name: str):
    """Find a sellable item in the player's inventory by name.
    
    Matching is forgiving: normalized name (lower, underscores) must match.
    Also allows matching against weapons.yaml keys via display name
    (similar to equip.find_weapon behavior).
    
    Returns the item if found, None otherwise.
    """
    wanted = _norm(item_name)
    if not wanted:
        return None
    
    # First, try direct match against item name
    for item in player.inventory.items:
        if _norm(getattr(item, "name", "")) == wanted:
            return item
    
    # If not found, check if it's a weapons.yaml key
    from terma.objects.weapon import WeaponFactory
    for key, data in WeaponFactory.WEAPON_DICT.items():
        if _norm(key) == wanted:
            # Check if player has a weapon with this display name
            display_name = _norm(data.get("name", key))
            for item in player.inventory.items:
                if getattr(item, "type", None) == "weapon" and _norm(getattr(item, "name", "")) == display_name:
                    return item
            break
    
    return None


def sell_value(item) -> int:
    """Calculate the sell value of an item."""
    if getattr(item, "type", "") == "weapon":
        return generate_price(item)
    else:
        return generate_item_price(item)


@event_logger
def sell_item(core: "Core", item: str = "", price: int | None = None, on_success=None, on_fail=None) -> None:
    """Sell an item from the inventory (callable from story YAML).
    
    ``sell_item(item='heal_potion', core=core)`` sells the named item.
    With no ``item``, fails gracefully. The sale price is either the
    explicit ``price`` argument or the item's calculated ``sell_value()``.
    
    Consumables with amount > 1 have their amount decremented; otherwise
    they are removed entirely. Weapons are removed completely.
    """
    if core is None:
        raise ValueError("Core is None")

    if core.player is None:
        core.console.print(ui_text_panel(text="Error: Player is None"))
        if on_fail:
            _call_callback(core, on_fail)
        core.console.print(Option(text="Proceed", func=lambda: core.goto_next(), next_node=core.next_node))
        return

    if not item:
        core.console.print(ui_text_panel(text="You must specify an item to sell."))
        if on_fail:
            _call_callback(core, on_fail)
        core.console.print(Option(text="Proceed", func=lambda: core.goto_next(), next_node=core.next_node))
        return

    # Find the item in inventory
    found = find_sellable(core.player, item)
    if found is None:
        core.console.print(ui_text_panel(text=f"You have nothing called {item} to sell."))
        if on_fail:
            _call_callback(core, on_fail)
        core.console.print(Option(text="Proceed", func=lambda: core.goto_next(), next_node=core.next_node))
        return

    # Check if it's an equipped weapon
    if found.type == "weapon":
        if core.player.equipped:
            equipped_norm = _norm(core.player.equipped)
            found_norm = _norm(found.name)
            if equipped_norm == found_norm:
                core.console.print(ui_text_panel(text=f"You cannot sell {found.name} while it is equipped. Unequip it first."))
                if on_fail:
                    _call_callback(core, on_fail)
                core.console.print(Option(text="Proceed", func=lambda: core.goto_next(), next_node=core.next_node))
                return

    # Calculate sale price
    sale_price = int(price) if price is not None else sell_value(found)

    # Remove/decrement item
    if found.type != "weapon" and getattr(found, "amount", 0) > 1:
        found.amount -= 1
    else:
        core.player.inventory.items.remove(found)

    # Add cash
    core.player.modify_attribute("cash", sale_price, f"sold {found.name}")

    core.console.print(ui_text_panel(text=f"Sold {found.name} for {sale_price} gold! (Cash: {core.player.cash})"))
    
    if on_success:
        _call_callback(core, on_success)

    core.console.print(Option(text="Proceed", func=lambda: core.goto_next(), next_node=core.next_node))


def _call_callback(core, callback):
    """Safely call a callback, handling strings as code."""
    if callback is None:
        return

    if callable(callback):
        try:
            callback()
        except Exception:
            logger.warning(f"sell_item: callable callback {callback} raised exception, ignored")
    elif isinstance(callback, str):
        # Check if it's a code string with function call syntax
        if "(" in callback or "." in callback:
            try:
                from terma.core.function_runner import execute_string
                execute_string(core, callback)
            except Exception:
                logger.warning(f"sell_item: code callback '{callback}' failed, ignored")
        # Otherwise ignore non-callable strings
