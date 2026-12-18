"""Tests for shop/economy and inventory functionality."""
import pytest
from unittest.mock import MagicMock, patch

from terma.core.events.shop import (
    generate_item_price,
    buy_item,
    buy_weapon,
    ITEM_SHOP,
    shop
)
from terma.core.events.sell_item import (
    _norm,
    find_sellable,
    sell_value,
    sell_item
)
from terma.ui.menus.inventory import (
    inventory_lines,
    use_inventory_item,
    equip_inventory_item,
    show_inventory
)
from terma.objects.item import ItemFactory
from terma.objects.weapon import WeaponFactory
from terma.objects.player import Player


class StubConsole:
    """Stub console for testing that captures printed items."""
    def __init__(self):
        self.printed = []
        self.border_style = None
        self.layout = None
        self.current_layout = MagicMock()

    def clear_display(self):
        self.printed.clear()

    def print(self, *args, **kwargs):
        self.printed.append((args, kwargs))

    def refresh(self):
        pass

    @property
    def table(self):
        class DummyTable:
            border_style = None
        return DummyTable()


class StubCore:
    """Stub core for testing with real Player."""
    def __init__(self, player=None):
        self.player = player or Player()
        self.console = StubConsole()
        self.next_node = "next"
        self.proceeded = False
        self.current_pane = []

    def goto_next(self):
        self.proceeded = True


class StubLayout:
    def update(self):
        return MagicMock()


# ============================================================================
# generate_item_price tests
# ============================================================================

def test_generate_item_price_basic():
    """Test basic item pricing."""
    # Juice (heal_amount=5 from items.yaml)
    juice = ItemFactory.generate("juice")
    price = generate_item_price(juice)
    assert price == 5 + 0*5 + 5  # base = 10

    # heal_potion (heal_amount=10 from items.yaml)
    potion = ItemFactory.generate("heal_potion")
    price = generate_item_price(potion)
    assert price == 5 + 0*5 + 10  # base = 15


def test_generate_item_price_with_rarity():
    """Test item pricing with rarity."""
    # Create an item with rarity
    item = ItemFactory.generate("juice")
    item.rarity = 2
    price = generate_item_price(item)
    assert price == 5 + 2*5 + 5  # base = 20


def test_generate_item_price_with_both_rarity_and_heal():
    """Test item pricing with both rarity and heal_amount."""
    potion = ItemFactory.generate("heal_potion")
    potion.rarity = 1
    price = generate_item_price(potion)
    assert price == 5 + 1*5 + 10  # base = 20


def test_generate_item_price_minimum_is_one():
    """Test that price never goes below 1."""
    # Item with negative heal_amount (shouldn't happen but test edge case)
    item = ItemFactory.generate("juice")
    item.heal_amount = -10
    price = generate_item_price(item)
    assert price >= 1


# ============================================================================
# buy_item tests
# ============================================================================

def test_buy_item_success_deducts_cash_and_adds_item():
    """Test successful purchase: cash deducted, item added to inventory."""
    player = Player()
    player.cash = 100
    initial_cash = player.cash
    item = ItemFactory.generate("juice")
    price = 10

    core = StubCore(player)
    result = buy_item(core, item, price)

    assert result is True
    assert player.cash == initial_cash - price
    assert item in player.inventory.items
    # Check printed message
    printed = core.console.printed
    assert len(printed) >= 1


def test_buy_item_insufficient_cash():
    """Test purchase fails when player doesn't have enough cash."""
    player = Player()
    player.cash = 5  # Very poor
    item = ItemFactory.generate("juice")
    price = 100

    core = StubCore(player)
    result = buy_item(core, item, price)

    assert result is False
    assert player.cash == 5
    assert item not in player.inventory.items
    # Check printed failure message
    printed = core.console.printed
    assert len(printed) >= 1


def test_buy_item_idempotent():
    """Test that buy_item doesn't mutate the price argument."""
    player = Player()
    item = ItemFactory.generate("juice")
    price = 50
    original_price = price

    core = StubCore(player)
    buy_item(core, item, price)

    assert price == original_price


# ============================================================================
# buy_weapon tests
# ============================================================================

def test_buy_weapon_success():
    """Test buying a weapon."""
    player = Player()
    player.cash = 100
    initial_cash = player.cash
    weapon = WeaponFactory.generate("sword")
    price = 50

    core = StubCore(player)
    result = buy_weapon(core, weapon, price)

    assert result is True
    assert player.cash == initial_cash - price
    assert weapon in player.inventory.items


# ============================================================================
# ITEM_SHOP tests
# ============================================================================

def test_ITEM_SHOP_returns_option_with_buy_func():
    """Test that ITEM_SHOP creates an Option with a buy function."""
    player = Player()
    core = StubCore(player)
    item = ItemFactory.generate("heal_potion")
    price = 25

    option = ITEM_SHOP(core, (item, price))

    assert option.text is not None
    assert option.func is not None
    # The option should be selectable
    assert option.selectable is True


# ============================================================================
# shop tests
# ============================================================================

