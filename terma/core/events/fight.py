"""fight.py — combat event."""
from terma.ui.options import CustomRenderable, create_weapon_option
from terma.objects.player import Player
from terma.ui.options import Reward, GRID, WEAPON
from terma.util.logger import logger, event_logger
from typing import TYPE_CHECKING, Literal
from terma.ui.options import ui_text_panel, Option
import random

if TYPE_CHECKING:
    from terma.objects.item import Item
    from terma.core.core import Core
    from terma.objects.entities import entity
    from terma.objects.weapon import Weapon, WeaponItem

REWARDS = Literal["auto", None, "Item"]

# --- Status-effect display styles (icon, rich-style) ---
STATUS_STYLES: dict = {
    "bleed":     ("\U000F1B87", "red"),
    "burn":      ("\U000F0238", "red1"),
    "poison":    ("\U000F10DB", "green"),
    "shock":     ("\U000F07A6", "yellow"),
    "stun":      ("\U000F07A6", "blue"),
    "slow":      ("\U000F005C", "red1"),
    "vamperism": ("\U000F02D8", "dark_red"),
    "holy":      ("\U000F0335", "gold1"),
    "cursed":    ("\U000F04B4", "dim"),
    "frost":     ("\U000F072A", "cyan"),
    "extra_turn":("\U000F051F", "grey"),
    "haste":     ("\U000F08FE", "cyan"),
    "regen":     ("\U000F02D8", "bold green"),
}

# How much extra damage each weapon effect adds per hit
EFFECT_DAMAGE: dict = {
    "bleed":     5,
    "burn":      8,
    "poison":    6,
    "shock":     10,
    "stun":      0,
    "slow":      0,
    "vamperism": 0,   # heals attacker instead
    "holy":      12,
    "cursed":    15,
}

# Vamperism heals the attacker for this fraction of base damage
VAMPERISM_LEECH = 0.15


def _get_damage_color(dmg: int) -> str:
    if dmg > 75:
        return "bold bright_red"
    elif dmg > 40:
        return "red"
    elif dmg > 20:
        return "orange_red1"
    return "dark_orange"


def _apply_weapon_effects(core: "Core", weapon: "WeaponItem", base_damage: int) -> int:
    """Apply weapon status effects and return total bonus damage."""
    from rich.table import Table
    from rich.panel import Panel
    from rich.text import Text

    if not weapon.effects:
        return 0

    bonus = 0
    effect_cells = []

    for effect in weapon.effects:
        effect_val = effect.value if hasattr(effect, "value") else str(effect)
        style_data = STATUS_STYLES.get(effect_val, ("\u2022", "white"))
        icon, style = style_data

        if effect_val == "vamperism":
            heal = int(base_damage * VAMPERISM_LEECH)
            core.player.modify_attribute("hp", heal, "vamperism leech")
            effect_cells.append(Text(f"{icon} {effect_val.capitalize()} (+{heal}hp)", style=style))
        else:
            extra = EFFECT_DAMAGE.get(effect_val, 0)
            bonus += extra
            effect_cells.append(Text(f"{icon} {effect_val.capitalize()} (+{extra})", style=style))

    if effect_cells:
        tbl = Table.grid(padding=(0, 2))
        for _ in effect_cells:
            tbl.add_column(justify="left")
        tbl.add_row(*effect_cells)
        header = Text("\U000F025B Effects Inflicted:", style="dim italic")
        core.console.print(Panel(tbl, title=header, title_align="left", border_style="dim"))

    return bonus


