# TermA Gameplay Fix Journal

Branch: `gameplay-fixes`  
Started: 2026-10-03  
Base commit: `ac76f58` (wip: save current state before gameplay fixes)

---

## Fix #1 — `player.modify_attribute()` silent stat mutations

**File:** `terma/objects/player.py`  
**Commit:** `0fded3b`

**Problem:** The method built a `property_map` dict that copied the values of `self.hp`, `self.luck`, etc. by value. Mutating the dict never touched `self`.

**Fix:** Replaced with `setattr(self, property, getattr(self, property) + amount)`. Expanded the MODIFIABLE set to cover all numeric player attrs (`attack`, `defense`, `speed`, `cash`, `charm`, `dmg`).

---

## Fix #2 — `apply_effect()` hardcoded Frost panel, no player state change

**File:** `terma/core/events/apply_effect.py`  
**Commit:** `60531c3`

**Problem:** The function displayed a hardcoded "Frost" panel regardless of the `effect` argument, and never called `modify_attribute()`.

**Fix:** Added `EFFECT_DATA` dict mapping effect names (frost, cold, burn, poison, bleed, shock, stun, regen, haste, bless) to `(icon, colour, hp_delta, description)`. Function now looks up the passed-in `effect`, renders the correct panel, then calls `player.modify_attribute("hp", hp_delta, ...)`. `remove_effect()` also updated to use the effect name.

---

## Fix #3 — Combat: crit, weapon effects, entity loot

**File:** `terma/core/events/fight.py`  
**Commit:** `7441b4d`

**Problem:** `deal_damage()` applied raw `weapon.damage` with no crit calculation. Weapon `EffectType` values were defined but never applied. Victory always dropped a hardcoded "sword" ignoring `entity.droppable_items` / `entity.loot`.

**Fix:**
- **Crit:** `random.randint(1, 100) <= weapon.crit` triggers 1.5× base damage.
- **Effects:** `_apply_weapon_effects()` iterates `weapon.effects`, adds per-effect bonus damage from `EFFECT_DAMAGE` dict, handles vamperism leech (+HP to player), displays an effects panel.
- **Loot:** `_victory()` checks `entity.droppable_items` (dict of `{item_name: drop_chance}`) first, then falls back to `entity.loot` list. Items are looked up via `WeaponFactory` → `ItemFactory`.
- **XP:** Awards `entity.xp_value` (or `level * 10`) to `player.exp` on victory.

---

## Fix #4 — `player.is_revivable()` hardcoded False, `player.revive()` missing

**File:** `terma/objects/player.py`  
**Commit:** `875921a`

**Problem:** `is_revivable()` returned `False` unconditionally. `revive()` didn't exist — calling it in fight caused `AttributeError`.

**Fix:** `is_revivable()` scans `inventory.items` for any item whose name matches `REVIVE_ITEMS = {"phoenix_feather", "revive_potion", "elixir_of_life"}`. `revive()` removes the first matching item and restores `hp = max_hp // 2`.

---

## Fix #5 — `sneak()` always `goto_next()` with no logic

**File:** `terma/core/events/sneak.py`  
**Commit:** `c594985`

**Problem:** The function did nothing — no stealth check, no outcome, no HP impact.

**Fix:** Added `_sneak_chance(agility)` scaling from 20 % (agility 0) to 80 % (agility 20+). On success: prints a stealth success message and proceeds. On failure: applies a random 5–15 HP penalty and proceeds. `on_success`/`on_fail` callbacks supported.

---

## Fix #6 — `investigate()` always `goto_next()` with no logic

**File:** `terma/core/events/investigate.py`  
**Commit:** `c71edae`

**Problem:** The entire function body was one line: `core.goto_next()`.

**Fix:** Added `_discovery_chance(luck)` scaling from 25 % to 75 %. On success (weighted 40/60): either grants a random consumable item from `_FINDABLE_ITEMS`, or prints a lore fragment from `_LORE_FRAGMENTS`. On failure: prints a "nothing found" message. `on_find`/`on_empty` callbacks supported.

