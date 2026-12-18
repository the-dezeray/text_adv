"""Tests for persistent player status effects."""
import pytest

from terma.objects.player import Player
from terma.core.events.apply_effect import apply_effect, DURATION_TURNS
from terma.core.core import Core as CoreType


class StubConsole:
    def __init__(self):
        self.printed = []
        self.display_cleared = False

    def clear_display(self):
        self.display_cleared = True

    def print(self, *args, **kwargs):
        self.printed.append(args)


class StubCore:
    def __init__(self, player=None):
        self.player = player if player is not None else Player()
        self.console = StubConsole()
        self.next_node = 1
        self.proceeded = False

    def goto_next(self):
        self.proceeded = True


# ============================================================================
# Player.add_effect / tick_effects tests
# ============================================================================

def test_player_add_effect_creates_new_effect():
    player = Player()
    player.add_effect("frost", turns=3, per_turn=-10)
    assert len(player.active_effects) == 1
    assert player.active_effects[0] == {"name": "frost", "turns_left": 3, "per_turn": -10}


def test_player_add_effect_refreshes_existing_effect():
    player = Player()
    player.add_effect("frost", turns=3, per_turn=-10)
    player.add_effect("frost", turns=5, per_turn=-15)
    assert len(player.active_effects) == 1
    # max() for both turns_left and per_turn
    assert player.active_effects[0] == {"name": "frost", "turns_left": 5, "per_turn": -15}


def test_player_tick_effects_applies_damage_per_turn():
    player = Player()
    player.add_effect("frost", turns=3, per_turn=-10)
    player.hp = 100

    # Tick 1
    delta = player.tick_effects()
    assert delta == -10
    assert player.hp == 100  # tick_effects returns delta, doesn't apply it
    assert len(player.active_effects) == 1
    assert player.active_effects[0]["turns_left"] == 2


def test_player_tick_effects_decrements_turns():
    player = Player()
    player.add_effect("frost", turns=3, per_turn=-10)
    assert player.active_effects[0]["turns_left"] == 3

    player.tick_effects()
    assert player.active_effects[0]["turns_left"] == 2

    player.tick_effects()
    assert player.active_effects[0]["turns_left"] == 1

    player.tick_effects()
    assert player.active_effects[0]["turns_left"] == 0


def test_player_tick_effects_drops_expired_effects():
    player = Player()
    player.add_effect("frost", turns=1, per_turn=-10)

    # First tick: turns_left goes from 1 to 0, effect is still in list
    player.tick_effects()
    assert len(player.active_effects) == 1
    assert player.active_effects[0]["turns_left"] == 0

    # Second tick: turns_left <= 0, effect is dropped
    player.tick_effects()
    assert len(player.active_effects) == 0


def test_player_tick_effects_zero_delta_status():
    player = Player()
    player.add_effect("stun", turns=3, per_turn=0)

    assert player.tick_effects() == 0
    assert len(player.active_effects) == 1
    assert player.active_effects[0]["turns_left"] == 2

    player.tick_effects()
    assert player.active_effects[0]["turns_left"] == 1

    player.tick_effects()
    assert player.active_effects[0]["turns_left"] == 0
    # Expired entry is dropped on the next tick (same as entity.tick_effects)
    player.tick_effects()
    assert len(player.active_effects) == 0


def test_player_tick_effects_accumulates_multiple_effects():
    player = Player()
    player.add_effect("frost", turns=3, per_turn=-10)
    player.add_effect("regen", turns=2, per_turn=+5)

    delta = player.tick_effects()
    assert delta == -5  # -10 + 5
    assert len(player.active_effects) == 2


def test_player_is_dead_default_false():
    player = Player()
    assert player.is_dead() is False
    player.hp = 0
    assert player.is_dead() is True
    player.hp = -5
    assert player.is_dead() is True
    player.hp = 1
    assert player.is_dead() is False


def test_player_defending_default_false():
    player = Player()
    assert player.defending is False


