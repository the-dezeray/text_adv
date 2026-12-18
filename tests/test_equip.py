"""Tests for the equip / armor mechanic."""
from terma.core.events.equip import best_defensive_weapon, equip, find_weapon
from terma.core.events.fight import (
    DEFENSE_MITIGATION_PER_POINT,
    MAX_MITIGATION,
    compute_damage,
    effective_defense,
)
from terma.objects.player import Player
from terma.objects.weapon import WeaponFactory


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


def test_player_effective_defense_includes_armor_and_equipped_gear():
    player = Player()
    assert player.equipped is None
    assert player.total_defense() == player.defense + player.armor

    player.armor = 5
    assert player.total_defense() == player.defense + 5

    player.equipped = "shield"
    assert player.equipped_weapon() is not None
    assert player.total_defense() == player.defense + 5 + 10


def test_equipped_state_survives_serialization_roundtrip():
    player = Player()
    player.equipped = "shield"
    data = player.to_dict()
    assert data["equipped"] == "shield"

    restored = Player(data)
    assert restored.equipped == "shield"
    assert restored.equipped_weapon() is not None
    assert restored.total_defense() == restored.defense + restored.armor + 10


def test_equipped_weapon_returns_none_when_not_carried():
    player = Player()
    player.equipped = "missing_weapon"
    assert player.equipped_weapon() is None
    assert player.total_defense() == player.defense + player.armor


def test_compute_damage_uses_armor_and_equipped_shield():
    player = Player()
    player.defense = 10
    player.armor = 0

    without_shield = compute_damage(100, None, player)
    assert without_shield == int(100 * (1 - 10 * DEFENSE_MITIGATION_PER_POINT))
    assert without_shield == 60

    player.equipped = "shield"  # +10 defence -> 20 total, capped at 75 %
    with_shield = compute_damage(100, None, player)
    expected_mitigation = min(
        (player.defense + 10) * DEFENSE_MITIGATION_PER_POINT, MAX_MITIGATION
    )
    assert with_shield == int(100 * (1 - expected_mitigation))
    assert with_shield < without_shield

    player.equipped = None
    player.armor = 5  # +5 armour -> 15 defence -> 60 % mitigation
    with_armor = compute_damage(100, None, player)
    assert with_armor == int(100 * (1 - 15 * DEFENSE_MITIGATION_PER_POINT))
    assert with_armor == 40


def test_damage_always_at_least_one():
    player = Player()
    player.defense = 1000
    player.armor = 1000
    player.equipped = "shield"
    assert effective_defense(player) == player.total_defense()
    assert compute_damage(1, None, player) == 1


def test_find_weapon_matches_display_name_and_yaml_key():
    player = Player()
    assert find_weapon(player, "shield").name == "shield"
    assert find_weapon(player, "SHIELD").name == "shield"
    assert find_weapon(player, "sword").name == "sword"
    assert find_weapon(player, "not_a_weapon") is None

    gate_shield = WeaponFactory.generate("gate_shield")
    player.inventory.add(gate_shield)
    assert find_weapon(player, "gate_shield") is gate_shield
    assert find_weapon(player, "cell_door") is gate_shield


def test_best_defensive_weapon_picks_highest_defence():
    player = Player()  # carries shield (10) and sword (0)
    assert best_defensive_weapon(player).name == "shield"

    gate_shield = WeaponFactory.generate("gate_shield")  # Cell Door, 12 defence
    player.inventory.add(gate_shield)
    assert best_defensive_weapon(player) is gate_shield


def test_equip_event_equips_named_shield_and_fires_callback():
    player = Player()
    core = StubCore(player)
    calls = []
    equip(core, item="shield", on_success=lambda: calls.append("ok"))
    assert player.equipped == "shield"
    assert calls == ["ok"]
    assert len(core.console.printed) == 2  # result panel + Proceed option


def test_equip_event_auto_selects_best_defensive_gear():
    player = Player()
    player.inventory.add(WeaponFactory.generate("gate_shield"))
    core = StubCore(player)
    equip(core)
    assert player.equipped == "Cell Door"


def test_equip_event_rejects_missing_and_non_defensive_items():
    player = Player()
    core = StubCore(player)
    calls = []
    equip(core, item="nothing_here", on_fail=lambda: calls.append("missing"))
    equip(core, item="sword", on_fail=lambda: calls.append("sword"))
    assert player.equipped is None
    assert calls == ["missing", "sword"]


def test_equip_callable_from_story_yaml_string():
    from terma.core.function_runner import execute_string

    player = Player()
    core = StubCore(player)
    execute_string(core, "equip(item='shield', core=core)")
    assert player.equipped == "shield"
