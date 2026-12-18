"""skills.py — skill learning event."""
from typing import TYPE_CHECKING, Callable, Any

from terma.ui.options import ui_text_panel, Option
from terma.util.logger import event_logger, logger

if TYPE_CHECKING:
    from terma.core.core import Core


def _normalize_skill_key(skill: str) -> str:
    """Normalize skill name: strip, lowercase, replace spaces with underscores."""
    return str(skill).strip().lower().replace(" ", "_")


@event_logger
def learn_skill(
    core: "Core",
    skill: str = "",
    amount: int = 1,
    text: str = "",
    on_success: Callable[[], None] | str | None = None,
    on_fail: Callable[[], None] | str | None = None,
) -> None:
    """Learn a new skill or increase an existing one.

    skill is normalized (spaces -> underscores, lowercase).
    amount can be negative to unlearn/descend.

    Prints a panel with the result and a 'Proceed' button.
    """
    if core is None:
        raise ValueError("Core is None")

    if not skill:
        core.console.clear_display()
        core.console.print(ui_text_panel(text="No skill specified."))
        if callable(on_fail):
            on_fail()
        elif isinstance(on_fail, str) and ("(" in on_fail or "." in on_fail):
            from terma.core.function_runner import execute_string
            execute_string(core, on_fail)
        core.console.print(Option(text="Proceed", func=lambda: core.goto_next(), next_node=core.next_node))
        return

    # Ensure player.skills exists and is a dict
    if not hasattr(core.player, "skills") or not isinstance(core.player.skills, dict):
        core.player.skills = {}

    key = _normalize_skill_key(skill)
    old = core.player.skills.get(key, 0)
    core.player.skills[key] = old + amount
    new_level = core.player.skills[key]

    core.console.clear_display()

    if text:
        message = text
    else:
        message = f"You learn {key} (level {new_level})."

    core.console.print(ui_text_panel(text=message))

    if callable(on_success):
        on_success()
    elif isinstance(on_success, str) and ("(" in on_success or "." in on_success):
        from terma.core.function_runner import execute_string
        execute_string(core, on_success)

    core.console.print(Option(text="Proceed", func=lambda: core.goto_next(), next_node=core.next_node))