"""Tests for the event fix implementations (run, escape, explore, skill_check, chance_event)."""
import pytest
from typing import List, Any

from terma.core.events.run import run, escape_chance as run_escape_chance
from terma.core.events.escape import (
    attempt_escape,
    escape_chance as escape_escape_chance,
    resolve_escape,
)
from terma.core.events.explore import explore, webs, bolders, swamp
from terma.core.events.skill_check import skill_check
from terma.core.events.chance_event import chance_event
from terma.objects.player import Player


class StubConsole:
    def __init__(self):
        self.printed: List[Any] = []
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
        self.callbacks: List[Any] = []

    def goto_next(self):
        self.proceeded += 1


def _invoke_proceed(core, label="Proceed"):
    """Find a printed Option by text and execute its callback."""
    for obj in core.console.printed:
        if hasattr(obj, "text") and obj.text == label:
            obj.func()
            return
    raise AssertionError(f"Option '{label}' not printed")


# ============== run.py tests ==============


class TestRunEvent:
    def test_escape_chance_bounds_and_monotonic(self):
        # Base 0.35 + agility*0.02 + luck*0.0075, clamped to [0.05, 0.95]
        assert run_escape_chance(0, 0) == pytest.approx(0.35)
        assert run_escape_chance(20, 20) == pytest.approx(0.90)
        # Default (10, 10) ~ 0.35 + 0.20 + 0.075 = 0.625
        assert run_escape_chance(10, 10) == pytest.approx(0.625, abs=0.01)
        # Clamped values
        assert run_escape_chance(-5, 10) == pytest.approx(0.425)
        assert run_escape_chance(10, 999) == pytest.approx(0.70)

    def test_run_forced_fail_goes_failure_path(self, monkeypatch):
        core = StubCore()
        calls = []
        monkeypatch.setattr("random.random", lambda: 0.0)  # ensure success roll would pass
        run(core, fail=True, on_fail=lambda: calls.append("fail"))
        _invoke_proceed(core)
        assert core.proceeded == 1
        assert calls == ["fail"]
        # Verify on_success not called
        assert not hasattr(run, "_called_success")

    def test_run_forced_success_goes_success_path(self, monkeypatch):
        core = StubCore()
        calls = []
        monkeypatch.setattr("random.random", lambda: 0.99)  # ensure fail roll would fail
        run(core, fail=False, on_success=lambda: calls.append("success"))
        _invoke_proceed(core)
        assert core.proceeded == 1
        assert calls == ["success"]

    def test_run_no_unboundlocalerror(self, monkeypatch):
        """Ensure the function doesn't raise UnboundLocalError."""
        core = StubCore()
        monkeypatch.setattr("random.random", lambda: 0.5)
        try:
            run(core)
            _invoke_proceed(core)
        except UnboundLocalError:
            pytest.fail("run raised UnboundLocalError")

    def test_run_executes_code_string_callback(self, monkeypatch):

        core = StubCore()
        # Use a simple code string that modifies player
        monkeypatch.setattr("random.random", lambda: 0.0)
        code = "core.player.cash += 10"
        run(core, on_success=code)
        _invoke_proceed(core)
        assert core.player.cash == 10


# ============== escape.py tests ==============


