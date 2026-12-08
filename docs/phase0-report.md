# Phase 0 — Compatibility spike report

**Date:** 2026-12-08
**Branch:** `feat/textual-ui`
**Status:** Complete — recommendation is **go**, with modifications listed below.
**Spike:** `terma/app/spike.py` (temporary; deleted in Phase 6)

---

## 1. Environment

| Item | Windows | WSL (Ubuntu 2) |
|---|---|---|
| Python | 3.13.13 (uv-managed) | 3.13.14 (uv-managed) |
| Textual | 8.2.8 | 8.2.8 |
| textualeffects | 0.2.0 | 0.2.0 |
| terminaltexteffects | 0.15.0 | 0.15.0 |
| Rich | 14.3.4 | 14.3.4 |
| Pygments | 2.21.0 | 2.21.0 |

The WSL venv was created separately as `.venv-wsl` (gitignored) so the
Windows `.venv` is untouched.

Interactive terminal testing was done through Textual's headless `run_test`
harness. The TUI has **not** yet been driven by hand in Windows Terminal or a
real WSL terminal; that remains a manual check for Phase 1.

---

## 2. Dependency changes (`pyproject.toml`)

Added:

- `textual==8.2.8`
- `textualeffects==0.2.0`
- `terminaltexteffects>=0.15,<0.16`

Changed:

- `rich==13.9.4` → `rich>=14.2.0,<15` (resolved 14.3.4)
- `pygments==2.19.1` → `pygments>=2.19.2` (resolved 2.21.0)

Deviations from the plan, and why:

1. **Pygments pin had to move.** Textual 8.2.8 requires `pygments>=2.19.2`;
   the old `==2.19.1` pin made the resolution unsatisfiable.
2. **Rich is capped below 15.** `rich>=14.2.0` resolved to 15.0.0. The old
   `terma/ui` still has to run until Phase 6, and a major Rich bump is an
   unnecessary risk now. The cap can be dropped at cutover.
3. **`[tool.pyrefly]` interpreter** updated from `.venv/bin/python` to
   `.venv/Scripts/python.exe` for the Windows venv (the plan anticipated this).

`uv sync` resolves cleanly; the old UI and domain still import under Rich 14.3.4.

---

## 3. What the spike does

`terma/app/spike.py`:

- `SpikeEffectLabel(EffectLabel)` — an overridden effect widget with
  `play()` / `skip()` / `cancel()`, `frame_rate=0`, widget-sized canvas,
  text wrapping, empty-text guard, absolute-deadline pacing at 30 FPS.
- `SpikeApp` — animated label, ESC/Q quit, Enter/Space skip, R replay,
  loop-lag sampler.
- `--bench` — headless benchmark suite (render cost, loop lag, ESC latency,
  effect compatibility).
- `--check-effects` — probes all 37 discovered effects with normal and short
  text.
- `--ansi` — use the upstream `Text.from_ansi` renderer for comparison.

Two rendering paths are implemented:

1. **ANSI** — `Text.from_ansi(frame)`, the upstream approach.
2. **Direct** — read TTE's `CharacterVisual` objects from the current terminal
   state and build Textual `Content` spans. This avoids parsing ~17 KB of
   per-character truecolor escape sequences every frame.

---

## 4. Measurements

### 4.1 Per-frame cost, 70×15 region (`Beams`)

Median of 5 repeated passes (Windows), frame generation + conversion only:

| Renderer | Median | Min | Max | Implied sustained FPS |
|---|---|---|---|---|
| `Text.from_ansi` | **16.6 ms** | 9.1 ms | 35.0 ms | ~60 |
| Direct `Content` | **4.4 ms** | 4.1 ms | 13.3 ms | ~225 |

WSL (repo on `/mnt/c`), same method:

| Renderer | Median | Implied sustained FPS |
|---|---|---|
| `Text.from_ansi` | **47.4 ms** | ~21 |
| Direct `Content` | **16.3 ms** | ~61 |

Single-run suites under load showed `Text.from_ansi` anywhere from 12 ms to
119 ms per frame; the direct path stayed in the 4–18 ms range. **The ANSI path
cannot hold 30 FPS reliably; the direct path can** (30 FPS = 33 ms budget).

Isolated `Text.from_ansi` on a static 70×15 ANSI frame: 12–73 ms mean,
p95 up to 143 ms. Cost is dominated by the number of SGR runs, which TTE
maximises.

### 4.2 Per-effect frame cost (direct renderer, first 60 frames)

Windows, ms per frame:

| Effect | TTE generation | Direct render | Total |
|---|---|---|---|
| Print | 0.3 | 0.9 | 1.2 |
| Decrypt | 0.4 | 1.3 | 1.7 |
| Fireworks | 0.9 | 0.3 | 1.2 |
| Wipe | 1.1 | 1.2 | 2.3 |
| Slide | 4.0 | 1.0 | 5.0 |
| Burn | 3.0 | 5.7 | 8.7 |
| Unstable | 4.3 | 5.8 | 10.1 |
| ErrorCorrect | 2.8 | 9.0 | 11.8 |
| BinaryPath | 7.3 | 2.2 | 9.5 |
| Expand | 42.0 | 10.3 | 52.3 |

`Expand` (and to a lesser degree `BinaryPath`/`Unstable`) can exceed a 30 FPS
frame budget by itself. Effects used for narration should be the cheap ones;
expensive effects should be reserved for short splash/transition bursts or
run at a lower FPS cap.

### 4.3 Event-loop responsiveness

Loop lag sampled every 20 ms while `Beams` ran (Windows):

| Scenario | p50 | p95 | max |
|---|---|---|---|
| Baseline (no animation) | 20.0 ms | 20.6 ms | 21.5 ms |
| Beams, ANSI renderer | 28–37 ms | 110–290 ms | 162–301 ms |
| Beams, direct renderer | 20.1–20.4 ms | 35–55 ms | 121–329 ms |

