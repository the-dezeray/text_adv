"""Tests for the gamble event mechanic (terma/core/events/gamble.py)."""
import pytest

from terma.core.events.gamble import gamble, place_bet, win_chance


class StubPlayer:
    def __init__(self, cash=100, luck=10):
        self.cash = cash
        self.luck = luck

    def modify_attribute(self, property, amount, text=""):
        assert property == "cash"
        self.cash += amount


class StubConsole:
    def __init__(self):
        self.printed = []

    def clear_display(self):
        pass

    def print(self, *args, **kwargs):
        self.printed.append(args)


class StubCore:
    def __init__(self, player):
        self.player = player
        self.console = StubConsole()
        self.next_node = 1
        self.proceeded = False

    def goto_next(self):
        self.proceeded = True


def test_win_chance_scales_with_luck():
    assert win_chance(0) == pytest.approx(0.40)
    assert win_chance(10) == pytest.approx(0.50)
    assert win_chance(20) == pytest.approx(0.60)
    assert win_chance(999) == pytest.approx(0.60)  # clamped
    assert win_chance(-5) == pytest.approx(0.40)   # clamped


def test_winning_bet_profits_the_stake():
    player = StubPlayer(cash=100, luck=10)
    won, delta, bet = place_bet(player, amount=30, roll=0.0)
    assert (won, delta, bet) == (True, 30, 30)
    assert player.cash == 130


def test_losing_bet_costs_the_stake():
    player = StubPlayer(cash=100, luck=10)
    won, delta, bet = place_bet(player, amount=30, roll=0.99)
    assert (won, delta, bet) == (False, -30, 30)
    assert player.cash == 70


def test_bet_is_clamped_to_all_in():
    player = StubPlayer(cash=25, luck=10)
    won, delta, bet = place_bet(player, amount=500, roll=0.99)
    assert (won, delta, bet) == (False, -25, 25)
    assert player.cash == 0  # never negative


def test_no_bet_when_broke_or_invalid_amount():
    for cash, amount in [(0, 10), (100, 0), (100, -5), (100, "lots")]:
        player = StubPlayer(cash=cash)
        assert place_bet(player, amount=amount, roll=0.0) == (None, 0, 0)
        assert player.cash == cash


def test_gamble_event_shows_proceed_and_fires_callback(monkeypatch):
    import random as random_module

    monkeypatch.setattr(random_module, "random", lambda: 0.0)  # always wins
    player = StubPlayer(cash=100, luck=10)
    core = StubCore(player)
    calls = []
    gamble(core, amount=40, on_win=lambda: calls.append("win"),
           on_lose=lambda: calls.append("lose"))
    assert player.cash == 140
    assert calls == ["win"]
    assert len(core.console.printed) == 2  # result panel + Proceed option


def test_gamble_callable_from_story_yaml_string(monkeypatch):
    """The exact string a story node would carry: gamble(amount=40, core=core)."""
    import random as random_module

    from terma.core.function_runner import execute_string

    monkeypatch.setattr(random_module, "random", lambda: 0.99)  # always loses
    player = StubPlayer(cash=100, luck=10)
    core = StubCore(player)
    execute_string(core, "gamble(amount=40, core=core)")
    assert player.cash == 60
