"""Advanced combat event — initiative, status effects, archetype AI, defend/flee, XP/level."""

from __future__ import annotations

import random
from typing import Literal

from terma.util.logger import logger, event_logger
from terma.ui.options import ui_text_panel, Option
from terma.objects.entities import entity as EntityClass
from terma.objects.player import Player
from terma.objects.weapon import WeaponFactory, EffectType
from terma.ui.options import GRID, CHOICE, WeaponOption
from rich.rule import Rule
from rich.text import Text
from rich.panel import Panel
from rich.console import ConsoleRenderable
from terma.core.function_runner import execute_string

REWARDS = Literal["auto", None, "Item"]

# ---------------------------------------------------------------------------
# Status-effect display styles (icon, rich-style)
# ---------------------------------------------------------------------------
STATUS_STYLES: dict = {
    "bleed":     ("\U000F1B87", "red"),
    "burn":      ("\U000F0238", "red1"),
    "poison":    ("\U000F10DB", "green"),
    "shock":     ("\U000F07A6", "yellow"),
    "stun":      ("\U000F07A6", "blue"),
    "slow":      ("\U000F005C", "red1"),
    "vamperism": ("\U000F02D8", "dark_red"),
    "holy":      ("\U000F0335", "gold1"),
    "cursed":    ("\U000F04B4", "dim"),
    "frost":     ("\U000F072A", "cyan"),
    "extra_turn":("\U000F051F", "grey"),
    "haste":     ("\U000F08FE", "cyan"),
    "regen":     ("\U000F02D8", "bold green"),
}

# Per-effect bonus damage added on top of base weapon damage
EFFECT_DAMAGE: dict = {
    "bleed":     5,
    "burn":      8,
    "poison":    6,
    "shock":     10,
    "stun":      0,
    "slow":      0,
    "vamperism": 0,   # heals attacker instead
    "holy":      12,
    "cursed":    15,
}

# How much vamperism heals the attacker (fraction of base damage)
VAMPERISM_LEECH = 0.15

# Defense mitigation: 4 % per defense point, capped at 75 %
DEFENSE_MITIGATION_PER_POINT = 0.04
MAX_MITIGATION = 0.75


def effective_defense(defender) -> int:
    """Total defense points: base defense + armor + equipped gear defence."""
    total_defense = getattr(defender, "total_defense", None)
    if callable(total_defense):
        return total_defense()
    total = (getattr(defender, "defense", 0) or 0) + (getattr(defender, "armor", 0) or 0)
    equipped = getattr(defender, "equipped", None)
    if equipped is not None:
        total += getattr(equipped, "defence", 0) or 0
    return total

# ---------------------------------------------------------------------------
# Initiative: speed + rng; haste/slow modify it
# ---------------------------------------------------------------------------
def compute_initiative(entity: EntityClass) -> int:
    """Return a higher-is-better initiative score."""
    return entity.speed + entity.agility + random.randint(1, 5)

# ---------------------------------------------------------------------------
# Damage formula (single source of truth for player + enemy hits)
# ---------------------------------------------------------------------------
def compute_damage(
    base: int,
    attacker: EntityClass,
    defender: EntityClass,
    weapon: object | None = None,
    is_crit: bool = False,
) -> int:
    """Return total damage after mitigation, resistances, and crit."""
    dmg = base
    if is_crit:
        dmg = int(dmg * 1.5)

    # Weapon effect bonus (instant, not DoT)
    bonus = 0
    if weapon and weapon.effects:
        for eff in weapon.effects:
            bonus += EFFECT_DAMAGE.get(eff.value, 0)

    # Defense mitigation (flat % reduction, includes armor + equipped shield)
    mitigation = effective_defense(defender) * DEFENSE_MITIGATION_PER_POINT
    mitigation = max(0.0, min(mitigation, MAX_MITIGATION))
    dmg = int(dmg * (1 - mitigation))

    # Resistances: only apply if the weapon has a matching effect
    attack_effects = set()
    if weapon and weapon.effects:
        attack_effects = {eff.value for eff in weapon.effects}
    
    for eff_name, res_pct in getattr(defender, "resistances", {}).items():
        if eff_name in EFFECT_DAMAGE and eff_name in attack_effects:
            dmg = int(dmg * (1 - res_pct))

    # Minimum 1 damage
    return max(1, dmg + bonus)


