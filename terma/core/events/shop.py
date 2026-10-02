from terma.ui.options import Option, GRID, WEAPON_SHOP
from terma.objects.weapon import WeaponFactory
from rich.rule import Rule
from rich.text import Text
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from terma.core.core import Core


def generate_price(weapon) -> int:
    rarity = weapon.rarity or 1
    return (weapon.damage + weapon.defence) * (rarity + 1)


def shop(core: "Core", level="low", count=2, items=[], prices=[], text=''):
    core.console.clear_display()
    core.console.print(Rule(title="shop", style="cyan1"))

    core.console.table.border_style = "green"
    core.console.print(Text("a strange man approaches you and says 'welcome to my cavern'", style="bold green"))
    core.console.print(Text(f"Your gold: [yellow]{core.player.cash}[/yellow]", style="bold yellow"))

    shop_weapons = WeaponFactory.generate_randomly(level, count)
    shop_items = [(w, generate_price(w)) for w in shop_weapons]

    core.console.print(GRID(renderItem=WEAPON_SHOP, core=core, ary=shop_items))

    def leave_shop():
        core.console.clear_display()
        core.goto_next()
        core.console.table.border_style = None

    core.console.print(Option(text="leave shop", func=leave_shop))
