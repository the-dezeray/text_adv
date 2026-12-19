"""Core game engine for the text adventure game."""
from __future__ import annotations
from terma.util.file_handler import load_yaml_file,write_yaml_file
from terma.ui.options import CustomRenderable, GRID
from rich.layout import Layout
from terma.objects.entities import Entities
from terma.objects.item import ItemFactory
from terma.objects.player import Player
from terma.util.paths import asset 
from terma.util.logger import logger
from terma.util.paths import asset
from rich.padding import Padding  
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn
from rich.console import Console as RichConsole
from typing import TYPE_CHECKING, Dict, Any, Optional, List,Callable,TypedDict
import datetime
import sys
import time
import yaml
from pathlib import Path
from terma.core.story import GameEngine
from terma.core.keyboard import KeyboardControl
from terma.ui.console import Console as MainConsole
from terma.ui.layouts.factory import LayoutType

from terma.core.ai import AI as OFFLINE_AI
from collections import deque
from terma.core.sound_player import SoundPlayer
from terma.ui.menus.main_menu import show_main_menu
# Import event handlers
from terma.core.events import *
from rich.live import Live
import traceback
from terma.types import Story
class Config(TypedDict):
    chapter_id: str
    story: str
    mute: bool
    tank: bool
    subchapter: str
    menu: bool
    current_stories: List[Story]
    use_own_api_keys: bool

def exit_story(core, text:str = "") -> None:
    """Exit the story and show the player's statistics."""
    if not core.test_mode:
        logger.info("Exiting story" )
        core.console.print(text)

        #self._state = "STATS"
        #self.console.layout = "STATS"
        core.TERMINATE()
    else: 
        core.console.print(text)

   