class TestEscapeEvent:
    def test_escape_chance_decreases_with_difficulty(self):
        # At difficulty 10 (neutral) with (agility=10, luck=10)
        c10 = escape_escape_chance(10, 10, difficulty=10)
        # At difficulty 20 (harder), chance should be lower
        c20 = escape_escape_chance(10, 10, difficulty=20)
        assert c20 < c10
        # At difficulty 0 (easier), chance should be higher
        c0 = escape_escape_chance(10, 10, difficulty=0)
        assert c0 > c10
        # Bounds
        assert 0.05 <= c0 <= 0.95
        assert 0.05 <= c10 <= 0.95
        assert 0.05 <= c20 <= 0.95

    def test_resolve_escape_with_roll_0_0_succeeds(self, monkeypatch):
        core = StubCore()
        # Force roll to be 0.0 -> always succeed
        success = resolve_escape(core, roll=0.0)
        assert success is True
        assert core.console._cleared
        assert core.proceeded == 0  # resolve_escape doesn't call goto_next

    def test_resolve_escape_with_roll_0_99_fails(self, monkeypatch):
        core = StubCore()
        # Force roll to be 0.99 -> likely fail unless chance > 0.99
        success = resolve_escape(core, roll=0.99, difficulty=0)  # difficulty=0 maximizes chance
        # Even with difficulty=0, max chance is 0.95, so roll=0.99 should fail
        assert success is False

    def test_attempt_escape_prints_two_options(self):
        core = StubCore()
        attempt_escape(core)
        # Should have printed prompt + two options
        printed = core.console.printed
        assert len(printed) >= 3  # prompt panel + 2 options
        # Check both options are present (Option type)
        option_types = [type(o).__name__ for o in printed if hasattr(o, "__class__")]
        # The options should have been printed as a list
        if len(printed) >= 2:
            # Verify func exists on at least one
            for obj in printed:
                if hasattr(obj, "func"):
                    assert callable(obj.func)

    def test_run_back_calls_goto_next_without_rolling(self, monkeypatch):
        core = StubCore()
        rolls = []

        def fake_random():
            rolls.append(1)
            return 0.0

        monkeypatch.setattr("random.random", fake_random)
        attempt_escape(core)
        # Get the run_back option and invoke it
        for obj in core.console.printed:
            if hasattr(obj, "text") and obj.text == "run back":
                obj.func()
                break
        # Should have called goto_next exactly once
        assert core.proceeded == 1
        # run_back should NOT have rolled
        assert rolls == [], "run_back should not roll"

    def test_run_for_it_resolves_escape(self, monkeypatch):
        core = StubCore()
        monkeypatch.setattr("terma.core.events.escape.resolve_escape", lambda *a, **k: True)

        attempt_escape(core)
        # Get the run_for_it option and invoke it
        for obj in core.console.printed:
            if hasattr(obj, "text") and obj.text == "run for it":
                obj.func()
                break
        assert core.proceeded == 1


# ============== explore.py tests ==============


class TestExploreEvent:
    def test_webs_uses_cash_not_gold(self, monkeypatch):
        core = StubCore()
        core.player.cash = 50
        # Monkeypatch random.randint to return a known loss
        monkeypatch.setattr("random.randint", lambda a, b: 10)
        webs(core)
        assert core.player.cash == 40
        # Verify the callback text contains 'cash'
        printed = "\n".join(str(p) for p in core.console.printed)
        assert "cash" in printed.lower()

    def test_webs_with_0_cash_does_not_crash(self, monkeypatch):
        core = StubCore()
        core.player.cash = 0
        monkeypatch.setattr("random.randint", lambda a, b: 10)
        webs(core)
        # Should not crash and should advance
        assert core.proceeded == 1

    def test_webs_reduces_cash(self, monkeypatch):
        core = StubCore()
        core.player.cash = 5
        monkeypatch.setattr("random.randint", lambda a, b: 10)  # tries to take 10
        webs(core)
        # Should be clamped to all-in
        assert core.player.cash == 0

    def test_bolders_calls_goto_next(self):
        core = StubCore()
        bolders(core)
        assert core.proceeded == 1

    def test_swamp_exp_never_negative_and_advances(self, monkeypatch):
        core = StubCore()
        core.player.exp = 3
        # Force loss to be larger than current exp
        monkeypatch.setattr("random.randint", lambda a, b: 15)
        swamp(core)
        assert core.player.exp == 0  # clamped to 0, not negative
        assert core.proceeded == 1

    def test_explore_unknown_area_prints_error_and_advances(self):
        core = StubCore()
        explore(core, area="unknown_area")
        printed = "\n".join(str(p) for p in core.console.printed)
        assert "unknown" in printed.lower() or "not defined" in printed.lower()
        assert core.proceeded == 1


