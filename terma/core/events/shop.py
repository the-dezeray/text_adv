from terma.ui.options import Option, GRID, WEAPON_SHOP, ui_text_panel
from terma.objects.weapon import WeaponFactory
from terma.objects.item import ItemFactory
from rich.rule import Rule
from rich.text import Text
from typing import TYPE_CHECKING, List, Tuple, Optional, Union

if TYPE_CHECKING:
    from terma.core.core import Core


def generate_price(weapon) -> int:
    rarity = weapon.rarity or 1
    return (weapon.damage + weapon.defence) * (rarity + 1)


def generate_item_price(item) -> int:
    """Generate a price for a non-weapon item based on rarity and heal amount."""
    base = 5 + (getattr(item, "rarity", 0) or 0) * 5 + (getattr(item, "heal_amount", 0) or 0)
    return max(1, base)


def buy_item(core: "Core", item, price: int) -> bool:
    """Buy an item from the shop. Returns True if successful."""
    if core.player.cash >= price:
        core.player.modify_attribute("cash", -price, f"bought {item.name}")
        core.player.inventory.add(item)
        core.console.print(ui_text_panel(text=f"Bought {item.name} for {price} gold!"))
        return True
    else:
        core.console.print(ui_text_panel(text=f"Not enough gold for {item.name} (need {price}, have {core.player.cash})."))
        return False


def buy_weapon(core: "Core", weapon, price: int) -> bool:
    """Buy a weapon from the shop. Reuses buy_item logic."""
    return buy_item(core, weapon, price)


def ITEM_SHOP(core: "Core", data: Tuple) -> Option:
    """Create a shop option for a generic item (non-weapon).
    
    Args:
        core: The core game state.
        data: A tuple of (item, price).
    
    Returns:
        An Option that will buy the item when selected.
    """
    item, price = data
    
    # Build display text with heal amount/description hint if available
    text = f"{item.name} - {price}g"
    if getattr(item, "heal_amount", 0):
        text += f" (+{item.heal_amount} HP)"
    elif getattr(item, "description", None):
        text += f" - {item.description}"
    
    return Option(
        text=text,
        func=lambda i=item, p=price: buy_item(core, i, p),
        disable_others=False
    )


def shop(core: "Core", level="low", count=2, items=None, prices=None, text=''):
    """Open the shop interface.
    
    Args:
        core: The core game state.
        level: Weapon/item level ('low', 'mid', 'high').
        count: Number of weapons to generate.
        items: Optional list of item definitions to include as item offers.
               If a non-empty list, each entry is passed to ItemFactory.generate().
               If None or empty, generates random items.
        prices: Optional list of prices matching items. If shorter than items,
                generates prices for remaining items.
        text: Optional intro text. If provided, uses it as the shop intro
              instead of the default 'a strange man approaches you...' line.
    """
    core.console.clear_display()
    core.console.print(Rule(title="shop", style="cyan1"))

    core.console.table.border_style = "green"
    
    # Handle intro text
    if text:
        core.console.print(Text(text, style="bold green"))
    else:
        core.console.print(Text("a strange man approaches you and says 'welcome to my cavern'", style="bold green"))
    
    core.console.print(Text(f"Your gold: [yellow]{core.player.cash}[/yellow]", style="bold yellow"))

    # Build weapon offers (prices are computed from weapon stats; the optional
    # prices argument applies to the explicit items list below).
    shop_weapons = WeaponFactory.generate_randomly(level, count)
    shop_items = [(w, generate_price(w)) for w in shop_weapons]

    core.console.print(GRID(renderItem=WEAPON_SHOP, core=core, ary=shop_items))

    # Build item offers
    item_offers = []
    
    # Handle items parameter
    if items is not None and len(items) > 0:
        for i, entry in enumerate(items):
            if entry is None:
                continue
            if isinstance(entry, dict):
                # Try create_item first, falls back to generate
                item = ItemFactory.create_item(entry)
                if item is None:
                    item = ItemFactory.generate(entry.get("name")) if entry.get("name") else None
            else:
                # Assume it's an item name string
                item = ItemFactory.generate(entry)
            
            if item is None:
                continue
                
            # Get price: from prices list if available and index exists, else generate
            if prices and i < len(prices):
                price = prices[i]
            else:
                price = generate_item_price(item)
            
            item_offers.append((item, price))
    else:
        # Auto-generate random items if items is None or empty
        generated_items = ItemFactory.generate_randomly(level=level, count=count)
        for item in generated_items:
            price = generate_item_price(item)
            item_offers.append((item, price))

    # Print item offers if any exist
    if item_offers:
        core.console.print(Text("\nItems:", style="bold cyan"))
        core.console.print(GRID(renderItem=ITEM_SHOP, core=core, ary=item_offers))

    def leave_shop():
        core.console.clear_display()
        core.goto_next()
        core.console.table.border_style = None

    core.console.print(Option(text="leave shop", func=leave_shop))
