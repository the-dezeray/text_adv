"""Tests for dialogue (interact) and trap mechanics (trigger_trap, disarm_trap)."""
import pytest
from typing import List, Any

import importlib

from terma.core.events.interact import interact, _show_node
from terma.core.events.trigger_trap import trigger_trap, disarm_trap, disarm_chance
from terma.objects.player import Player

interact_module = importlib.import_module("terma.core.events.interact")


class StubConsole:
    def __init__(self):
        self.printed: List[Any] = []
        self._cleared = False
        self.table = None

    def clear_display(self):
        self._cleared = True

    def print(self, *args, **kwargs):
        self.printed.extend(args)

    def refresh(self):
        pass


class StubCore:
    def __init__(self, player=None, console=None, next_node="next_node"):
        self.player = player or Player()
        self.console = console or StubConsole()
        self.next_node = next_node
        self.proceeded = 0

    def goto_next(self):
        self.proceeded += 1


def _find_option_by_text(core, text):
    """Find an Option object by its text attribute."""
    for obj in core.console.printed:
        if hasattr(obj, "text") and obj.text == text:
            return obj
    return None


def _printable_text(obj):
    """Extract text from an Option, Rich Padding/Panel, or plain string."""
    if hasattr(obj, "text"):
        return str(obj.text)
    if hasattr(obj, "renderable"):
        return str(obj.renderable)
    return str(obj)


# ============== interact.py tests ==============


class TestInteractEvent:
    def test_interact_prints_greeting_and_responses(self, monkeypatch):
        """Verify interact prints greeting text and Option objects for responses."""
        fake_interactions = {
            "whisper": {
                "greeting": {
                    "text": "Welcome traveler!",
                    "responses": [
                        {"text": "Option A", "next_node": "details"},
                        {"text": "Option B", "function": "core.player.cash += 5"},
                    ],
                },
                "details": {
                    "text": "Here are the details.",
                    "responses": [{"text": "Close", "next_node": None}],
                },
            }
        }
        monkeypatch.setattr(interact_module, "load_yaml_file", lambda path: fake_interactions)

        core = StubCore()
        interact(core, entity="whisper")
        printed = core.console.printed

        # Check greeting text panel
        greeting_found = any("Welcome traveler!" in _printable_text(p) for p in printed)
        assert greeting_found, "Greeting text should be printed"

        # Check Options were printed
        options = [p for p in printed if hasattr(p, "text") and hasattr(p, "func")]
        assert len(options) >= 2, "Should have at least two Options printed"

    def test_interact_dialogue_progression(self, monkeypatch):
        """Verify response with next_node advances to next node."""
        fake_interactions = {
            "silent_keeper": {
                "greeting": {
                    "text": "Hello.",
                    "responses": [{"text": "Details", "next_node": "details"}],
                },
                "details": {
                    "text": "Details here.",
                    "responses": [],
                },
            }
        }
        monkeypatch.setattr(interact_module, "load_yaml_file", lambda path: fake_interactions)

        core = StubCore()
        interact(core, entity="silent_keeper")
        printed = core.console.printed

        # Find the "Details" option and invoke it
        details_opt = _find_option_by_text(core, "Details")
        assert details_opt is not None, "Details option should exist"
        details_opt.func()  # Should call _show_node with "details"
        # After invocation, the details text should now be in printed
        details_text = [p for p in core.console.printed if "Details here." in _printable_text(p)]
        assert len(details_text) >= 1, "Details text should be printed after progression"

    def test_interact_function_callback_executes(self, monkeypatch):
        """Verify response with function callback executes code string."""
        fake_interactions = {
            "vendor": {
                "greeting": {
                    "text": "Buy something?",
                    "responses": [{"text": "Add cash", "function": "core.player.cash += 10"}],
                }
            }
        }
        monkeypatch.setattr(interact_module, "load_yaml_file", lambda path: fake_interactions)

        core = StubCore()
        core.player.cash = 0
        interact(core, entity="vendor")
        opt = _find_option_by_text(core, "Add cash")
        assert opt is not None
        opt.func()
        assert core.player.cash == 10, "Function should have been executed"

    def test_interact_null_function_gotos_next(self, monkeypatch):
        """Verify response with function=null calls goto_next."""
        fake_interactions = {
            "npc": {
                "greeting": {
                    "text": "Bye.",
                    "responses": [{"text": "Leave", "function": None, "next_node": None}],
                }
            }
        }
        monkeypatch.setattr(interact_module, "load_yaml_file", lambda path: fake_interactions)

        core = StubCore()
        interact(core, entity="npc")
        opt = _find_option_by_text(core, "Leave")
        assert opt is not None
        opt.func()
        assert core.proceeded == 1, "Should have called goto_next"

    def test_interact_missing_entity_prints_error_and_advances(self, monkeypatch):
        """Verify missing entity prints error panel and Proceed option."""
        fake_interactions = {"other": {"greeting": {"text": "Hi", "responses": []}}}
        monkeypatch.setattr(interact_module, "load_yaml_file", lambda path: fake_interactions)

        core = StubCore()
        interact(core, entity="missing_entity")
        printed = core.console.printed
        printed_texts = [p.text if hasattr(p, "text") else str(p) for p in printed]

        # Error message present
        error_found = any("missing_entity" in str(t).lower() or "not found" in str(t).lower() for t in printed_texts)
        assert error_found, "Should print error about missing entity"

        # Proceed option present
        proceed = _find_option_by_text(core, "Proceed")
        assert proceed is not None, "Proceed option should be present"
        proceed.func()
        assert core.proceeded == 1

    def test_interact_case_insensitive_lookup(self, monkeypatch):
        """Verify entity lookup is case-insensitive."""
        fake_interactions = {"Vendor": {"greeting": {"text": "Hi", "responses": []}}}
        monkeypatch.setattr(interact_module, "load_yaml_file", lambda path: fake_interactions)

        core = StubCore()
        interact(core, entity="vendor")  # lowercase
        # Should succeed (no error printed)
        printed = core.console.printed
        printed_texts = [p.text if hasattr(p, "text") else str(p) for p in printed]
        error_found = any("not found" in str(t).lower() for t in printed_texts)
        assert not error_found, "Should find entity via case-insensitive lookup"


