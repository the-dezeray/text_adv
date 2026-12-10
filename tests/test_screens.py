"""Tests for settings, inventory, and the shop."""

import asyncio

from terma.app.app import TermAApp
from terma.app.screens.inventory import InventoryScreen
from terma.app.screens.settings import SettingsScreen, ROWS
from terma.app.screens.shop import ShopEntry, ShopScreen, sell_price_of
from terma.app.screens.story import StoryScreen, _shop_request
from terma.app.settings import load_settings, save_settings
from terma.game.session import GameSession
from terma.objects.item import ItemFactory
from terma.util.file_handler import load_yaml_file, write_yaml_file


def test_item_round_trip_keeps_presentation_fields():
    item = ItemFactory.generate("heal_potion")
    assert item is not None
    assert item.description.startswith("A healing potion")
    assert item.heal_amount == 10

    restored = ItemFactory.create_item(item.to_dict())
    assert restored is not None
    assert restored.name == "heal potion"
    assert restored.heal_amount == 10
    assert restored.description == item.description


def test_settings_round_trip_preserves_other_config(tmp_path, monkeypatch):
    import terma.app.settings as settings_module

    config_path = tmp_path / "config.yaml"
    write_yaml_file(
        config_path,
        {
            "keep": "this",
            "settings": {"mute": True, "volume": 0.5},
            "vim": {"enabled": False},
        },
    )
    monkeypatch.setattr(settings_module, "CONFIG_FILE", config_path)

    loaded = load_settings()
    assert loaded["mute"] is True
    assert loaded["volume"] == 0.5
    assert loaded["vim_keys"] is False

    save_settings(
        {
            "mute": False,
            "volume": 0.7,
            "vim_keys": True,
            "reading_width": 68,
            "key_hints": False,
        }
    )
    saved = load_yaml_file(config_path)
    assert saved["keep"] == "this"
    assert saved["settings"]["volume"] == 0.7
    assert saved["settings"]["reading_width"] == 68
    assert saved["settings"]["key_hints"] is False
    assert saved["vim"]["enabled"] is True


def test_story_recognises_shop_events():
    assert _shop_request("shop( core=core, text='hi', level='mid', count=3)") == (
        "mid",
        3,
    )
    assert _shop_request("rest(core=core)") is None


def test_shop_opens_from_a_story_event():
    async def run() -> None:
        app = TermAApp()
        async with app.run_test(size=(90, 28)) as pilot:
            session = GameSession()
            session.start_new()
            session.game_engine.set_current_node("18")
            app.push_screen(StoryScreen(session))
            await pilot.pause(0.2)

            await pilot.press("enter")
            await pilot.pause(0.2)
            assert isinstance(app.screen, ShopScreen)

    asyncio.run(run())


def test_reading_width_setting_resizes_the_story_stage():
    async def run() -> None:
        app = TermAApp()
        app.settings["reading_width"] = 60
        async with app.run_test(size=(100, 28)) as pilot:
            session = GameSession()
            session.start_new()
            app.push_screen(StoryScreen(session))
            await pilot.pause(0.2)
            assert app.screen.query_one("#story-stage").region.width == 60

    asyncio.run(run())


def test_command_palette_exposes_story_screens():
    async def run() -> None:
        app = TermAApp()
        async with app.run_test(size=(80, 24)) as pilot:
            session = GameSession()
            session.start_new()
            app.push_screen(StoryScreen(session))
            await pilot.pause(0.2)
            titles = {command.title for command in app.get_system_commands(app.screen)}
            assert {"Inventory", "Shop", "Settings"} <= titles

    asyncio.run(run())


def test_inventory_uses_a_healing_item():
    async def run() -> None:
        app = TermAApp()
        async with app.run_test(size=(80, 24)) as pilot:
            session = GameSession()
            session.start_new()
            session.player.hp = 5
            potion = ItemFactory.generate("heal_potion")
            assert potion is not None
            session.player.inventory.add(potion)

            app.push_screen(InventoryScreen(session))
            await pilot.pause(0.2)
            screen = app.screen
            assert isinstance(screen, InventoryScreen)
            screen._selected = session.player.inventory.items.index(potion)
            screen.action_use()
            await pilot.pause(0.1)

            assert session.player.hp == 15
            assert potion not in session.player.inventory.items

    asyncio.run(run())


def test_shop_buys_then_sells():
    async def run() -> None:
        app = TermAApp()
        async with app.run_test(size=(90, 28)) as pilot:
            session = GameSession()
            session.start_new()
            session.player.cash = 50
            water = ItemFactory.generate("water")
            assert water is not None
            screen = ShopScreen(session, stock=[ShopEntry(water, 5)])
            app.push_screen(screen)
            await pilot.pause(0.2)

            screen.action_trade()
            assert session.player.cash == 45
            assert water in session.player.inventory.items

            screen.action_toggle_mode()
            entries = screen._entries
            screen._selected = next(
                index for index, (item, _) in enumerate(entries) if item is water
            )
            screen.action_trade()
            assert session.player.cash == 45 + sell_price_of(water)
            assert water not in session.player.inventory.items

    asyncio.run(run())


def test_story_opens_inventory_and_settings(monkeypatch):
    monkeypatch.setattr("terma.app.app.save_settings", lambda settings: None)

    async def run() -> None:
        app = TermAApp()
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press("enter")
            await pilot.pause()
            await pilot.press("down")
            await pilot.press("enter")
            await pilot.pause(0.2)
            assert isinstance(app.screen, StoryScreen)

            await pilot.press("i")
            await pilot.pause(0.1)
            assert isinstance(app.screen, InventoryScreen)
            await pilot.press("escape")
            await pilot.pause(0.1)
            assert isinstance(app.screen, StoryScreen)

            await pilot.press("s")
            await pilot.pause(0.1)
            assert isinstance(app.screen, SettingsScreen)
            await pilot.press("escape")
            await pilot.pause(0.1)
            assert isinstance(app.screen, StoryScreen)

    asyncio.run(run())


def test_settings_screen_toggles_without_touching_real_config(monkeypatch):
    monkeypatch.setattr("terma.app.app.save_settings", lambda settings: None)

    async def run() -> None:
        app = TermAApp()
        async with app.run_test(size=(80, 24)) as pilot:
            app.push_screen(SettingsScreen())
            await pilot.pause(0.2)
            screen = app.screen
            assert isinstance(screen, SettingsScreen)
            screen._selected = next(
                index for index, (key, _) in enumerate(ROWS) if key == "key_hints"
            )
            before = app.settings["key_hints"]
            screen.action_activate()
            assert app.settings["key_hints"] is not before

    asyncio.run(run())
