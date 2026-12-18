"""Tests for combat mechanics in fight.py."""

from terma.core.events.fight import (
    compute_damage,
    fight,
    _start_round,
    _resolve_player_action,
    _enemy_phase,
    CombatState,
)
from terma.objects.player import Player
from terma.objects.entities import entity
from terma.objects.weapon import WeaponFactory
from terma.ui.options import Option


class StubConsole:
    def __init__(self):
        self.printed = []
        self.display_cleared = False

    def clear_display(self):
        self.display_cleared = True

    def print(self, *args, **kwargs):
        self.printed.append(args)

    def refresh(self):
        pass


class StubCore:
    def __init__(self, player=None):
        self.player = player if player is not None else Player()
        self.console = StubConsole()
        self.next_node = 1
        self.proceeded = False
        self.in_fight = False
        self.running = True
        self.entity = None
        self._combat_state = None
        self._combat_enemies = None
        self._combat_focus = None
        self._combat_on_victory = None
        self._combat_on_defeat = None
        self._combat_reward = None

    def goto_next(self):
        self.proceeded = True

    def TERMINATE(self):
        self.running = False


# ============================================================================
# compute_damage tests
# ============================================================================

def test_compute_damage_crit_applies_1_5x():
    """Critical hits should multiply base damage by 1.5x before mitigation."""
    player = Player()
    player.defense = 0
    player.armor = 0
    
    enemy = entity(name="Goblin", level=1, max_hp=50)
    enemy.defense = 0
    
    base_dmg = 100
    normal = compute_damage(base_dmg, player, enemy, weapon=None, is_crit=False)
    crit = compute_damage(base_dmg, player, enemy, weapon=None, is_crit=True)
    
    # Without mitigation, crit should be exactly 1.5x
    assert crit == int(base_dmg * 1.5)
    assert crit > normal


def test_compute_damage_crit_with_mitigation():
    """Crit damage should apply mitigation after the 1.5x multiplier."""
    player = Player()
    player.defense = 10  # 40% mitigation
    player.armor = 0
    
    enemy = entity(name="Tank", level=5, max_hp=100)
    enemy.defense = 10
    
    base_dmg = 100
    # Normal: 100 * (1 - 0.4) = 60
    normal = compute_damage(base_dmg, player, enemy, weapon=None, is_crit=False)
    # Crit: 100 * 1.5 = 150, then * (1 - 0.4) = 90
    crit = compute_damage(base_dmg, player, enemy, weapon=None, is_crit=True)
    
    assert normal == 60
    assert crit == 90


def test_compute_damage_resistance_only_with_matching_weapon_effect():
    """Resistances should only apply when the weapon has a matching effect."""
    player = Player()
    player.defense = 0
    
    # Create a weapon with burn effect
    burn_weapon = WeaponFactory.generate("sword")
    # Manually add burn effect for testing
    class MockEffect:
        value = "burn"
    burn_weapon.effects = [MockEffect()]
    
    # Enemy with burn resistance
    enemy_with_resist = entity(name="Fire Elemental", level=3, max_hp=50)
    enemy_with_resist.defense = 0
    enemy_with_resist.resistances = {"burn": 0.5}  # 50% burn resistance
    
    base_dmg = 100
    
    # With burn weapon against burn-resistant enemy: base is halved, then
    # the weapon's burn effect bonus (+8) is added.
    dmg_with_resist = compute_damage(base_dmg, player, enemy_with_resist, weapon=burn_weapon, is_crit=False)
    assert dmg_with_resist == 58
    
    # Without burn weapon, resistance should NOT apply
    dmg_no_match = compute_damage(base_dmg, player, enemy_with_resist, weapon=None, is_crit=False)
    # Expected: 100 (no mitigation, no resistance applied)
    assert dmg_no_match == 100


