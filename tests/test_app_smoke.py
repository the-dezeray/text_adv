"""Smoke tests for the Textual app and the headless session."""

import asyncio

from textual.widgets import Static

from terma.app.app import TermAApp
from terma.app.screens.story import StoryScreen
from terma.app.theme import AMBER, DIM, story_text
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


def test_narration_strips_authoring_placeholders():
    session = GameSession()
    for node_id in session.game_engine.story.nodes:
        session.game_engine.set_current_node(node_id)
        assert "NODE_TEXT" not in session.narration


def test_story_markup_is_reduced_to_palette_roles():
    text = story_text("[red1]stone[/] [cyan]hint[/] [bold]loud[/]")
    assert [span.style for span in text.spans] == [AMBER, DIM, "bold"]


def test_app_smoke_title_to_story():
    async def run() -> None:
        app = TermAApp()
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            assert type(app.screen).__name__ == "TitleScreen"

            await pilot.press("enter")
            await pilot.pause()
            assert type(app.screen).__name__ == "MainMenuScreen"

            await pilot.press("down")  # continue -> new game
            await pilot.press("enter")
            await pilot.pause(0.2)
            assert isinstance(app.screen, StoryScreen)
            story: StoryScreen = app.screen
            assert story.session.node is not None
            assert story.session.node.id == "0"
            assert story._selected == 0

            await pilot.press("enter")  # first choice
            await pilot.pause(0.2)
            assert story.session.node is not None
            assert story.session.node.id == "1"
            assert story._selected == 0

    asyncio.run(run())


def test_story_document_contains_text_and_choices():
    async def run() -> None:
        app = TermAApp()
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press("enter")
            await pilot.pause()
            await pilot.press("down")  # continue -> new game
            await pilot.press("enter")
            await pilot.pause(0.2)

            story = app.screen
            assert isinstance(story, StoryScreen)

            narration = story.query_one("#story-narration", Static)
            choices = story.query_one("#story-choices", Static)
            assert "tumbling into consciousness" in narration.visual.plain
            assert "Open your eyes fully." in choices.visual.plain
            assert choices.visual.plain.startswith("> ")

            await pilot.press("down")
            await pilot.pause(0.1)
            assert story._selected == 0  # single choice wraps to itself

    asyncio.run(run())


def test_stage_is_centred_and_bounded():
    async def run() -> None:
        for width, expected in ((120, 76), (80, 76), (48, 44)):
            app = TermAApp()
            async with app.run_test(size=(width, 28)) as pilot:
                session = GameSession()
                session.start_new()
                app.push_screen(StoryScreen(session))
                await pilot.pause(0.2)

                stage = app.screen.query_one("#story-stage")
                assert stage.region.width == expected
                if width - 4 > expected:
                    assert stage.region.x > 2
                else:
                    assert stage.region.x == 2

    asyncio.run(run())