def test_shop_custom_text_displayed(monkeypatch):
    """Test that custom text is displayed instead of default intro."""
    player = Player()
    core = StubCore(player)

    # Mock WeaponFactory.generate_randomly to return empty list
    monkeypatch.setattr(WeaponFactory, "generate_randomly", lambda *args, **kwargs: [])

    shop(core, text="Custom shop intro!")

    # Check that custom text was printed (Rich Text renders via str())
    printed = core.console.printed
    found_custom = any(
        "Custom shop intro!" in str(arg)
        for args, _ in printed
        for arg in args
    )
    assert found_custom


def test_shop_with_explicit_items_list(monkeypatch):
    """Test shop with explicit items list."""
    player = Player()
    core = StubCore(player)
    player.cash = 500  # Give plenty of cash

    # Create explicit items
    items = [
        {"name": "juice", "type": "consumable", "heal_amount": 10},
        {"name": "heal_potion", "type": "potion", "heal_amount": 20}
    ]
    prices = [5, 25]

    # Mock WeaponFactory.generate_randomly
    monkeypatch.setattr(WeaponFactory, "generate_randomly", lambda *args, **kwargs: [])

    shop(core, items=items, prices=prices)

    # Items should be in inventory after shop interaction (simulated buy)
    printed = core.console.printed


def test_shop_auto_generates_items_when_none_provided(monkeypatch):
    """Test that shop auto-generates items when items=None."""
    player = Player()
    core = StubCore(player)

    # Track what was generated
    generated_items = []
    original_generate_randomly = ItemFactory.generate_randomly

    def mock_generate(*args, **kwargs):
        result = original_generate_randomly(*args, **kwargs)
        generated_items.extend(result)
        return result

    monkeypatch.setattr(ItemFactory, "generate_randomly", mock_generate)
    monkeypatch.setattr(WeaponFactory, "generate_randomly", lambda *args, **kwargs: [])

    shop(core, level="low", count=2)

    # Items should have been generated
    assert len(generated_items) > 0


# ============================================================================
# sell_item helper tests
# ============================================================================

def test_norm_normalizes_strings():
    """Test _norm function normalizes strings."""
    assert _norm("Heal Potion") == "heal_potion"
    assert _norm("  Sword  ") == "sword"
    assert _norm("Cell Door") == "cell_door"


def test_find_sellable_finds_item_by_name():
    """Test find_sellable locates items by name."""
    player = Player()
    player.inventory.add(ItemFactory.generate("heal_potion"))

    found = find_sellable(player, "heal_potion")
    assert found is not None
    assert found.name == "heal potion"


def test_find_sellable_finds_item_by_normalized_name():
    """Test find_sellable handles normalized names."""
    player = Player()
    player.inventory.add(ItemFactory.generate("heal_potion"))

    # Try with spaces instead of underscores
    found = find_sellable(player, "heal potion")
    assert found is not None


def test_sell_value_returns_price_for_weapons():
    """Test sell_value uses generate_price for weapons."""
    weapon = WeaponFactory.generate("sword")
    value = sell_value(weapon)
    # Should use generate_price logic
    assert value > 0


def test_sell_value_returns_price_for_items():
    """Test sell_value uses generate_item_price for non-weapons."""
    item = ItemFactory.generate("heal_potion")
    value = sell_value(item)
    # Should use generate_item_price logic
    assert value > 0


# ============================================================================
# sell_item event tests
# ============================================================================

def test_sell_item_decrements_amount_when_gt_one():
    """Test selling a consumable with amount > 1 decrements amount."""
    player = Player()
    player.inventory.items.clear()
    potion = ItemFactory.generate("heal_potion", amount=5)
    player.inventory.add(potion)
    initial_amount = potion.amount
    initial_cash = player.cash

    core = StubCore(player)
    sell_item(core, item="heal_potion", price=10)

    # Amount should be decremented
    assert player.inventory.items[0].amount == initial_amount - 1
    # Cash should increase
    assert player.cash == initial_cash + 10


def test_sell_item_removes_last_item():
    """Test selling the last of an item removes it from inventory."""
    player = Player()
    player.inventory.add(ItemFactory.generate("juice", amount=1))
    initial_count = len(player.inventory.items)

    core = StubCore(player)
    sell_item(core, item="juice", price=5)

    # Item should be removed
    assert len(player.inventory.items) == initial_count - 1


def test_sell_item_sells_weapon_not_equipped():
    """Test selling an unequipped weapon."""
    player = Player()
    player.inventory.items.clear()
    weapon = WeaponFactory.generate("sword")
    player.inventory.add(weapon)

    core = StubCore(player)
    initial_cash = player.cash

    sell_item(core, item="sword", price=None)

    # Weapon should be removed (all weapons are removed entirely)
    assert weapon not in player.inventory.items
    # Cash should increase
    assert player.cash > initial_cash


def test_sell_item_refuses_equipped_weapon():
    """Test selling an equipped weapon is refused."""
    player = Player()
    shield = WeaponFactory.generate("shield")
    player.inventory.add(shield)
    player.equipped = "shield"

    initial_cash = player.cash
    initial_inventory_count = len(player.inventory.items)

    core = StubCore(player)
    calls = []
    sell_item(core, item="shield", on_fail=lambda: calls.append("failed"))

    # Inventory and cash should be unchanged
    assert len(player.inventory.items) == initial_inventory_count
    assert player.cash == initial_cash
    # on_fail should have been called
    assert "failed" in calls


