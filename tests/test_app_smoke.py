"""Smoke tests for the Textual app and the headless session."""

import asyncio

from terma.app.app import TermAApp
from terma.game.session import GameSession


def test_session_new_game_and_choose():
    session = GameSession()
    node = session.start_new()
    assert node is not None
    assert node.id == "0"
    assert session.choices

    next_node = session.choose(0)
    assert next_node is not None
    assert next_node.id == "1"


def test_session_choice_without_target_returns_none():
    session = GameSession()
    session.start_new()
    assert session.choose(99) is None


def test_app_smoke_title_to_story():
    async def run() -> None:
        app = TermAApp()
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            assert type(app.screen).__name__ == "TitleScreen"

            await pilot.press("enter")
            await pilot.pause()
            assert type(app.screen).__name__ == "MainMenuScreen"

            await pilot.press("enter")  # New Game
            await pilot.pause(0.2)
            assert type(app.screen).__name__ == "StoryScreen"
            assert app.screen.query_one("#choices").option_count == 1

            await pilot.press("enter")  # first choice
            await pilot.pause(0.2)
            header = app.screen.query_one("#story-header")
            assert "Obsidian" in header.visual.plain

    asyncio.run(run())
