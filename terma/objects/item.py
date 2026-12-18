from terma.util.file_handler import load_yaml_file
from terma.util.logger import logger
from terma.util.paths import world_asset
from typing import Optional

class Item:
    def __init__(self, **kwargs):
        self.type = kwargs.pop("type", None)
        self.amount = kwargs.pop("amount", 0)
        self.name = kwargs.pop("name", None)
        # Consumable fields from items.yaml (were previously discarded)
        self.heal_amount = kwargs.pop("heal_amount", 0) or 0
        self.description = kwargs.pop("description", None)
        self.effects = kwargs.pop("effects", [])

    def to_dict(self) -> dict:
        return {
            "type": self.type,
            "amount": self.amount,
            "name": self.name,
            "heal_amount": self.heal_amount,
            "description": self.description,
            "effects": self.effects,
        }   

class ItemFactory:
    ITEM_DICT = load_yaml_file(world_asset("items.yaml"))
    low_level_items = [name for name, data in ITEM_DICT.items() if data.get("lvl") == "low"]
    mid_level_items = [name for name, data in ITEM_DICT.items() if data.get("lvl") == "mid"]
    high_level_items = [name for name, data in ITEM_DICT.items() if data.get("lvl") == "high"]
    @classmethod
    def generate_randomly(cls,type:str ="potion",level:str = "low",count:int=1 ):

        """
        Generate a list of random items based on the specified level.
        """
        if level == "mid":
            item_names = cls.mid_level_items
        elif level == "high":
            item_names = cls.high_level_items
        else:
            item_names = cls.low_level_items

        if not item_names:
            logger.warning(f"No items found for level '{level}'.")
            return []

        from random import sample
        selected_names = sample(item_names, min(count, len(item_names)))
        return [item for name in selected_names if (item := cls.generate(name)) is not None]
    @classmethod
    def create_item(cls, item: dict) -> Optional[Item]:
        """
        Create an Item from a dictionary (e.g. loaded from a save game).

        Any non-weapon item type is accepted (``consumable``, ``potion``,
        ``currency``, ...); previously only ``type == "item"`` matched, so
        consumables loaded from a save silently became ``None``.
        """
        if not item or item.get("type") == "weapon":
            return None
        item_instance = Item(**item)
        if item_instance.name:
            return item_instance
        logger.warning(f"Item '{item}' not found in item data.")
        return None
    @classmethod
    def generate(cls, name: str,amount:int=1) -> Optional[Item]:
        args = cls.ITEM_DICT.get(name)
        if args:
  
            item_instance= Item(**args)
            item_instance.amount = amount
            logger.info(f"Item {item_instance.name} generated")
            return item_instance
        else:
            logger.warning(f"item  '{name}' not found in item data.")
            return None

