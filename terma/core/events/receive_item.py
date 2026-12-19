from terma.ui.options import ui_text_panel, Option
import random
from terma.objects.item import ItemFactory
from terma.objects.weapon import WeaponFactory
from terma.util.logger import logger
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from terma.core.core import Core


def _norm(name) -> str:
    return str(name or "").strip().lower().replace(" ", "_")


def _find_item(name: str):
    """Resolve an item/weapon name forgivingly (case, spaces, underscores)."""
    if not name:
        return None, None

    # Exact key lookups first
    if name in ItemFactory.ITEM_DICT:
        return ItemFactory.generate(name), "item"
    if name in WeaponFactory.WEAPON_DICT:
        return WeaponFactory.generate(name), "weapon"

    wanted = _norm(name)
    for key in ItemFactory.ITEM_DICT:
        if _norm(key) == wanted:
            return ItemFactory.generate(key), "item"
    for key, data in WeaponFactory.WEAPON_DICT.items():
        if _norm(key) == wanted or _norm(data.get("name")) == wanted:
            return WeaponFactory.generate(key), "weapon"
    return None, None


def receive_item(core: "Core", item: str | list[str], text: str | None = None) -> None:
    """Grant one or more items/weapons to the player and advance the story."""
    if core is None:
        raise ValueError("Core is None")

    names = list(item) if isinstance(item, (list, tuple)) else [item]

    obtained = []
    missing = []
    for name in names:
        instance, _kind = _find_item(name)
        if instance is None:
            missing.append(str(name))
            continue
        core.player.inventory.add(instance)
        obtained.append(instance.name)

    if not obtained:
        failure_text = (
            text if text and not missing
            else "the system has failed to grant you " + ", ".join(missing or [str(item)])
        )
        logger.warning(f"receive_item(): could not grant {missing or item}")
        core.console.print(ui_text_panel(text=failure_text))
        core.goto_next()
        return

    if text:
        display = text
    else:
        one_item_texts = [
            "you have obtained",
            "you have found",
            "you have received",
            "an item has been added to your inventory",
            "you stumbled upon",
            "you picked up",
            "you acquired",
            "it's yours now",
            "you now possess",
        ]
        if len(obtained) > 1:
            multiple_items_texts = [
                "you discover items in your hands",
                "you collected several items",
                "a group of items lies before you",
                "you've acquired a handful of things",
                "you gathered the following",
                "these items now belong to you",
                "you scoop up a few things",
                "your hands are full with",
            ]
            display = random.choice(multiple_items_texts) + " : " + ", ".join(obtained)
        else:
            display = random.choice(one_item_texts) + " : " + obtained[0]

    if missing:
        display += "\n[dim](Could not find: " + ", ".join(missing) + ")[/dim]"

    core.console.print(ui_text_panel(text=display))
    core.goto_next()