# ---------------------------------------------------------------------------
# Enemy AI by archetype (returns action: "attack" | "defend" | "ability" | "flee")
# ---------------------------------------------------------------------------
def enemy_choose_action(entity: EntityClass, state: dict) -> str:
    """Select an archetype-driven action for the enemy this round."""
    arche = entity.archetype
    hp_pct = entity.hp / entity.max_hp if entity.max_hp else 1.0
    initiative_order = state.get("initiative_order", [])

    if arche == "brute":
        # Every 3rd round uses a heavy attack; otherwise basic hit.
        if state.get("round_num", 1) % 3 == 0:
            return "attack"
        # 30% chance to "flee" if heavily wounded (below 30% HP).
        if hp_pct < 0.3 and random.random() < 0.3:
            return "flee"
        return "attack"

    if arche == "skirmisher":
        # Hit-and-run: 40% flee chance if HP < 40%.
        if hp_pct < 0.4 and random.random() < 0.4:
            return "flee"
        # Prefer attack when player's agility is not hugely higher.
        player_agility = state.get("player_agility", 0)
        if entity.agility > player_agility * 1.2:
            return "attack"
        return "defend"  # keep distance

    if arche == "caster":
        # Casts a DoT debuff every 2 rounds; otherwise basic attack.
        if state.get("round_num", 1) % 2 == 0:
            return "ability"  # player code will apply a status effect
        # 20% flee if below 25% HP.
        if hp_pct < 0.25 and random.random() < 0.2:
            return "flee"
        return "attack"

    # Default fallback
    return "attack"


# ---------------------------------------------------------------------------
# Core combat state (kept on core; survives clear_display())
# ---------------------------------------------------------------------------
class CombatState:
    """Holds fight-round data so UI can render history, not just the tick."""

    def __init__(self) -> None:
        self.round_num: int = 0
        self.initiative_order: list[EntityClass] = []  # [player, ...enemies]
        self.turn_index: int = 0  # who acts next in the order
        self.log: list[str] = []  # round-description strings for the combat log
        self.fled: bool = False

    def add_log(self, msg: str) -> None:
        self.log.append(msg)
        # keep log bounded
        if len(self.log) > 30:
            self.log = self.log[-30:]

    def clear_log(self) -> None:
        self.log.clear()


# ---------------------------------------------------------------------------
# Status-effect ticking (called at the start of each round)
# ---------------------------------------------------------------------------
def tick_statuses(entity: EntityClass) -> int:
    """Apply per-turn effects; return total HP delta this tick (negative = loss)."""
    return entity.tick_effects()


# ---------------------------------------------------------------------------
# Flee mechanic (called from player menu each round)
# ---------------------------------------------------------------------------
def try_flee(player_agility: int, enemy_agility: int) -> bool:
    """Agility-check based flee chance; higher agility = better chance."""
    ratio = min(player_agility, enemy_agility) / max(enemy_agility, 1)
    base_chance = 0.20  # 20% floor
    scaled = base_chance + ratio * 0.40  # up to 60% when player agility = enemy agility
    return random.random() < min(scaled, 0.60)


# ---------------------------------------------------------------------------
# Main fight entry point (callback-driven)
# ---------------------------------------------------------------------------

