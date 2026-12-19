from terma.ui.options import ui_text_panel
from terma.util.logger import logger, event_logger
from rich.panel import Panel
from rich.text import Text
from rich.align import Align
from rich.padding import Padding
from rich.table import Table
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from terma.core.core import Core

# Maps effect names to (icon, colour, hp_delta, description)
EFFECT_DATA: dict = {
    "frost":    ("\uf2dc", "cyan1",      -15, "are frozen in place, limbs stiff with cold."),
    "cold":     ("\uf2dc", "cyan",       -10, "feel a biting chill seep into your bones."),
    "burn":     ("\uf46a", "red1",       -25, "are engulfed in searing flames."),
    "poison":   ("\uf0e2", "green",      -20, "feel venom coursing through your veins."),
    "bleed":    ("\uf1b8", "red",        -18, "are bleeding heavily from your wounds."),
    "shock":    ("\uf0e7", "yellow",     -20, "are struck by a bolt of lightning."),
    "stun":     ("\uf0e7", "blue",        0,  "are dazed and stunned, unable to act."),
    "regen":    ("\uf004", "green",      +20, "feel your wounds knitting together."),
    "haste":    ("\uf554", "cyan",        0,  "feel a surge of speed course through you."),
    "bless":    ("\uf005", "gold1",      +15, "feel divine energy fortify your body."),
    "blindness": ("\uf06e", "grey50",     0,  "are blinded and cannot see."),
    "charm":    ("\uf004", "magenta",     0,  "are charmed and cannot resist."),
    "star_curse": ("\uf005", "blue",    -10,  "feel a cold celestial curse settle over you."),
    "curse":    ("\uf005", "magenta",    -10,  "are afflicted by a lingering curse."),
    "slow":     ("\uf252", "cyan",        0,  "feel your movements slow to a crawl."),
}

# Fallback metadata for story-defined effects not listed above (neutral, no HP loss)
UNKNOWN_EFFECT_DATA = ("\uf005", "white", 0, "are affected by a strange effect.")

DURATION_TURNS: dict = {
    "short":  1,
    "medium": 3,
    "long":   5,
}


def apply_effect(core: "Core", effect: str = "frost", duration: str = "medium", text: str = "", str: str = "") -> None:
    """Apply a named status effect to the player.

    Looks up effect metadata, displays a styled panel, then calls
    player.modify_attribute() so the HP delta is real.
    """
    effect = (effect or "frost").lower()
    data = EFFECT_DATA.get(effect, UNKNOWN_EFFECT_DATA)
    icon, color, hp_delta, description = data

    duration_key = duration.lower() if hasattr(duration, "lower") else duration
    turn_count = DURATION_TURNS.get(duration_key or "medium", 3)
    try:
        turn_count = max(1, int(duration))
    except (TypeError, ValueError):
        pass

    # Use the caller-supplied narrative text if provided, otherwise use the
    # generic description from EFFECT_DATA.
    narrative = str or text or f"You {description}"

    # Build the display panel
    title_text  = Text(f"{icon} {effect.upper()}", style=f"bold {color}")
    desc_text   = Text(narrative, style="white")
    hp_label    = "HP" if hp_delta <= 0 else "+HP"
    damage_text = Text(f"\uf004 {hp_delta:+d} {hp_label}", style="bold red" if hp_delta < 0 else "bold green")
    dur_text    = Text(f"\uf017 {turn_count} turns", style="dim")

    table = Table.grid(padding=(0, 1))
    table.add_row(desc_text)
    table.add_row(damage_text, dur_text)

    panel = Panel(
        Align.center(table),
        title=title_text,
        title_align="left",
        subtitle="Status Effect",
        subtitle_align="right",
        border_style=color,
        expand=True,
        width=60,
    )

    core.console.clear_display()
    core.console.print(Align(Padding(panel, pad=(2, 0, 0, 0)), align="center"))

    # --- Actually mutate player state ---
    if hp_delta != 0:
        core.player.modify_attribute("hp", hp_delta, narrative)

    # Persist status effects on the player
    if hp_delta == 0:
        # hp_delta==0 effect (e.g. stun, haste): full duration, no HP tick
        core.player.add_effect(effect, turns=turn_count, per_turn=0)
    elif turn_count > 1:
        # Keep the immediate HP delta as the first tick, register ongoing effect
        core.player.add_effect(effect, turns=turn_count - 1, per_turn=hp_delta)

    core.goto_next()


def remove_effect(core: "Core", effect: str = "", duration: str = None, text: str = "") -> None:
    """Remove a named status effect (or all effects when no name is given)."""
    if core is None:
        raise ValueError("Core is None")

    player = core.player
    target = str(effect or "").strip().lower()
    effects = getattr(player, "active_effects", None)

    if isinstance(effects, list):
        if target:
            player.active_effects = [
                eff for eff in effects
                if str(eff.get("name", "")).strip().lower() != target
            ]
        else:
            player.active_effects = []

    logger.info(f"remove_effect(): removed '{effect or 'all'}'")
    core.console.clear_display()
    core.console.print(ui_text_panel(text=text or f"The {effect} effect fades."))
    core.goto_next()