def test_player_to_dict_preserves_active_effects_and_defending():
    player = Player()
    player.defending = True
    player.add_effect("frost", turns=3, per_turn=-10)
    player.add_effect("stun", turns=2, per_turn=0)

    data = player.to_dict()
    assert data["defending"] is True
    assert data["active_effects"] == [
        {"name": "frost", "turns_left": 3, "per_turn": -10},
        {"name": "stun", "turns_left": 2, "per_turn": 0},
    ]

    # Roundtrip
    restored = Player(data)
    assert restored.defending is True
    assert restored.active_effects == [
        {"name": "frost", "turns_left": 3, "per_turn": -10},
        {"name": "stun", "turns_left": 2, "per_turn": 0},
    ]


# ============================================================================
# apply_effect tests
# ============================================================================

def test_apply_effect_short_duration_applies_immediate_and_no_ongoing():
    """1-turn effect: immediate HP delta only, no ongoing effect."""
    core = StubCore()
    player = core.player
    initial_hp = player.hp

    # 'short' = 1 turn, frost = -15
    apply_effect(core, effect="frost", duration="short")
    assert player.hp == initial_hp - 15
    assert player.active_effects == []
    assert core.console.display_cleared
    assert core.proceeded


def test_apply_effect_medium_duration_applies_immediate_and_registers_ongoing():
    """3-turn effect: immediate + 2 remaining ticks."""
    core = StubCore()
    player = core.player
    initial_hp = player.hp

    # 'medium' = 3 turns, frost = -15
    apply_effect(core, effect="frost", duration="medium")
    assert player.hp == initial_hp - 15
    assert len(player.active_effects) == 1
    assert player.active_effects[0]["name"] == "frost"
    assert player.active_effects[0]["turns_left"] == 2  # turn_count - 1
    assert player.active_effects[0]["per_turn"] == -15


def test_apply_effect_hp_delta_zero_registers_status():
    """hp_delta==0 effect registers with turns but per_turn=0."""
    core = StubCore()
    player = core.player
    initial_hp = player.hp

    # 'stun' = 0 HP delta, 'medium' = 3 turns
    apply_effect(core, effect="stun", duration="medium")
    assert player.hp == initial_hp  # no change
    assert len(player.active_effects) == 1
    assert player.active_effects[0]["name"] == "stun"
    assert player.active_effects[0]["turns_left"] == 3
    assert player.active_effects[0]["per_turn"] == 0


# ============================================================================
# Core.goto_next ticks player active effects tests
# ============================================================================

class LightweightCore:
    """Minimal stub for testing Core.goto_next behavior."""
    def __init__(self):
        self.next_node = "node_2"
        self.chapter_id = "node_1"
        self.player = Player()
        self.continue_game_called = False
        self.log = []

    def continue_game(self):
        self.continue_game_called = True

def test_goto_next_ticks_player_effects():
    core = LightweightCore()
    core.player.hp = 100
    core.player.add_effect("frost", turns=3, per_turn=-10)

    # Before goto_next
    assert len(core.player.active_effects) == 1
    assert core.player.active_effects[0]["turns_left"] == 3

    # Call the real Core.goto_next against the lightweight stub
    CoreType.goto_next(core)

    # Effect should have ticked
    assert core.player.hp == 90  # 100 + (-10)
    assert len(core.player.active_effects) == 1
    assert core.player.active_effects[0]["turns_left"] == 2
    assert core.chapter_id == "node_2"
    assert core.continue_game_called


def test_goto_next_no_crash_without_player():
    core = LightweightCore()
    core.player = None

    # Should not crash
    CoreType.goto_next(core)
    assert core.chapter_id == "node_2"
    assert core.continue_game_called


def test_goto_next_no_crash_without_tick_effects():
    core = LightweightCore()
    core.player = object()

    # Should not crash
    CoreType.goto_next(core)
    assert core.chapter_id == "node_2"
    assert core.continue_game_called
