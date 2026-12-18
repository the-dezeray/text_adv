"""Tests for social skills, MP-based ability casting, and faith/prayer mechanics."""
import pytest

from terma.core.events.persuade import persuade, resolve_persuade, persuade_chance
from terma.core.events.skills import learn_skill
from terma.core.events.cast_ability import cast_ability
from terma.core.events.faith import pray, prayer_chance

from terma.objects.player import Player


class StubConsole:
    def __init__(self):
        self.printed = []
        self._cleared = False

    def clear_display(self):
        self._cleared = True

    def print(self, *args, **kwargs):
        self.printed.extend(args)

    def refresh(self):
        pass


class StubCore:
    def __init__(self, player=None, console=None):
        self.player = player or Player()
        self.console = console or StubConsole()
        self.next_node = "next"
        self.proceeded = 0
        self.callbacks = []

    def goto_next(self):
        self.proceeded += 1


class StubEntity:
    def __init__(self, hp=100, name="target"):
        self.hp = hp
        self.name = name


def _invoke_proceed(core, label="Proceed"):
    """Find a printed Option by text and execute its callback."""
    for obj in core.console.printed:
        if hasattr(obj, "text") and obj.text == label:
            obj.func()
            return
    raise AssertionError(f"Option '{label}' not printed")


# ============== persuade tests ==============


class TestPersuadeChance:
    def test_bounds(self):
        # Base 0.30 + 0 + 0 - 0 = 0.30 clamped to [0.05, 0.95]
        assert 0.05 <= persuade_chance(0, 0) <= 0.95
        assert 0.05 <= persuade_chance(20, 20) <= 0.95

    def test_monotonic_charm(self):
        assert persuade_chance(0, 0) < persuade_chance(10, 0)
        assert persuade_chance(10, 0) < persuade_chance(20, 0)

    def test_monotonic_luck(self):
        assert persuade_chance(0, 0) < persuade_chance(0, 10)
        assert persuade_chance(0, 10) < persuade_chance(0, 20)

    def test_monotonic_difficulty(self):
        assert persuade_chance(10, 10, difficulty=0) > persuade_chance(10, 10, difficulty=10)
        assert persuade_chance(10, 10, difficulty=10) > persuade_chance(10, 10, difficulty=20)

    def test_extreme_values_clamped(self):
        # Low charm/luck + high difficulty -> low bound
        low = persuade_chance(-10, -10, difficulty=30)
        assert low >= 0.05
        # High charm/luck + low difficulty -> high bound
        high = persuade_chance(30, 30, difficulty=0)
        assert high <= 0.95


class TestResolvePersuade:
    def test_resolve_persuade_with_roll_0_0_succeeds(self, monkeypatch):
        core = StubCore()
        calls = []
        success = resolve_persuade(core, roll=0.0, on_success=lambda: calls.append("ok"))
        assert success is True
        assert core.console._cleared is True
        # on_success should be called
        assert calls == ["ok"]

    def test_resolve_persuade_with_roll_0_99_fails(self, monkeypatch):
        core = StubCore()
        calls = []
        success = resolve_persuade(core, roll=0.99, difficulty=0, on_fail=lambda: calls.append("fail"))
        # Even with difficulty=0, max chance is 0.95, so roll=0.99 should fail
        assert success is False
        assert core.console._cleared is True
        # on_fail should be called on failure path
        assert calls == ["fail"]

    def test_resolve_persuade_clears_display(self):
        core = StubCore()
        resolve_persuade(core, roll=0.0)
        assert core.console._cleared is True

    def test_resolve_persuade_returns_bool(self):
        core = StubCore()
        assert isinstance(resolve_persuade(core, roll=0.0), bool)
        assert isinstance(resolve_persuade(core, roll=0.99), bool)

    def test_resolve_persuade_executes_code_string_callback(self):
        core = StubCore()
        resolve_persuade(core, roll=0.0, on_success="core.player.cash += 10")
        assert core.player.cash == 10


