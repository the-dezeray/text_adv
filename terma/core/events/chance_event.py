from terma.util.logger import logger, event_logger
from terma.ui.options import ui_text_panel, Option
from typing import TYPE_CHECKING, Callable, Optional, Union
import random

if TYPE_CHECKING:
    from terma.core.core import Core


@event_logger
def chance_event(
    core: "Core",
    on_success: Optional[Callable[[], None]] = None,
    on_fail: Optional[Callable[[], None]] = None,
    probability: float = 0.0,
    text: str = "",
    success_text: Optional[str] = None,
    fail_text: Optional[str] = None,
) -> None:
    """Resolve a random chance event.

    Roll against probability; success if roll < probability.
    Displays appropriate message and fires the selected callback.
    Callbacks can be callable or code strings (safe execution).
    """
    roll = random.random()
    success = roll < probability

    core.console.clear_display()

    # Determine which text to show
    if success:
        if success_text:
            msg = success_text
        elif text:
            msg = text
        else:
            msg = "The odds favor you this time."
    else:
        if fail_text:
            msg = fail_text
        elif text:
            msg = text
        else:
            msg = "Fate turns against you."

    # Build flavor text
    if probability > 0.5:
        flavor = f"\n(Odds: {probability*100:.0f}% success)"
    elif probability > 0:
        flavor = f"\n(Odds: {(1-probability)*100:.0f}% failure)"
    else:
        flavor = ""

    core.console.print(ui_text_panel(text=msg + flavor))

    # Determine callback
    callback = on_success if success else on_fail

    def proceed():
        if callable(callback):
            callback()
        elif isinstance(callback, str) and ("(" in callback or "." in callback):
            from terma.core.function_runner import execute_string
            execute_string(core, callback)
        core.goto_next()

    core.console.print(Option(text="Proceed", func=proceed, next_node=core.next_node))