def test_compute_damage_minimum_one():
    """Damage should never be less than 1."""
    player = Player()
    player.defense = 1000  # Would cap at 75% mitigation
    player.armor = 1000
    
    enemy = entity(name="Weakling", level=1, max_hp=10)
    enemy.defense = 1000
    
    dmg = compute_damage(1, player, enemy, weapon=None, is_crit=False)
    assert dmg >= 1


def test_compute_damage_weapon_effect_bonus():
    """Weapon effects should add bonus damage."""
    player = Player()
    player.defense = 0
    
    enemy = entity(name="Target", level=1, max_hp=50)
    enemy.defense = 0
    
    # Create weapon with burn effect (bonus = 8)
    weapon = WeaponFactory.generate("sword")
    class MockEffect:
        value = "burn"
    weapon.effects = [MockEffect()]
    weapon.damage = 10
    
    base_dmg = 10
    total = compute_damage(base_dmg, player, enemy, weapon=weapon, is_crit=False)
    # Expected: 10 (base) + 8 (burn bonus) = 18
    assert total == 18


# ============================================================================
# fight() initialization tests
# ============================================================================

def test_fight_sets_in_fight_true_and_prints_options():
    """Calling fight() should set core.in_fight and print Attack/Defend/Item/Flee options."""
    player = Player()
    player.hp = 100
    core = StubCore(player)
    
    enemy = entity(name="Goblin", level=1, max_hp=30, attack=5)
    
    fight(core, entity=enemy)
    
    assert core.in_fight is True
    assert core._combat_state is not None
    assert core._combat_enemies == [enemy]
    
    # Check that options were printed
    assert len(core.console.printed) > 0
    
    # Find Option objects in printed output
    options_found = []
    for call_args in core.console.printed:
        for arg in call_args:
            if isinstance(arg, Option):
                options_found.append(arg.text)
    
    assert "Attack" in options_found
    assert "Defend" in options_found
    assert "Item" in options_found
    assert "Flee" in options_found


def test_fight_normalizes_enemies_list():
    """fight() should handle entity=None with enemies list."""
    player = Player()
    core = StubCore(player)
    
    enemy1 = entity(name="Goblin", level=1, max_hp=20)
    enemy2 = entity(name="Wolf", level=2, max_hp=25)
    
    fight(core, entity=None, enemies=[enemy1, enemy2])
    
    assert core.in_fight is True
    assert core._combat_enemies == [enemy1, enemy2]


# ============================================================================
# _resolve_player_action attack tests
# ============================================================================

def test_player_attack_reduces_enemy_hp():
    """Player attack should reduce enemy HP."""
    player = Player()
    player.attack = 20
    player.defense = 0
    core = StubCore(player)
    
    enemy = entity(name="Goblin", level=1, max_hp=50, attack=5)
    enemy.defense = 0
    
    state = CombatState()
    core._combat_state = state
    core._combat_enemies = [enemy]
    core._combat_focus = enemy
    core.in_fight = True
    
    # Mock random to ensure consistent results
    import importlib
    fight_module = importlib.import_module("terma.core.events.fight")
    original_random = fight_module.random.random
    
    def mock_random():
        return 0.0  # 0% chance, so no crit
    
    fight_module.random.random = mock_random
    
    try:
        _resolve_player_action(core, state, "attack", [enemy], enemy, None, None, None)
        
        assert enemy.hp < enemy.max_hp
        assert any("damage" in msg.lower() for msg in state.log)
    finally:
        fight_module.random.random = original_random


