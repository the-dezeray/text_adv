"""Tests for the remaining gameplay mechanics implemented in events/."""

import pytest

from terma.objects.player import Player
from terma.objects.item import ItemFactory
from terma.objects.weapon import WeaponFactory
from terma.core.events.rest import rest
from terma.core.events.display_text import display_text
from terma.core.events.apply_effect import apply_effect, remove_effect
from terma.core.events.generators import (
    randomly_generate_weapons,
    randomly_generate_items,
    show_items,
)
from terma.core.events.sidequest import load_sidequest
from terma.core.events.receive_item import receive_item
from terma.core.events.read import read
from terma.core.events.attempt_steal import attempt_steal
from terma.core.events.explore import explore
from terma.core.events.trigger_trap import trigger_trap
from terma.core.events.fight import _resolve_defeat, CombatState


class StubConsole:
    def __init__(self):
        self.printed = []
        self.renderables = []
        self._cleared = False

    def clear_display(self):
        self._cleared = True

    def print(self, *args, **kwargs):
        self.printed.extend(args)

    def refresh(self):
        pass


class StubCore:
    def __init__(self, player=None):
        self.player = player or Player()
        self.console = StubConsole()
        self.next_node = "next"
        self.proceeded = 0
        self.in_fight = False
        self.auto_generate_text = False
        self._combat_state = None
        self._combat_enemies = []
        self._combat_focus = None
        self._combat_reward = None
        self._combat_on_victory = None
        self._combat_on_defeat = None

    def goto_next(self):
        self.proceeded += 1


def _find_options(core, label=None):
    opts = [o for o in core.console.printed if hasattr(o, "text") and hasattr(o, "func")]
    if label is not None:
        return [o for o in opts if o.text == label]
    return opts


def _invoke(core, label):
    matches = _find_options(core, label)
    assert matches, f"Option '{label}' not found; printed={core.console.printed}"
    matches[0].func()


def _printed_text(core):
    return "\n".join(str(p) for p in core.console.printed)


# --- rest ---

def test_rest_restores_20_percent_hp_and_25_percent_mp_clamped():
    core = StubCore()
    core.player.max_hp = 100
    core.player.hp = 50
    core.player.max_mp = 100
    core.player.mp = 20

    rest(core)

    assert core.player.hp == 70
    assert core.player.mp == 45
    text = _printed_text(core)
    assert "+20 HP" in text and "+25 MP" in text
    _invoke(core, "Proceed")
    assert core.proceeded == 1


def test_rest_clamps_at_max_and_never_lowers():
    core = StubCore()
    core.player.max_hp = 100
    core.player.hp = 95
    core.player.max_mp = 100
    core.player.mp = 100

    rest(core)

    assert core.player.hp == 100
    assert core.player.mp == 100


def test_rest_dream_event_triggers_on_low_roll(monkeypatch):
    import importlib
    rest_module = importlib.import_module("terma.core.events.rest")

    monkeypatch.setattr(rest_module.random, "random", lambda: 0.01)
    monkeypatch.setattr(rest_module.random, "choice", lambda seq: seq[0])
    core = StubCore()
    rest(core, event="dream", probability=0.2)
    assert "dream" in _printed_text(core).lower()


# --- display_text ---

def test_display_text_prints_given_text_and_advances():
    core = StubCore()
    display_text(core, text="nothing happens")
    assert "nothing happens" in _printed_text(core)
    _invoke(core, "Proceed")
    assert core.proceeded == 1


# --- remove_effect / apply_effect ---

def test_remove_effect_removes_named_and_all_effects():
    core = StubCore()
    core.player.add_effect("blindness", turns=3, per_turn=0)
    core.player.add_effect("frost", turns=3, per_turn=-10)

    remove_effect(core, effect="blindness")
    assert [e["name"] for e in core.player.active_effects] == ["frost"]
    assert core.proceeded == 1

    remove_effect(core)
    assert core.player.active_effects == []
    assert core.proceeded == 2


def test_apply_effect_unknown_effect_neutral_not_frost_damage():
    core = StubCore()
    before = core.player.hp
    apply_effect(core, effect="blindness", duration="medium")
    assert core.player.hp == before  # no accidental frost damage
    names = [e["name"] for e in core.player.active_effects]
    assert "blindness" in names
    assert core.proceeded == 1


# --- generators ---

def test_randomly_generate_weapons_pick_adds_to_inventory_and_proceeds():
    core = StubCore()
    weapons = randomly_generate_weapons(core, count=2, level="low")
    assert len(weapons) == 2
    option = _find_options(core, weapons[0].name)[0]
    option.func()
    assert weapons[0] in core.player.inventory.items
    _invoke(core, "leave and proceed")
    assert core.proceeded == 1


def test_randomly_generate_items_pick_adds_to_inventory_and_proceeds():
    core = StubCore()
    items = randomly_generate_items(core, count=2, level="low")
    assert len(items) == 2
    option = _find_options(core, items[0].name)[0]
    option.func()
    assert items[0] in core.player.inventory.items
    _invoke(core, "leave and proceed")
    assert core.proceeded == 1


