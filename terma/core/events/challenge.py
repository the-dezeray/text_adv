"""challenge.py — offer a challenge to the player with quest tracking."""
from typing import TYPE_CHECKING, Optional

from terma.ui.options import Option
from terma.util.logger import event_logger, logger

if TYPE_CHECKING:
    from terma.core.core import Core


@event_logger
def challenge(
    core: "Core",
    quest: str = "LabyrinthHeart",
    text: str = "",
    status: str = "active",
    goal: int = 1,
) -> None:
    """Challenge event that requires the player to make a choice and tracks quest state.

    ``challenge(core, quest='LabyrinthHeart', text='...', status='active', goal=3)``
    displays a panel with the challenge description and an option based on status:
    - 'active': 'Accept the challenge' (starts quest as active)
    - 'failed': 'Decline the challenge' (marks quest as failed or creates failed quest)
    - 'completed'/'complete': 'Complete the challenge' (marks quest as completed)
    """
    if core is None:
        raise ValueError("Core is None")

    player = core.player

    core.console.clear_display()

    # Default text if not provided
    if not text:
        text = f"A challenge awaits: {quest}"
    core.console.print(text)

    if status == "active":
        # Accept option starts or updates quest as active
        def accept_func():
            existing = player.get_quest(quest)
            if existing:
                player.update_quest(quest, status="active")
                logger.info(f"challenge '{quest}' accepted (updated to active)")
            else:
                player.start_quest(quest, goal=goal, status="active")
                logger.info(f"challenge '{quest}' accepted (started active, goal={goal})")
            core.goto_next()

        core.console.print(
            Option(text="Accept the challenge", func=accept_func, next_node=core.next_node)
        )

    elif status == "failed":
        # Decline option marks quest as failed
        def decline_func():
            existing = player.get_quest(quest)
            if existing:
                player.update_quest(quest, status="failed")
                logger.info(f"challenge '{quest}' declined (marked as failed)")
            else:
                player.start_quest(quest, goal=goal, status="failed")
                logger.info(f"challenge '{quest}' declined (started as failed, goal={goal})")
            core.goto_next()

        core.console.print(
            Option(text="Decline the challenge", func=decline_func, next_node=core.next_node)
        )

    elif status in ("completed", "complete"):
        # Complete option marks quest as completed
        def complete_func():
            existing = player.get_quest(quest)
            if existing:
                player.update_quest(quest, status="completed")
                logger.info(f"challenge '{quest}' completed (updated to completed)")
            else:
                player.start_quest(quest, goal=goal, status="completed")
                logger.info(f"challenge '{quest}' completed (started as completed, goal={goal})")
            core.goto_next()

        core.console.print(
            Option(text="Complete the challenge", func=complete_func, next_node=core.next_node)
        )
    else:
        # Unknown status, fallback to accept
        def fallback_func():
            core.goto_next()

        core.console.print(
            Option(text="Proceed", func=fallback_func, next_node=core.next_node)
        )
