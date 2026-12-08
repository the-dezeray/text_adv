# TermA → Textual + TerminalTextEffects Migration Plan

**Status:** Ready for implementation
**Created:** 2026-12-07
**Target branch:** `feat/textual-ui`
**Repo:** `C:\Users\HP\Downloads\dev\py-projects\text_adv`

> Handoff note for the next agent: read this file top to bottom before touching code.
> Start with **Phase 0**. Do not delete `terma/ui` until Phase 6.

---

## 1. Goal

Replace the current hand-rolled Rich UI (`terma/ui`, `terma/core/core.py`, custom
`TyperWritter`/`Delay` effects) with a **Textual application** that uses
**TerminalTextEffects (TTE)** for character-level animation via the
**`textualeffects`** wrapper.

Keep the existing game domain (story engine, player, inventory, entities, events,
YAML assets) and refactor it to be UI-agnostic. The UI is rebuilt from scratch.

### Non-goals

- Do not port the old layout/menu code. It is being deleted.
- Do not preserve `terma/ui` APIs.
- Do not use TTE's `terminal_output()` / alternate-screen takeover. Textual owns the terminal.
- Do not add multiplayer, networking, or new game mechanics.

---

## 2. Locked decisions

| Decision | Choice |
|---|---|
| TUI framework | **Textual 8.2.8** (pin exact until tested) |
| TTE integration | **`textualeffects==0.2.0`** as a dependency, subclassed (vendor its ~100 lines only if Textual 8 compatibility breaks) |
| TTE version | `terminaltexteffects>=0.15,<0.16` |
| Rich | bump to `rich>=14.2.0` (required by Textual); old `rich==13.9.4` pin removed |
| Domain/UI split | **Clean refactor**: events return result objects; no `console.print` shim |
| Audio | Keep `terma/core/sound_player.py` (pygame). Textual has no audio API. |
| Branch | `feat/textual-ui` off `main` |
| Agent strategy | One lead agent for Phases 0–4; parallel subagents for Phase 5 with disjoint files |

**Note:** The user sometimes says "TextFlow"; they mean **Textual**.

---

## 3. Current state notes (important)

These are real quirks in the repo. Do not get stuck on them.

- `terma/ui/pages.py` is empty.
- `terma/core/trail.py` calls Gemini at **import time**. Never import it.
- `terma/main.py` contains debug `print()` calls and a bogus `core.rich_live_instance = 38`.
- `core.continue_game()` renders a hardcoded title + choices but **not** `node.text`.
- `debug.py` is referenced by the README but does not exist.
- `terma/ui/options.py` is the current effects/selection layer (`TyperWritter`, `Delay`, `Option`, `GRID`). It will be deleted.
- `terma/core/events/*` call `core.console.print(...)` and `core.goto_next()` directly. This is the main coupling to remove.
- `terma/core/function_runner.py` executes YAML function strings with `exec` and expects side effects.
- `terma/ui` imports `PIL`, `art`, `rich_pixels`; keep those deps until cutover, then prune.
- `.venv` may be stale or mixed Windows/Linux. Run `uv sync` first.
- `pyproject.toml` `[tool.pyrefly]` points at `.venv/bin/python` (Linux). If on Windows, update or ignore.

---

## 4. Dependencies

Edit `pyproject.toml`:

```toml
dependencies = [
    "art>=6.4",
    "google-genai>=1.7.0",
    "google-generativeai>=0.8.4",
    "markdown-it-py==3.0.0",
    "mdurl==0.1.2",
    "overrides>=7.7.0",
    "pycparser>=2.23",
    "pygame>=2.5.0",
    "pygments==2.19.1",
    "python-dotenv>=1.0.1",
    "pyyaml==6.0.2",
    "readchar==4.2.1",
    "rich>=14.2.0",              # changed from ==13.9.4
    "rich-pixels>=3.0.1",
    "ruff>=0.11.0",
    "six==1.17.0",
    "textual==8.2.8",            # new
    "textualeffects==0.2.0",     # new
    "terminaltexteffects>=0.15,<0.16",  # new
]
```

