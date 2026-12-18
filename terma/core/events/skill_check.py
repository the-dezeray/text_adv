from terma.util.logger import logger
from terma.ui.options import ui_text_panel, Option
from typing import TYPE_CHECKING, Optional
from rich.rule import Rule

if TYPE_CHECKING:
    from terma.core.core import Core


def skill_check(
    core: "Core",
    skill: str = "",
    limit: int = 0,
    on_success=None,
    on_sucess=None,
    on_fail=None,
    difficulty: Optional[int] = None,
) -> None:
    """Check a player skill against a threshold.

    Supports:
      - skill_check(core=core, skill='hp', limit=2)
      - skill_check(skill='agility', difficulty=12, core=core)
      - on_sucess typo alias for on_success

    A defined value of 0 is valid; missing/undefined skills print error and advance.
    """
    # Support typo alias
    final_on_success = on_success if on_success is not None else on_sucess

    # Determine threshold
    threshold = difficulty if difficulty is not None else limit

    # Try core.player.get_attribute first
    skill_value = core.player.get_attribute(key=skill)
    if skill_value is None:
        # Try skills dict fallback
        skills_dict = getattr(core.player, "skills", {})
        if isinstance(skills_dict, dict):
            skill_value = skills_dict.get(skill)

    if skill_value is None:
        # Skill not defined anywhere
        logger.warning(f"skill_check: skill '{skill}' is not defined")
        core.console.print(ui_text_panel(
            text=f"[red]Skill '{skill}' is not defined[/red]"
        ))
        if callable(on_fail):
            on_fail()
        elif isinstance(on_fail, str) and ("(" in on_fail or "." in on_fail):
            from terma.core.function_runner import execute_string
            execute_string(core, on_fail)
        core.goto_next()
        return

    # Now compare value to threshold
    if skill_value >= threshold:
        logger.info(f"skill_check: '{skill}' ({skill_value}) >= {threshold} — success")
        core.console.print(Rule(title="Success!", align="center", style="bold green"))
        if callable(final_on_success):
            final_on_success()
        elif isinstance(final_on_success, str) and ("(" in final_on_success or "." in final_on_success):
            from terma.core.function_runner import execute_string
            execute_string(core, final_on_success)
        core.goto_next()
    else:
        logger.info(f"skill_check: '{skill}' ({skill_value}) < {threshold} — fail")
        core.console.print(Rule(title="Failed", align="center", style="bold red"))
        if callable(on_fail):
            on_fail()
        elif isinstance(on_fail, str) and ("(" in on_fail or "." in on_fail):
            from terma.core.function_runner import execute_string
            execute_string(core, on_fail)
        core.goto_next()
