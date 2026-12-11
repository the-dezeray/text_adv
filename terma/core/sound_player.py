from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, Optional

from terma.util.logger import logger


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


class SoundPlayer:
    """Thin pygame mixer wrapper used by the Textual app.

    Asset paths are registered up front, but pygame itself is only imported and
    initialized once playback is enabled. Headless test runs therefore stay
    silent and never touch the audio device.
    """

    def __init__(
        self,
        enable: bool = True,
        music_volume: float = 0.5,
        effects_volume: float = 0.7,
    ) -> None:
        self._music_tracks: Dict[str, Path] = {}
        self._sound_effect_paths: Dict[str, Path] = {}
        self._sound_effects: Dict[str, Any] = {}

        self._music_volume = _clamp(music_volume)
        self._effects_volume = _clamp(effects_volume)
        self._current_music: Optional[str] = None

        self.pygame = None
        self._pygame_loaded = False
        self._enabled = False

        if enable:
            self._init_pygame()
            self._enabled = self._pygame_loaded
        else:
            logger.info("Sound disabled - skipping pygame initialization")

    # -- state ---------------------------------------------------------

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def music_tracks(self) -> tuple[str, ...]:
        return tuple(self._music_tracks)

    @property
    def sound_effects(self) -> tuple[str, ...]:
        return tuple(self._sound_effect_paths)

    @property
    def music_volume(self) -> float:
        return self._music_volume

    @music_volume.setter
    def music_volume(self, value: float) -> None:
        self._music_volume = _clamp(value)
        if self._enabled and self._pygame_loaded:
            self.pygame.mixer.music.set_volume(self._music_volume)

    @property
    def effects_volume(self) -> float:
        return self._effects_volume

    @effects_volume.setter
    def effects_volume(self, value: float) -> None:
        self._effects_volume = _clamp(value)
        for sound in self._sound_effects.values():
            sound.set_volume(self._effects_volume)

    def set_enabled(self, enable: bool) -> None:
        """Enable or disable playback without discarding registered assets."""
        if enable and not self._pygame_loaded:
            self._init_pygame()
        self._enabled = bool(enable and self._pygame_loaded)
        if not self._enabled:
            self.stop_music()
        logger.info(f"Sound playback {'enabled' if self._enabled else 'disabled'}")

    # -- pygame --------------------------------------------------------

    def _init_pygame(self) -> None:
        """Import and initialize the pygame mixer only once."""
        if self._pygame_loaded:
            return

        try:
            # Keep pygame's support banner off stdout; Textual owns the screen.
            os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
            import pygame

            pygame.mixer.init()
            self.pygame = pygame
            self._pygame_loaded = True
            logger.info("Pygame mixer initialized")
        except Exception as error:
            logger.error(f"Failed to initialize audio: {error}")
            self._pygame_loaded = False
            self._enabled = False

    # -- asset registration -------------------------------------------

    def load_music_track(self, track_name: str, file_path: str | Path) -> None:
        """Register a track; the file is only loaded when it is played."""
        self._music_tracks[track_name] = Path(file_path)

    def load_sound_effect(self, effect_name: str, file_path: str | Path) -> None:
        """Register an effect; the Sound object is created lazily on first play."""
        self._sound_effect_paths[effect_name] = Path(file_path)
        self._sound_effects.pop(effect_name, None)

    # -- playback ------------------------------------------------------

    def play_music(self, track_name: str, loops: int = -1) -> None:
        if not self._enabled or not self._pygame_loaded:
            return

        path = self._music_tracks.get(track_name)
        if path is None:
            logger.warning(f"Unknown music track: {track_name}")
            return

        if self._current_music == track_name and self.pygame.mixer.music.get_busy():
            return

        try:
            self.stop_music()
            self.pygame.mixer.music.load(str(path))
            self.pygame.mixer.music.set_volume(self._music_volume)
            self.pygame.mixer.music.play(loops)
            self._current_music = track_name
        except Exception as error:
            logger.error(f"Could not play music '{track_name}': {error}")
            self._current_music = None

    def play_sound_effect(self, effect_name: str) -> None:
        if not self._enabled or not self._pygame_loaded:
            return

        sound = self._effect(effect_name)
        if sound is None:
            return

        sound.set_volume(self._effects_volume)
        sound.play()

    def _effect(self, effect_name: str) -> Any | None:
        if effect_name in self._sound_effects:
            return self._sound_effects[effect_name]

        path = self._sound_effect_paths.get(effect_name)
        if path is None:
            logger.warning(f"Unknown sound effect: {effect_name}")
            return None

        try:
            sound = self.pygame.mixer.Sound(str(path))
        except Exception as error:
            logger.error(f"Could not load sound effect '{effect_name}': {error}")
            return None

        self._sound_effects[effect_name] = sound
        return sound

    def stop_music(self) -> None:
        if self._pygame_loaded and self.pygame is not None:
            try:
                self.pygame.mixer.music.stop()
            except Exception as error:
                logger.error(f"Could not stop music: {error}")
        self._current_music = None

    def close(self) -> None:
        if self._pygame_loaded and self.pygame is not None:
            try:
                self.pygame.mixer.music.stop()
                self.pygame.mixer.quit()
                logger.info("Sound player closed")
            except Exception as error:
                logger.error(f"Could not close audio: {error}")

        self._sound_effects.clear()
        self._pygame_loaded = False
        self._enabled = False
        self._current_music = None