def test_show_items_grants_tuple_list_and_advances():
    core = StubCore()
    show_items(core, items=("juice", 3))
    juices = [i for i in core.player.inventory.items if i.name == "juice"]
    assert len(juices) == 1
    assert juices[0].amount == 3
    _invoke(core, "You can now proceed with your adventure.")
    assert core.proceeded == 1

    core = StubCore()
    show_items(core, items=[("water", 1), ("sword", 1)])
    names = [i.name for i in core.player.inventory.items]
    assert names.count("water") == 1
    assert names.count("sword") >= 1


# --- load_sidequest ---

def test_load_sidequest_accept_parses_goal_and_stores_metadata():
    core = StubCore()
    load_sidequest(
        core,
        quest_id="EchoingCrystals",
        objective="Find 3 Echoing Crystals",
        reward_location_node="-2",
    )
    _invoke(core, "Accept the quest")
    quest = core.player.get_quest("EchoingCrystals")
    assert quest is not None
    assert quest["goal"] == 3
    assert quest["status"] == "active"
    assert quest["objective"] == "Find 3 Echoing Crystals"
    assert quest["reward_location_node"] == "-2"
    assert core.proceeded == 1


def test_load_sidequest_decline_does_not_start_quest():
    core = StubCore()
    calls = []
    load_sidequest(core, quest_id="EchoingCrystals", objective="Find 3", on_fail=lambda: calls.append("no"))
    _invoke(core, "Decline")
    assert core.player.get_quest("EchoingCrystals") is None
    assert calls == ["no"]
    assert core.proceeded == 1


def test_load_sidequest_importable_from_events():
    from terma.core.events import load_sidequest as exported
    assert callable(exported)


# --- receive_item ---

def test_receive_item_grants_forgiving_name_and_advances():
    core = StubCore()
    receive_item(core, item="Heal_Potion")
    names = [i.name for i in core.player.inventory.items]
    assert "heal potion" in names
    assert core.proceeded == 1


def test_receive_item_list_and_invalid_do_not_add_none():
    core = StubCore()
    receive_item(core, item=["juice", "sword"])
    names = [i.name for i in core.player.inventory.items]
    assert "juice" in names
    assert "sword" in names
    assert core.proceeded == 1

    core = StubCore()
    before = len(core.player.inventory.items)
    receive_item(core, item="definitely_missing_item")
    assert len(core.player.inventory.items) == before
    assert all(item is not None for item in core.player.inventory.items)
    assert core.proceeded == 1


# --- read ---

def test_read_unknown_text_prints_fallback_and_offers_proceed():
    core = StubCore()
    read(core, text_id="missing_scroll")
    assert "nothing readable" in _printed_text(core).lower()
    _invoke(core, "Proceed")
    assert core.proceeded == 1


# --- attempt_steal ---

def test_attempt_steal_string_on_fail_callback_is_safe(monkeypatch):
    import importlib
    steal_module = importlib.import_module("terma.core.events.attempt_steal")

    monkeypatch.setattr(steal_module.random, "random", lambda: 0.99)
    core = StubCore()
    core.player.cash = 0
    attempt_steal(core, item="lunarbloom", on_fail="core.player.cash += 7")
    assert core.player.cash == 7
    _invoke(core, "Proceed")
    assert core.proceeded == 1


# --- explore / trap ---

def test_explore_loose_rock_area_advances():
    core = StubCore()
    explore(core, area="loose_rock")
    assert "loose rock" in _printed_text(core).lower()
    assert core.proceeded == 1


def test_flames_trap_applies_fire_style_secondary_damage():
    core = StubCore()
    core.player.hp = 100
    # lvl 2 -> base 20 + 50% flames secondary 10 = 30
    trigger_trap(core, type="flames", lvl=2, text="Fire licks at you")
    assert core.player.hp == 70
    assert core.proceeded == 1


# --- revive wiring ---

class _ReviveItem:
    name = "phoenix_feather"
    type = "item"


def test_defeat_consumes_revive_item_and_resumes_fight():
    core = StubCore()
    core.player.hp = 0
    core.player.max_hp = 100
    core.player.inventory.add(_ReviveItem())
    enemy = EntityStub()

    state = CombatState()
    state.round_num = 1
    core._combat_state = state
    core._combat_enemies = [enemy]
    core._combat_focus = enemy

    _resolve_defeat(core, state, None)

    assert core.in_fight is True
    assert core.player.hp == 50
    assert all(getattr(i, "name", "") != "phoenix_feather" for i in core.player.inventory.items)
    assert any("revive" in msg.lower() for msg in state.log)


class EntityStub:
    name = "Goblin"
    hp = 10
    max_hp = 30
    attack = 1
    defense = 0
    agility = 1
    crit = 0
    speed = 1
    luck = 10
    archetype = "brute"
    resistances = {}
    active_effects = []
    droppable_items = {}
    loot = []
    xp_value = 1
    level = 1
    defending = False

    def is_alive(self):
        return self.hp > 0

    def tick_effects(self):
        return 0

    def add_effect(self, *a, **k):
        pass