def test_sell_item_missing_item_calls_on_fail():
    """Test selling a non-existent item calls on_fail."""
    player = Player()
    core = StubCore(player)
    calls = []
    sell_item(core, item="nonexistent", on_fail=lambda: calls.append("missing"))

    assert "missing" in calls


def test_sell_item_explicit_price_overrides():
    """Test explicit price parameter overrides calculated value."""
    player = Player()
    player.inventory.add(ItemFactory.generate("juice", amount=1))
    initial_cash = player.cash

    core = StubCore(player)
    sell_item(core, item="juice", price=999)

    # Cash increase should match explicit price
    assert player.cash == initial_cash + 999


def test_sell_item_proceed_option_advances():
    """Test that the Proceed option's func calls goto_next."""
    player = Player()
    player.inventory.add(ItemFactory.generate("juice", amount=1))
    core = StubCore(player)

    sell_item(core, item="juice")

    # Find the Proceed option in printed items
    proceed_option = None
    for args, _ in core.console.printed:
        for arg in args:
            if hasattr(arg, 'func') and hasattr(arg, 'text'):
                if 'Proceed' in str(getattr(arg, 'text', '')):
                    proceed_option = arg
                    break

    assert proceed_option is not None
    assert hasattr(proceed_option, 'func')
    # Call the func and verify it advances
    old_proceeded = core.proceeded
    proceed_option.func()
    assert core.proceeded is True


# ============================================================================
# inventory_lines tests
# ============================================================================

def test_inventory_lines_empty_inventory():
    """Test inventory_lines with no items."""
    player = Player()
    player.inventory.items.clear()
    player.equipped = None

    lines = inventory_lines(player)

    assert "Empty" in lines


def test_inventory_lines_with_equipped_shield():
    """Test inventory_lines shows equipped shield."""
    player = Player()
    player.inventory.items.clear()
    player.inventory.add(WeaponFactory.generate("shield"))
    player.equipped = "shield"

    lines = inventory_lines(player)

    # Should show equipped line
    equipped_lines = [l for l in lines if "Equipped:" in l]
    assert len(equipped_lines) > 0
    assert "shield" in equipped_lines[0].lower()


def test_inventory_lines_lists_items():
    """Test inventory_lines lists all items."""
    player = Player()
    player.inventory.items.clear()
    player.inventory.add(ItemFactory.generate("heal_potion"))
    player.inventory.add(ItemFactory.generate("juice"))

    lines = inventory_lines(player)

    # Should contain at least 2 item lines
    item_lines = [l for l in lines if l.startswith("- ")]
    assert len(item_lines) >= 2


# ============================================================================
# use_inventory_item tests
# ============================================================================

def test_use_inventory_item_consumes_and_heals():
    """Test using a consumable item heals the player."""
    player = Player()
    player.hp = 50  # Not at full health
    player.max_hp = 100
    player.inventory.items.clear()
    player.inventory.add(ItemFactory.generate("heal_potion"))

    core = StubCore(player)
    result = use_inventory_item(core, player.inventory.items[0])

    assert result is True
    assert player.hp > 50  # Healed
    # Item should be consumed (amount decremented or removed)
    assert len(player.inventory.items) == 0


def test_use_inventory_item_no_full_health():
    """Test using a consumable at full HP returns False."""
    player = Player()
    player.hp = player.max_hp
    player.inventory.items.clear()
    player.inventory.add(ItemFactory.generate("heal_potion"))

    core = StubCore(player)
    result = use_inventory_item(core, player.inventory.items[0])

    assert result is False
    # Item should NOT be consumed
    assert len(player.inventory.items) == 1


def test_use_inventory_item_non_consumable():
    """Test using a non-consumable returns False."""
    player = Player()
    player.inventory.add(WeaponFactory.generate("sword"))

    core = StubCore(player)
    result = use_inventory_item(core, player.inventory.items[0])

    assert result is False


# ============================================================================
# equip_inventory_item tests
# ============================================================================

def test_equip_inventory_item_equips_shield():
    """Test equipping a shield works."""
    player = Player()
    shield = WeaponFactory.generate("shield")
    player.inventory.add(shield)

    core = StubCore(player)
    result = equip_inventory_item(core, shield)

    assert result is True
    assert player.equipped == "shield"


def test_equip_inventory_item_rejects_sword():
    """Test that a sword cannot be equipped (no positive defence)."""
    player = Player()
    sword = WeaponFactory.generate("sword")
    player.inventory.add(sword)

    core = StubCore(player)
    result = equip_inventory_item(core, sword)

    assert result is False
    assert player.equipped is None


def test_equip_inventory_item_non_weapon():
    """Test that non-weapons cannot be equipped."""
    player = Player()
    player.inventory.items.clear()
    player.inventory.add(ItemFactory.generate("heal_potion"))

    core = StubCore(player)
    result = equip_inventory_item(core, player.inventory.items[0])

    assert result is False
