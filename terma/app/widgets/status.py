"""One restrained status line: health, energy, and coin."""

from __future__ import annotations

from rich.text import Text
from textual.widgets import Static

from terma.app.theme import AMBER, DIM, FAINT, GREEN, RED, TEXT

BAR_CELLS = 8


def _bar(current: int, maximum: int, colour: str) -> Text:
    maximum = max(1, maximum)
    current = max(0, min(current, maximum))
    filled = round(BAR_CELLS * current / maximum)
    bar = Text()
    bar.append("█" * filled, style=colour)
    bar.append("░" * (BAR_CELLS - filled), style=FAINT)
    return bar


class StatusBar(Static):
    """Displays the player's vitals without coloured badges or panels."""

    def update_status(self, player, location: str = "") -> None:
        hp_ratio = player.hp / max(1, player.max_hp)
        hp_colour = GREEN if hp_ratio > 0.5 else AMBER if hp_ratio > 0.25 else RED

        width = self.content_region.width or self.size.width or 100
        line = Text()
        if width >= 58:
            line.append("hp ", style=DIM)
            line.append_text(_bar(player.hp, player.max_hp, hp_colour))
            line.append(f" {player.hp}/{player.max_hp}", style=TEXT)
            line.append("   ", style=FAINT)
            line.append("mp ", style=DIM)
            line.append_text(_bar(player.mp, player.max_mp, DIM))
            line.append(f" {player.mp}/{player.max_mp}", style=TEXT)
            line.append("   ", style=FAINT)
            line.append("gold ", style=DIM)
            line.append(str(player.cash), style=AMBER)
        elif width >= 34:
            line.append("hp ", style=DIM)
            line.append(f"{player.hp}/{player.max_hp}", style=hp_colour)
            line.append("   ", style=FAINT)
            line.append("mp ", style=DIM)
            line.append(f"{player.mp}/{player.max_mp}", style=TEXT)
            line.append("   ", style=FAINT)
            line.append("gold ", style=DIM)
            line.append(str(player.cash), style=AMBER)
        else:
            line.append("hp ", style=DIM)
            line.append(f"{player.hp}/{player.max_hp}", style=hp_colour)
            line.append("   ", style=FAINT)
            line.append("mp ", style=DIM)
            line.append(f"{player.mp}/{player.max_mp}", style=TEXT)

        if location:
            line.append("   ", style=FAINT)
            line.append(location, style=DIM)
        self.update(line)