class TestPersuadeEvent:
    def test_persuade_prints_proceed_option(self):
        core = StubCore()
        persuade(core)
        # Should have printed clear_display + panel + Option
        printed = core.console.printed
        option_texts = [getattr(o, "text", None) for o in printed]
        assert "Proceed" in option_texts

    def test_persuade_proceed_calls_goto_next(self):
        core = StubCore()
        persuade(core)
        _invoke_proceed(core)
        assert core.proceeded == 1

    def test_persuade_code_string_callback_executes(self):
        core = StubCore()
        persuade(core, roll=0.0, on_success="core.player.cash += 100")
        _invoke_proceed(core)
        assert core.player.cash == 100


# ============== learn_skill tests ==============


class TestLearnSkill:
    def test_learn_skill_adds_new_skill(self):
        core = StubCore()
        learn_skill(core, skill="stealth")
        assert "stealth" in core.player.skills
        assert core.player.skills["stealth"] == 1

    def test_learn_skillincrements_existing(self):
        core = StubCore()
        core.player.skills = {"stealth": 3}
        learn_skill(core, skill="stealth", amount=2)
        assert core.player.skills["stealth"] == 5

    def test_learn_skill_normalizes_name_with_spaces(self):
        core = StubCore()
        learn_skill(core, skill="fire magic", amount=1)
        assert "fire_magic" in core.player.skills

    def test_learn_skill_missing_skill_prints_error_and_advances(self):
        core = StubCore()
        learn_skill(core, skill="", on_fail=lambda: core.callbacks.append("fail"))
        printed = "\n".join(str(p) for p in core.console.printed)
        assert "No skill specified" in printed
        _invoke_proceed(core)
        assert core.proceeded == 1
        assert core.callbacks == ["fail"]

    def test_learn_skill_callback_fires(self):
        core = StubCore()
        calls = []
        learn_skill(core, skill="stealth", on_success=lambda: calls.append("ok"))
        assert calls == ["ok"]
        _invoke_proceed(core)
        assert core.proceeded == 1

    def test_learn_skill_code_string_callback_executes(self):
        core = StubCore()
        learn_skill(core, skill="stealth", on_success="core.player.cash += 50")
        assert core.player.cash == 50


# ============== cast_ability tests ==============


class TestCastAbility:
    def test_insufficient_mp_leaves_mp_unchanged_and_calls_on_fail(self):
        core = StubCore()
        core.player.mp = 5
        cast_ability(core, ability="fireball", mp_cost=10, on_fail=lambda: core.callbacks.append("fail"))
        # MP should be unchanged
        assert core.player.mp == 5
        assert core.callbacks == ["fail"]
        _invoke_proceed(core)
        assert core.proceeded == 1

    def test_insufficient_mp_prints_error(self):
        core = StubCore()
        core.player.mp = 5
        cast_ability(core, ability="fireball", mp_cost=10)
        printed = "\n".join(str(p) for p in core.console.printed)
        assert "Not enough MP" in printed
        assert "Current MP: 5" in printed

    def test_success_deducts_mp(self):
        core = StubCore()
        core.player.mp = 50
        cast_ability(core, ability="fireball", mp_cost=10)
        assert core.player.mp == 40

    def test_success_damages_target_entity(self):
        core = StubCore()
        core.player.mp = 50
        core.entity = StubEntity(hp=100, name="goblin")
        cast_ability(core, ability="fireball", damage=20, target=core.entity)
        assert core.entity.hp == 80

    def test_success_without_target_still_spends_mp(self):
        core = StubCore()
        core.player.mp = 50
        cast_ability(core, ability="fireball", damage=20)  # no target
        assert core.player.mp == 40

    def test_success_heals_player_clamped_at_max_hp(self):
        core = StubCore()
        core.player.mp = 50
        core.player.hp = 90
        core.player.max_hp = 100
        cast_ability(core, ability="heal", heal=20)
        # Only 10 HP restored (clamped to max_hp)
        assert core.player.hp == 100

    def test_success_calls_on_success_and_advances(self):
        core = StubCore()
        core.player.mp = 50
        calls = []
        cast_ability(core, ability="fireball", on_success=lambda: calls.append("ok"))
        assert calls == ["ok"]
        _invoke_proceed(core)
        assert core.proceeded == 1

    def test_code_string_callback_executes(self):
        core = StubCore()
        core.player.mp = 50
        cast_ability(core, ability="fireball", on_success="core.player.cash += 99")
        assert core.player.cash == 99


