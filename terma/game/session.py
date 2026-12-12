"""UI-agnostic game session layer.

Phase 3 scope: enough of the domain to drive the Textual story screen.
Event execution (`function` strings) is not wired yet; that is Phase 4.
"""

from __future__ import annotations

import re

from terma.core.story import GameEngine, StoryNode
from terma.objects.player import Player
from terma.util.file_handler import load_yaml_file
from terma.util.logger import logger
from terma.util.paths import asset

DEFAULT_STORY = "gemini_story.yaml"

# Story files contain authoring placeholders such as
# ``[NODE_TEXT_WILL_UPDATE_BASED_ON_FUNCTION_RESULT_FROM_NODE_5_CHOICE_1]``.
# Event results would replace them in Phase 4; for now hide them.
PLACEHOLDER_RE = re.compile(r"\[NODE_TEXT[^\]]*\]\s*")

# A fresh player should start at full health. The domain default is
# hp=100 / max_hp=43, which is not a sensible starting state.
NEW_GAME_PLAYER = {
    "hp": 43,
    "max_hp": 43,
    "mp": 50,
    "max_mp": 100,
}


class GameSession:
    """Owns the story engine and player, and exposes a UI-free API."""

    def __init__(self, story_file: str = DEFAULT_STORY) -> None:
        self.game_engine = GameEngine(story_file)
        self.player = Player(dict(NEW_GAME_PLAYER))

    # -- state ---------------------------------------------------------

    @property
    def node(self) -> StoryNode | None:
        return self.game_engine.get_current_node()

    @property
    def location(self) -> str:
        node = self.node
        return (node.location if node and node.location else "Unknown") or "Unknown"

    @property
    def narration(self) -> str:
        """Story text with authoring placeholders removed."""
        node = self.node
        if node is None:
            return ""
        return PLACEHOLDER_RE.sub("", node.text or "").strip()

    @property
    def image(self) -> str | None:
        """Optional image id/path for the current story node."""
        node = self.node
        return getattr(node, "image", None) if node else None

    @property
    def image_alt(self) -> str:
        """Text fallback for the current story image."""
        node = self.node
        return str(getattr(node, "image_alt", "") or "") if node else ""

    @property
    def story_name(self) -> str:
        return self.game_engine.story_name

    @property
    def choices(self) -> list[str]:
        node = self.node
        return [str(choice.get("text", "...")) for choice in node.choices] if node else []

    # -- lifecycle -----------------------------------------------------

    def start_new(self) -> StoryNode | None:
        """Restart the current story at its first node."""
        self.game_engine.load_story_file(
            self.game_engine.story_file, current_node="0"
        )
        self.player = Player(dict(NEW_GAME_PLAYER))
        return self.node

    def resume_latest(self) -> StoryNode | None:
        """Load the most recently accessed save from config, if any."""
        try:
            config = load_yaml_file(asset("config", "config.yaml"))
        except Exception as error:  # pragma: no cover - defensive
            logger.error(f"Could not read config for resume: {error}")
            return None

        saves = config.get("current_stories") or []
        if not saves:
            return None

        save = max(saves, key=lambda entry: entry.get("last_accessed", 0) or 0)
        story_file = save.get("file_path") or DEFAULT_STORY
        node_id = str(save.get("current_node", "0"))
        story_name = save.get("id")
        ok = self.game_engine.load_story_file(
            story_file,
            current_node=node_id,
            story_name=str(story_name) if story_name else None,
        )
        return self.node if ok else None

    def choose(self, index: int) -> StoryNode | None:
        """Move to the node selected by ``index``.

        Returns the new node, or ``None`` if the choice has no valid target
        (the end of a branch).
        """
        node = self.node
        if node is None or not 0 <= index < len(node.choices):
            return None

        choice = node.choices[index]
        next_id = choice.get("next_node")
        if next_id is None:
            return None

        next_id = str(next_id)
        if next_id not in self.game_engine.story.nodes:
            logger.error(f"Choice {index} points at missing node {next_id!r}")
            return None

        # Events are Phase 4. Log them so the gap is visible during the slice.
        function = choice.get("function")
        if function:
            logger.info(f"Skipping YAML event (Phase 4): {function}")

        self.game_engine.set_current_node(next_id)
        return self.node
