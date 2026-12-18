"""This module contains the run event."""

import random
from typing import TYPE_CHECKING, Optional, Callable, Union

from terma.ui.options import ui_text_panel, Option
from terma.util.logger import logger, event_logger

if TYPE_CHECKING:
    from terma.core.core import Core


def escape_chance(agility: int, luck: int) -> float:
    """Calculate escape success chance based on agility and luck.

    Base chance: 35%
    Agility contributes up to 40% (at 20 agility)
    Luck contributes up to 15% (at 20 luck)
    Clamped to [0.05, 0.95].
    """
    chance = (
        0.35
        + min(max(agility, 0), 20) / 20 * 0.40
        + min(max(luck, 0), 20) / 20 * 0.15
    )
    return max(0.05, min(0.95, chance))


@event_logger
def run(
    core: "Core",
    fail: Optional[bool] = None,
    decision: Optional[bool] = None,
    on_success: Optional[Callable[[], None]] = None,
    on_fail: Optional[Callable[[], None]] = None,
) -> None:
    """Attempt an escape action.

    If fail is explicitly True, the escape fails.
    If fail is explicitly False, the escape succeeds.
    Otherwise, compute escape chance from agility + luck and roll.
    """
    if decision is None:
        # Initial call, trigger immediate resolution
        core.console.clear_display()
        core.console.print(ui_text_panel(text="Attempting escape..."))
        run(core=core, decision=True, fail=fail, on_success=on_success, on_fail=on_fail)
        return

    # decision=True path: compute outcome
    if fail is True:
        success = False
    elif fail is False:
        success = True
    else:
        chance = escape_chance(core.player.agility, core.player.luck)
        success = random.random() < chance

    core.console.clear_display()

    if success:
        msg = "You successfully escape!"
        logger.info(f"run(): success (agility={core.player.agility}, luck={core.player.luck})")
        core.console.print(ui_text_panel(text=msg))
        if callable(on_success):
            on_success()
        elif isinstance(on_success, str) and ("(" in on_success or "." in on_success):
            from terma.core.function_runner import execute_string
            execute_string(core, on_success)
        if callable(on_fail):
            pass  # on_fail not called on success
    else:
        msg = "You fail to escape!"
        logger.info(f"run(): fail (agility={core.player.agility}, luck={core.player.luck})")
        core.console.print(ui_text_panel(text=msg))
        if callable(on_fail):
            on_fail()
        elif isinstance(on_fail, str) and ("(" in on_fail or "." in on_fail):
            from terma.core.function_runner import execute_string
            execute_string(core, on_fail)
        if callable(on_success):
            pass  # on_success not called on fail

    core.console.print(Option(text="Proceed", func=lambda: core.goto_next(), next_node=core.next_node))
