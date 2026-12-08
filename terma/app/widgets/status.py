"""One-line HP / MP / gold / location bar."""

from __future__ import annotations

from rich.text import Text
from textual.widgets import Static

BAR_CELLS = 10


def _bar(current: int, maximum: int) -> tuple[str, str]:
    maximum = max(1, maximum)
    current = max(0, min(current, maximum))
    filled = round(BAR_CELLS * current / maximum)
    colour = "#3fb950" if current > maximum * 0.5 else "#d29922"
    if current <= maximum * 0.25:
        colour = "#f85149"
    return "█" * filled + "░" * (BAR_CELLS - filled), colour


class StatusBar(Static):
    """Displays the player's vitals and current location."""

    def update_status(self, player, location: str = "") -> None:
        hp_bar, hp_colour = _bar(player.hp, player.max_hp)
        mp_bar, mp_colour = _bar(player.mp, player.max_mp)

        line = Text()
        line.append(" HP ", style="bold #0d1117 on #3fb950")
        line.append(f" {hp_bar} ", style=hp_colour)
        line.append(f"{player.hp}/{player.max_hp}", style="bold #d6d6d6")
        line.append("   ")
        line.append(" MP ", style="bold #0d1117 on #58a6ff")
        line.append(f" {mp_bar} ", style=mp_colour)
        line.append(f"{player.mp}/{player.max_mp}", style="bold #d6d6d6")
        line.append("   ")
        line.append("GOLD ", style="#8b949e")
        line.append(str(player.cash), style="bold #d9a441")
        if location:
            line.append("   ")
            line.append("◆ ", style="#d9a441")
            line.append(location, style="#8b949e")
        self.update(line)