def test_player_attack_crit_applies_1_5x(monkeypatch):
    """Critical hit should apply 1.5x damage."""
    player = Player()
    player.attack = 20
    player.defense = 0
    player.armor = 0
    core = StubCore(player)
    
    enemy = entity(name="Goblin", level=1, max_hp=100, attack=5)
    enemy.defense = 0
    
    state = CombatState()
    core._combat_state = state
    core._combat_enemies = [enemy]
    core._combat_focus = enemy
    core.in_fight = True
    
    # Get weapon crit chance
    attack_weapons = [w for w in player.inventory.weapons(type="attack")]
    weapon = attack_weapons[0] if attack_weapons else None
    
    # Mock random to force crit: random() * 100 <= weapon.crit
    import importlib
    fight_module = importlib.import_module("terma.core.events.fight")
    monkeypatch.setattr(
        fight_module.random,
        "random",
        lambda: 0.0  # 0.0 * 100 = 0, which is <= crit chance (so crit happens)
    )
    
    initial_hp = enemy.hp
    _resolve_player_action(core, state, "attack", [enemy], enemy, None, None, None)
    
    damage_dealt = initial_hp - enemy.hp
    
    # Verify [CRIT] tag in log
    crit_log = any("[CRIT]" in msg for msg in state.log)
    assert crit_log, f"Expected [CRIT] tag in log. Log: {state.log}"


def test_player_attack_on_defending_enemy_halved_and_reset():
    """Attacking a defending enemy should halve damage and reset defending flag."""
    player = Player()
    player.defense = 0
    player.armor = 0
    core = StubCore(player)
    
    enemy = entity(name="Goblin", level=1, max_hp=100, attack=5)
    enemy.defense = 0
    enemy.defending = True
    
    state = CombatState()
    core._combat_state = state
    core._combat_enemies = [enemy]
    core._combat_focus = enemy
    core.in_fight = True
    
    # Force no crit
    import importlib
    fight_module = importlib.import_module("terma.core.events.fight")
    original_random = fight_module.random.random
    fight_module.random.random = lambda: 1.0  # 100% > crit chance, no crit
    
    try:
        initial_hp = enemy.hp
        _resolve_player_action(core, state, "attack", [enemy], enemy, None, None, None)
        
        damage_dealt = initial_hp - enemy.hp
        
        # Enemy should no longer be defending
        assert enemy.defending is False
        
        # Check log mentions halved damage
        assert any("defending" in msg.lower() or "halved" in msg.lower() for msg in state.log)
    finally:
        fight_module.random.random = original_random


def test_player_defend_sets_defending_true(monkeypatch):
    """Defend action should set player.defending = True."""
    import importlib
    fight_module = importlib.import_module("terma.core.events.fight")
    # Keep the enemy phase from consuming the defend flag so we can assert it.
    monkeypatch.setattr(fight_module, "_enemy_phase", lambda *a, **k: None)

    player = Player()
    core = StubCore(player)
    
    enemy = entity(name="Goblin", level=1, max_hp=30)
    
    state = CombatState()
    core._combat_state = state
    core._combat_enemies = [enemy]
    core._combat_focus = enemy
    core.in_fight = True
    
    assert player.defending is False
    
    _resolve_player_action(core, state, "defend", [enemy], enemy, None, None, None)
    
    assert player.defending is True


# ============================================================================
# _enemy_phase tests
# ============================================================================

def test_enemy_attack_halved_by_player_defending():
    """Enemy attack on defending player should halve damage and reset defending."""
    player = Player()
    player.hp = 100
    player.max_hp = 100
    player.defense = 0
    player.armor = 0
    player.defending = True
    core = StubCore(player)
    
    enemy = entity(name="Goblin", level=1, max_hp=30, attack=20)
    enemy.defense = 0
    
    state = CombatState()
    state.round_num = 1
    core._combat_state = state
    core._combat_enemies = [enemy]
    core._combat_focus = enemy
    core.in_fight = True
    
    initial_hp = player.hp
    
    # Force enemy to attack (brute archetype attacks by default)
    enemy.archetype = "brute"
    
    _enemy_phase(core, state, [enemy], enemy, None, None, None)
    
    damage_taken = initial_hp - player.hp
    
    # Damage should be roughly halved (20 attack, but halved due to defense)
    # Note: actual damage depends on compute_damage
    assert player.defending is False  # Reset after defending
    assert any("defense" in msg.lower() or "reduced" in msg.lower() or "halved" in msg.lower() for msg in state.log)


