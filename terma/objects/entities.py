"""handle Entity generation and creation"""

from terma.util.file_handler import load_yaml_file
from terma.util.logger import logger

from terma.util.paths import world_asset


class entity:
    """Represents a combat entity (player, enemy, NPC)."""

    def __init__(self, **kwargs) -> None:
        # Core identity
        self.name: str = kwargs.pop("name", "unnamed_entity")
        self.level: int = kwargs.pop("level", 1)
        self.archetype: str = kwargs.pop("archetype", "brute")
        self.description: str = kwargs.pop("description", "")
        self.img: str = kwargs.pop("img", "")

        # Stat blocks — read from kwargs, never overwrite to None
        self.max_hp: int = kwargs.get("max_hp", self.level * 20)
        self.hp: int = kwargs.get("hp", self.max_hp)
        self.attack: int = kwargs.get("attack", self.level * 3)
        self.defense: int = kwargs.get("defense", self.level * 1.5)
        self.agility: int = kwargs.get("agility", 0)
        self.crit: int = kwargs.get("crit", 0)
        self.speed: int = kwargs.get("speed", self.level * 3)
        self.luck: int = kwargs.get("luck", 10)

        # Combatants's special fields
        self.resistances: dict = kwargs.get("resistances", {})  # e.g. {"burn": 0.3, "stun": 0.5}
        self.active_effects: list = kwargs.get("active_effects", [])  # [{name, turns_left, per_turn}]

        # Loot / reward
        self.droppable_items: dict = kwargs.get("droppable_items", {})  # {"item_name": chance}
        self.loot: list = kwargs.get("loot", [])
        self.xp_value: int = kwargs.get("xp_value", None) or (self.level * 10)

        # Turn tracking
        self.turn: bool = False
        self.defending: bool = False  # set True when player chooses Defend

        # AI / behaviour
        self.ai_weights: dict = kwargs.get("ai_weights", {"attack": 0.6, "defend": 0.2, "ability": 0.2})

    def to_dict(self) -> dict:
        """Serialize for save-game YAML persistence."""
        return {
            "name": self.name,
            "level": self.level,
            "archetype": self.archetype,
            "img": self.img,
            "max_hp": self.max_hp,
            "hp": self.hp,
            "attack": self.attack,
            "defense": self.defense,
            "agility": self.agility,
            "crit": self.crit,
            "speed": self.speed,
            "luck": self.luck,
            "resistances": self.resistances,
            "active_effects": self.active_effects,
            "droppable_items": self.droppable_items,
            "loot": self.loot,
            "xp_value": self.xp_value,
            "defending": self.defending,
        }

    def is_alive(self) -> bool:
        return self.hp > 0

    def reset_turn(self) -> None:
        self.turn = False
        self.defending = False

    def add_effect(self, name: str, turns: int, per_turn: int = 0) -> None:
        """Add or refresh a status effect."""
        for eff in self.active_effects:
            if eff["name"] == name:
                eff["turns_left"] = max(eff["turns_left"], turns)
                eff["per_turn"] = max(eff["per_turn"], per_turn)
                return
        self.active_effects.append({"name": name, "turns_left": turns, "per_turn": per_turn})

    def tick_effects(self) -> int:
        """Apply per-turn effects; returns total HP change this tick."""
        total_delta = 0
        surviving: list = []
        for eff in self.active_effects:
            if eff["turns_left"] <= 0:
                continue  # expired, drop it
            delta = eff.get("per_turn", 0)
            total_delta += delta
            # store reduced duration
            eff["turns_left"] -= 1
            surviving.append(eff)
        self.active_effects = surviving
        return total_delta

    def __repr__(self) -> str:
        return f"<entity name={self.name} hp={self.hp}/{self.max_hp} lvl={self.level} arche={self.archetype}>"


class Entities:
    """Factory for creating entity instances from YAML definitions."""
    ENTITIES_DICT = load_yaml_file(world_asset("entities.yaml"))

    @classmethod
    def generate(cls, **kwargs) -> entity:
        type_name = kwargs.pop("type", None)
        if type_name is None or type_name not in cls.ENTITIES_DICT:
            logger.error(f"Entity type '{type_name}' not defined in entities.yaml")
            # Fallback: create a minimal entity from kwargs only
            return entity(**kwargs)

        template: dict = cls.ENTITIES_DICT[type_name]
        # Merge template with overrides; kwargs win over YAML
        merged = {**template, **kwargs}
        instance = entity(**merged)
        logger.info(f"Generated entity '{type_name}' lvl {instance.level}")
        return instance