def deal_damage(core: "Core", weapon: "WeaponItem") -> None:
    """Player attacks the entity with the given weapon; handles crit + effects."""
    from rich.rule import Rule

    base = weapon.damage
    crit_triggered = False

    # Crit check
    if weapon.crit > 0 and random.randint(1, 100) <= weapon.crit:
        base = int(base * 1.5)
        crit_triggered = True

    # Apply weapon effects, get bonus
    bonus = _apply_weapon_effects(core, weapon, base)
    total = base + bonus

    core.entity.hp -= total

    # Print attack summary
    bar = "/" * min(total // 3, 20)
    color = _get_damage_color(total)
    crit_tag = " [bold yellow]\U000F0343 CRIT![/bold yellow]" if crit_triggered else ""
    core.console.print(Rule(f"[\U0000F007] Player Turn", style="sky_blue1", align="left"))
    core.console.print(
        ui_text_panel(text=f"\U000F0ECF Dealt [{color}]{total}[/] damage [{color}]{bar}[/]{crit_tag}")
    )

    _fight(core)


@event_logger
def fight(
    core: "Core",
    entity: "entity" = None,
    repeat: int = 0,
    reward: REWARDS = None,
) -> None:
    """Initiate a fight sequence against an entity."""
    if entity is None:
        logger.info("fight(): entity is None, skipping")
        return

    core.console.clear_display()
    core.console.refresh()
    core.move_on = False
    core.entity = entity
    core.player.turn = True
    core.in_fight = True
    core.console.initialize_fight_mode()
    core.console.clear_display()
    _fight(core)


def _victory(core: "Core") -> None:
    """Handle post-victory: show loot from entity.droppable_items / entity.loot."""
    from rich.rule import Rule
    from terma.objects.weapon import WeaponFactory
    from terma.objects.item import ItemFactory

    core.console.clear_display()
    core.console.print(Rule("[bold green]\U000F092E Victory![/bold green]", style="green"))

    entity = core.entity
    dropped: list = []

    # Try droppable_items dict first  {"sword": 0.8, "bat": 0.4}
    if entity.droppable_items:
        for item_name, chance in entity.droppable_items.items():
            roll = random.random()
            if roll <= float(chance):
                weapon = WeaponFactory.generate(name=item_name)
                if weapon:
                    core.player.inventory.add(weapon)
                    dropped.append(weapon.name)
                else:
                    item = ItemFactory.generate(name=item_name)
                    if item:
                        core.player.inventory.add(item)
                        dropped.append(item.name)

    # Fall back to entity.loot list  ["sword", "bat"]
    elif entity.loot:
        for item_name in entity.loot:
            weapon = WeaponFactory.generate(name=item_name)
            if weapon:
                core.player.inventory.add(weapon)
                dropped.append(weapon.name)
            else:
                item = ItemFactory.generate(name=item_name)
                if item:
                    core.player.inventory.add(item)
                    dropped.append(item.name)

    if dropped:
        loot_str = ", ".join(f"[yellow]{n}[/yellow]" for n in dropped)
        core.console.print(ui_text_panel(text=f"\U000F1178 Loot: {loot_str}"))
    else:
        core.console.print(ui_text_panel(text="\U000F1178 The enemy dropped nothing."))

    # Grant XP
    xp = getattr(entity, "xp_value", None) or (getattr(entity, "level", 1) * 10)
    core.player.modify_attribute("exp", xp, "combat victory")
    core.console.print(ui_text_panel(text=f"\U000F0400 Gained {xp} XP"))

    core.in_fight = False
    core.console.print(Option(text="Proceed", func=lambda: core.goto_next(), next_node=core.next_node))


def _fight(core: "Core") -> None:
    """One tick of the fight loop — alternates player/enemy turns."""
    player: Player = core.player
    entity = core.entity

    core.console.clear_display()

    from rich.rule import Rule

    status = (
        f"[bold green]Player HP: {player.hp}[/bold green] | "
        f"[bold red]Enemy HP: {entity.hp}[/bold red]"
    )
    core.console.print(Rule(status, style="bold white"))

    turn_label = "[bold blue]Your Turn[/bold blue]" if player.turn else "[bold red]Enemy Turn[/bold red]"
    core.console.print(ui_text_panel(text=turn_label))

    if player.turn:
        core.console.print(ui_text_panel(text="Choose your weapon:"))
        ary = player.inventory.weapons(type="attack")
        core.console.print(GRID(ary=ary, core=core, renderItem=WEAPON))
        player.turn = False
        entity.turn = True

    else:
        core.console.print(ui_text_panel(text="Brace for the enemy's strike…"))
        ary = player.inventory.weapons(type="defence")
        core.console.print(GRID(ary=ary, core=core, renderItem=WEAPON))

        # Enemy attacks player
        entity.deal_damage(player)
        entity.turn = False
        player.turn = True

    # --- Win/loss checks ---
    if player.hp <= 0:
        if player.is_revivable():
            player.revive()
        else:
            core.console.print(ui_text_panel(text="[bold red]You have been defeated![/bold red]"))
            core.in_fight = False
        return

    if entity.hp <= 0:
        _victory(core)
