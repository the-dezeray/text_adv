from terma.objects.inventory import Inventory
from terma.objects.weapon import WeaponFactory
from terma.util.logger import logger


class Player:
    def __init__(self,dict = {}):
        self.hp = dict.get("hp", 100)
        self.max_hp = dict.get("max_hp", 43)
        self.exp = dict.get("exp", 70)
        self.level = dict.get("level", 0)
        self.max_exp = dict.get("max_exp", 100)
        self.attack = dict.get("attack", 10)
        self.defense = dict.get("defense", 10)
        self.speed = dict.get("speed", 10)
        self.name = dict.get("name", "default-name")
        self.cash = dict.get("cash", 0)
        self.charm = dict.get("charm", 0)
        self.dmg = dict.get("dmg", 0)
        self.luck = dict.get("luck", 10)
        self.crit = dict.get("crit", 0)
        self.max_mp = dict.get("max_mp", 100)
        self.mp = dict.get("mp", 50)
        self.faith = dict.get("faith", 0)
        self.turn = dict.get("turn", False)
        self.agility = dict.get("agility", 0)
        self.armor = dict.get("armor", 0)
        self.equipped = dict.get("equipped", None)  # name of equipped defensive weapon
        self.description = dict.get("description", "")
        self.skills = dict.get("skills", {})
        self.resistance = dict.get("resistance", {})
        # Sync resistances attribute for combat compatibility
        self.resistances = dict.get("resistances", self.resistance)
        self.defending = dict.get("defending", False)
        self.active_effects = list(dict.get("active_effects", []))
        self.quests = {
            k: (v.copy() if hasattr(v, "copy") else v)
            for k, v in (dict.get("quests") or {}).items()
        }

        self.inventory = Inventory(dict.get("inventory", []))

        self.add_basic_weapons()
        #self.add_basic_skills()
        #self.add_basic_resistance()
        logger.info("Player created")
  
    def to_dict(self)->dict:
        dict = self.__dict__.copy()
        dict["inventory"] = [item.to_dict() for item in self.inventory.items]
        return dict
    
    def is_dead(self) -> bool:
        """Return True if player HP is 0 or below."""
        return self.hp <= 0
    
    def add_effect(self, name: str, turns: int, per_turn: int = 0) -> None:
        """Add or refresh a status effect."""
        for eff in self.active_effects:
            if eff["name"] == name:
                eff["turns_left"] = max(eff["turns_left"], turns)
                # Keep the stronger per-turn magnitude (more negative damage or
                # higher healing wins over a weaker reapplication).
                if abs(per_turn) > abs(eff["per_turn"]):
                    eff["per_turn"] = per_turn
                return
        self.active_effects.append({"name": name, "turns_left": turns, "per_turn": per_turn})
    
    def tick_effects(self) -> int:
        """Apply per-turn effects; returns total HP change this tick."""
        total_delta = 0
        surviving = []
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
    def trap_interaction(self, trap: dict):
        """Interact with a trap dict by applying damage via contact_with_trap."""
        if isinstance(trap, dict):
            self.contact_with_trap(trap.get("type", "fire"), trap.get("lvl", 1))
        else:
            logger.warning(f"trap_interaction received invalid trap: {trap}")
    def modify_attribute(self, property: str, amount: int, text: str = "") -> None:
        MODIFIABLE = {
            "hp", "max_hp", "exp", "level", "max_exp",
            "luck", "crit", "mp", "max_mp", "faith",
            "agility", "armor", "attack", "defense",
            "speed", "cash", "charm", "dmg",
        }
        if property in MODIFIABLE and hasattr(self, property):
            old = getattr(self, property)
            new = old + amount
            setattr(self, property, new)
            logger.info(f"Player {property} modified by {amount}: {old} -> {new}")
        else:
            logger.error(f"Player attribute '{property}' not modifiable")
            
    def equipped_weapon(self):
        """Return the equipped defensive weapon, or None if it is not carried."""
        if not self.equipped:
            return None
        wanted = str(self.equipped).strip().lower().replace(" ", "_")
        for item in self.inventory.items:
            if getattr(item, "type", None) != "weapon":
                continue
            if str(getattr(item, "name", "")).strip().lower().replace(" ", "_") == wanted:
                return item
        return None

    def total_defense(self) -> int:
        """Effective defense: base defense + armor stat + equipped weapon defence."""
        total = (self.defense or 0) + (self.armor or 0)
        weapon = self.equipped_weapon()
        if weapon is not None:
            total += getattr(weapon, "defence", 0) or 0
        return total

    def add_basic_resistance(self):
        pass

    def add_basic_skills(self):
        pass
    def contact_with_trap(self, type: str, lvl: int) -> None:
        """Apply damage from a trap.

        Damage scales with trap level.  Certain trap types carry secondary
        effects (poison, burn) in addition to the base HP hit.
        """
        # Base damage = 10 * level, capped at 80
        base_damage = min(10 * max(lvl, 1), 80)

        # Type-specific secondary penalty  (negative = loss, positive = none here)
        secondary: dict = {
            "fire":     ("hp",      -int(base_damage * 0.5)),  # extra burn damage
            "flames":   ("hp",      -int(base_damage * 0.5)),  # story alias for fire
            "poison":   ("mp",      -15),                       # drain MP
            "spike":    ("hp",      -int(base_damage * 0.25)), # bleed follow-up
            "electric": ("agility", -2),                        # slows
            "ice":      ("agility", -1),                        # slows slightly
        }

        self.modify_attribute("hp", -base_damage, f"{type} trap lvl {lvl}")
        logger.info(f"Trap '{type}' lvl {lvl}: -{base_damage} HP")

        trap_key = (type or "").lower()
        if trap_key in secondary:
            attr, delta = secondary[trap_key]
            self.modify_attribute(attr, delta, f"{type} trap secondary")
            logger.info(f"Trap '{type}' secondary: {attr} {delta:+}")
    def add_basic_weapons(self):
        self.inventory.add(WeaponFactory.generate(name="shield"))
        self.inventory.add(WeaponFactory.generate(name="sword"))
    
  
    # Items whose presence in the inventory allow an automatic revive on death
    REVIVE_ITEMS = {"phoenix_feather", "revive_potion", "elixir_of_life"}

    def is_revivable(self) -> bool:
        """Return True if the player has a revive item in their inventory."""
        for item in self.inventory.items:
            if getattr(item, "name", "").lower().replace(" ", "_") in self.REVIVE_ITEMS:
                return True
        return False

    def revive(self) -> None:
        """Consume a revive item and restore the player to 50 % max HP."""
        for item in list(self.inventory.items):
            if getattr(item, "name", "").lower().replace(" ", "_") in self.REVIVE_ITEMS:
                self.inventory.items.remove(item)
                self.hp = max(1, self.max_hp // 2)
                logger.info(f"Player revived using {item.name}, restored to {self.hp} HP")
                return
        # Safety fallback — should only be called after is_revivable() returned True
        logger.error("revive() called but no revive item found")
    def get_attribute(self, key: str):
        if hasattr(self, key):
            return getattr(self, key)
        else:
            logger.error(f"Player attribute {key} not found")
            return None

    def start_quest(self, name: str, goal: int | None = None, status: str = "active") -> dict:
        """Start or update a quest. Returns the quest dict."""
        if name in self.quests:
            quest = self.quests[name]
            if status:
                quest["status"] = status
            if goal is not None:
                quest["goal"] = max(1, int(goal))
            return quest
        normalized_goal = max(1, int(goal)) if goal is not None else 1
        self.quests[name] = {"status": status, "progress": 0, "goal": normalized_goal}
        return self.quests[name]

    def get_quest(self, name: str) -> dict | None:
        """Return the quest dict if it exists, None otherwise."""
        return self.quests.get(name)

    def update_quest(self, name: str, status: str | None = None, progress: int | None = None) -> dict | None:
        """Update quest status and/or progress. Returns the quest dict or None if not found."""
        if name not in self.quests:
            return None
        quest = self.quests[name]
        if status is not None:
            quest["status"] = status
        if progress is not None:
            progress = max(0, int(progress))
            quest["progress"] = progress
            goal = quest["goal"]
            if progress >= goal:
                quest["status"] = "completed"
        return quest

    def advance_quest(self, name: str, amount: int = 1) -> dict | None:
        """Advance quest progress. Returns the quest dict or None if not found."""
        if name not in self.quests:
            return None
        quest = self.quests[name]
        quest["progress"] = quest.get("progress", 0) + amount
        goal = quest["goal"]
        if quest["progress"] >= goal:
            quest["status"] = "completed"
        return quest

    def is_quest_complete(self, name: str) -> bool:
        """Return True if quest exists and is completed."""
        if name not in self.quests:
            return False
        return self.quests[name]["status"] == "completed"
    
    def apply_tank_mode(self) -> None:
        """Apply tank mode bonuses: +50 max_hp, full heal, +5 defense, +5 armor."""
        self.max_hp += 50
        self.hp = self.max_hp
        self.defense += 5
        self.armor += 5
        logger.info(f"Tank mode applied: max_hp={self.max_hp}, hp={self.hp}, defense={self.defense}, armor={self.armor}")