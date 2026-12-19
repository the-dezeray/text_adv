"""Rest event: recover HP/MP and optionally trigger a dream event."""
import random
from typing import TYPE_CHECKING

from terma.util.logger import logger, event_logger
from terma.ui.options import ui_text_panel, Option

if TYPE_CHECKING:
    from terma.core.core import Core

# Flavor lines for a triggered rest dream event
DREAM_TEXTS = [
    "You dream of a silver door opening onto a starless sky.",
    "You dream of footsteps echoing behind you in a long corridor.",
    "You dream of a voice whispering a name you almost remember.",
    "You dream of warm light and the smell of rain on stone.",
]


@event_logger
def rest(core: "Core", event=None, probability: float = 0, text: str = "") -> None:
    """Rest for a while, restoring 20% max HP and 25% max MP (clamped to max).

    If ``event`` is supplied there is a ``probability`` chance the rest also
    triggers a dream/flavor event.  Actual gains and current totals are shown.
    """
    if core is None:
        raise ValueError("Core is None")

    player = core.player

    # Restore 20% max HP and 25% max MP without exceeding the caps
    hp_gap = max(0, player.max_hp - player.hp)
    hp_gain = min(int(player.max_hp * 0.20), hp_gap)
    if hp_gain > 0:
        player.modify_attribute("hp", hp_gain, "rest")

    mp_gap = max(0, player.max_mp - player.mp)
    mp_gain = min(int(player.max_mp * 0.25), mp_gap)
    if mp_gain > 0:
        player.modify_attribute("mp", mp_gain, "rest")

    logger.info(f"rest(): restored {hp_gain} HP and {mp_gain} MP")

    message = text or "You rest for a while."
    if hp_gain > 0 or mp_gain > 0:
        parts = []
        if hp_gain > 0:
            parts.append(f"+{hp_gain} HP")
        if mp_gain > 0:
            parts.append(f"+{mp_gain} MP")
        message += "\n" + " / ".join(parts)
    else:
        message += "\nYou are already fully rested."

    message += (
        f"\nHP: {player.hp}/{player.max_hp}  "
        f"MP: {player.mp}/{player.max_mp}"
    )

    # Optional random dream event
    if event and probability and random.random() < probability:
        dream = random.choice(DREAM_TEXTS)
        logger.info(f"rest(): dream event '{event}' triggered")
        message += f"\n[italic]{dream}[/italic]"

    core.console.clear_display()
    core.console.print(ui_text_panel(text=message))

    core.console.print(
        Option(
            text="Proceed",
            func=lambda: core.goto_next(),
            next_node=core.next_node,
        )
    )