Commands:

```bash
git switch -c feat/textual-ui
uv sync
uv run python -c "import textual, textualeffects, terminaltexteffects; print(textual.__version__)"
```

If the venv is stale: `uv sync --reinstall`.

---

## 5. Target architecture

```
terma/
├── app/                        # NEW: Textual presentation layer
│   ├── __init__.py
│   ├── app.py                  # TermAApp: screens, bindings, command palette, audio
│   ├── app.tcss                # theme, layout, borders
│   ├── effects.yaml            # scene -> TTE effect + config
│   ├── widgets/
│   │   ├── __init__.py
│   │   ├── narration.py        # NarrationEffect(EffectLabel): pacing, wrap, replay, skip
│   │   ├── status.py           # StatusBar: HP/MP/gold/location
│   │   └── choice_list.py      # thin wrapper over OptionList
│   └── screens/
│       ├── __init__.py
│       ├── title.py            # SplashScreen + Beams
│       ├── main_menu.py
│       ├── story.py            # location + narration + choices + status
│       ├── inventory.py
│       ├── combat.py
│       ├── settings.py
│       ├── game_over.py
│       └── load_game.py
├── game/                       # NEW: UI-agnostic session layer
│   ├── __init__.py
│   ├── session.py              # GameSession: story, player, results, audio
│   └── results.py              # result dataclasses
├── core/                       # KEPT + refactored
│   ├── story.py                # GameEngine (keep)
│   ├── events/                 # refactor to return results
│   ├── function_runner.py      # adapt to GameSession + result collection
│   ├── sound_player.py         # keep
│   └── core.py                 # DELETE at Phase 6
├── objects/                    # KEEP as-is
├── util/                       # KEEP as-is
├── assets/                     # KEEP (stories, config, sounds)
└── ui/                         # DELETE at Phase 6
```

---

## 6. Core interfaces

### 6.1 Result objects (`terma/game/results.py`)

Events and `GameSession` produce these. Screens consume them.

```python
from dataclasses import dataclass, field
from typing import Literal

@dataclass
class Narration:
    text: str
    effect: str | None = None          # override effects.yaml
    markup: bool = True                # story text may contain [red1]...[/]

@dataclass
class Location:
    name: str

@dataclass
class Choice:
    text: str
    index: int

@dataclass
class Choices:
    options: list[Choice]
    prompt: str = "What do you do?"

@dataclass
class Panel:
    title: str
    body: str
    style: str = "default"

@dataclass
class StatUpdate:
    hp: int | None = None
    max_hp: int | None = None
    mp: int | None = None
    max_mp: int | None = None
    gold: int | None = None
    xp: int | None = None

@dataclass
class SoundCue:
    name: str

@dataclass
class Transition:
    effect: str
    text: str = ""

@dataclass
class GameOver:
    reason: str

@dataclass
class ExitGame:
    pass

Result = Narration | Location | Choices | Panel | StatUpdate | SoundCue | Transition | GameOver | ExitGame
```

### 6.2 GameSession (`terma/game/session.py`)

Owns the domain and exposes a UI-free API.

```python
class GameSession:
    player: Player
    game_engine: GameEngine
    audio: SoundPlayer
    next_node: str | None

    def current_node(self) -> StoryNode | None: ...
    def start(self) -> list[Result]: ...
    def choose(self, index: int) -> list[Result]: ...
    def advance(self) -> list[Result]: ...
    def save(self) -> None: ...
    def load(self, save: dict) -> list[Result]: ...
    def run_yaml_function(self, code: str) -> list[Result]: ...
```

- `choose()` resolves the choice's `next_node`, runs its `function` string via
  `function_runner`, collects results, and returns them in order.
- `run_yaml_function()` creates a fresh result collector, `exec`s the code with
  `session` in scope, and returns collected results. Events may either `return`
  results or call `session.emit(result)`; normalize both.
- No Textual imports in `terma/game` or `terma/core`. This is the boundary.

### 6.3 Event refactor contract

Old:

