from terma.ui.layouts.factory import LayoutType
from terma.ui.options import VolumeOption
from rich.padding import Padding
from PIL.ImageMath import lambda_eval
from typing import TYPE_CHECKING , List
from terma.ui.options import Option
from rich.panel import Panel
from terma.ui.options import MenuOption,Option,MinimalMenuOption,MinimalTextOption, StoryTextOption,MinimalKeyboardOption
from terma.ui.window import window
from rich.text import Text
if TYPE_CHECKING:
    from terma.ui.console import Console
    from terma.core.core import Core

# Item types that can be consumed for healing
CONSUMABLE_TYPES = {"consumable", "potion"}


def _norm(name) -> str:
    return str(name or "").lower().replace(" ", "_")


def is_consumable(item) -> bool:
    return getattr(item, "type", None) in CONSUMABLE_TYPES


@window
def show_inventory(core):
    core.console.clear_display()
    
    # Transition to inventory layout
    core.console._transtion_layout(LayoutType.INVENTORY)
            
    # Display inventory contents
    ui_text = Text(text="\n".join(inventory_lines(core.player)), justify="full")
    core.console.print(Padding(ui_text))

    # Print options for each inventory item
    for item in core.player.inventory.items:
        item_type = getattr(item, "type", "")
        
        # Consumable potion/food
        if is_consumable(item):
            core.console.print(Option(
                text=f"Use {item.name}",
                func=lambda i=item: _use_and_redisplay(core, i)
            ))
        # Defensive weapon (has positive defence)
        elif item_type == "weapon" and getattr(item, "defence", 0) > 0:
            core.console.print(Option(
                text=f"Equip {item.name}",
                func=lambda i=item: _equip_and_redisplay(core, i)
            ))
        # Other weapon (sword, etc.)
        elif item_type == "weapon":
            core.console.print(Option(
                text=f"Item: {item.name} (weapon)",
                func=lambda: None
            ))
        # Other item type
        else:
            core.console.print(Option(
                text=f"Item: {item.name}",
                func=lambda: None
            ))

    # Close button
    core.console.print(Option(
        text="Close",
        func=core.console.back
    ))

    core.console.layout = "INVENTORY"


def inventory_lines(player) -> List[str]:
    """Generate inventory display lines.
    
    Returns a list of strings describing the equipped item (if any)
    and all items in the inventory.
    """
    lines = []
    
    # Equipped weapon (defensive gear)
    if player.equipped:
        equipped = player.equipped_weapon()
        if equipped:
            lines.append(f"Equipped: {equipped.name} (+{equipped.defence} defence)")
    
    # List all inventory items
    has_items = False
    for item in player.inventory.items:
        has_items = True
        item_type = getattr(item, "type", "")
        
        # Base info
        info = f"- {item.name}"
        
        # Type/amount info
        if item_type in CONSUMABLE_TYPES:
            if getattr(item, "amount", 0) > 1:
                info += f" (x{item.amount})"
            if getattr(item, "heal_amount", 0):
                info += f" (+{item.heal_amount} HP)"
        elif item_type == "weapon":
            info += f" [{item_type}]"
            if getattr(item, "damage", 0):
                info += f" dmg:{item.damage}"
            if getattr(item, "defence", 0):
                info += f" def:{item.defence}"
        else:
            info += f" [{item_type}]"
            if getattr(item, "amount", 0) > 1:
                info += f" (x{item.amount})"
        
        lines.append(info)
    
    if not has_items and not (player.equipped and player.equipped_weapon()):
        lines.append("Empty")
    
    return lines