WSL direct: p50 20.8 ms, p95 57.6 ms, max 432 ms.

- Median lag is unchanged from baseline with the direct renderer.
- p95 is above the 50 ms exit target under repeat runs; the outliers are
  compositor/OS jitter, not TTE `time.sleep` (frame limiting is disabled).
- Absolute maximums of 120–430 ms were observed occasionally on both
  platforms. They need to be reproduced interactively in Phase 2 before
  calling the `~50 ms` criterion met.
- Disabling GC during playback did not reduce the outliers.

### 4.4 Input latency and lifecycle

| Check | Result |
|---|---|
| ESC during playback (direct) | 4–12 ms to quit dispatch |
| ESC during playback (ANSI) | 8–120 ms |
| Enter skip (direct) | ~66 ms including pilot round-trip |
| Terminal resize mid-effect | no crash; effect continues |
| Empty text | guarded, no `max()` crash |
| Loop-lag harness deadlock | avoided by not using `pilot.pause()` while animating |

Note: `pilot.pause()` waits for the screen to be idle, and an animating effect
never becomes idle. Tests must use `asyncio.sleep` instead. This is recorded in
the spike and is relevant to Phase 2/6 tests.

---

## 5. Compatibility issues found

1. **`textualeffects.EffectLabel` is not usable as shipped.**
   - It never sets `terminal_config.frame_rate = 0`, so TTE's
     `Terminal.enforce_framerate()` calls `time.sleep()` inside the worker and
     blocks the event loop.
   - `height = text.count("\n")` is off by one.
   - `max(len(line) ...)` raises on empty input.
   - No `play()`, `skip()`, or resize handling; text is fixed at construction.
   - Its `on_mount` runs *in addition to* a subclass `on_mount` (Textual
     dispatches handlers across the whole MRO), so naive subclassing starts
     the effect twice.
   - **Consequence:** Phase 2 must vendor/rewrite the widget. Override
     `run_effect`, not `on_mount`.

2. **`textualeffects` effect discovery works on TTE 0.15.** All 37 effects
   are discovered via `module.get_effect_resources()`.

3. **All 37 effects work with the direct renderer** on a 70×15 text region.

4. **`ErrorCorrect` yields zero frames for 5-character input** (`StopIteration`
   on the first `next()`). Short/empty text needs a fallback to a static label.
   This is the only effect that failed the short-input probe.

5. **Direct rendering depends on TTE internals:** `terminal._visible_characters`,
   `visible_left/right/top/bottom`, `canvas_row_offset`, `canvas_column_offset`,
   `character.motion.current_coord`, `character.layer`,
   `character.animation.current_character_visual`, and the private
   `_fg_color_code` / `_bg_color_code` fields. The existing
   `terminaltexteffects>=0.15,<0.16` pin contains the risk; add an
   `AttributeError` fallback to `Text.from_ansi` when vendoring.

6. **`Static.update()` triggers a layout pass by default.** Per-frame updates
   must pass `layout=False`; otherwise the compositor does avoidable work.

7. **`terminaltexteffects` has no `__version__` attribute.** Use
   `importlib.metadata.version()` (already done in the spike).

8. **`textualeffects.SplashScreen` is coupled to its own `EffectLabel`.**
   Replacing `EffectLabel` breaks the splash widget too, so Phase 1's
   `TitleScreen` should be a local implementation (or vendor both).

9. **Rich 15.0.0 is what `rich>=14.2.0` resolves to today.** Capped at `<15`
   to keep the old UI working; revisit at Phase 6.

10. **TTE still reads the real terminal for some defaults.** Explicitly setting
    `canvas_width/height`, `wrap_text`, and `ignore_terminal_dimensions` made
    construction deterministic headlessly; keep all three set in production.

---

## 6. Exit criteria

| Criterion | Status |
|---|---|
| Animated label runs at stable 30 FPS | **Met with direct renderer** (~4–18 ms/frame); **not met with ANSI** (~17–52 ms/frame) |
| ESC quits immediately | **Met** (4–12 ms direct) |
| No event-loop stalls > ~50 ms | **Not proven** — p50 is flat and input is responsive, but p95/max outliers of 100–430 ms occur on both platforms; needs interactive re-check |
| Effect discovery on TTE 0.15 | **Met** (37/37) |
| Windows Terminal + WSL | **Partially met** — headless on both; manual TUI run still pending |

---

## 7. Recommendations before Phase 1

1. Keep Textual 8.2.8, TTE 0.15.x, `textualeffects` 0.2.0 pinned, but plan to
   **vendor the widget layer** into `terma/app/widgets/`:
   `NarrationEffect` uses the direct renderer, `play/skip/cancel`, and a local
   splash screen. `textualeffects` then only supplies effect discovery; it can
   be dropped entirely at cutover.
2. Ship the direct renderer as the default, with `Text.from_ansi` as a guarded
   fallback for TTE internal changes.
3. Guard empty and very short text (fall back to static `Content.from_markup`).
4. Use `update(..., layout=False)` for frame updates; recompute canvas on
   `Resize` only.
5. Use `asyncio.sleep` (never `pilot.pause`) while animating in tests.
6. Add a `--no-anim` path that calls `render_final_frame()` instead of
   draining with sleeps.
7. Re-measure loop lag interactively in Windows Terminal and WSL in Phase 2;
   if the >50 ms outliers persist, try a strip-based widget (`render_line`
   returning cached `Strip`s) rather than `Static.update` per frame. A
   prototype measured ~10.8 ms to build strips and no worse lag than
   `Content`, but was not faster enough to justify the extra complexity yet.