---

## Fix #7 — `attempt_steal()` always `goto_next()`, no check

**File:** `terma/core/events/attempt_steal.py`  
**Commit:** `48403b6`

**Problem:** The function printed a decorative red bar and called `goto_next()` — no stealth or luck involved.

**Fix:** Added `_steal_chance(agility, luck)` — 60 % weight on agility, 40 % on luck, scaling 15 %–80 %. On success: tries `WeaponFactory.generate(item)` then `ItemFactory.generate(item)` and adds to inventory. On failure: 8–20 HP penalty. `on_success`/`on_fail` callbacks supported.

---

## Fix #8 — `rest()` doesn't restore HP or MP

**File:** `terma/core/events/rest.py`  
**Commit:** `5f7c48f`

**Problem:** The function displayed "You rest for a while" and offered a Proceed button — HP and MP were unchanged.

**Fix:** Restores 20 % of `max_hp` and 25 % of `max_mp`, both clamped so they cannot exceed the stat's maximum. Displays the actual gain and current totals.

---

## Fix #9 — `player.contact_with_trap()` was `...` (unimplemented)

**File:** `terma/objects/player.py`  
**Commit:** `8f5c3fe`

**Problem:** `trigger_trap()` called `player.contact_with_trap(type, lvl)` which was a bare `...` ellipsis — no damage applied.

**Fix:** Implemented with `base_damage = min(lvl * 10, 80)` applied to HP. Type-specific secondary penalties:

| Trap type  | Secondary effect         |
|------------|--------------------------|
| `fire`     | +50 % burn HP damage     |
| `poison`   | −15 MP                   |
| `spike`    | +25 % bleed HP damage    |
| `electric` | −2 agility               |
| `ice`      | −1 agility               |

---

## Fix #10 — Save/load path mismatch

**File:** `terma/core/core.py`  
**Commit:** `d176776`

**Problem:** `load_config()` correctly read from `asset("saves","save_game.yaml")` → `terma/assets/saves/save_game.yaml`. But `save_game()` wrote to `"data/save_game.yaml"` and `"data/config.yaml"` (relative paths that don't exist) — saving silently wrote to the wrong place (or errored).

**Fix:** Replaced both hard-coded relative paths with `asset("saves","save_game.yaml")` and `asset("config","config.yaml")`.

---

## Fix #11 — `SoundPlayer` always disabled regardless of config

**File:** `terma/core/core.py`  
**Commit:** `64d379c`

**Problem:** `Core.__init__` hardcoded `SoundPlayer(enable=False)`. The `mute` flag in `config.yaml → settings.mute` was never read.

**Fix:** `load_config()` (called during `_post_initialize`) now reads `config["settings"]["mute"]` and re-initializes `self.sound_player = SoundPlayer(enable=not mute)`. Default if key is missing is `mute=False` (sound on).

---

## Summary

| # | File | Issue | Status |
|---|------|-------|--------|
| 1 | `objects/player.py` | `modify_attribute` dict-copy bug | ✅ |
| 2 | `events/apply_effect.py` | Hardcoded effect, no state change | ✅ |
| 3 | `events/fight.py` | No crit, no effects, hardcoded loot | ✅ |
| 4 | `objects/player.py` | `is_revivable` hardcoded, `revive` missing | ✅ |
| 5 | `events/sneak.py` | No stealth check | ✅ |
| 6 | `events/investigate.py` | Empty stub | ✅ |
| 7 | `events/attempt_steal.py` | No steal check | ✅ |
| 8 | `events/rest.py` | HP/MP not restored | ✅ |
| 9 | `objects/player.py` | `contact_with_trap` was `...` | ✅ |
| 10 | `core/core.py` | Save wrote to wrong path | ✅ |
| 11 | `core/core.py` | Sound always disabled | ✅ |