# ============== trigger_trap.py tests ==============


class TestTriggerTrapEvent:
    def test_trigger_trap_dynamic_title(self, monkeypatch):
        """Verify trap title is dynamic based on type."""
        core = StubCore()
        trigger_trap(core, type="poison", lvl=2, text="A nozzle hisses.")
        printed = "\n".join(str(p) for p in core.console.printed)
        assert "POISON TRAP" in printed, "Title should include 'POISON TRAP'"
        assert "FLAME" not in printed, "Should not contain hardcoded FLAME"

    def test_trigger_trap_dynamic_damage(self, monkeypatch):
        """Verify damage is calculated from lvl, not hardcoded."""
        core = StubCore()
        trigger_trap(core, type="poison", lvl=2, text="Poison sprays.")
        printed = "\n".join(str(p) for p in core.console.printed)
        # Level 2 -> base_damage = min(10 * 2, 80) = 20
        assert "- 20" in printed, "Should show actual damage 20, not hardcoded -82"
        # Verify contact_with_trap was called
        assert core.player.hp < 100, "Player should have taken damage"

    def test_trigger_trap_calls_contact_with_trap(self, monkeypatch):
        """Verify trigger_trap calls core.player.contact_with_trap."""
        core = StubCore()
        original = core.player.contact_with_trap
        calls = []

        def mock_contact(t, l):
            calls.append((t, l))
            original(t, l)

        core.player.contact_with_trap = mock_contact
        trigger_trap(core, type="electric", lvl=3)
        assert ("electric", 3) in calls, "contact_with_trap should be called with correct args"

    def test_trigger_trap_capped_damage(self):
        """Verify damage is capped at 80 for high levels."""
        core = StubCore()
        trigger_trap(core, type="fire", lvl=15, text="Big explosion.")
        printed = "\n".join(str(p) for p in core.console.printed)
        assert "- 80" in printed, "Damage should be capped at 80"

    def test_trigger_trap_generic_trap_when_none(self):
        """Verify generic 'TRAP' title when type is 'None' or empty."""
        core = StubCore()
        trigger_trap(core, type="None", lvl=1)
        printed = "\n".join(str(p) for p in core.console.printed)
        assert "TRAP" in printed and "NONE" not in printed, "Should show generic TRAP"


# ============== disarm_trap.py tests ==============