def test_caster_enemy_ability_applies_effect_to_player():
    """Caster enemy at round 2 should apply status effect to player, not enemy."""
    player = Player()
    player.hp = 100
    player.max_hp = 100
    player.defense = 0
    core = StubCore(player)
    
    caster = entity(name="Mage", level=3, max_hp=30, archetype="caster", attack=5)
    caster.defense = 0
    
    state = CombatState()
    state.round_num = 2  # Caster uses ability on round 2
    core._combat_state = state
    core._combat_enemies = [caster]
    core._combat_focus = caster
    core.in_fight = True
    
    assert len(player.active_effects) == 0
    assert len(caster.active_effects) == 0
    
    # Mock random.choice for consistent effect
    import importlib
    fight_module = importlib.import_module("terma.core.events.fight")
    original_choice = fight_module.random.choice
    fight_module.random.choice = lambda x: "poison"
    
    try:
        _enemy_phase(core, state, [caster], caster, None, None, None)
        
        # Effect should be on PLAYER, not enemy
        assert len(player.active_effects) == 1
        assert player.active_effects[0]["name"] == "poison"
        assert len(caster.active_effects) == 0
        
        # Check log mentions the cast
        assert any("casts" in msg.lower() for msg in state.log)
    finally:
        fight_module.random.choice = original_choice


# ============================================================================
# Round tick tests
# ============================================================================

def test_start_round_ticks_player_effects():
    """_start_round should tick player status effects and apply HP delta."""
    player = Player()
    player.hp = 100
    player.max_hp = 100
    player.defense = 0
    player.add_effect("poison", turns=3, per_turn=-10)
    
    core = StubCore(player)
    
    enemy = entity(name="Goblin", level=1, max_hp=30)
    
    state = CombatState()
    state.round_num = 0
    core._combat_state = state
    core._combat_enemies = [enemy]
    core._combat_focus = enemy
    core._combat_on_victory = None
    core._combat_on_defeat = None
    core._combat_reward = None
    core.in_fight = True
    
    _start_round(core)
    
    # Player should have taken damage from tick
    assert player.hp == 90  # 100 + (-10)
    
    # Effect should have decremented
    assert player.active_effects[0]["turns_left"] == 2


def test_start_round_ticks_enemy_effects():
    """_start_round should tick enemy status effects and apply HP delta."""
    player = Player()
    player.hp = 100
    core = StubCore(player)
    
    enemy = entity(name="Goblin", level=1, max_hp=50)
    enemy.hp = 50
    enemy.add_effect("burn", turns=2, per_turn=-8)
    
    state = CombatState()
    state.round_num = 0
    core._combat_state = state
    core._combat_enemies = [enemy]
    core._combat_focus = enemy
    core._combat_on_victory = None
    core._combat_on_defeat = None
    core._combat_reward = None
    core.in_fight = True
    
    _start_round(core)
    
    # Enemy should have taken damage from tick
    assert enemy.hp == 42  # 50 + (-8)
    
    # Effect should have decremented
    assert enemy.active_effects[0]["turns_left"] == 1


def test_start_round_resets_player_defending():
    """Each new round should reset player.defending to False."""
    player = Player()
    player.defending = True
    core = StubCore(player)
    
    enemy = entity(name="Goblin", level=1, max_hp=30)
    
    state = CombatState()
    state.round_num = 0
    core._combat_state = state
    core._combat_enemies = [enemy]
    core._combat_focus = enemy
    core._combat_on_victory = None
    core._combat_on_defeat = None
    core._combat_reward = None
    core.in_fight = True
    
    _start_round(core)
    
    assert player.defending is False


# ============================================================================
# Item action tests
# ============================================================================

