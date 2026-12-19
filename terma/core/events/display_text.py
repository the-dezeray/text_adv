from terma.util.logger import logger, event_logger
from terma.ui.options import ui_text_panel, Option
from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:
    from terma.core.core import Core


@event_logger
def display_text(core: "Core", text: str = "", on_success: Callable | str | None = None) -> None:
    """Display a block of narrative text and offer a Proceed option."""
    if core is None:
        raise ValueError("Core is None")

    logger.info(f"display_text: {text}")
    core.console.clear_display()
    core.console.print(ui_text_panel(text=text or "You rest for a while."))

    if callable(on_success):
        on_success()
    elif isinstance(on_success, str) and ("(" in on_success or "." in on_success):
        from terma.core.function_runner import execute_string
        execute_string(core, on_success)

    core.console.print(
        Option(
            text="Proceed",
            func=lambda: core.goto_next(),
            next_node=core.next_node,
        )
    )