@event_logger
def fight(
    core,
    entity: EntityClass | None = None,
    repeat: int = 0,
    reward: REWARDS = None,
    on_victory: str | None = None,
    on_defeat: str | None = None,
    enemies: list[EntityClass] | None = None,
) -> None:
    """Initiate an advanced combat sequence.

    Features
    --------
    - Speed-based initiative (haste/slow matter)
    - Status-effect ticking (DoT, stun-skip, regen, vamperism heal)
    - Enemy archetype AI (brute / skirmisher / caster)
    - Player Defend action (halves next incoming hit)
    - Flee chance each round (agility check)
    - XP + level-up curve after victory
    - Full loot / gold drops
    - on_victory / on_defeat story hooks (backward-compatible)
    """
    # --- Bootstrapping ---
    if entity is None and enemies is None:
        logger.error("fight(): no entity or enemies provided")
        return

    # Normalise to a single enemy list
    if enemies is None:
        enemies = [entity]  # type: ignore
    elif isinstance(entity, EntityClass):
        enemies = [entity]  # type: ignore

    # Player reference
    player: Player = core.player

    # If we have multiple enemies, pick one as the "focus" for YAML/function hooks;
    # the combat engine loops over all of them.
    focus = enemies[0]

    # --- Build combat state ---
    state = CombatState()
    state.add_log("Combat started!")

    # Populate initiative order: player + all enemies, sorted fast→slow.
    all_actors = [player] + enemies
    # Shuffle ties slightly
    random.shuffle(all_actors)
    # Re-sort by computed initiative (higher = acts first)
    init_scores = {id(a): compute_initiative(a) for a in all_actors}
    state.initiative_order = sorted(all_actors, key=lambda a: init_scores[id(a)], reverse=True)
    state.add_log(f"Initiative: {[a.name for a in state.initiative_order]}")

    # --- Mark fight as active ---
    core.in_fight = True
    core.entity = focus  # keep backward compat for UI hooks

    # Store combat state on core so callbacks can access it
    core._combat_state = state
    core._combat_enemies = enemies
    core._combat_focus = focus
    core._combat_on_victory = on_victory
    core._combat_on_defeat = on_defeat
    core._combat_reward = reward

    # Start the first round
    _start_round(core)


# ---------------------------------------------------------------------------
# Round flow (callback-driven, no blocking loops)
# ---------------------------------------------------------------------------

def _start_round(core) -> None:
    """Begin a new combat round: tick effects, check deaths, show player menu."""
    if not getattr(core, "in_fight", False):
        return
    
    state: CombatState = getattr(core, "_combat_state", None)
    enemies: list = getattr(core, "_combat_enemies", [])
    focus = getattr(core, "_combat_focus", None)
    on_victory = getattr(core, "_combat_on_victory", None)
    on_defeat = getattr(core, "_combat_on_defeat", None)
    reward = getattr(core, "_combat_reward", None)
    
    if state is None:
        logger.error("_start_round: no combat state")
        return
    
    player: Player = core.player
    
    # Increment round
    state.round_num += 1
    state.add_log(f"--- Round {state.round_num} ---")
    
    # Reset player defending at start of round
    player.defending = False
    
    # ---- Tick status effects ----
    # Tick player effects
    delta = player.tick_effects()
    if delta != 0:
        player.modify_attribute("hp", delta, "status effects")
        sign = "+" if delta > 0 else ""
        state.add_log(f"Player {sign}{delta} HP from status effects.")
    
    # Tick each enemy's effects
    for e in enemies:
        if not e.is_alive():
            continue
        delta = tick_statuses(e)
        if delta != 0:
            e.hp += delta
            sign = "+" if delta > 0 else ""
            state.add_log(f"{e.name} {sign}{delta} HP from status effects.")
    
    # ---- Check for dead combatants after tick ----
    alive_enemies = [e for e in enemies if e.is_alive()]
    if not alive_enemies:
        core.in_fight = False
        _resolve_victory(core, state, alive_enemies, enemies, on_victory, reward)
        return
    
    if player.is_dead():
        core.in_fight = False
        _resolve_defeat(core, state, on_defeat)
        return
    
    # Show player action menu
    _player_action_menu(core, state, enemies, focus, on_victory, on_defeat, reward)


