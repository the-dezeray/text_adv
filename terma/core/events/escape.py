"""escape.py — escape attempt event with agility and luck based success."""
import random
from typing import TYPE_CHECKING, Callable, Optional, Union

from terma.ui.options import ui_text_panel, Option
from terma.util.logger import event_logger, logger

if TYPE_CHECKING:
    from terma.core.core import Core


def escape_chance(agility: int, luck: int, difficulty: Optional[int] = None) -> float:
    """Calculate escape success chance.

    Base chance: 30%
    Agility contributes up to 60% (at 20 agility)
    Luck contributes up to 20% (at 20 luck)
    Difficulty penalty: -4% per point above 10 (difficulty 10 is neutral)
    Clamped to [0.05, 0.95].
    """
    threshold = 10 if difficulty is None else difficulty
    chance = (
        0.30
        + min(max(agility, 0), 20) * 0.03
        + min(max(luck, 0), 20) * 0.01
        - (threshold - 10) * 0.04
    )
    return max(0.05, min(0.95, chance))


def resolve_escape(
    core: "Core",
    type: str = "",
    difficulty: Optional[int] = None,
    roll: Optional[float] = None,
    on_success: Optional[Callable[[], None]] = None,
    on_fail: Optional[Callable[[], None]] = None,
) -> bool:
    """Resolve an escape attempt and print result.

    Returns True on success, False on failure.
    Calls on_success/on_fail callbacks (callable or code-string).
    """
    if roll is None:
        roll = random.random()

    core.console.clear_display()
    chance = escape_chance(core.player.agility, core.player.luck, difficulty)
    success = roll < chance

    type_label = type or "the area"

    if success:
        logger.info(f"resolve_escape(): success (type={type}, difficulty={difficulty}, roll={roll:.2f} < {chance:.2f})")
        core.console.print(ui_text_panel(
            text=f"\U000F04E4 You successfully escape {type_label}!"
        ))
        if callable(on_success):
            on_success()
        elif isinstance(on_success, str) and ("(" in on_success or "." in on_success):
            from terma.core.function_runner import execute_string
            execute_string(core, on_success)
    else:
        logger.info(f"resolve_escape(): caught (type={type}, difficulty={difficulty}, roll={roll:.2f} >= {chance:.2f})")
        core.console.print(ui_text_panel(
            text=f"\U000F0583 You are caught trying to escape {type_label}!"
        ))
        if callable(on_fail):
            on_fail()
        elif isinstance(on_fail, str) and ("(" in on_fail or "." in on_fail):
            from terma.core.function_runner import execute_string
            execute_string(core, on_fail)

    return success


@event_logger
def attempt_escape(
    core: "Core",
    type: str = "",
    difficulty: Optional[int] = None,
    on_success: Optional[Callable[[], None]] = None,
    on_fail: Optional[Callable[[], None]] = None,
) -> None:
    """Attempt to escape from a situation.

    Shows two choices: "run for it" (roll escape chance) and "run back"
    (automatically fails, no roll).

    type and difficulty are logged but not used in the success message.
    """
    core.console.clear_display()

    type_label = type or "the area"
    core.console.print(ui_text_panel(text=f"Trying to escape from {type_label}..."))

    # "run for it" button: rolls escape chance
    def run_for_it():
        resolve_escape(core, type=type, difficulty=difficulty, on_success=on_success, on_fail=on_fail)
        core.goto_next()

    # "run back" button: no roll, just go back
    def run_back():
        logger.info(f"attempt_escape(): run back (type={type}, difficulty={difficulty})")
        core.goto_next()

    core.console.print(Option(text="run for it", func=run_for_it))
    core.console.print(Option(text="run back", func=run_back))

