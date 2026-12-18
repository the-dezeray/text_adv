"""Tests for player quest tracking system and quest events."""

from terma.objects.player import Player
from terma.core.events.sidequest import sidequest
from terma.core.events.challenge import challenge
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
        self.next_node += 1


# ============================================================================
# Player quest methods tests
# ============================================================================

def test_player_start_quest_creates_new_quest():
    player = Player()
    quest = player.start_quest("LabyrinthHeart", goal=3, status="active")
    assert "LabyrinthHeart" in player.quests
    assert quest == {"status": "active", "progress": 0, "goal": 3}


def test_player_start_quest_updates_existing_quest():
    player = Player()
    player.start_quest("LabyrinthHeart", goal=3, status="active")
    player.update_quest("LabyrinthHeart", progress=1)
    quest = player.start_quest("LabyrinthHeart", status="inactive")
    assert quest["status"] == "inactive"
    assert quest["progress"] == 1
    assert quest["goal"] == 3


def test_player_get_quest_returns_quest_if_exists():
    player = Player()
    player.start_quest("LabyrinthHeart", goal=2)
    quest = player.get_quest("LabyrinthHeart")
    assert quest is not None
    assert quest["status"] == "active"
    assert quest["goal"] == 2


def test_player_get_quest_returns_none_if_missing():
    player = Player()
    quest = player.get_quest("NonExistent")
    assert quest is None


def test_player_update_quest_status():
    player = Player()
    player.start_quest("LabyrinthHeart", goal=3, status="active")
    quest = player.update_quest("LabyrinthHeart", status="inactive")
    assert quest["status"] == "inactive"
    assert quest["progress"] == 0


def test_player_update_quest_progress():
    player = Player()
    player.start_quest("LabyrinthHeart", goal=3, status="active")
    quest = player.update_quest("LabyrinthHeart", progress=2)
    assert quest["progress"] == 2
    assert quest["status"] == "active"  # Not yet completed


def test_player_update_quest_auto_completes_at_goal():
    player = Player()
    player.start_quest("LabyrinthHeart", goal=3, status="active")
    quest = player.update_quest("LabyrinthHeart", progress=3)
    assert quest["progress"] == 3
    assert quest["status"] == "completed"


def test_player_update_quest_nonexistent_returns_none():
    player = Player()
    quest = player.update_quest("NonExistent", status="failed")
    assert quest is None


def test_player_advance_quest():
    player = Player()
    player.start_quest("LabyrinthHeart", goal=3, status="active")
    quest = player.advance_quest("LabyrinthHeart", amount=2)
    assert quest["progress"] == 2
    assert quest["status"] == "active"


def test_player_advance_quest_auto_completes():
    player = Player()
    player.start_quest("LabyrinthHeart", goal=2, status="active")
    quest = player.advance_quest("LabyrinthHeart", amount=2)
    assert quest["progress"] == 2
    assert quest["status"] == "completed"


def test_player_advance_quest_nonexistent_returns_none():
    player = Player()
    quest = player.advance_quest("NonExistent", amount=1)
    assert quest is None


def test_player_is_quest_complete_true():
    player = Player()
    player.start_quest("LabyrinthHeart", goal=1, status="completed")
    assert player.is_quest_complete("LabyrinthHeart") is True


def test_player_is_quest_complete_false_status():
    player = Player()
    player.start_quest("LabyrinthHeart", goal=1, status="active")
    assert player.is_quest_complete("LabyrinthHeart") is False


def test_player_is_quest_complete_false_missing():
    player = Player()
    assert player.is_quest_complete("NonExistent") is False


def test_player_start_quest_preserves_progress():
    player = Player()
    player.start_quest("LabyrinthHeart", goal=3, status="active")
    player.advance_quest("LabyrinthHeart", amount=2)
    player.start_quest("LabyrinthHeart", goal=5)  # New goal, same quest
    assert player.quests["LabyrinthHeart"]["progress"] == 2
    assert player.quests["LabyrinthHeart"]["goal"] == 5


def test_player_to_dict_preserves_quests():
    player = Player()
    player.start_quest("LabyrinthHeart", goal=3, status="active")
    player.advance_quest("LabyrinthHeart", amount=1)
    player.start_quest("SideQuest", goal=1, status="completed")

    data = player.to_dict()
    assert "LabyrinthHeart" in data["quests"]
    assert data["quests"]["LabyrinthHeart"]["progress"] == 1
    assert data["quests"]["SideQuest"]["status"] == "completed"

    # Roundtrip
    restored = Player(data)
    assert restored.quests["LabyrinthHeart"]["progress"] == 1
    assert restored.quests["SideQuest"]["status"] == "completed"


def test_player_quests_is_plain_dict():
    player = Player()
    player.start_quest("LabyrinthHeart", goal=1)
    assert isinstance(player.quests, dict)
    assert not hasattr(player.quests, "__dict__")  # Plain dict, not an object


