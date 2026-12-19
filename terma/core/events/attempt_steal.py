"""attempt_steal.py — try to steal an item; uses stealth + luck."""
import random
from terma.util.logger import logger, event_logger
from terma.ui.options import ui_text_panel, Option
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from terma.core.core import Core


def _call_callback(core: "Core", callback: Any) -> None:
    """Invoke a callable or executable code-string callback safely."""
    if callback is None:
        return
    try:
        if callable(callback):
            callback()
        elif isinstance(callback, str) and ("(" in callback or "." in callback):
            from terma.core.function_runner import execute_string
            execute_string(core, callback)
    except Exception as exc:
        logger.error(f"attempt_steal: callback error: {exc}")


def _steal_chance(agility: int, luck: int) -> float:
    """Combined stealth chance: 15 %–80 % based on agility + luck."""
    score = (min(agility, 20) / 20) * 0.6 + (min(luck, 20) / 20) * 0.4
    return 0.15 + score * 0.65


@event_logger
def attempt_steal(
    core: "Core",
    item: str = "",
    stealth_check: int = 0,
    on_success=None,
    on_fail=None,
) -> None:
    """Attempt to steal an item.

    Success depends on agility (stealth) + luck.  On success the item is added
    to the player's inventory.  On failure, the player takes an HP penalty.
    """
    if core is None:
        raise ValueError("Core is None")

    agility = core.player.agility
    luck    = core.player.luck
    chance  = _steal_chance(agility, luck)
    roll    = random.random()
    success = roll <= chance

    item_label = item or "the item"
    core.console.clear_display()

    if success:
        logger.info(f"attempt_steal(): success (roll {roll:.2f} <= {chance:.2f}), item='{item}'")
        # Try to add the item to inventory
        added = False
        if item:
            from terma.objects.weapon import WeaponFactory
            from terma.objects.item import ItemFactory
            obj = WeaponFactory.generate(name=item) or ItemFactory.generate(name=item)
            if obj:
                core.player.inventory.add(obj)
                added = True

        if added:
            msg = f"\U000F04E4 Success! You pocket the [yellow]{item_label}[/yellow] without a sound."
        else:
            msg = f"\U000F04E4 Success! You reach out and take what you need — nobody notices."

        core.console.print(ui_text_panel(text=msg))
        _call_callback(core, on_success)
    else:
        penalty = random.randint(8, 20)
        core.player.modify_attribute("hp", -penalty, "caught stealing")
        logger.info(f"attempt_steal(): caught (roll {roll:.2f} > {chance:.2f}), -{penalty} HP")
        core.console.print(
            ui_text_panel(
                text=(
                    f"\U000F0583 You are caught trying to steal {item_label}! "
                    f"[red]-{penalty} HP[/red] from the altercation."
                )
            )
        )
        _call_callback(core, on_fail)

    core.console.print(Option(text="Proceed", func=lambda: core.goto_next(), next_node=core.next_node))
