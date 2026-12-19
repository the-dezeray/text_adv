from terma.ui.options import CustomRenderable, ui_text_panel, Option
from terma.util.logger import logger, event_logger
from terma.util.file_handler import load_yaml_file
import random

import random


def creek(core, depth=0) -> None:
    """Creek event: Player might get hit by a boulder, taking HP damage."""
    if random.choice([True, False]):
        core.console.print(ui_text_panel(text="A boulder has fallen on you!"))
        core.player.modify_attribute("hp", -10, "boulder")

        if core.player.hp <= 0:
            core.console.print(ui_text_panel(text="You have been crushed."))
            core.console.print(Option(text="proceed", func=lambda: core.goto_next()))
            return

        if random.choice([True, False]) and depth < 3:
            # Continue deeper into danger
            creek(core, depth + 1)
            return
        else:
            # Survived all attacks, but still needs resolution
            core.console.print(ui_text_panel(text="You barely made it through the creaky terrain."))
            core.console.print(Option(text="proceed", func=lambda: core.goto_next()))
            return
    else:
        core.console.print(ui_text_panel(text="You make it safely across the creaky terrain."))
        core.console.print(Option(text="proceed", func=lambda: core.goto_next()))


def swamp(core):
    """Swamp event: Player loses experience."""
    loss = random.randint(5, 15)
    core.player.exp = max(0, core.player.exp - loss)
    core.console.print(ui_text_panel(text=f"The swamp drains your energy... you lose {loss} EXP!"))
    core.goto_next()


def webs(core):
    """Webs event: Player loses some cash."""
    loss = random.randint(1, 20)
    if hasattr(core.player, "cash") and core.player.cash > 0:
        loss = min(loss, core.player.cash)
        core.player.modify_attribute("cash", -loss, "webs")
        core.console.print(ui_text_panel(text=f"Sticky webs slow you down! You drop {loss} cash."))
    else:
        core.console.print(ui_text_panel(text="The webs tangle you, but you have no cash to lose."))
    core.goto_next()


def bolders(core):
    """Boulders event: Player loses a random attribute."""
    possible_attrs = ["hp", "dmg", "mp"]
    attr = random.choice(possible_attrs)
    if hasattr(core.player, attr):
        val = getattr(core.player, attr)
        reduction = random.randint(1, 3)
        new_val = max(0, val - reduction)
        setattr(core.player, attr, new_val)
        core.console.print(ui_text_panel(text=f"A falling rock hits your {attr}! You lose {reduction} {attr}."))
    else:
        core.console.print(ui_text_panel(text="A boulder crashes nearby, but you're unharmed... for now."))
    core.goto_next()


def loose_rock(core):
    """Loose rock event: peer under a loose rock before moving on."""
    core.console.print(ui_text_panel(text="You lift the loose rock and peer into the dark gap beneath it."))
    core.goto_next()


@event_logger
def explore(core=None, area=None, text: str = ""):
    """Handles exploration logic for different areas."""
    if core is None:
        raise ValueError("Core is None")
    if text:
        core.console.print(ui_text_panel(text=text))
    areas = {
        "creek": lambda: creek(core),
        "swamp": lambda: swamp(core),
        "webs": lambda: webs(core),
        "bolders": lambda: bolders(core),
        "boulders": lambda: bolders(core),
        "loose_rock": lambda: loose_rock(core),
    }

    if area in areas:
        areas[area]()
    else:
        logger.error(f"story: '{area}' not defined.")
        core.console.print(ui_text_panel(text=f"'{area}' is an unknown area."))
        core.goto_next()