# ============================================================================
# sidequest tests
# ============================================================================

def test_sidequest_accept_starts_quest():
    core = StubCore()
    player = core.player

    # Simulate calling sidequest with on_accept=None
    sidequest(core, quest="TestQuest", text="Test text", goal=3)

    # Find the Accept option
    accept_option = None
    for printed_args in core.console.printed:
        for item in printed_args:
            if hasattr(item, "text") and "Accept the quest" in item.text:
                accept_option = item
                break

    assert accept_option is not None

    # Invoke the Accept callback directly
    accept_option.func()

    # Verify quest was started and goto_next was called
    assert player.get_quest("TestQuest") is not None
    assert player.get_quest("TestQuest")["status"] == "active"
    assert player.get_quest("TestQuest")["goal"] == 3
    assert core.proceeded is True


def test_sidequest_decline_does_not_start_quest():
    core = StubCore()
    player = core.player
    on_fail_called = []

    sidequest(core, quest="TestQuest", goal=2, on_fail=lambda: on_fail_called.append(True))

    # Find the Decline option
    decline_option = None
    for printed_args in core.console.printed:
        for item in printed_args:
            if hasattr(item, "text") and "Decline" in item.text:
                decline_option = item
                break

    assert decline_option is not None

    # Manually invoke decline callback
    decline_option.func()

    assert player.get_quest("TestQuest") is None
    assert on_fail_called == [True]
    assert core.proceeded is True


def test_sidequest_invokes_on_accept_callable():
    core = StubCore()
    callback_called = []

    def on_accept_callback():
        callback_called.append(True)

    sidequest(core, quest="TestQuest", on_accept=on_accept_callback)

    accept_option = None
    for printed_args in core.console.printed:
        for item in printed_args:
            if hasattr(item, "text") and "Accept the quest" in item.text:
                accept_option = item
                break

    assert accept_option is not None
    accept_option.func()

    assert callback_called == [True]


def test_sidequest_invokes_on_fail_callable():
    core = StubCore()
    callback_called = []

    def on_fail_callback():
        callback_called.append(True)

    sidequest(core, quest="TestQuest", on_fail=on_fail_callback)

    decline_option = None
    for printed_args in core.console.printed:
        for item in printed_args:
            if hasattr(item, "text") and "Decline" in item.text:
                decline_option = item
                break

    assert decline_option is not None
    decline_option.func()

    assert callback_called == [True]


def test_sidequest_default_text():
    core = StubCore()
    sidequest(core, quest="DefaultQuest")

    # Check that default text was printed
    default_text = "New sidequest: DefaultQuest"
    found_default = False
    for printed_args in core.console.printed:
        for item in printed_args:
            if hasattr(item, "__str__") and default_text in str(item):
                found_default = True
                break

    assert found_default is True


# ============================================================================
# challenge tests
# ============================================================================

def test_challenge_active_accept_starts_quest():
    core = StubCore()
    player = core.player

    challenge(core, quest="TestChallenge", status="active", goal=2)

    accept_option = None
    for printed_args in core.console.printed:
        for item in printed_args:
            if hasattr(item, "text") and "Accept the challenge" in item.text:
                accept_option = item
                break

    assert accept_option is not None
    accept_option.func()

    quest = player.get_quest("TestChallenge")
    assert quest is not None
    assert quest["status"] == "active"
    assert quest["goal"] == 2
    assert core.proceeded is True


def test_challenge_failed_decline_marks_failed():
    core = StubCore()
    player = core.player

    challenge(core, quest="TestChallenge", status="failed")

    decline_option = None
    for printed_args in core.console.printed:
        for item in printed_args:
            if hasattr(item, "text") and "Decline the challenge" in item.text:
                decline_option = item
                break

    assert decline_option is not None
    decline_option.func()

    quest = player.get_quest("TestChallenge")
    assert quest is not None
    assert quest["status"] == "failed"
    assert core.proceeded is True


def test_challenge_completed_marks_completed():
    core = StubCore()
    player = core.player

    challenge(core, quest="TestChallenge", status="completed", goal=1)

    complete_option = None
    for printed_args in core.console.printed:
        for item in printed_args:
            if hasattr(item, "text") and "Complete the challenge" in item.text:
                complete_option = item
                break

    assert complete_option is not None
    complete_option.func()

    quest = player.get_quest("TestChallenge")
    assert quest is not None
    assert quest["status"] == "completed"
    assert core.proceeded is True


# ============================================================================
# Import tests
# ============================================================================

def test_sidequest_importable_from_events():
    from terma.core.events import sidequest
    assert callable(sidequest)


def test_challenge_importable_from_events():
    from terma.core.events import challenge
    assert callable(challenge)
