"""cast_ability.py — magical ability casting using MP stats."""
from typing import TYPE_CHECKING, Callable, Any

from terma.ui.options import ui_text_panel, Option
from terma.util.logger import event_logger, logger

if TYPE_CHECKING:
    from terma.core.core import Core


@event_logger
def cast_ability(
    core: "Core",
    ability: str = "arcane_bolt",
    mp_cost: int = 10,
    damage: int = 15,
    heal: int = 0,
    text: str = "",
    on_success: Callable[[], None] | str | None = None,
    on_fail: Callable[[], None] | str | None = None,
    target: Any = None,
) -> None:
    """Cast a magical ability.

    If MP is insufficient, prints error and calls on_fail, then proceeds.
    On success, deducts MP, applies damage to target (if any), heals player (if specified),
    and prints a panel with the result.

    target is used to find an entity to damage (hasattr(tgt, 'hp')).
    """
    if core is None:
        raise ValueError("Core is None")

    # Check MP
    if core.player.mp < mp_cost:
        core.console.clear_display()
        core.console.print(
            ui_text_panel(
                text=f"Not enough MP to cast {ability}. Current MP: {core.player.mp}, Cost: {mp_cost}"
            )
        )
        if callable(on_fail):
            on_fail()
        elif isinstance(on_fail, str) and ("(" in on_fail or "." in on_fail):
            from terma.core.function_runner import execute_string
            execute_string(core, on_fail)
        core.console.print(Option(text="Proceed", func=lambda: core.goto_next(), next_node=core.next_node))
        return

    # Deduct MP
    core.player.modify_attribute("mp", -mp_cost, f"cast {ability}")

    # Build message
    if text:
        message = text
    else:
        message = f"You cast {ability}!"

    # MP line
    message += f"\n-{mp_cost} MP (MP: {core.player.mp}/{core.player.max_mp})"

    # Healing (clamped to max_hp)
    if heal > 0:
        actual_heal = max(0, min(int(heal), core.player.max_hp - core.player.hp))
        if actual_heal > 0:
            core.player.modify_attribute("hp", actual_heal, ability)
            message += f"\n+{actual_heal} HP"

    # Damage
    if damage > 0:
        tgt = target if target is not None else getattr(core, "entity", None)
        if tgt is not None and hasattr(tgt, "hp"):
            old_hp = getattr(tgt, "hp", 0)
            tgt.hp = old_hp - int(damage)
            message += f"\n{damage} damage to {getattr(tgt, 'name', 'target')}"
        else:
            message += "\n(no target)"

    core.console.clear_display()
    core.console.print(ui_text_panel(text=message))

    if callable(on_success):
        on_success()
    elif isinstance(on_success, str) and ("(" in on_success or "." in on_success):
        from terma.core.function_runner import execute_string
        execute_string(core, on_success)

    core.console.print(Option(text="Proceed", func=lambda: core.goto_next(), next_node=core.next_node))