class TestDisarmTrapEvent:
    def test_disarm_chance_bounds_and_decreases_with_lvl(self):
        """Verify disarm_chance stays in [0.05, 0.95] and drops with level."""
        # Base 0.25 + agility 10/20*0.45 + luck 10/20*0.20 = 0.575
        assert disarm_chance(10, 10, lvl=1) == pytest.approx(0.575)

        # Max stats at lvl 1
        c_max_l1 = disarm_chance(20, 20, lvl=1)
        assert c_max_l1 >= 0.70, "High stats at lvl 1 should give high chance"

        # Same stats at higher level should have lower chance
        c_max_l3 = disarm_chance(20, 20, lvl=3)
        assert c_max_l3 < c_max_l1, "Chance should decrease with level"
        assert c_max_l3 >= 0.05, "Chance should not go below 0.05"

        # Minimum chance at high level with low stats
        c_min = disarm_chance(0, 0, lvl=10)
        assert 0.05 <= c_min <= 0.07, "Min chance should be near 5%"

    def test_disarm_success_uses_on_success_no_damage(self, monkeypatch):
        """Verify success calls on_success, prints success message, and does not damage player."""
        core = StubCore()
        calls = []
        # Force success with roll=0.0
        disarm_trap(core, type="fire", lvl=1, on_success=lambda: calls.append("success"), roll=0.0)

        printed = "\n".join(str(p) for p in core.console.printed)
        assert "You deftly disarm the fire trap" in printed
        assert core.player.hp == 100, "Player should not be damaged on success"
        assert calls == ["success"]
        assert core.proceeded == 0  # disarm_trap prints Option but doesn't invoke goto_next yet

    def test_disarm_failure_calls_contact_with_trap_and_on_fail(self, monkeypatch):
        """Verify failure damages player, calls on_fail, and prints failure message."""
        core = StubCore()
        calls = []
        original = core.player.contact_with_trap
        contact_calls = []

        def mock_contact(t, l):
            contact_calls.append((t, l))
            original(t, l)

        core.player.contact_with_trap = mock_contact

        # Force failure with roll=0.99
        disarm_trap(core, type="poison", lvl=2, on_fail=lambda: calls.append("fail"), roll=0.99)

        printed = "\n".join(str(p) for p in core.console.printed)
        assert "You fail to disarm the poison trap" in printed
        assert ("poison", 2) in contact_calls, "Should call contact_with_trap"
        assert calls == ["fail"]
        assert core.player.hp < 100, "Player should be damaged"

    def test_disarm_invokes_proceed_calls_goto_next(self):
        """Verify Proceed option calls goto_next."""
        core = StubCore()
        disarm_trap(core, type="spike", lvl=1, roll=0.0)  # force success

        opt = _find_option_by_text(core, "Proceed")
        assert opt is not None
        opt.func()
        assert core.proceeded == 1

    def test_disarm_executes_string_callback_safely(self, monkeypatch):
        """Verify on_success/on_fail code strings execute safely."""
        core = StubCore()
        core.player.cash = 0

        # Success path with code string
        disarm_trap(core, type="fire", lvl=1, on_success="core.player.cash += 100", roll=0.0)
        assert core.player.cash == 100

        core.player.cash = 0
        # Failure path with code string
        disarm_trap(core, type="poison", lvl=1, on_fail="core.player.cash += 50", roll=0.99)
        assert core.player.cash == 50


# ============== Player.trap_interaction tests ==============


class TestPlayerTrapInteraction:
    def test_trap_interaction_applies_damage(self):
        """Verify Player.trap_interaction calls contact_with_trap and reduces HP."""
        player = Player()
        original_hp = player.hp
        trap = {"type": "fire", "lvl": 2}
        player.trap_interaction(trap)
        assert player.hp < original_hp, "HP should decrease after trap interaction"

    def test_trap_interaction_with_invalid_trap_logs_warning(self, monkeypatch):
        """Verify Player.trap_interaction logs warning for invalid trap."""
        player = Player()
        # monkeypatch logger warning
        warnings = []
        original_warning = player.logger.warning if hasattr(player, "logger") else lambda *a: None

        def capture_warning(msg, *args):
            warnings.append(msg)

        import terma.util.logger
        terma.util.logger.logger.warning = capture_warning

        player.trap_interaction("not a dict")
        terma.util.logger.logger.warning = original_warning

        assert any("invalid" in w.lower() or "trap" in w.lower() for w in warnings)

    def test_trap_interaction_defaults(self):
        """Verify trap_interaction uses defaults when keys missing."""
        player = Player()
        original_hp = player.hp
        trap = {}  # no type/lvl
        player.trap_interaction(trap)
        # Should use defaults ("fire", 1) -> base damage 10
        assert player.hp < original_hp
