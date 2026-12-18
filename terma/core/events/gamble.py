"""gamble.py — bet cash on a coin flip; luck shifts the odds."""
import random
from terma.util.logger import logger, event_logger
from terma.ui.options import ui_text_panel, Option
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from terma.core.core import Core
    from terma.objects.player import Player


def win_chance(luck: int) -> float:
    """Win probability: 40 % (luck 0) to 60 % (luck 20+), 50 % at default luck 10."""
    ratio = min(max(luck, 0), 20) / 20
    return 0.40 + ratio * 0.20


def place_bet(player: "Player", amount: int = 10, roll: float = None):
    """Resolve one bet against ``player.cash``.

    Returns ``(won, delta, bet)``:
    - ``(None, 0, 0)`` — no bet placed (amount <= 0, or player has no cash).
    - ``(True, bet, bet)`` — win: profit equal to the stake (stake returned
      plus winnings, i.e. double your money).
    - ``(False, -bet, bet)`` — lose: the stake is gone.

    A stake larger than the player's cash is clamped to an all-in bet, so
    cash can never go negative. ``roll`` may be passed in tests; otherwise
    a random roll in [0, 1) is used.
    """
    try:
        bet = int(amount)
    except (TypeError, ValueError):
        return None, 0, 0
    if bet <= 0 or player.cash <= 0:
        return None, 0, 0

    bet = min(bet, player.cash)
    if roll is None:
        roll = random.random()
    won = roll < win_chance(player.luck)
    delta = bet if won else -bet
    player.modify_attribute("cash", delta, f"gambled {'won' if won else 'lost'} {bet}")
    logger.info(f"gamble(): bet {bet}, roll {roll:.2f}, won={won}, cash {player.cash}")
    return won, delta, bet


@event_logger
def gamble(core: "Core", amount: int = 10, on_win=None, on_lose=None) -> None:
    """Bet ``amount`` cash on a coin flip (callable from story YAML).

    ``gamble(amount=50, core=core)`` — stakes 50 cash (clamped to all-in
    when the player carries less). Win and you profit the stake; lose and
    it is gone. Win chance rises with the player's luck (40% at luck 0,
    50% at the default 10, 60% at luck 20+). With no cash, nothing is
    staked and ``on_lose`` fires.
    """
    if core is None:
        raise ValueError("Core is None")

    player = core.player
    won, delta, bet = place_bet(player, amount)

    core.console.clear_display()
    if won is None:
        logger.info("gamble(): no bet placed (invalid amount or no cash)")
        core.console.print(ui_text_panel(
            text="You reach for your coin purse… but there is nothing to wager."))
        if on_lose:
            on_lose()
    elif won:
        core.console.print(ui_text_panel(
            text=(f"\U000F05A2 The coin lands in your favour! "
                  f"[green]+{delta} cash[/green]\n"
                  f"Cash: {player.cash}")))
        if on_win:
            on_win()
    else:
        core.console.print(ui_text_panel(
            text=(f"\U000F05A2 The coin lands against you. "
                  f"[red]-{bet} cash[/red]\n"
                  f"Cash: {player.cash}")))
        if on_lose:
            on_lose()

    core.console.print(Option(text="Proceed", func=lambda: core.goto_next(), next_node=core.next_node))