def _player_action_menu(core, state: CombatState, enemies: list, focus, on_victory, on_defeat, reward) -> None:
    """Display the player's action options and return (non-blocking)."""
    if not getattr(core, "in_fight", False):
        return
    
    player: Player = core.player
    if player.is_dead():
        return
    
    # Show round summary
    core.console.print(ui_text_panel(text="\n".join(state.log[-10:])))
    
    # Build action options
    def do_attack():
        _resolve_player_action(core, state, "attack", enemies, focus, on_victory, on_defeat, reward)
    
    def do_defend():
        _resolve_player_action(core, state, "defend", enemies, focus, on_victory, on_defeat, reward)
    
    def do_item():
        _resolve_player_action(core, state, "item", enemies, focus, on_victory, on_defeat, reward)
    
    def do_flee():
        _resolve_player_action(core, state, "flee", enemies, focus, on_victory, on_defeat, reward)
    
    # Print options
    core.console.print(Option(text="Attack", func=do_attack))
    core.console.print(Option(text="Defend", func=do_defend))
    core.console.print(Option(text="Item", func=do_item))
    core.console.print(Option(text="Flee", func=do_flee))


def _resolve_player_action(core, state: CombatState, action: str, enemies: list, focus, on_victory, on_defeat, reward) -> None:
    """Resolve the player's chosen action synchronously."""
    if not getattr(core, "in_fight", False):
        return
    
    player: Player = core.player
    
    if action == "attack":
        # Get first attack weapon from inventory
        attack_weapons = [w for w in player.inventory.weapons(type="attack")]
        if not attack_weapons:
            state.add_log("You have no weapons ready to attack!")
        else:
            weapon = attack_weapons[0]
            alive_enemies = [e for e in enemies if e.is_alive()]
            
            for e in alive_enemies:
                # Single crit roll for this enemy
                is_crit = random.random() * 100 <= weapon.crit
                # Base damage includes weapon damage + player.dmg stat
                base_damage = weapon.damage + (getattr(player, 'dmg', 0) or 0)
                total = compute_damage(base_damage, player, e, weapon, is_crit=is_crit)
                
                # Check defending
                if e.defending:
                    total = max(1, total // 2)
                    e.defending = False
                    state.add_log(f"{e.name} was defending — damage halved!")
                
                # Apply damage
                e.hp -= total
                crit_tag = " [CRIT]" if is_crit else ""
                state.add_log(f"You deal [bright_red]{total}[/bright_red] damage to {e.name}{crit_tag}.")
            
            # Vampirism heal (once, based on weapon base damage)
            if weapon and any(getattr(eff, "value", None) == "vamperism" for eff in weapon.effects):
                heal = int(weapon.damage * VAMPERISM_LEECH)
                player.modify_attribute("hp", heal, "vamperism leech")
                state.add_log(f"You heal [green]{heal}[/green] HP from vamperism.")
    
    elif action == "defend":
        player.defending = True
        state.add_log("[green]You brace for defense — next incoming hit is halved.[/green]")
    
    elif action == "item":
        from terma.core.events.use_item import consume_item
        used_item, healed = consume_item(player)
        if used_item is None:
            state.add_log("You have no usable items!")
        elif healed == 0:
            state.add_log(f"Already at full HP — {used_item.name} not used!")
        else:
            state.add_log(f"You use {used_item.name} and recover [green]{healed}[/green] HP.")
    
    elif action == "flee":
        if try_flee(player.agility, focus.agility):
            state.add_log("[green]You successfully flee![/green]")
            core.in_fight = False
            core.goto_next()
            return
        else:
            state.add_log("[red]Failed to flee — enemy free hit![/red]")
            # Free hit from each living enemy
            for e in enemies:
                if not e.is_alive():
                    continue
                total = compute_damage(e.attack, e, player)
                player.modify_attribute("hp", -total, f"free hit from {e.name}")
                state.add_log(f"{e.name} free hits you for [red]{total}[/red] damage!")
    
    # Check for victory/defeat
    alive_enemies = [e for e in enemies if e.is_alive()]
    if not alive_enemies:
        core.in_fight = False
        _resolve_victory(core, state, alive_enemies, enemies, on_victory, reward)
        return
    
    if player.is_dead():
        core.in_fight = False
        _resolve_defeat(core, state, on_defeat)
        return
    
    # Proceed to enemy phase
    _enemy_phase(core, state, enemies, focus, on_victory, on_defeat, reward)


def _enemy_phase(core, state: CombatState, enemies: list, focus, on_victory, on_defeat, reward) -> None:
    """Process all living enemy turns, then loop back to next round."""
    if not getattr(core, "in_fight", False):
        return
    
    player: Player = core.player
    
    for e in enemies:
        if not e.is_alive():
            continue
        
        action = enemy_choose_action(e, {
            "round_num": state.round_num,
            "initiative_order": state.initiative_order,
            "player_agility": player.agility,
        })
        state.add_log(f"{e.name} chooses: {action}.")
        
        if action == "attack":
            total = compute_damage(e.attack, e, player)
            if player.defending:
                total = max(1, total // 2)
                state.add_log("[green]Your defense reduced the damage by half.[/green]")
                player.defending = False
            player.modify_attribute("hp", -total, f"hit by {e.name}")
            state.add_log(f"{e.name} attacks you for [red]{total}[/red] damage!")
        
        elif action == "defend":
            e.defending = True
            state.add_log(f"{e.name} braces for defense.")
        
        elif action == "ability":
            # Caster applies a status effect to the PLAYER
            effect_name = random.choice(["poison", "frost", "burn"])
            per_turn = -10 if effect_name == "poison" else -8
            # Apply immediate damage
            player.modify_attribute("hp", per_turn, f"hit by {effect_name}")
            # Attach effect to the PLAYER (not the enemy!)
            player.add_effect(effect_name, turns=3, per_turn=per_turn)
            state.add_log(f"{e.name} casts {effect_name} on you! ({per_turn} HP per round for 3 rounds).")
        
        elif action == "flee":
            if try_flee(e.agility, player.agility):
                state.add_log(f"[green]{e.name} flees![/green]")
                core.in_fight = False
                core.goto_next()
                return
            else:
                state.add_log(f"[red]{e.name} failed to flee — you get a free hit![/red]")
                # Player free hit uses player.attack + player.dmg
                base_damage = player.attack + (getattr(player, 'dmg', 0) or 0)
                total = compute_damage(base_damage, player, e)
                e.hp -= total
                state.add_log(f"You deal [bright_red]{total}[/bright_red] damage to {e.name} as they flee!")
    
    # Check for victory/defeat after enemy phase
    alive_enemies = [e for e in enemies if e.is_alive()]
    if not alive_enemies:
        core.in_fight = False
        _resolve_victory(core, state, alive_enemies, enemies, on_victory, reward)
        return
    
    if player.is_dead():
        core.in_fight = False
        _resolve_defeat(core, state, on_defeat)
        return
    
    # Loop back to start next round
    _start_round(core)


# ---------------------------------------------------------------------------
# Victory / Defeat resolution
# ---------------------------------------------------------------------------

def _resolve_victory(
    core,
    state: CombatState,
    alive_enemies: list,
    all_enemies: list,
    on_victory: str | None,
    reward: REWARDS | None,
) -> None:
    """Handle everything after a win: loot, gold, XP, level-up, story hooks."""
    player: Player = core.player
    state.add_log("[bold green]Victory![/bold green]")

    # --- Loot ---
    dropped: list = []
    for e in all_enemies:
        # droppable_items dict
        for item_name, chance in e.droppable_items.items():
            if random.random() <= chance:
                weapon = WeaponFactory.generate(name=item_name)
                if weapon:
                    player.inventory.add(weapon)
                    dropped.append(weapon.name)
                else:
                    from terma.objects.item import ItemFactory
                    item = ItemFactory.generate(name=item_name)
                    if item:
                        player.inventory.add(item)
                        dropped.append(item.name)

        # loot list fallback
        for name in e.loot:
            weapon = WeaponFactory.generate(name=name)
            if weapon:
                player.inventory.add(weapon)
                dropped.append(weapon.name)
            else:
                from terma.objects.item import ItemFactory
                item = ItemFactory.generate(name=name)
                if item:
                    player.inventory.add(item)
                    dropped.append(item.name)

    # --- Gold/cash drops ---
    gold_drop = sum(random.randint(1, max(1, getattr(e, 'level', 1) or 1)) for e in all_enemies)
    if gold_drop > 0:
        player.modify_attribute('cash', gold_drop, 'combat victory')
        state.add_log(f"Gained [yellow]{gold_drop}g[/yellow] gold")

    # Build loot display string
    if dropped:
        loot_str = ", ".join(f"[yellow]{n}[/yellow]" for n in dropped)
        if gold_drop > 0:
            loot_str += f", [yellow]Gold: {gold_drop}g[/yellow]"
        core.console.print(ui_text_panel(text=f"Loot: {loot_str}"))
    elif gold_drop > 0:
        core.console.print(ui_text_panel(text=f"Loot: [yellow]Gold: {gold_drop}g[/yellow]"))
    else:
        core.console.print(ui_text_panel(text="The enemies dropped nothing."))

    # --- XP & level-up ---
    total_xp = sum((e.xp_value or (e.level * 10)) for e in all_enemies)
    player.modify_attribute("exp", total_xp, "combat victory")
    state.add_log(f"Gained [magenta]{total_xp}[/magenta] XP")

    # Level-up curve: every 100 XP gives a level, max HP +2, +1 attack/defense
    while player.exp >= player.max_exp:
        player.level += 1
        player.max_exp = int(100 * (player.level ** 1.5))  # curve
        player.max_hp += 2
        player.attack += 1
        player.defense += 1
        player.modify_attribute("hp", 2, "level up")  # heal +2 HP (old hp preserved, max raised)
        state.add_log(f"[bold green]Level up! You are now level {player.level}[/bold green] — +2 max HP, +1 ATK, +1 DEF.")

    # --- Hooks ---
    if on_victory:
        try:
            execute_string(core, on_victory)
        except Exception as exc:
            logger.error(f"on_victory hook error: {exc}")

    # Victory UI
    core.console.print(ui_text_panel(text="[bold green]Victory![/bold green]"))
    core.in_fight = False
    core.console.print(Option(text="Proceed", func=lambda: core.goto_next(), next_node=core.next_node))


def _resolve_defeat(core, state: CombatState, on_defeat: str | None) -> None:
    """Handle player death / run termination, consuming a revive item if held."""
    player: Player = core.player

    # Automatic revive: consume a revive item and resume the fight at half HP
    if hasattr(player, "is_revivable") and player.is_revivable():
        player.revive()
        state.add_log("[bold green]A revive item shatters and pulls you back from the brink![/bold green]")
        core.console.print(ui_text_panel(text="[bold green]You were revived![/bold green]"))
        core.in_fight = True
        _start_round(core)
        return

    state.add_log("[bold red]Defeat...[/bold red]")
    core.in_fight = False

    if on_defeat:
        try:
            execute_string(core, on_defeat)
        except Exception as exc:
            logger.error(f"on_defeat hook error: {exc}")

    # Permadeath per the earlier decision — terminate the run
    core.console.print(ui_text_panel(text="[bold red]You have been defeated... run terminated.[/bold red]"))
    # Note: the existing core.TERMINATE() path is called by the caller if desired.
    # Here we just mark the fight as over; the main loop can decide to end or restart.
    core.console.print(Option(text="Exit", func=lambda: core.TERMINATE(), next_node="-1"))