```python
def rest(core, event=None, probability=0):
    core.console.clear_display()
    core.console.print(ui_text_panel(...))
    core.console.print(Option(text="Proceed", func=lambda: core.goto_next()))
```

New:

```python
def rest(session, event=None, probability=0):
    player = session.player
    ...
    return [
        StatUpdate(hp=player.hp, max_hp=player.max_hp, mp=player.mp, max_mp=player.max_mp),
        Narration(f"You rest for a while... +{actual_hp} HP +{actual_mp} MP"),
        Choices([Choice("Proceed", 0)]),
        SoundCue("rest"),
    ]
```

Rules:
- Events take `session` (not `core`) and return `list[Result] | Result | None`.
- No Rich/Textual imports in `core/events`.
- Keep gameplay math unchanged (see `journal.md` for the 11 fixes).
- `execute_string()` in `function_runner.py` must collect results.

### 6.4 Effect layer

`textualeffects.EffectLabel` is the base. Known gaps to fix in
`terma/app/widgets/narration.py`:

| Gap | Fix |
|---|---|
| Uses TTE `frame_rate=60` → `Terminal.enforce_framerate()` calls `time.sleep()` and blocks Textual's loop | Set `effect.terminal_config.frame_rate = 0`; drive frames with `await asyncio.sleep(1 / fps)` |
| No text wrapping | Set `wrap_text=True`; canvas = widget content region |
| Canvas = longest line, not widget size | Set `canvas_width/height` from `self.size`, `ignore_terminal_dimensions=True` |
| Text fixed at construction | Add `play(text, effect, config)` that resets the iterator |
| No skip | Add `skip()` that pulls frames to the final one and stops |
| `max()` on empty text crashes | Guard empty input; render static text |
| `height = text.count("\n")` off by one | `text.count("\n") + 1` |

Sketch:

```python
class NarrationEffect(EffectLabel):
    FPS = 30

    def play(self, text: str, effect: str = "Print", config: dict | None = None) -> None:
        self.text = text
        self.effect = effect
        self.config = config or {}
        self._skip = False
        self.run_worker(self._run(), exclusive=True)

    async def _run(self) -> None:
        effect = effects[self.effect](self.text)
        effect.terminal_config.frame_rate = 0
        effect.terminal_config.wrap_text = True
        effect.terminal_config.ignore_terminal_dimensions = True
        effect.terminal_config.canvas_width = max(20, self.size.width)
        effect.terminal_config.canvas_height = max(5, self.size.height)
        for key, value in self.config.items():
            if hasattr(effect.effect_config, key):
                setattr(effect.effect_config, key, value)
        last = ""
        for frame in effect:
            last = frame
            self.update(Text.from_ansi(frame))
            if self._skip:
                break
            await asyncio.sleep(1 / self.FPS)
        if self._skip and last:
            # drain to final frame quickly
            for frame in effect:
                last = frame
            self.update(Text.from_ansi(last))
        self.post_message(self.EffectFinished(self.effect))
```

Add a headless mode (`TERMA_NO_ANIM=1` or `--no-anim`) that consumes the iterator
to the final frame without sleeping. Use it in tests.

### 6.5 Effect registry (`terma/app/effects.yaml`)

```yaml
title:      { effect: Beams,       config: {} }
heading:    { effect: Decrypt,     config: {} }
story:      { effect: Print,       config: { speed: 0.02 } }
choices:    { effect: Slide,       config: {} }
combat:     { effect: Unstable,    config: {} }
damage:     { effect: ErrorCorrect, config: {} }
victory:    { effect: Fireworks,   config: {} }
death:      { effect: Burn,        config: {} }
menu:       { effect: Wipe,        config: {} }
inventory:  { effect: Expand,      config: {} }
```

Validate keys against `effect.effect_config` with `hasattr` (as `textualeffects`
does). Add a Settings/Visuals screen to override effect + speed + `no_color`.

### 6.6 Markup

Story YAML uses Rich markup (`[red1]...[/]`, `[cyan1]...[/]`).

