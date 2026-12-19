"""Random loot event — tiered rewards with cash and items."""

from __future__ import annotations

import random
from typing import TYPE_CHECKING

from terma.util.logger import logger, event_logger
from terma.ui.options import ui_text_panel, Option
from terma.objects.item import ItemFactory
from terma.objects.weapon import WeaponFactory

if TYPE_CHECKING:
    from terma.core.core import Core


@event_logger
def random_loot(
    core: 'Core',
    tier: str = 'minor',
    text: str = '',
    on_success=None
) -> None:
    """Roll for random loot based on tier and apply rewards.
    
    Args:
        core: The game core instance.
        tier: Loot tier - 'minor' or 'major'. Minor gives small cash or 
              low-level consumable. Major gives weapon + cash or potion.
        text: Optional narrative text to display.
        on_success: Optional callback to execute after loot is applied.
    
    The function always provides a Proceed option to advance the story,
    even if factories return None/empty.
    """
    rewards_text = []
    
    if tier == 'minor':
        # 50% cash, 50% item
        if random.random() < 0.5:
            # Cash reward: 3-10 gold
            amount = random.randint(3, 10)
            core.player.modify_attribute('cash', amount, 'loot')
            rewards_text.append(f"[yellow]Gold: {amount}g[/yellow]")
        else:
            # Item reward: random consumable
            item_types = ['juice', 'water', 'heal_potion']
            item_name = random.choice(item_types)
            item = ItemFactory.generate(item_name)
            if item:
                core.player.inventory.add(item)
                rewards_text.append(f"[cyan]Item: {item.name}[/cyan]")
            else:
                # Fallback to small cash if item factory fails
                amount = random.randint(1, 5)
                core.player.modify_attribute('cash', amount, 'loot fallback')
                rewards_text.append(f"[yellow]Gold: {amount}g[/yellow]")
    
    elif tier == 'major':
        # Major loot: 50% weapon + 25-50 cash OR 50% potion + 25-50 cash
        cash_amount = random.randint(25, 50)
        core.player.modify_attribute('cash', cash_amount, 'loot')
        rewards_text.append(f"[yellow]Gold: {cash_amount}g[/yellow]")
        
        if random.random() < 0.5:
            # Weapon
            weapons = WeaponFactory.generate_randomly('low', 1)
            if weapons:
                weapon = weapons[0]
                core.player.inventory.add(weapon)
                rewards_text.append(f"[magenta]Weapon: {weapon.name}[/magenta]")
        else:
            # Potion
            potion = ItemFactory.generate('heal_potion')
            if potion:
                core.player.inventory.add(potion)
                rewards_text.append(f"[cyan]Item: {potion.name}[/cyan]")
    
    else:
        # Unknown tier defaults to minor
        logger.warning(f"Unknown loot tier '{tier}', defaulting to minor")
        amount = random.randint(3, 10)
        core.player.modify_attribute('cash', amount, 'loot')
        rewards_text.append(f"[yellow]Gold: {amount}g[/yellow]")
    
    # Build display text
    display_lines = []
    if text:
        display_lines.append(text)
    if rewards_text:
        display_lines.append("You found: " + ", ".join(rewards_text))
    
    if display_lines:
        core.console.print(ui_text_panel(text="\n".join(display_lines)))
    
    # Call on_success callback if provided
    if callable(on_success):
        try:
            on_success()
        except Exception as e:
            logger.error(f"random_loot on_success callback error: {e}")
    
    # Always provide Proceed option
    core.console.print(Option(text="Proceed", func=lambda: core.goto_next()))
