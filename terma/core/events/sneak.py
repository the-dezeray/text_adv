"""sneak.py — stealth event with agility-based success roll."""
import random
from terma.util.logger import logger, event_logger
from terma.ui.options import ui_text_panel, Option
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from terma.core.core import Core

# Agility threshold at which the player has a guaranteed 80 % chance to succeed.
# Below this, the chance scales linearly down to 20 %.
_MAX_AGILITY = 20
_MIN_CHANCE   = 0.20
_MAX_CHANCE   = 0.80


def _sneak_chance(agility: int) -> float:
    ratio = min(agility, _MAX_AGILITY) / _MAX_AGILITY
    return _MIN_CHANCE + ratio * (_MAX_CHANCE - _MIN_CHANCE)


@event_logger
def sneak(core: "Core" = None, place: str = None, on_success=None, on_fail=None) -> None:
    """Attempt to sneak past a location.

    Success is determined by the player's agility stat.  On success the player
    moves on silently.  On failure they are spotted and take a small HP penalty.
    """
    if core is None:
        raise ValueError("Core is None")

    agility = core.player.agility
    chance  = _sneak_chance(agility)
    roll    = random.random()
    success = roll <= chance

    core.console.clear_display()

    place_label = place or "the area"

    if success:
        logger.info(f"sneak(): success (roll {roll:.2f} <= {chance:.2f})")
        core.console.print(
            ui_text_panel(text=f"\U000F04E4 You slip past {place_label} undetected.")
        )
        if on_success:
            on_success()
        core.console.print(Option(text="Proceed", func=lambda: core.goto_next(), next_node=core.next_node))
    else:
        penalty = random.randint(5, 15)
        core.player.modify_attribute("hp", -penalty, "spotted while sneaking")
        logger.info(f"sneak(): failed (roll {roll:.2f} > {chance:.2f}), -{penalty} HP")
        core.console.print(
            ui_text_panel(
                text=(
                    f"\U000F0583 You are spotted in {place_label}! "
                    f"[red]-{penalty} HP[/red] from the struggle."
                )
            )
        )
        if on_fail:
            on_fail()
        core.console.print(Option(text="Proceed", func=lambda: core.goto_next(), next_node=core.next_node))
