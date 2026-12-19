"""sidequest.py — offer a sidequest to the player with Accept/Decline options."""
from typing import TYPE_CHECKING, Callable, Any

from terma.ui.options import ui_text_panel, Option
from terma.util.logger import event_logger, logger

if TYPE_CHECKING:
    from terma.core.core import Core


def _execute_callback(callback: Any, core: "Core") -> None:
    """Execute a callback if provided. Supports callable or code-string."""
    if callback is None:
        return
    try:
        if callable(callback):
            callback()
        elif isinstance(callback, str):
            if "(" in callback or "." in callback:
                from terma.core.function_runner import execute_string
                execute_string(core, callback)
            else:
                logger.warning(f"sidequest: callback string '{callback}' not executable")
        else:
            logger.warning(f"sidequest: callback type {type(callback)} not supported")
    except Exception as e:
        logger.error(f"sidequest: callback execution failed: {e}")


@event_logger
def sidequest(
    core: "Core",
    quest: str = "LabyrinthHeart",
    text: str = "",
    goal: int = 1,
    status: str = "active",
    on_accept: Callable | str | None = None,
    on_fail: Callable | str | None = None,
) -> None:
    """Offer a sidequest to the player (callable from story YAML).

    ``sidequest(quest='LabyrinthHeart', text='...', goal=3, core=core)``
    displays a panel with the quest description and two options:
    'Accept the quest' (adds the quest and calls on_accept) or 'Decline'
    (calls on_fail without adding the quest).

    on_accept/on_fail can be callables or code-strings (with '(' or '.').
    """
    if core is None:
        raise ValueError("Core is None")

    player = core.player

    core.console.clear_display()

    # Default text if not provided
    display_text = text if text else f"New sidequest: {quest}"
    goal_line = f"Goal: {goal} objective(s)" if goal > 1 else "Goal: 1 objective"
    full_text = f"{display_text}\n[dim]{goal_line}[/dim]"

    core.console.print(ui_text_panel(text=full_text))

    # Accept option
    def accept_func():
        player.start_quest(quest, goal=goal, status=status)
        logger.info(f"sidequest '{quest}' accepted (status={status}, goal={goal})")
        _execute_callback(on_accept, core)
        core.goto_next()

    core.console.print(
        Option(text="Accept the quest", func=accept_func, next_node=core.next_node)
    )

    # Decline option
    def decline_func():
        logger.info(f"sidequest '{quest}' declined")
        _execute_callback(on_fail, core)
        core.goto_next()

    core.console.print(
        Option(text="Decline", func=decline_func, next_node=core.next_node)
    )


@event_logger
def load_sidequest(
    core: "Core",
    quest_id: str = "",
    objective: str = "",
    reward_location_node=None,
    goal: int | None = None,
    text: str = "",
    status: str = "active",
    on_accept: Callable | str | None = None,
    on_fail: Callable | str | None = None,
) -> None:
    """Offer a sidequest loaded from story YAML.

    Accepts the story-friendly arguments
    ``load_sidequest(quest_id='EchoingCrystals', objective='Find 3 Echoing
    Crystals', reward_location_node='-2', core=core)``.  The quest goal is
    inferred from the first number in ``objective`` (falling back to 1).
    """
    if core is None:
        raise ValueError("Core is None")

    quest_name = quest_id or "SideQuest"
    if goal is None:
        import re
        match = re.search(r"\d+", str(objective or ""))
        goal = int(match.group()) if match else 1
    goal = max(1, int(goal))

    display_text = text or f"New sidequest: {quest_name}"
    if objective:
        display_text += f"\n[dim]Objective: {objective}[/dim]"
    display_text += f"\n[dim]Goal: {goal} objective(s)[/dim]"

    core.console.clear_display()
    core.console.print(ui_text_panel(text=display_text))

    def accept_func():
        quest = core.player.start_quest(quest_name, goal=goal, status=status)
        if objective:
            quest["objective"] = objective
        if reward_location_node is not None:
            quest["reward_location_node"] = reward_location_node
        logger.info(f"load_sidequest '{quest_name}' accepted (goal={goal})")
        _execute_callback(on_accept, core)
        core.goto_next()

    def decline_func():
        logger.info(f"load_sidequest '{quest_name}' declined")
        _execute_callback(on_fail, core)
        core.goto_next()

    core.console.print(
        Option(text="Accept the quest", func=accept_func, next_node=core.next_node)
    )
    core.console.print(
        Option(text="Decline", func=decline_func, next_node=core.next_node)
    )