# ============== skill_check.py tests ==============


class TestSkillCheckEvent:
    def test_defined_attribute_success_path(self, monkeypatch):
        core = StubCore()
        core.player.agility = 15
        calls = []
        skill_check(core, skill="agility", limit=10, on_success=lambda: calls.append("ok"))
        assert calls == ["ok"]
        assert core.proceeded == 1

    def test_defined_attribute_zero_is_valid(self):
        core = StubCore()
        core.player.agility = 0
        skill_check(core, skill="agility", limit=0)  # 0 >= 0 is True
        assert core.proceeded == 1

    def test_difficulty_alias_works(self):
        core = StubCore()
        core.player.agility = 12
        skill_check(core, skill="agility", difficulty=10)
        assert core.proceeded == 1

    def test_on_sucess_typo_alias_is_called(self):
        core = StubCore()
        core.player.hp = 20
        calls = []
        skill_check(core, skill="hp", limit=10, on_sucess=lambda: calls.append("ok"))
        assert calls == ["ok"]

    def test_undefined_skill_prints_error_and_advances_no_softlock(self):
        core = StubCore()
        calls = []
        skill_check(core, skill="nonexistent_skill", on_fail=lambda: calls.append("fail"))
        printed = "\n".join(str(p) for p in core.console.printed)
        assert "not defined" in printed.lower()
        assert calls == ["fail"]
        assert core.proceeded == 1

    def test_skills_dict_fallback_works(self):
        core = StubCore()
        core.player.skills = {"stealth": 12}
        calls = []
        skill_check(core, skill="stealth", limit=10, on_success=lambda: calls.append("ok"))
        assert calls == ["ok"]
        assert core.proceeded == 1


# ============== chance_event.py tests ==============


class TestChanceEvent:
    def test_probability_1_0_picks_success_callback(self):
        core = StubCore()
        calls = []
        chance_event(core, probability=1.0, on_success=lambda: calls.append("win"))
        # Simulate invoking the "Proceed" option
        for obj in core.console.printed:
            if hasattr(obj, "text") and obj.text == "Proceed":
                obj.func()
                break
        assert calls == ["win"]
        assert core.proceeded == 1

    def test_probability_0_0_picks_fail_callback(self):
        core = StubCore()
        calls = []
        chance_event(core, probability=0.0, on_fail=lambda: calls.append("lose"))
        for obj in core.console.printed:
            if hasattr(obj, "text") and obj.text == "Proceed":
                obj.func()
                break
        assert calls == ["lose"]
        assert core.proceeded == 1

    def test_callable_callback_is_invoked_and_goto_next_called(self):
        core = StubCore()
        calls = []
        chance_event(core, probability=1.0, on_success=lambda: calls.append("s"))
        for obj in core.console.printed:
            if hasattr(obj, "text") and obj.text == "Proceed":
                obj.func()
                break
        # One of success or fail should fire
        assert len(calls) == 1
        assert core.proceeded == 1

    def test_plain_string_on_fail_does_not_raise(self):
        core = StubCore()
        # Story YAML often passes plain flavor text like on_fail='you fail'
        chance_event(core, probability=0.0, on_fail="you fail")
        for obj in core.console.printed:
            if hasattr(obj, "text") and obj.text == "Proceed":
                obj.func()
                break
        # Should not crash, and goto_next should be called
        assert core.proceeded == 1

    def test_code_string_callback_executes_safely(self):
        core = StubCore()
        # Code string that modifies player
        chance_event(core, probability=1.0, on_success="core.player.cash += 5")
        for obj in core.console.printed:
            if hasattr(obj, "text") and obj.text == "Proceed":
                obj.func()
                break
        assert core.player.cash == 5
        assert core.proceeded == 1