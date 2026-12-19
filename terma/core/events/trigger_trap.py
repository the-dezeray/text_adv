from rich.align import Align
from rich.panel import Panel
from rich.text import Text
from rich.padding import Padding
from terma.ui.options import CustomRenderable, Option
from terma.util.logger import logger, event_logger
from terma.ui.options import Delay
from typing import TYPE_CHECKING
from terma.ui.options import TyperWritter
import random
if TYPE_CHECKING:
    from terma.core.core import Core
from terma.ui.options import ui_text_panel
from terma.core.function_runner import execute_string


def disarm_chance(agility: int, luck: int, lvl: int = 1) -> float:
    """Calculate the chance to disarm a trap.
    
    Base 25% + up to 45% from agility + up to 20% from luck,
    minus 5% per trap level, clamped to [5%, 95%].
    """
    agility_part = min(max(agility, 0), 20) / 20 * 0.45
    luck_part = min(max(luck, 0), 20) / 20 * 0.20
    lvl_penalty = (max(lvl, 1) - 1) * 0.05
    chance = 0.25 + agility_part + luck_part - lvl_penalty
    return max(0.05, min(0.95, chance))


@event_logger
def trigger_trap(core: "Core", type: str = "None", lvl: int = 1, text: str = "You have been hit by a trap") -> None:
    """Trigger a trap with dynamic presentation based on type and level."""
    core.console.print(Align(Panel(renderable="", height=2, width=20), align="center"))

    # Dynamic title: use provided type or default to generic "TRAP"
    if type and type.lower() not in ("none", ""):
        trap_title = f"{type.upper()} TRAP"
    else:
        trap_title = "TRAP"

    core.console.print(Align(Padding(renderable=f"[red]🡐🡐🡐{trap_title}🡐🡐[/red]"), align="center"))
    core.console.print(Delay(duration=1))

    core.console.print(Align(Padding(renderable=f"[dim red]{text}[/dim red]"), align="center"))
    core.console.print(Delay(duration=1))

    # Calculate damage dynamically
    base_damage = min(10 * max(lvl, 1), 80)
    text_damage = f"[orange_red1]" + "*" * 20 + "[/orange_red1]" + f" [red1]- {base_damage}[/red1]"
    core.console.print(Align(Padding(renderable=text_damage), align="center"))
    core.console.print(Delay(duration=0.3))
    core.console.print(Align(Padding(renderable="[cyan3]it stings but you try to recover and continue[/cyan3]"), align="center"))
    core.console.print(Delay(duration=0.3))
    core.console.print(TyperWritter(text=text))

    core.player.contact_with_trap(type, lvl)
    if core.player.is_dead() and core.player.is_revivable():
        core.player.revive()
        core.console.print(ui_text_panel(text="[bold green]A revive charm shatters and pulls you back from the brink![/bold green]"))
    core.goto_next()


@event_logger
def disarm_trap(core: "Core", type: str = "fire", lvl: int = 1, on_success=None, on_fail=None, roll: float | None = None) -> bool:
    """Attempt to disarm a trap based on agility and luck.
    
    Args:
        core: The game core.
        type: The trap type for display.
        lvl: The trap level (affects difficulty).
        on_success: Callback for success (callable or code string).
        on_fail: Callback for failure (callable or code string).
        roll: Optional pre-determined random roll (for testing).
    
    Returns:
        True if disarmed successfully, False otherwise.
    """
    if roll is None:
        roll = random.random()
    
    chance = disarm_chance(core.player.agility, core.player.luck, lvl)
    success = roll < chance

    core.console.clear_display()

    if success:
        logger.info(f"disarm_trap(): success (roll {roll:.2f} < {chance:.2f})")
        core.console.print(
            ui_text_panel(text=f"[bold green]You deftly disarm the {type} trap![/bold green]")
        )
        if on_success:
            if isinstance(on_success, str) and ("(" in on_success or "." in on_success):
                execute_string(core, on_success)
            elif callable(on_success):
                on_success()
    else:
        logger.info(f"disarm_trap(): failed (roll {roll:.2f} >= {chance:.2f})")
        core.console.print(
            ui_text_panel(text=f"[bold red]You fail to disarm the {type} trap![/bold red]")
        )
        core.player.contact_with_trap(type, lvl)
        if on_fail:
            if isinstance(on_fail, str) and ("(" in on_fail or "." in on_fail):
                execute_string(core, on_fail)
            elif callable(on_fail):
                on_fail()

    core.console.print(Option(text="Proceed", func=lambda: core.goto_next()))
    return success
