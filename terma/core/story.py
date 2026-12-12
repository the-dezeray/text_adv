"""Story management system for the text adventure game."""

from typing import Dict, Any, Optional, List, Union
from terma.util.logger import logger
from terma.util.file_handler import load_yaml_file
from pathlib import Path
from terma.util.paths import asset
from terma.types import Story

class StoryNode:
    """Represents a single node in the game story."""
    def __init__(self, node_id: Union[str, int], data: Dict[str, Any]):
        self.id = str(node_id)  # Convert node_id to string
        self.location = data.get("location")
        self.text = data.get("text", "")
        self.image = data.get("image")
        self.image_alt = data.get("image_alt", "")
        self.choices = data.get("choices", [])
        
    def get_next_node_id(self, choice_index: int) -> Optional[str]:
        """Get the ID of the next node based on the choice index."""
        if 0 <= choice_index < len(self.choices):
            return str(self.choices[choice_index].get("next_node"))
        return None
        
    def get_function(self, choice_index: int) -> Optional[str]:
        """Get the function string for a particular choice."""
        if 0 <= choice_index < len(self.choices):
            return self.choices[choice_index].get("function")
        return None


class StoryGraph:
    """Manages the entire story structure as a graph of nodes."""
    def __init__(self, story_data: Dict[str, Any]):
        self.nodes: Dict[str, StoryNode] = {}

        # Create StoryNode objects for each node in the story data

        for node_id, node_data in story_data.items():
            self.nodes[str(node_id)] = StoryNode(node_id, node_data)
            
    def get_node(self, node_id: Union[str, int]) -> Optional[StoryNode]:
        """Get a node by its ID."""
        return self.nodes.get(str(node_id))

    def validate(self) -> List[str]:
        """Validate the story graph, returning a list of errors."""
        errors = []
        
        # Check for broken links (next_node values that don't exist)
        for node_id, node in self.nodes.items():
            for i, choice in enumerate(node.choices):
                next_node_id = str(choice.get("next_node"))
                if next_node_id and next_node_id not in self.nodes:
                    errors.append(f"Node '{node_id}' choice {i+1} points to non-existent node '{next_node_id}'")
        
        # Check for unreachable nodes
        reachable_nodes = set()
        start_node = "0"  # Assuming 0 is always the start
        
        def mark_reachable(node_id: str) -> None:
            if node_id in reachable_nodes or node_id not in self.nodes:
                return
                
            reachable_nodes.add(node_id)
            node = self.nodes[node_id]
            
            for choice in node.choices:
                next_node = str(choice.get("next_node"))
                if next_node:
                    mark_reachable(next_node)
                    
        mark_reachable(start_node)
        
        unreachable = set(self.nodes.keys()) - reachable_nodes
        for node_id in unreachable:
            errors.append(f"Node '{node_id}' is unreachable from the start node")
            
        return errors


class GameEngine:
    """Manages the game's story and state."""
    def __init__(self, story_path: str | Path = "gemini_story.yaml"):
        self.story_data: Dict[str, Any] = {}
        self.metadata: Dict[str, Any] = {}
        self.story_name = "the path"
        self.story_file = "gemini_story.yaml"
        self.story = StoryGraph({})
        self.current_node_id = "0"  # Default starting point
        self.temp_story: Optional[StoryGraph] = None

        if isinstance(story_path, Path):
            file_name = story_path.name
        else:
            file_name = str(story_path)
            if "/" in file_name or "\\" in file_name:
                file_name = Path(file_name).name
        self.load_story_file(file_name)

    def load_story_file(self, file_name: str, current_node: str = "0", story_name: Optional[str] = None) -> bool:
        """Load a story YAML file from the stories assets directory and set engine state."""
        try:
            story_path = asset("stories", file_name)
            data = self.load_yaml(story_path)
            if not data:
                logger.error(f"Story file '{file_name}' is empty or could not be loaded")
                return False

            self.story_data = dict(data)
            self.metadata = self.story_data.pop("metadata", {}) if isinstance(self.story_data.get("metadata"), dict) else {}
            self.story = StoryGraph(self.story_data)
            self.temp_story = None
            self.story_file = file_name

            if story_name:
                self.story_name = story_name
            else:
                self.story_name = self.metadata.get("title") or Path(file_name).stem

            self.current_node_id = str(current_node) if str(current_node) in self.story.nodes else "0"
            logger.info(f"Loaded story '{self.story_name}' from {file_name} at node {self.current_node_id}")
            return True
        except Exception as e:
            logger.error(f"Error loading story file {file_name}: {e}")
            return False

    def load_save(self, save: Story) -> Dict[str, Any]:
        """Load and apply a saved story state."""
        try:
            file_name = save.get("file_path") or save.get("id") or "gemini_story.yaml"
            if not str(file_name).endswith((".yaml", ".yml")):
                file_name = f"{file_name}.yaml"
            current_node = str(save.get("current_node", "0"))
            story_name = save.get("id")
            ok = self.load_story_file(str(file_name), current_node=current_node, story_name=str(story_name) if story_name else None)
            if not ok:
                return {}
            logger.info(f"Story loaded successfully from save: {save}")
            return self.story_data
        except Exception as e:
            logger.error(f"Error loading story from {save}: {e}")
            return {}
    def load_yaml(self, story_path:str| Path) -> Dict[str, Any]:
        """Load the story from YAML file.
        
        Args:
            story_path: Path to the story YAML file
            
        Returns:
            Dict[str, Any]: The loaded story data
        """
        try:
            if isinstance(story_path, str):
                story_path = Path(story_path)
            data = load_yaml_file(story_path)
            logger.info(f"Loaded story data: {data}")
            return data
        except Exception as e:
            logger.error(f"Error loading story: {e}")
            return {}
            
    def validate_story(self) -> bool:
        """Validate the story structure.
        
        Returns:
            bool: True if the story is valid, False otherwise
        """
        errors = self.story.validate()
        if errors:
            for error in errors:
                logger.error(f"[bold red]{error}[/bold red]")
            return False
        return True
        
    def get_current_node(self) -> Optional[StoryNode]:
        """Get the current story node.
        
        Returns:
            Optional[StoryNode]: The current node or None if not found
        """
        story = self.temp_story if self.temp_story is not None else self.story
        return story.get_node(self.current_node_id)
        
    def set_current_node(self, node_id: Union[str, int]) -> None:
        """Set the current story node.
        
        Args:
            node_id: The ID of the node to set as current
        """
        story = self.temp_story if self.temp_story is not None else self.story
        node_id_str = str(node_id)
        if node_id_str not in story.nodes:
            error_msg = f"The node '{node_id_str}' is not defined in the story"
            logger.critical(error_msg)
            raise ValueError(error_msg)
        self.current_node_id = node_id_str
        logger.info(f"Changed to node: {node_id_str}")
        
    def set_temp_story(self, story_data: Dict[str, Any]) -> None:
        """Set a temporary story for the current session.
        
        Args:
            story_data: The story data to use temporarily
        """
        self.temp_story = StoryGraph(story_data)
        self.current_node_id = "0"  # Reset to start of temp story
    def get_all_events(self) -> List[str]:
        """Get all events from the story."""
        events = []
        for node in self.story.nodes.values():
            for choice in node.choices:
                if choice.get("function"):
                    events.append(choice.get("function"))
        return events