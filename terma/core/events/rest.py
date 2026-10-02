"""rest.py — rest to restore HP and MP."""
from terma.util.logger import logger, event_logger
from terma.ui.options import ui_text_panel, Option
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from terma.core.core import Core

# How much of max HP/MP is restored per rest (20 % by default)
_HP_RESTORE_RATIO = 0.20
_MP_RESTORE_RATIO = 0.25


@event_logger
def rest(core: "Core", event=None, probability: float = 0) -> None:
    """Rest to recover HP and MP.

    Restores _HP_RESTORE_RATIO of max_hp and _MP_RESTORE_RATIO of max_mp.
    Neither stat is allowed to exceed its maximum.
    """
    player = core.player

    hp_gain = max(1, int(player.max_hp * _HP_RESTORE_RATIO))
    mp_gain = max(1, int(player.max_mp * _MP_RESTORE_RATIO))

    # Clamp to max values
    actual_hp = min(hp_gain, player.max_hp - player.hp)
    actual_mp = min(mp_gain, player.max_mp - player.mp)

    player.modify_attribute("hp", actual_hp, "rest")
    player.modify_attribute("mp", actual_mp, "rest")

    logger.info(f"rest(): +{actual_hp} HP, +{actual_mp} MP")

    core.console.clear_display()
    core.console.print(
        ui_text_panel(
            text=(
                f"\U000F02E3 You rest for a while...\n"
                f"[green]+{actual_hp} HP[/green]  [cyan]+{actual_mp} MP[/cyan]\n"
                f"HP: {player.hp}/{player.max_hp}  MP: {player.mp}/{player.max_mp}"
            )
        )
    )
    core.console.print(
        Option(text="Proceed", func=lambda: core.goto_next(), next_node=core.next_node)
    )
