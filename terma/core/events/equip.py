"""equip.py — equip a defensive weapon from the inventory."""
from typing import TYPE_CHECKING

from terma.objects.weapon import WeaponFactory
from terma.ui.options import Option, ui_text_panel
from terma.util.logger import event_logger, logger

if TYPE_CHECKING:
    from terma.core.core import Core


def _norm(name) -> str:
    return str(name or "").strip().lower().replace(" ", "_")


def find_weapon(player, item_name: str = ""):
    """Find a weapon in the player's inventory by display name or YAML key.

    Matching is forgiving: case, spaces and underscores are ignored, and a
    weapons.yaml key such as ``gate_shield`` also matches its display name
    ``Cell Door``. Returns None when the player carries no such weapon.
    """
    wanted = _norm(item_name)
    if not wanted:
        return None
    # Translate a weapons.yaml key to the weapon's display name when possible.
    for key, data in WeaponFactory.WEAPON_DICT.items():
        if _norm(key) == wanted:
            wanted = _norm(data.get("name", key))
            break
    for item in player.inventory.items:
        if getattr(item, "type", None) != "weapon":
            continue
        if _norm(getattr(item, "name", "")) == wanted:
            return item
    return None


def best_defensive_weapon(player):
    """Return the highest-defence weapon carried, or None if there is none."""
    candidates = [
        item for item in player.inventory.items
        if getattr(item, "type", None) == "weapon"
        and (getattr(item, "defence", 0) or 0) > 0
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda w: w.defence)


@event_logger
def equip(core: "Core", item: str = "", on_success=None, on_fail=None) -> None:
    """Equip a defensive weapon from the inventory (callable from story YAML).

    ``equip(item='shield', core=core)`` equips the named weapon, matched by
    display name or weapons.yaml key. With no ``item``, the highest-defence
    weapon carried is equipped automatically. Only weapons with positive
    ``defence`` count as defensive gear (a sword cannot be equipped as armor).
    Equipping replaces any previously equipped item; the bonus is added to
    the player's defense when combat damage is computed.
    """
    if core is None:
        raise ValueError("Core is None")

    player = core.player
    weapon = find_weapon(player, item) if item else best_defensive_weapon(player)

    core.console.clear_display()

    if weapon is None:
        label = item or "defensive gear"
        logger.info(f"equip(): no matching weapon '{label}' in inventory")
        core.console.print(ui_text_panel(
            text=f"You have no {label} to equip." if item
            else "You have no defensive gear to equip."
        ))
        if on_fail:
            on_fail()
    elif (getattr(weapon, "defence", 0) or 0) <= 0:
        logger.info(f"equip(): '{weapon.name}' has no positive defence")
        core.console.print(ui_text_panel(
            text=f"[yellow]{weapon.name}[/yellow] offers no protection — it cannot be equipped as armor."
        ))
        if on_fail:
            on_fail()
    else:
        previous = player.equipped
        player.equipped = weapon.name
        bonus = getattr(weapon, "defence", 0) or 0
        logger.info(
            f"equip(): equipped {weapon.name} (+{bonus} defence), total={player.total_defense()}"
        )
        msg = (
            f"\U000F013F You equip [yellow]{weapon.name}[/yellow].\n"
            f"[green]+{bonus} defence[/green] — total defence: [cyan]{player.total_defense()}[/cyan]"
        )
        if previous and previous != weapon.name:
            msg += f"\n[dim]Replaced {previous}.[/dim]"
        core.console.print(ui_text_panel(text=msg))
        if on_success:
            on_success()

    core.console.print(Option(text="Proceed", func=lambda: core.goto_next(), next_node=core.next_node))