- For static Textual widgets: pass through Rich `Text.from_markup`.
- For TTE input: strip to plain text via `Text.from_markup(text).plain` so TTE can
  apply its own gradient/colors. If preserving markup colors is desired later,
  convert to ANSI and set `existing_color_handling="always"`.

---

## 7. Phases

### Phase 0 — Compatibility spike

- Create branch; update deps; `uv sync`.
- Add a temporary `terma/app/spike.py`:
  - `TermAApp(App)` with `EffectLabel("TermA", effect="Beams")`.
  - ESC quits.
  - Verify input remains responsive during the effect.
- Verify `textualeffects.effects.effects` discovers effects on TTE 0.15
  (it calls `module.get_effect_resources()`).
- Measure `Text.from_ansi` cost for a 70×15 region at 30 FPS.
- Test in Windows Terminal and WSL.

**Exit:** animated label runs at a stable 30 FPS; ESC quits immediately; no
event-loop stalls longer than ~50 ms.

### Phase 1 — App skeleton

Files: `terma/app/app.py`, `app.tcss`, `screens/title.py`, `screens/main_menu.py`.

- `TermAApp` with `CSS_PATH = "app.tcss"`, `TITLE = "TermA"`.
- `TitleScreen`: `SplashScreen` from `textualeffects` with `Beams`; dismiss → menu.
- `MainMenuScreen`: `OptionList` with New Game / Continue / Settings / About / Quit.
- `Footer` + bindings (`q` quit, `?` help, `ctrl+p` command palette).
- `ENABLE_COMMAND_PALETTE = True`; register commands in Phase 5.
- `App.notify()` for feedback.

**Exit:** launch → title splash → menu → quit. Resize works.

### Phase 2 — Effect layer

Files: `terma/app/widgets/narration.py`, `terma/app/effects.yaml`.

- Implement `NarrationEffect` per §6.4.
- Implement `skip()` and `play()`.
- Load `effects.yaml` with a small loader; fall back to defaults.
- Add `--no-anim` / `TERMA_NO_ANIM` headless path.

**Exit:** a demo screen replays three different effects on three texts; Enter
skips; no-anim renders final frames instantly.

### Phase 3 — Playable vertical slice

Files: `terma/game/session.py`, `terma/game/results.py`, `terma/app/screens/story.py`,
`terma/app/widgets/status.py`, `terma/app/widgets/choice_list.py`.

- `StoryScreen` composition: location header, `NarrationEffect`, `OptionList`, `StatusBar`.
- Wire `GameEngine` + `Player` through `GameSession`.
- `OptionList.OptionSelected` → `session.choose(index)` → render results.
- Handle `Narration`, `Location`, `Choices`, `StatUpdate`, `Panel`.
- Story text from `node.text` (currently never displayed — fix that).

**Exit:** New Game → node 0 narration animates → choose → node 1 renders. HP/MP bar updates.

### Phase 4 — Domain decoupling

Files: `terma/core/events/*.py`, `terma/core/function_runner.py`.

- Port events in this order: `rest`, `display_text`, `apply_effect`, `modify_player_attribute`,
  `receive_item`, `sneak`, `investigate`, `attempt_steal`, `trigger_trap`, `chance_event`,
  `skill_check`, `read`, `explore`, `shop`, `fight`, `escape`, `run`, `interact`,
  `challenge`, `exit`.
- Remove `terma.ui.options` imports from events.
- Keep gameplay math identical; `journal.md` documents the 11 fixes.
- `function_runner.execute_string(session, code)` collects results.

**Exit:** all events import without Textual/Rich; `GameSession` can run every event
headlessly and return results.

### Phase 5 — Remaining screens (parallelizable)

- Inventory: `DataTable` + item details + use/equip/drop actions.
- Settings/Visuals: effect picker, animation speed, `no_color`, audio mute/volume,
  keybindings. Persist to `terma/assets/config/config.yaml`.
