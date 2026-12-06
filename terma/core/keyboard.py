from __future__ import annotations  

from terma.ui.options import VolumeOption

from terma.core.function_runner import execute_string
"""Handles keyboard input and control for the game."""

from terma.util.logger import logger
from terma.ui.options import  CustomRenderable
from typing import TYPE_CHECKING, Dict, Callable, Optional, Any,List
from readchar import readkey
from readchar import key as KEY
from terma.core.non_blocking_input import NonBlockingInput
from terma.ui.menus.main_menu import show_main_menu
from terma.ui.menus.help import show_help
from terma.ui.menus.inventory import show_inventory
from terma.ui.menus.log import show_log

from terma.ui.menus.keybindings_menu import show_keybindings_menu_options
if TYPE_CHECKING:
    from terma.core.core import Core


class KeyboardControl:
    """Handles all keyboard input and control for the game.
    
    This class manages keyboard input, command mode, and option selection.
    It provides a centralized way to handle all keyboard interactions.
    """
    
    def __init__(self, core:"Core"):
        """Initialize the keyboard controller.
        
        Args:
            core: The game's core instance
        """
        self.core = core
        self.input_block: NonBlockingInput = NonBlockingInput()
        self.current_entry_text = ""
        self._setup_key_actions()
    
        self.nkey = ""
        self.refresh_on_key = False
        logger.info("Keyboard controller initialized")
        self.setting_key_type: Optional[str] = None  # Type of key being set, if any
    def _setup_key_actions(self) -> None:
        """Setup the key action mappings."""
        config = self.core.config["keymaps"]
        reach_key = {
            "up": KEY.UP,
            "down": KEY.DOWN,
            "left": KEY.LEFT,
            "right": KEY.RIGHT,
            "enter": KEY.ENTER,
            "backspace": KEY.BACKSPACE,
            
                    }
        for key, value in config.items():
            value =reach_key.get(value, None)
            if value is not None:
                self.core.config["keymaps"][key] = value
            
        if config is None:
            logger.error("Configuration not found, using default key mappings")
            config =None 
            KEY.BACKSPACE
        self.key_actions: Dict[str, Callable] = config
        self.function_map: Dict[str, Callable] = {
              "move_right": lambda: self.scroll_options(-1,"right"),
            "backspace": self.handle_backspace,
            "move_left": lambda: self.scroll_options(1,"left"),
          
            "move_up": lambda: self.scroll_options(1),
            "move_down": lambda: self.scroll_options(-1),
            "enter": self.handle_enter,
            "help": lambda: self.handle_show_keybindings(),
            "log":  lambda: show_log(self.core),
            "restart_app": self.core.restart_app,
            "reload_files": self.core.reload_files,
            "keybindings": self.show_keybindings,
            "stats": self._handle_stats,
            "show_settings":lambda:  self.show_settings_v2(), 
            "menu": lambda:  show_main_menu(self.core),
            "show_inventory": lambda: show_inventory(self.core),
            'quit': self.handle_escape,
            "command_mode": self.handle_command_mode,
            "go_back": self.core.console.back
        }
    def show_settings_v2(self):
        show_main_menu(self.core)
        from terma.ui.menus.settings import show_settings_menu
        show_settings_menu(self.core)

    def show_keybindings(self):

        console = self.core.console
        console._transition_layout("MENU")
        show_keybindings_menu_options(self.core)


    def execute_on_key(self, key: str) -> None:
        """Execute the appropriate action for the given key.
        
        Args:
            key: The key that was pressed
        """
        logger.debug(f"Key pressed: {key}")
        try: 
            if key != KEY.ESC and key != KEY.ENTER:
                self.nkey = key
            if self.refresh_on_key:
                if key == KEY.ESC:
                    self.refresh_on_key = False 
                    self.core.console.back()
                if  key==KEY.ENTER :
                    self.refresh_on_key = False
                    self.core.config["keymaps"][self.setting_key_type] = self.nkey

                    self.core.console.refresh()
                    self.core.console.back()
                self.core.console.refresh()
            else:
                if self.core.command_mode:
                    self._handle_command_mode_input(key)
                else:
                    def get_key_by_value(d: dict, value):
                        for key, val in d.items():
                            if val == value:
                                return key
                        return None  # or raise an error if not found
                    function_id = get_key_by_value(self.key_actions, key)
                    logger.debug(f"Function ID for key '{key}': {function_id}")
                    action: Callable|None = self.function_map.get(function_id,None)
                    if action:
                        logger.debug(f"Executing action for key '{key}': {action}")
                        action()
                    else:
                        logger.debug(f"Unhandled key: {key}")

                self.core.console.refresh()
        except Exception as e:
            logger.error(f"Error executing key action: {e}")

    def _handle_command_mode_input(self, key: str) -> None:
        
        """Handle input while in command mode.
        
        Args:
            key: The key that was pressed
        """
        if key == "q":
            self.handle_escape()
        elif key == ":":
            self.handle_command_mode()
        elif key == KEY.ENTER:
            if not self.core.ai_studio:
                self._execute_command()
            else:
                self.core.ai.prompt(self.core.current_entry_text)
        elif key == KEY.BACKSPACE:
            self.handle_backspace()
        else:
            self.core.current_entry_text += key

    def _execute_command(self) -> None:
        """Execute the current command and clear the input."""
        try:
            self.core.execute_command(self.core.current_entry_text)
            self.core.current_entry_text = ""
        except Exception as e:
            logger.error(f"Error executing command: {e}")

    def handle_command_mode(self) -> None:
        """Toggle command mode on/off."""
        self.core.command_mode = not self.core.command_mode
        logger.debug(f"Command mode {'enabled' if self.core.command_mode else 'disabled'}")
    def handle_show_keybindings(self) -> None:
        """Show the keybindings menu."""
        self.core.show_keybindings = not self.core.show_keybindings
        logger.debug(f"Show keybindings {'enabled' if self.core.show_keybindings else 'disabled'}")
    def handle_escape(self) -> None:
        """Handle escape key press."""
        logger.info("Game termination requested")
        self.core.TERMINATE()

    def handle_backspace(self) -> None:
        """Handle backspace key press."""
        if self.core.current_entry_text:
            self.core.current_entry_text = self.core.current_entry_text[:-1]

    def handle_enter(self) -> None:
        """Handle enter key press."""
        self.core.selected_option = 1
        self.execute_selected_option()

    def scroll_options(self, value: int, direction: str = "") -> None:
        """Scroll through available options.
        
        Args:
            value: Direction to scroll (1 for up/left, -1 for down/right)
            direction: The direction of the scroll ("up", "down", "left", "right")
        """
        try:

            selectable_options: list[CustomRenderable] = self.core.console.get_selectable_options()
            options_len: int = len(selectable_options)

            if options_len == 0:
                return

            # Find the currently selected option's index
            current_index = next((i for i, opt in enumerate(selectable_options) if opt.selected), 0)
            instance = selectable_options[current_index]
            if isinstance(instance, VolumeOption) and direction in ["left", "right"]:
                instance.volume(value)
            else:
                # Calculate new index with modulo arithmetic for circular behavior
                new_index = (current_index - value) % options_len
                
                # Update selected status for all options
                for i, option in enumerate(selectable_options):
                    option.selected = (i == new_index)
                
                # Update the core's selected_option to match
                self.core.selected_option = new_index
                
        except Exception as e:
            logger.error(f"Error scrolling options: {e}")

    def execute_selected_option(self) -> None:
        """Execute the currently selected option."""
        try:
            core: Core = self.core
            selectable_options = core.console.get_selectable_options()
            
            # Find the selected option
            selected_option = next((opt for opt in selectable_options if opt.selected), None)
            
            if selected_option:
                # Clear selection state
               
                # Disable all other selectable options
                if hasattr(selected_option, 'disable_others') and selected_option.disable_others:
                    selected_option.selected = False
                    for option in selectable_options:
                        option.selectable = False
                
                # Execute the appropriate function based on type
                if isinstance(selected_option.func, str):
                    if selected_option.sound:
                        self.core.sound_player.play_sound_effect(selected_option.sound)
                    self._execute_yaml_function(selected_option)
                elif callable(selected_option.func):
                    self._execute_callable_function(selected_option)
                else:
                    self._execute_default_function(selected_option)
                    
        except Exception as e:
            logger.error(f"Error executing selected option: {e}")

    def _execute_yaml_function(self, option: CustomRenderable) -> None:
        """Execute a YAML function.
        
        Args:
            option: The selected option containing the function
        """
        self.core.next_node = option.next_node
        execute_string(self.core, option.func)
    

    def _execute_callable_function(self, option: CustomRenderable) -> None:
        """Execute a callable function.
        
        Args:
            option: The selected option containing the function
        """
        if option.next_node is not None:
            self.core.next_node = option.next_node
        option.func()

    def _execute_default_function(self, option: CustomRenderable) -> None:
        """Execute the default function behavior.
        
        Args:
            option: The selected option
        """
        self.core.chapter_id = (
            option.next_node
            if option.next_node is not None
            else self.core.next_node
        )
        self.core.continue_game()

    def _handle_stats(self) -> None:
        """Handle stats menu display."""
        try:
            self.core.show_stats()
        except Exception as e:
            logger.error(f"Error showing stats: {e}")

    def _handle_settings(self) -> None:
        """Handle settings menu display."""
        try:
            self.core.show_settings()
        except Exception as e:
            logger.error(f"Error showing settings: {e}")
    def update(self) -> None:
        key = self.input_block.get_key()
        if key:
            self.execute_on_key(key)
    def stop(self) -> None:
        if self.input_block:
            self.input_block.stop()