def use_inventory_item(core, item) -> bool:
    """Attempt to use a consumable item from inventory.
    
    Returns True if the item was consumed/used, False otherwise.
    """
    if getattr(item, "type", None) not in CONSUMABLE_TYPES:
        from terma.ui.options import ui_text_panel
        core.console.print(ui_text_panel(text=f"You cannot use {item.name} — it is not a consumable."))
        return False
    
    from terma.core.events.use_item import consume_item
    from terma.ui.options import ui_text_panel
    
    # Use consume_item to handle the actual logic
    found, healed = consume_item(core.player, item.name)
    
    if found is None:
        core.console.print(ui_text_panel(text=f"You have no {item.name} to use."))
        return False
    
    if healed == 0:
        core.console.print(ui_text_panel(text=f"You are already at full health — {item.name} kept."))
        return False
    
    core.console.print(ui_text_panel(text=f"You use {item.name}. +{healed} HP\nHP: {core.player.hp}/{core.player.max_hp}"))
    return True


def equip_inventory_item(core, item) -> bool:
    """Attempt to equip a defensive weapon.
    
    Returns True if successfully equipped, False otherwise.
    """
    if getattr(item, "type", "") != "weapon":
        from terma.ui.options import ui_text_panel
        core.console.print(ui_text_panel(text=f"{item.name} is not equipment."))
        return False
    
    if getattr(item, "defence", 0) <= 0:
        from terma.ui.options import ui_text_panel
        core.console.print(ui_text_panel(text=f"{item.name} offers no protection — it cannot be equipped as armor."))
        return False
    
    core.player.equipped = item.name
    bonus = getattr(item, "defence", 0) or 0
    from terma.ui.options import ui_text_panel
    core.console.print(ui_text_panel(text=f"Equipped {item.name}. (+{bonus} defence)"))
    return True


def _use_and_redisplay(core, item):
    """Use a consumable item and re-display inventory."""
    core.console.clear_display()
    use_inventory_item(core, item)
    # Rebuild the inventory display
    core.console.clear_display()
    core.console._transtion_layout(LayoutType.INVENTORY)
    
    ui_text = Text(text="\n".join(inventory_lines(core.player)), justify="full")
    core.console.print(Padding(ui_text))
    
    for it in core.player.inventory.items:
        it_type = getattr(it, "type", "")
        
        if getattr(it, "type", None) in CONSUMABLE_TYPES:
            core.console.print(Option(
                text=f"Use {it.name}",
                func=lambda i=it: _use_and_redisplay(core, i)
            ))
        elif it_type == "weapon" and getattr(it, "defence", 0) > 0:
            core.console.print(Option(
                text=f"Equip {it.name}",
                func=lambda i=it: _equip_and_redisplay(core, i)
            ))
        elif it_type == "weapon":
            core.console.print(Option(
                text=f"Item: {it.name} (weapon)",
                func=lambda: None
            ))
        else:
            core.console.print(Option(
                text=f"Item: {it.name}",
                func=lambda: None
            ))

    core.console.print(Option(
        text="Close",
        func=core.console.back
    ))
    
    core.console.layout = "INVENTORY"


def _equip_and_redisplay(core, item):
    """Equip a defensive weapon and re-display inventory."""
    core.console.clear_display()
    equip_inventory_item(core, item)
    # Rebuild the inventory display
    core.console.clear_display()
    core.console._transtion_layout(LayoutType.INVENTORY)
    
    ui_text = Text(text="\n".join(inventory_lines(core.player)), justify="full")
    core.console.print(Padding(ui_text))
    
    for it in core.player.inventory.items:
        it_type = getattr(it, "type", "")
        
        if getattr(it, "type", None) in CONSUMABLE_TYPES:
            core.console.print(Option(
                text=f"Use {it.name}",
                func=lambda i=it: _use_and_redisplay(core, i)
            ))
        elif it_type == "weapon" and getattr(it, "defence", 0) > 0:
            core.console.print(Option(
                text=f"Equip {it.name}",
                func=lambda i=it: _equip_and_redisplay(core, i)
            ))
        elif it_type == "weapon":
            core.console.print(Option(
                text=f"Item: {it.name} (weapon)",
                func=lambda: None
            ))
        else:
            core.console.print(Option(
                text=f"Item: {it.name}",
                func=lambda: None
            ))

    core.console.print(Option(
        text="Close",
        func=core.console.back
    ))
    
    core.console.layout = "INVENTORY"