- Combat: enemy panel, HP gauges, weapon `OptionList`, attack/flee, damage effects.
- Game Over: `SplashScreen` + `Burn` + stats.
- Save/Load: list saves, load, delete.
- Help/Log: `RichLog` or `TextArea`; command palette commands.
- Command palette: Open Inventory, Save, Toggle Mute, Change Effect Theme, Help.

**Exit:** full game loop playable without `terma/ui`.

### Phase 6 — Cutover

- Point `terma/__main__.py` at `terma.app.app:main`.
- Delete `terma/ui`, `terma/core/core.py`, `terma/main.py`, `terma/run.py` (or reduce
  to a shim), and the temporary spike.
- Prune unused deps (`art`, `rich-pixels`, `overrides`, `pycparser`) only after
  confirming no imports remain.
- Update `README.md`, `journal.md`, and this plan's status.
- Add tests:
  - `tests/test_results.py` — result dataclasses.
  - `tests/test_session.py` — choose/advance/save/load headless.
  - `tests/test_effects.py` — no-anim final frame for 3 effects.
  - `tests/test_story_screen.py` — Textual `run_test` + snapshot (optional).

**Exit:** `uv run python -m terma` launches the new UI; `uv run pytest` passes;
`terma/ui` is gone.

---

## 8. Agent / subagent strategy

**Lead agent** owns Phases 0–4 and integration:
- `terma/app/app.py`, `app.tcss`
- `terma/app/widgets/narration.py`
- `terma/game/*`
- `terma/core/events/*`
- `terma/core/function_runner.py`
- Entry point and final merge

**Subagents (Phase 5 only)** work on disjoint files:

| Subagent | Files | Deliverable |
|---|---|---|
| A | `terma/app/screens/inventory.py` | Inventory screen + tests |
| B | `terma/app/screens/settings.py`, command palette provider | Settings/Visuals + audio + commands |
| C | `terma/app/screens/combat.py`, `game_over.py` | Combat + death flow |
| D | `docs/`, `tests/`, README/journal | Docs + snapshot tests |

Rules:
- Subagents must not edit `app.py`, `effects.yaml`, or `terma/game/*` without lead approval.
- Lead reviews and integrates each subagent's output.
- If parallel edits to `app.py` are unavoidable, use separate worktrees and merge sequentially.

---

## 9. Risks & mitigations

| Risk | Mitigation |
|---|---|
| `textualeffects` 0.2.0 untested against Textual 8.2.8 | Phase 0 spike; pin exact versions; vendor the ~100-line widget if needed |
| TTE `time.sleep` blocks the event loop | `frame_rate=0` + async pacing |
| `Text.from_ansi` cost per frame | Animate only the narration panel; cap 30 FPS; cache final frame |
| Rich 13→14 breaks old UI | Old UI is deleted; don't run both in one env |
| TTE canvas size vs. widget size / resize | Recompute on `Resize`; restart or show final frame |
| Empty/short text (`EmptyInputError`) | Guard and fall back to `Static` |
| Story markup leaking to TTE | `Text.from_markup(...).plain` |
| Windows/WSL ANSI differences | Test both; Textual handles terminal setup; require Windows Terminal / modern WSL terminal |
| Domain refactor breaks gameplay | Port event-by-event; keep math; add headless session tests |
| Scope creep from sidebars/tabs | Ship vertical slice first; add UI flourishes after Phase 4 |

---

## 10. Definition of done

- `uv run python -m terma` launches a Textual app with a TTE-animated title.
- New Game → story node narration animates → choices work → next node loads.
- Inventory, settings, combat, save/load, game over are functional.
- Audio mute/volume works; command palette exposes core actions.
- `terma/ui` and the old `Core` orchestrator are deleted.
- `uv run pytest` passes.
- README and journal describe the new architecture.

---

## 11. Suggested first prompt for the implementation agent

> Read `PLAN_TEXTUAL_MIGRATION.md` in the repo root. Then execute Phase 0:
> create branch `feat/textual-ui`, update dependencies, run `uv sync`, and build
> the temporary Textual + `textualeffects` spike. Report the measured frame cost
> and any compatibility issues before starting Phase 1.