# ============== pray tests ==============


class TestPrayerChance:
    def test_bounds(self):
        # Base 0.20 -> clamped to [0.05, 0.95]
        assert 0.05 <= prayer_chance(0, 0) <= 0.95
        assert 0.05 <= prayer_chance(20, 20) <= 0.95

    def test_monotonic_faith(self):
        assert prayer_chance(0, 0) < prayer_chance(10, 0)
        assert prayer_chance(10, 0) < prayer_chance(20, 0)

    def test_monotonic_luck(self):
        assert prayer_chance(0, 0) < prayer_chance(0, 10)
        assert prayer_chance(0, 10) < prayer_chance(0, 20)

    def test_monotonic_difficulty(self):
        assert prayer_chance(10, 10, difficulty=0) > prayer_chance(10, 10, difficulty=10)
        assert prayer_chance(10, 10, difficulty=10) > prayer_chance(10, 10, difficulty=20)


class TestPray:
    def test_pray_with_roll_0_0_restores_hp_mp_clamped(self):
        core = StubCore()
        core.player.hp = 90
        core.player.mp = 80
        core.player.max_hp = 100
        core.player.max_mp = 100
        calls = []
        # Force success
        from terma.core.events.faith import pray
        import terma.core.events.faith as faith_module

        original_random = faith_module.random.random
        faith_module.random.random = lambda: 0.0

        try:
            pray(core, roll=0.0, on_success=lambda: calls.append("ok"))
        finally:
            faith_module.random.random = original_random

        assert calls == ["ok"]
        assert core.player.hp == 95  # +5
        assert core.player.mp == 85  # +5
        _invoke_proceed(core)
        assert core.proceeded == 1

    def test_pray_with_roll_0_99_no_heal(self):
        core = StubCore()
        core.player.hp = 90
        core.player.mp = 80
        calls = []
        # Force failure
        from terma.core.events.faith import pray
        import terma.core.events.faith as faith_module

        original_random = faith_module.random.random
        faith_module.random.random = lambda: 0.99

        try:
            pray(core, roll=0.99, on_fail=lambda: calls.append("fail"))
        finally:
            faith_module.random.random = original_random

        assert calls == ["fail"]
        # No restore
        assert core.player.hp == 90
        assert core.player.mp == 80
        _invoke_proceed(core)
        assert core.proceeded == 1

    def test_pray_prints_proceed_option(self):
        core = StubCore()
        from terma.core.events.faith import pray
        import terma.core.events.faith as faith_module
        original_random = faith_module.random.random
        faith_module.random.random = lambda: 0.0
        try:
            pray(core)
        finally:
            faith_module.random.random = original_random
        option_texts = [getattr(o, "text", None) for o in core.console.printed]
        assert "Proceed" in option_texts

    def test_pray_code_string_callback_executes(self):
        core = StubCore()
        from terma.core.events.faith import pray
        import terma.core.events.faith as faith_module
        original_random = faith_module.random.random
        faith_module.random.random = lambda: 0.0
        try:
            pray(core, on_success="core.player.cash += 77")
        finally:
            faith_module.random.random = original_random
        assert core.player.cash == 77


# ============== import tests ==============


class TestImports:
    def test_persuade_importable(self):
        from terma.core.events import persuade
        assert callable(persuade)

    def test_learn_skill_importable(self):
        from terma.core.events import learn_skill
        assert callable(learn_skill)

    def test_cast_ability_importable(self):
        from terma.core.events import cast_ability
        assert callable(cast_ability)

    def test_pray_importable(self):
        from terma.core.events import pray
        assert callable(pray)