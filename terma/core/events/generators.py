"""events/generators.py — random weapon/item generation and show_items event."""
from terma.util.logger import logger, event_logger
from terma.objects.weapon import WeaponFactory
from terma.objects.item import ItemFactory
from terma.ui.options import ui_text_panel, Option
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from terma.core.core import Core


@event_logger
def randomly_generate_weapons(core: "Core", count: int = 1, level: str = "low"):
    """Generate random weapons and let the player pick which to take.

    Returns the list of generated weapons (empty if none could be made).
    """
    if core is None:
        raise ValueError("Core is None")

    weapons = WeaponFactory.generate_randomly(level=level, count=count)
    if not weapons:
        logger.warning(f"No weapons found for level '{level}'.")
        core.console.print(ui_text_panel(text="You find no weapons."))
        core.console.print(Option(text="Proceed", func=lambda: core.goto_next(), next_node=core.next_node))
        return []

    core.console.print(ui_text_panel(text="You find some weapons:"))

    def pick_weapon(index, weapon, option):
        core.player.inventory.add(weapon)
        core.console.print(ui_text_panel(text=f"You take the {weapon.name}."))
        try:
            core.console.renderables.remove(option)
        except (ValueError, AttributeError):
            pass

    for weapon in weapons:
        option = Option(text=weapon.name, disable_others=False)
        option.func = lambda w=weapon, o=option: pick_weapon(0, w, o)
        core.console.print(option)

    core.console.print(
        Option(
            text="leave and proceed",
            func=lambda: core.goto_next(),
            next_node=core.next_node,
        )
    )
    return weapons


@event_logger
def randomly_generate_items(core: "Core", count: int = 1, level: str = "low"):
    """Generate random items and let the player pick which to take.

    Returns the list of generated items (empty if none could be made).
    """
    if core is None:
        raise ValueError("Core is None")

    items = ItemFactory.generate_randomly(level=level, count=count)
    if not items:
        logger.warning(f"No items found for level '{level}'.")
        core.console.print(ui_text_panel(text="You find no items."))
        core.console.print(Option(text="Proceed", func=lambda: core.goto_next(), next_node=core.next_node))
        return []

    core.console.print(ui_text_panel(text="You find some items:"))

    def pick_item(item, option):
        core.player.inventory.add(item)
        core.console.print(ui_text_panel(text=f"You take the {item.name}."))
        try:
            core.console.renderables.remove(option)
        except (ValueError, AttributeError):
            pass

    for item in items:
        option = Option(text=item.name, disable_others=False)
        option.func = lambda i=item, o=option: pick_item(i, o)
        core.console.print(option)

    core.console.print(
        Option(
            text="leave and proceed",
            func=lambda: core.goto_next(),
            next_node=core.next_node,
        )
    )
    return items


@event_logger
def show_items(core: "Core", items=None, on_success=None) -> None:
    """Grant one or more items/weapons to the player and offer Proceed.

    ``items`` accepts:
      - a tuple ``(name, count)``
      - a list of ``(name, count)`` tuples
      - a single item name string
      - a list of item name strings
    """
    if core is None:
        raise ValueError("Core is None")

    if items is None:
        logger.warning("No items to display.")
        core.console.print(ui_text_panel(text="No items to display."))
        core.console.print(Option(text="Proceed", func=lambda: core.goto_next(), next_node=core.next_node))
        return

    # Normalise to a list of (name, count) pairs
    if isinstance(items, str):
        grants = [(items, 1)]
    elif isinstance(items, tuple) and len(items) == 2 and not isinstance(items[0], (tuple, list)):
        grants = [(items[0], int(items[1]))]
    elif isinstance(items, (list, tuple)):
        grants = []
        for entry in items:
            if isinstance(entry, str):
                grants.append((entry, 1))
            elif isinstance(entry, (list, tuple)) and entry:
                name = entry[0]
                count = int(entry[1]) if len(entry) > 1 else 1
                grants.append((name, count))
    else:
        grants = []

    found_any = False
    for name, count in grants:
        count = max(1, int(count))
        item_instance = ItemFactory.generate(name=name, amount=count)
        if item_instance is None:
            item_instance = WeaponFactory.generate(name=name, amount=count)
        if item_instance is not None:
            core.player.inventory.add(item_instance)
            found_any = True
            core.console.print(ui_text_panel(text=f"You have added {count} {name}(s) to your inventory."))
        else:
            logger.warning(f"Failed to generate item or weapon with name '{name}' and count {count}.")
            core.console.print(ui_text_panel(text=f"No item or weapon named '{name}' was found."))

    if not found_any and not grants:
        logger.warning("No items to display.")
        core.console.print(ui_text_panel(text="No items to display."))

    if callable(on_success):
        on_success()
    elif isinstance(on_success, str) and ("(" in on_success or "." in on_success):
        from terma.core.function_runner import execute_string
        execute_string(core, on_success)

    core.console.print(
        Option(
            text="You can now proceed with your adventure.",
            func=lambda: core.goto_next(),
            next_node=core.next_node,
        )
    )
