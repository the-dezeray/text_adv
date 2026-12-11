"""Audio wiring tests: registration, settings propagation and story cues."""

import asyncio

from terma.app.app import TermAApp
from terma.app.screens.story import StoryScreen
from terma.core.sound_player import SoundPlayer
from terma.game.session import GameSession


def test_disabled_player_ignores_unknown_assets():
    player = SoundPlayer(enable=False)

    # Unknown names must be a no-op, not a KeyError.
    player.play_sound_effect("missing-effect")
    player.play_music("missing-track")

    assert player.enabled is False


def test_registered_assets_are_exposed_by_stem():
    app = TermAApp()

    assert "awekening" in app.audio.sound_effects
    assert "intro" in app.audio.music_tracks


def test_settings_drive_the_audio_player():
    app = TermAApp()
    app.settings.update({"mute": True, "volume": 0.3, "music_volume": 0.2})
    app.apply_audio_settings()

    # Headless test runs must never open an audio device.
    assert app.audio.enabled is False
    assert app.audio.effects_volume == 0.3
    assert app.audio.music_volume == 0.2


def test_story_choice_plays_its_sound(monkeypatch):
    async def run() -> None:
        app = TermAApp()
        played: list[str] = []
        monkeypatch.setattr(app, "play_sound_effect", played.append)

        async with app.run_test(size=(80, 24)) as pilot:
            session = GameSession()
            session.start_new()
            app.push_screen(StoryScreen(session))
            await pilot.pause(0.2)

            # Node 0's only choice is annotated with sound: "awekening".
            await pilot.press("enter")
            await pilot.pause(0.2)

            assert played == ["awekening"]

    asyncio.run(run())


def test_audio_is_released_when_the_app_exits():
    async def run() -> None:
        app = TermAApp()
        closed: list[bool] = []
        app.audio.close = lambda: closed.append(True)

        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause(0.1)

        assert closed == [True]

    asyncio.run(run())


def test_music_volume_round_trips_through_settings(tmp_path, monkeypatch):
    import terma.app.settings as settings_module
    from terma.util.file_handler import load_yaml_file, write_yaml_file

    config_path = tmp_path / "config.yaml"
    write_yaml_file(config_path, {"settings": {"music_volume": 0.4}})
    monkeypatch.setattr(settings_module, "CONFIG_FILE", config_path)

    assert settings_module.load_settings()["music_volume"] == 0.4

    settings_module.save_settings({**settings_module.DEFAULT_SETTINGS, "music_volume": 0.8})
    saved = load_yaml_file(config_path)
    assert saved["settings"]["music_volume"] == 0.8