class Core:
    """Core game engine that manages the game state and coordinates between components."""

    def __init__(self,sound_enabled:bool=False) -> None:
        """Initialize the core game engine."""
        # UI Components

        self.saved_game: bool = False
       
        self.rich_live_instance: "Live"
        self.current_pane = []
        self.volume:int =  9
        self.music_volume:int = 9
        self.sound_enabled= sound_enabled
        self._layout = Layout()
        self.auto_generate_text: bool = False
        
        # Initialize console first
        self.console = MainConsole(core=self)
        self.is_typing: bool = False
        self.menu: bool = False
        # Game State

        self.running: bool = True
        self.test_mode: bool = False
        self.in_fight: bool = False
        self.in_game: bool = True
        self.move_on: bool = True
        self.ai_studio: bool = True

                
        
        self.sound_player = SoundPlayer(enable=False)  # re-initialized after config loads in _post_initialize

         

        self._state: str = "INGAME"
        self._command_mode: bool = False
        self._disable_command_mode: bool = False
        self.ai : OFFLINE_AI
        # Story and Progress
        self.game_engine = GameEngine(story_path=asset("stories","gemini_story.yaml"))

        self.next_node: Optional[str] = None
        self.current_entry_text: str = ""
        self.config : Config
        self.keyboard_controller :KeyboardControl
        # Player and Entities
        self.player :Player 
        self.entity: Optional[Entities] = None
        self.others: List[Any] = []
        self.use_own_api_keys = True
        # Input and Control
        self.show_keybindings: bool = False
        self.key_listener = None
        self.selected_option: int = 0
        self.s: str = "options"
        
        # Progress Tracking
        self.job_progress = Progress(
            "{task.description}",
            SpinnerColumn(),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        )
        self.overall_progress = Progress()
        self.overall_task = self.overall_progress.add_task("All Jobs", total=1000)
        
        # Post-initialization
        self._post_initialize()
        
        logger.info("Core game engine initialized")
    def clear_data(self)->bool:
        return False
    def set_language(self,lang)->bool:
        return False

    def restart_app(self):
        
        logger.info("Restarting game")
    def reload_files(self):
        """Reload game files."""
        logger.info("Reloading game files")
    def _post_initialize(self) -> None:
        """Perform post-initialization tasks."""

        current_time = datetime.datetime.now()
        logger.info(f"New game instance {current_time}")    
        self.load_config()
        self.ai = OFFLINE_AI(core=self)
        self.game_engine.validate_story()
        self.keyboard_controller = KeyboardControl(core=self)
    def load_config(self)->None:
        config: dict= load_yaml_file(asset("config","config.yaml"))
        
        if self.validate_config(config):
            from typing import cast
            self.config = cast(Config, config)
            saved_game = load_yaml_file(asset("saves","save_game.yaml"))
            self.player = Player(saved_game["player"])

            # Respect the mute flag from config settings
            mute: bool = config.get("settings", {}).get("mute", False)
            sound_enabled = not mute
            self.sound_player = SoundPlayer(enable=sound_enabled)
            logger.info(f"SoundPlayer initialized: enabled={sound_enabled} (mute={mute})")

        else:
                logger.error("Invalid configuration file, using default settings")
            
    def validate_config(self,config)->bool:
        """Validate the configuration file."""
        return True
    @property
    def chapter_id(self) -> str:
        """Get the current chapter ID."""
        return str(self.game_engine.current_node_id)

    @chapter_id.setter
    def chapter_id(self, value: str) -> None:
        """Set the current chapter ID.
        
        Args:
            value: The chapter ID to set
        """
        if value == "-1" or value == -1:
            self.game_engine.current_node_id = "-1"
        else:
            self.game_engine.set_current_node(str(value))

    def execute_yaml_function(self, func: str) -> Any:
        """Execute a function defined in YAML.
        
        Args:
            func: The function to execute
            
        Returns:
            Any: The result of the function execution
        """
        logger.info(f"Executing function: {func}")
        local_scope = {"core": self}
        
        try:
            return exec(func, globals(), local_scope)
        except Exception as e:
            logger.error(f"Error executing function {func}: {e}")
            raise

    @property
    def command_mode(self) -> bool:
        """Get the command mode state."""
        return self._command_mode

    @command_mode.setter
    def command_mode(self, value: bool) -> None:
        """Set the command mode state.
        
        Args:
            value: The new command mode state
        """
        if not self._disable_command_mode:
            self._command_mode = bool(value)
            self.console.toggle_command_mode()
            if not self.ai_studio:
                self.chapter_id = "1"
                self.console.layout = "INGAME"

    def TERMINATE(self) -> None:
        """Terminate the game and clean up resources."""
        logger.info("Terminating game")
        self.running = False
        try:
            self.save_game()
        except Exception as e:
            logger.error(f"Fatal error saving game: {e}")
        if self.rich_live_instance:
            self.rich_live_instance.stop()
        if self.keyboard_controller:
            self.keyboard_controller.stop()

        sys.exit(0)
    def save_game(self)->None:
        current_game = self.config.get("current_stories") or []
        if not isinstance(current_game, list):
            current_game = []

        story_entry = {
            "id": self.game_engine.story_name,
            "last_accessed": int(time.time()),
            "current_node": self.game_engine.current_node_id,
            "file_path": getattr(self.game_engine, "story_file", "gemini_story.yaml"),
        }

        def save_last_accessed():
            for i in current_game:
                if i.get("id") == story_entry["id"] or i.get("file_path") == story_entry["file_path"]:
                    i.update(story_entry)
                    return
            current_game.append(story_entry)

        save_last_accessed()

        self.config["current_stories"] = current_game
        write_yaml_file(asset("config","config.yaml"), self.config)
        game_state = {
            "chapter_id": self.chapter_id,
            "in_fight": self.in_fight,
            "enemy": self.entity.__dict__ if self.entity else None,
            "player": self.player.to_dict(),
            "current_node": self.game_engine.current_node_id,
            "next_node": self.next_node,
            "story_name": self.game_engine.story_name,
        }
        write_yaml_file(asset("saves","save_game.yaml"), game_state)
    
    def load_story(self, story) -> bool:
        """Load a story file and optionally set the current node.
        
        Args:
            story: Can be:
                - dict with 'file_path'/'story'/'path' and optional 'current_node'
                - str path to the story file
                
        Returns:
            bool: True if story loaded successfully, False otherwise.
        """
        path = None
        current = '0'
        
        if isinstance(story, dict):
            path = story.get('file_path') or story.get('story') or story.get('path')
            current = str(story.get('current_node', '0') or '0')
        elif isinstance(story, str):
            path = story
            current = '0'
        
        if not path:
            logger.error("load_story: no valid story path provided")
            return False
        
        try:
            if hasattr(self.game_engine, 'load_story_file') and callable(self.game_engine.load_story_file):
                return self.game_engine.load_story_file(str(path), current_node=current)
            else:
                logger.error("load_story: game_engine.load_story_file not available")
                return False
        except Exception as e:
            logger.error(f"load_story error: {e}")
            return False
    
    def continue_game(self) -> None:
        """Continue the game from the current state."""
        if self.chapter_id == "-1":
            self.chapter_id = 0
            return

        current_node = self.game_engine.get_current_node()
        if not current_node:
            logger.error(f"Current node {self.chapter_id} not found")
            # Reset to a valid starting point
            self.chapter_id = "0"
            current_node = self.game_engine.get_current_node()
            if not current_node:
                logger.critical("Failed to load starting node")
                return
        
        # Display chapter title
        from rich.rule import Rule
        title = "[b green]\uf1bb Deep Forest[/b green]"
        self.console.print(Rule(title=title, align="left", style="cyan"))

        
        # Display choices
        from terma.ui.options import Option,CHOICE

        self.console.print(GRID(ary=current_node.choices,renderItem=CHOICE))
        
        self.console.refresh()

    def goto_next(self) -> None:
        """Go to the next node in the story."""
        if not self.next_node:
            logger.error("No next node specified")
            return
        
        # Tick player status effects at the start of goto_next
        if getattr(self, 'player', None) is not None and hasattr(self.player, 'tick_effects'):
            delta = self.player.tick_effects()
            if delta != 0:
                self.player.modify_attribute('hp', delta, 'status effects')
                logger.info(f"Player status effects: {delta:+d} HP")

        logger.info(f"Going to next node: {self.next_node}")
        self.chapter_id = self.next_node
        self.continue_game()

    def execute_command(self, command: str) -> None:
        """Execute a game command.
        
        Args:
            command: The command to execute
        """
        try:
            match command.lower():
                case "kill":
                    self.TERMINATE()
                case _:
                    logger.warning(f"Unknown command: {command}")
        except Exception as e:
            logger.error(f"Error executing command {command}: {e}")

    def show_settings(self) -> None:
        """Show the game settings menu."""
        logger.info("Showing settings menu")
        self._state = "SETTINGS"
        self.console.layout = "SETTINGS"
        self.console.refresh()

    def show_stats(self) -> None:
        """Show the player's statistics."""
        logger.info("Showing player stats")
        self._state = "STATS"
        self.console.layout = "STATS"
        self.console.refresh()

    def run(self) -> None:
        try:
            with self.console.create_live_context(self) as self.rich_live_instance:

                
                
                if self.menu:
                    self.console._transtion_layout(LayoutType.START_MENU)
                    show_main_menu(self)
                else:
                    self.console._transtion_layout(LayoutType.IN_GAME)

                #self.keyboard_controller.execute_on_key( "\x00\x4d") # this will be fixed as of now dont touch this no time
                while self.running:
                    time.sleep(0.01)
                    try:
                        self.keyboard_controller.update()
                        # Update progress bars
                        for job in self.job_progress.tasks:
                            if not job.finished:
                                self.job_progress.advance(job.id)
                        
                        # Refresh console if typing is happening
                        if self.is_typing:
                            self.console.refresh()
                    except Exception as e:
                        logger.error(f"Error in main game loop: {e}")
                        continue
        except Exception as e:
            logger.error(f"Error in main game execution: {e}")
            raise
    