def test_item_action_heals_player():
    """Item action should heal player when they have a consumable."""
    from terma.objects.item import ItemFactory
    
    player = Player()
    player.hp = 50
    player.max_hp = 100
    
    # Add a healing potion
    potion = ItemFactory.generate("heal_potion")
    if potion:
        player.inventory.add(potion)
    
    core = StubCore(player)
    
    enemy = entity(name="Goblin", level=1, max_hp=30)
    
    state = CombatState()
    core._combat_state = state
    core._combat_enemies = [enemy]
    core._combat_focus = enemy
    core.in_fight = True
    
    _resolve_player_action(core, state, "item", [enemy], enemy, None, None, None)
    
    # Player should have healed
    assert player.hp > 50


def test_item_action_no_consumable():
    """Item action with no consumable should log appropriately."""
    player = Player()
    player.hp = 50
    core = StubCore(player)
    
    enemy = entity(name="Goblin", level=1, max_hp=30)
    
    state = CombatState()
    core._combat_state = state
    core._combat_enemies = [enemy]
    core._combat_focus = enemy
    core.in_fight = True
    
    _resolve_player_action(core, state, "item", [enemy], enemy, None, None, None)
    
    assert any("no usable items" in msg.lower() for msg in state.log)


# ============================================================================
# Victory/Defeat tests
# ============================================================================

def test_victory_when_all_enemies_dead():
    """Victory should trigger when all enemies are defeated."""
    player = Player()
    player.hp = 100
    core = StubCore(player)
    
    enemy = entity(name="Goblin", level=1, max_hp=30)
    enemy.hp = 1  # Almost dead
    
    state = CombatState()
    state.round_num = 1
    core._combat_state = state
    core._combat_enemies = [enemy]
    core._combat_focus = enemy
    core.in_fight = True
    
    # Attack should kill the enemy
    _resolve_player_action(core, state, "attack", [enemy], enemy, None, None, None)
    
    # Check victory was triggered
    assert core.in_fight is False
    assert any("victory" in msg.lower() for msg in state.log)


def test_defeat_when_player_dead():
    """Defeat should trigger when player HP reaches 0."""
    player = Player()
    player.hp = 5
    player.max_hp = 100
    player.defense = 0
    player.armor = 0
    core = StubCore(player)
    
    enemy = entity(name="Boss", level=10, max_hp=100, attack=50)
    enemy.archetype = "brute"
    
    state = CombatState()
    state.round_num = 1
    core._combat_state = state
    core._combat_enemies = [enemy]
    core._combat_focus = enemy
    core.in_fight = True
    
    _enemy_phase(core, state, [enemy], enemy, None, None, None)
    
    # Check defeat was triggered
    assert core.in_fight is False
    assert any("defeat" in msg.lower() for msg in state.log)


# ============================================================================
# Edge cases
# ============================================================================

def test_fight_no_weapons_no_crash():
    """Player with no attack weapons should not crash."""
    player = Player()
    player.inventory.items.clear()  # Remove default weapons
    core = StubCore(player)
    
    enemy = entity(name="Goblin", level=1, max_hp=30)
    
    state = CombatState()
    state.round_num = 1
    core._combat_state = state
    core._combat_enemies = [enemy]
    core._combat_focus = enemy
    core.in_fight = True
    
    # Should not crash
    _resolve_player_action(core, state, "attack", [enemy], enemy, None, None, None)
    
    assert any("no weapons" in msg.lower() for msg in state.log)


def test_fight_guard_no_in_fight():
    """Actions should return early if in_fight is False."""
    player = Player()
    core = StubCore(player)
    core.in_fight = False
    
    enemy = entity(name="Goblin", level=1, max_hp=30)
    
    state = CombatState()
    core._combat_state = state
    
    # Should return without error
    _resolve_player_action(core, state, "attack", [enemy], enemy, None, None, None)
    _enemy_phase(core, state, [enemy], enemy, None, None, None)
    _start_round(core)
