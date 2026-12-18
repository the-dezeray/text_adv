"""faith.py — faith/prayer mechanic using faith and luck stats."""
import random
from typing import TYPE_CHECKING, Callable, Any

from terma.ui.options import ui_text_panel, Option
from terma.util.logger import event_logger, logger

if TYPE_CHECKING:
    from terma.core.core import Core


def prayer_chance(faith: int, luck: int, difficulty: int = 10) -> float:
    """Calculate prayer success chance.

    Base chance: 20%
    Faith contributes up to 55% (at 20 faith)
    Luck contributes up to 15% (at 20 luck)
    Difficulty penalty: -5% per point above 10 (difficulty 10 is neutral)
    Clamped to [0.05, 0.95].
    """
    chance = (
        0.20
        + min(max(faith, 0), 20) * 0.0275
        + min(max(luck, 0), 20) * 0.0075
        - (difficulty - 10) * 0.05
    )
    return max(0.05, min(0.95, chance))


@event_logger
def pray(
    core: "Core",
    difficulty: int = 10,
    text: str = "",
    roll: float | None = None,
    on_success: Callable[[], None] | str | None = None,
    on_fail: Callable[[], None] | str | None = None,
) -> None:
    """Attempt a prayer.

    On success, restores up to 5 HP and 5 MP clamped to max_hp/max_mp.
    On failure, no restore occurs.
    """
    if core is None:
        raise ValueError("Core is None")

    if roll is None:
        roll = random.random()

    chance = prayer_chance(core.player.faith, core.player.luck, difficulty)
    success = roll < chance

    core.console.clear_display()

    if success:
        logger.info(f"pray(): success (roll={roll:.2f} < {chance:.2f}, difficulty={difficulty})")

        # Heal HP (up to 5, clamped to max_hp)
        hp_gap = max(0, core.player.max_hp - core.player.hp)
        actual_hp = min(5, hp_gap)
        if actual_hp > 0:
            core.player.modify_attribute("hp", actual_hp, "prayer")

        # Restore MP (up to 5, clamped to max_mp)
        mp_gap = max(0, core.player.max_mp - core.player.mp)
        actual_mp = min(5, mp_gap)
        if actual_mp > 0:
            core.player.modify_attribute("mp", actual_mp, "prayer")

        # Build message
        if text:
            message = text
        else:
            message = "A warm light answers your prayer."

        if actual_hp > 0 or actual_mp > 0:
            parts = []
            if actual_hp > 0:
                parts.append(f"+{actual_hp} HP")
            if actual_mp > 0:
                parts.append(f"+{actual_mp} MP")
            message += "\n" + " / ".join(parts)

        core.console.print(ui_text_panel(text=message))

        if callable(on_success):
            on_success()
        elif isinstance(on_success, str) and ("(" in on_success or "." in on_success):
            from terma.core.function_runner import execute_string
            execute_string(core, on_success)
    else:
        logger.info(f"pray(): failure (roll={roll:.2f} >= {chance:.2f}, difficulty={difficulty})")

        if text:
            message = text
        else:
            message = "The heavens remain silent."

        core.console.print(ui_text_panel(text=message))

        if callable(on_fail):
            on_fail()
        elif isinstance(on_fail, str) and ("(" in on_fail or "." in on_fail):
            from terma.core.function_runner import execute_string
            execute_string(core, on_fail)

    core.console.print(Option(text="Proceed", func=lambda: core.goto_next(), next_node=core.next_node))