"""persuade.py — persuasion mechanic using charm and luck stats."""
import random
from typing import TYPE_CHECKING, Callable, Any

from terma.ui.options import ui_text_panel, Option
from terma.util.logger import event_logger, logger

if TYPE_CHECKING:
    from terma.core.core import Core


def persuade_chance(charm: int, luck: int, difficulty: int = 10) -> float:
    """Calculate persuasion success chance.

    Base chance: 30%
    Charm contributes up to 50% (at 20 charm)
    Luck contributes up to 15% (at 20 luck)
    Difficulty penalty: -5% per point above 10 (difficulty 10 is neutral)
    Clamped to [0.05, 0.95].
    """
    chance = (
        0.30
        + min(max(charm, 0), 20) * 0.025
        + min(max(luck, 0), 20) * 0.0075
        - (difficulty - 10) * 0.05
    )
    return max(0.05, min(0.95, chance))


def resolve_persuade(
    core: "Core",
    target: str = "",
    difficulty: int = 10,
    roll: float | None = None,
    on_success: Callable[[], None] | str | None = None,
    on_fail: Callable[[], None] | str | None = None,
) -> bool:
    """Resolve a persuasion attempt and print result.

    Returns True on success, False on failure.
    Calls on_success/on_fail callbacks (callable or code-string).
    """
    if roll is None:
        roll = random.random()

    chance = persuade_chance(core.player.charm, core.player.luck, difficulty)
    success = roll < chance

    core.console.clear_display()

    label = target or "them"

    if success:
        logger.info(f"resolve_persuade(): success (roll={roll:.2f} < {chance:.2f}, target={target}, difficulty={difficulty})")
        core.console.print(ui_text_panel(text=f"\U000F04E4 You persuade {label}!"))
        if callable(on_success):
            on_success()
        elif isinstance(on_success, str) and ("(" in on_success or "." in on_success):
            from terma.core.function_runner import execute_string
            execute_string(core, on_success)
    else:
        logger.info(f"resolve_persuade(): failure (roll={roll:.2f} >= {chance:.2f}, target={target}, difficulty={difficulty})")
        core.console.print(ui_text_panel(text=f"Your words fail to persuade {label}."))
        if callable(on_fail):
            on_fail()
        elif isinstance(on_fail, str) and ("(" in on_fail or "." in on_fail):
            from terma.core.function_runner import execute_string
            execute_string(core, on_fail)

    return success


@event_logger
def persuade(
    core: "Core",
    target: str = "",
    difficulty: int = 10,
    on_success: Callable[[], None] | str | None = None,
    on_fail: Callable[[], None] | str | None = None,
    roll: float | None = None,
) -> None:
    """Attempt to persuade someone.

    target and difficulty are logged but not used in the success message.
    Shows a single 'Proceed' button.
    """
    if core is None:
        raise ValueError("Core is None")

    core.console.clear_display()
    resolve_persuade(core, target=target, difficulty=difficulty, roll=roll,
                     on_success=on_success, on_fail=on_fail)
    core.console.print(Option(text="Proceed", func=lambda: core.goto_next(), next_node=core.next_node))