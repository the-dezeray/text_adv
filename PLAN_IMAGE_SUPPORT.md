# TermA Image Support Plan

**Status:** Phase 1–4 complete. Native Sixel/TGP rendering is implemented
(`textual-image` + `pillow>=12`) with an automatic block-art fallback.
**Created:** 2026-12-11
**Last updated:** 2026-12-11
**Repo:** `C:\Users\HP\Downloads\dev\py-projects\text_adv`
**Target UI:** Textual 8.2.8 (`terma/app`)
**Related:** `PLAN_TEXTUAL_MIGRATION.md`

**TL;DR:** Use `rich-pixels` (already installed, works everywhere) as the
default renderer, especially inside scrolling story screens. Add `textual-image`
(Sixel/TGP) only as an optional, fixed-pane upgrade, and only with
`pillow>=12`. Do not use `term-image`, `textual-imageview`, or `chafa.py`.

---

## 1. Goal

Add optional images to the Textual UI without breaking the terminal-first,
keyboard-first design:

| Where | What | Size class |
|---|---|---|
| Story nodes | Illustration / scene art | large, optional |
| Inventory / shop | Item and weapon icons | 16–32 px sprites |
| Combat (future screen) | Enemy portrait | medium |
| Title / About | Logo or splash art | large, static |
| Story YAML | `image:` on a node, optional `metadata.cover` | author-controlled |

Images must degrade cleanly: a missing file, an unsupported terminal, or a
headless test run should never crash the game or block the event loop.

### Non-goals

- No animated images, video, or image editing.
- No web/browser rendering path.
- Images are decoration; all gameplay information stays in text.

---

## 2. What exists today

### Assets

`terma/assets/images/` already contains:

- 16×16 and 32×32 pixel-art sprites (`weapons/*.png`, `icon1.png`, `1.png`…)
- Large logo/art files (`a.png`, `sdf.png`, `sword.png`, 1200–2000 px)
- Dummy enemy sprites (`dummy_enemy_1.png`, `dummy_enemy_2.png`)

### Schema gaps

- `StoryNode` (`terma/core/story.py`) has no image field.
- `entity` (`terma/objects/entities.py`) has no portrait/icon field.
- `Item` / `WeaponItem` preserve `img` only because they copy unknown kwargs;
  nothing resolves or renders it. Only 4 YAML entries currently set `img`.
- `terma/app` has no image imports at all.

### Existing renderer

`rich-pixels` was used by the old Rich UI (`terma/ui/components.py`) for enemy
sprites via `Pixels.from_image_path(...)`. It is still installed and works under
the new Textual UI.

---

## 3. Library options (verified against this repo)

Environment tested: Python 3.13, Textual 8.2.8, Windows Terminal 1.25, Rich 14.3.4.

| Library | Version | Role | Verdict |
|---|---|---|---|
| **Pillow** | 11.1.0 installed; 13.0.0 available | Decode, resize, cache | Required either way. Pin explicitly; it is currently only transitive via `rich-pixels`. |
| **rich-pixels** | 3.0.1 | Rich renderable: half-cell / full-cell pixel art | **Best compatibility.** Pure Rich renderable, works in `Static`, no terminal query, works everywhere truecolor does. Already installed. |
| **textual-image** | 0.14.4 | Textual widget + Rich renderable; Sixel / Kitty TGP / half-cell / Unicode | **Best fidelity, optional backend.** Works, but needs `Pillow>=12` and supporting terminal for native modes. |
| textual-imageview | 0.1.1 | Old Textual image viewer with zoom/pan | Avoid: last release 2023, unmaintained. |
| term-image | 0.7.2 | Standalone terminal image viewer | Avoid: requires `Pillow<11`, conflicts with current env; no Textual widget. |
| chafa.py | 1.2.0 | Python bindings to native Chafa | Avoid: extra system library; CLI is also a packaging problem. |
| art | 6.4 | ASCII/figlet text art | Not an image renderer. Useful only for static ASCII banners. |
| pygame | 2.6.1 | Audio | Keep for audio only; do not use for TUI drawing. |

Textual 8.2.8 itself ships no image widget, so one of the two renderers above
is required.

### Test results

- `rich-pixels` inside a Textual 8.2.8 `Static`: **works** (mounted and
  rendered headlessly; `RichVisual`).
- `textual-image` 0.14.4 half-cell and Unicode widgets inside Textual 8.2.8:
  **works with Pillow 13**.
- `textual-image` 0.14.4 with the repo's current Pillow 11.1.0:
  **fails** in `_pixeldata.py:147` with
  `AttributeError: 'Image' object has no attribute 'get_flattened_data'`.
  The package metadata says `pillow>=10.3.0`, but the code needs a newer Pillow.
  An explicit `pillow>=12` pin is required.
- Native Sixel/TGP could not be exercised headlessly here. Windows Terminal
  1.25 on this machine is new enough for Sixel (needs 1.22+); manual check still
  required.

### Render cost (headless, one render)

| Input | `rich-pixels` | `textual-image` half-cell |
|---|---:|---:|
| 16×16 sprite → 16×8 cells | 0.76 ms | 3.20 ms |
| 1280×1280 art → 40×20 cells | 14.28 ms | 46.37 ms |
| 2000×576 logo → 60×20 cells | 9.72 ms | 40.59 ms |

Both are fine for static images if the result is cached. `rich-pixels` is
3–5× faster and uses nearest-neighbour scaling, which is correct for pixel art.
`textual-image` uses Pillow's default resize, which blurs small sprites unless
they are pre-scaled with `Image.Resampling.NEAREST`.

---

## 4. Recommendation

Use **one `Picture` widget with two backends**:

1. **Default / universal backend: `rich-pixels`.**
   - Used for all sprites, inventory/shop icons, and story art.
   - Works inside `VerticalScroll` and with the TTE narration effects.
   - No terminal probing, no native escape sequences.
   - Good enough for 16×16/32×32 art and acceptable for large art at these
     column widths.

2. **Optional high-fidelity backend: `textual-image`.**
   - Only for fixed panes (title, About, future combat side panel), not inside
     a scrolling story column or during a TTE animation.
   - Uses Sixel/TGP when the terminal supports it; falls back to half-cell or
     Unicode.
   - Requires `pillow>=12` and an explicit user setting/feature flag.
   - Must be imported and probed **before** `TermAApp.run()`, because Textual
     owns stdin afterwards. `textual-image` probes at import time with a
     2-second timeout.

This gives universal compatibility first, with native image quality as an
opt-in enhancement. It also avoids adding a dependency that can hang startup
in unsupported terminals.

### Dependency changes

For the universal path, only pin what is already used:

```toml
"pillow>=11.1.0",       # make the transitive dependency explicit
"rich-pixels>=3.0.1",
```

If the optional native backend is approved:

```toml
"textual-image[textual]>=0.14.4",
"pillow>=12,<14",       # textual-image 0.14.4 breaks with 11.x
```

Do **not** add `term-image`, `textual-imageview`, or `chafa.py`.

---

## 5. Architecture

```
terma/
├── app/
│   ├── media.py                 # NEW: backend detection, asset resolution, cache
│   └── widgets/
│       └── picture.py           # NEW: Picture(Static) / Icon(Static)
├── assets/
│   └── images/
│       ├── story/               # NEW: scene illustrations
│       ├── enemies/             # NEW: portraits (existing dummies move here later)
│       ├── items/               # NEW: item icons
│       ├── ui/                  # NEW: logos, splash art
│       └── ...                  # existing flat files remain for compatibility
```

### `terma/app/media.py`

Responsibilities:

- Resolve an asset id to a path, with fallbacks:
  `items/<id>.png` → `<id>.png` → `None`.
- Detect the requested/available backend once:
  `off | richpixels | auto | sixel | tgp | halfcell | unicode`.
- Cache rendered objects with an LRU keyed by
  `(path, mtime, cell_width, cell_height, backend)`.
- Provide `render_pixels(path, cells) -> Pixels | None` and
  `render_native_pixels(path, cells) -> Renderable | None`.
- Never raise into the UI: log and return `None` for missing/invalid images.

### `terma/app/widgets/picture.py`

```python
class Picture(Static):
    """A cached image that re-renders only when its cell size changes."""

    def __init__(self, source: str | Path | None, *, cells: tuple[int, int] | None = None,
                 alt: str = "", backend: str = "auto") -> None: ...

    def on_resize(self) -> None:
        if self._cells != self._target_cells():
            self._refresh_image()

    def _refresh_image(self) -> None:
        renderable = render_picture(...)
        if renderable is None:
            self.update(Text(self.alt, style=DIM))
        else:
            self.update(renderable)
```

Rules:

- `height: auto` but cap with CSS (`max-height`) so choices stay visible.
- `display = False` when there is no image, so layout does not reserve space.
- Re-render on `Resize` only; not on every narration redraw.
- Preload in a worker (`@work(thread=True)`) for large files; mount with a
  placeholder/alt text, then update.
- For `rich-pixels`, call `Pixels.from_image_path(path, resize=(w, h))` where
  `h` is even; the widget occupies `w × ceil(h/2)` cells.

### Backend selection

```
TERMA_IMAGES=off|auto|richpixels|sixel|tgp|halfcell|unicode
--no-images
```

- Default: `auto` → `richpixels` for sprites, native if available for fixed panes.
- `off` must be the default in tests/CI and must not import `textual-image`.
- The selected backend is logged once at startup and shown in Settings.
- Fallback order: requested native → Sixel → TGP → half-cell → Unicode →
  `richpixels` → alt text.

---

## 6. Data model and asset naming

### Story nodes

```yaml
metadata:
  title: The Obsidian Labyrinth
  cover: ui/labyrinth-cover

0:
  location: "The Brink of Awareness"
  image: story/awakening
  image_alt: "A dimly glowing stone on uneven ground."
  text: "..."
```

- `image` is an asset id or a path relative to `terma/assets/images/`.
- `image_alt` is the text fallback; if absent, no image is shown.
- `metadata.cover` is used by the story-select screen/title.

### Items / weapons

Existing YAML already has `img:`; standardise it:

```yaml
juice:
  name: juice
  img: items/juice
```

Resolve `items/juice` → `assets/images/items/juice.png`, then
`assets/images/juice.png` as a legacy fallback. The current files are not yet
named consistently (`img: bat` while sprites are `weapons/1.png`), so add a
small mapping or rename assets during Phase 1.

### Entities

```yaml
snake:
  name: "Snake"
  img: enemies/snake
```

Extend `entity` with `self.img = kwargs.get("img")` and include it in
`to_dict()` only if present (keep saves backward-compatible).

---

## 7. UI integration

### Story screen

Add an optional `Picture` between the header and narration, inside the
`VerticalScroll`:

```
header
  [optional illustration: full reading width, capped height]
narration
choices
status
```

- Only render when `session.node.image` is set and the `show_images` setting is
  on.
- Cap height at roughly one-third of the viewport (`max-height: 12` or CSS
  `1fr` with a max).
- Use `richpixels` here; do **not** use Sixel inside this scroll container.

### Inventory / shop

Add a 16×8-cell icon next to the detail heading:

```
juice                      consumable
[icon]  A refreshing drink. Restores 5 health.
```

- Keep the current text list unchanged; the icon is in the detail pane only.
- If the icon is missing, omit the widget rather than showing a placeholder box.

### Title / About

Use a large logo only if the backend is native (Sixel/TGP) or if a pre-rendered
half-cell logo is available. Otherwise keep the current text banner — the
existing `TERMA` wordmark is already clean.

### Combat (future)

Enemy portrait in a fixed right-hand pane, player status on the left, same
pattern as the old `enemy_tab`. This is the best place for the native backend.

---

## 8. Settings and accessibility

Add to `terma/app/settings.py`:

```python
DEFAULT_SETTINGS = {
    ...,
    "show_images": True,
    "image_backend": "auto",   # off | auto | richpixels | sixel | tgp | halfcell | unicode
}
```

- Settings screen: **Images: on/off**, **Image renderer: auto / blocks / native**.
- `--no-images` and `TERMA_IMAGES=off` override the config.
- Always keep `image_alt` as a text fallback.
- Do not let images steal keyboard focus or change the reading width.

---

## 9. Performance and correctness

- Cache decoded image data, not just the final `Pixels`, so resize is cheap.
- Re-render on resize only; debounce resize events.
- Run decode/encode for files > ~200 KB in a worker thread.
- Never block the Textual event loop for Sixel encoding; use `run_worker`.
- Clear/close PIL images (`with Image.open(...)`) to avoid file locks on Windows.
- Keep `rich-pixels` resize dimensions even (`h += h % 2`) to avoid clipping.
- For native images, keep the widget inside the viewport; Sixel placement breaks
  when the image is taller than the terminal or scrolled.

---

## 10. Phases

### Phase 0 — Compatibility spike (0.5 day)

- Confirm Windows Terminal version ≥ 1.22 (already 1.25 here).
- Run `uv run --with "textual-image[textual]" --with "pillow>=12"` on a tiny
  Textual app with a `HalfcellImage` and a `SixelImage` in a fixed pane.
- Confirm the same app in WSL / the target terminal.
- Decide whether native support is worth the Pillow bump; record the decision.

**Exit:** one image renders in a real terminal, and the fallback path is known.

### Phase 1 — Asset contract + resolver (1 day) — ✅ complete

- Added `terma/app/media.py` with path resolution and an LRU render cache.
- Added `image`, `image_alt` to `StoryNode`; `img` is read from items/weapons.
- Added tests for path fallback, missing files, invalid paths, aspect fitting,
  and the `show_images`/`TERMA_IMAGES` switches.

**Exit met:** `resolve_image("items/juice")` returns a path or `None`, and unit
tests cover both.

### Phase 2 — `Picture` widget + `rich-pixels` (1–2 days) — ✅ complete

- Implemented `Picture` / `Icon` in `terma/app/widgets/picture.py` with cached
  rendering, resize handling, and alt-text fallback.
- Integrated icons into `InventoryScreen` and `ShopScreen`.
- Added `show_images` setting and `--no-images`.
- Added headless tests: mount, missing image, settings off, story image.

**Exit met:** items with `img:` show icons; `off` mode hides them.

### Phase 3 — Story art + title/about (1–2 days) — 🟡 partial

- ✅ Render `node.image` above narration, capped at 12 rows.
- ⬜ Add story cover support to the story-select/continue screen.
- ⬜ Add logo support for title/about only if a good half-cell asset exists.
- ✅ Checked narrow widths via existing layout tests; add more image-specific
  narrow-width assertions when assets exist.

**Remaining exit:** a real story asset should be added and checked at 80×24 and
narrow widths; title/about are optional.

### Phase 4 — Optional native backend (1–2 days) — ✅ complete

- Added `textual-image[textual]>=0.14.4` + `pillow>=12,<14`.
- `terma.app.media.configure_image_backend()` probes once in `main()` before
  `TermAApp.run()`, using `textual-image`'s real Kitty/Sixel capability query.
- Native Sixel/TGP is used automatically when detected; `image_backend` /
  `TERMA_IMAGE_BACKEND` / `--image-backend` can force `blocks`, `native`,
  `tgp` or `sixel`.
- Story illustrations use native graphics; item icons always use block art.
- Block fallback now pre-scales large art with LANCZOS (sprites still use
  NEAREST) so downscaled art is less noisy.
- `SixelOptions` tuning is still available for later if palette quality needs it.

**Exit:** native images render in a supported terminal; unsupported terminals
fall back to half-cell/Unicode/rich-pixels without a traceback.

### Phase 5 — Combat + polish (later)

- Enemy portraits, player avatar, victory/defeat art.
- Pre-render common sprites at build time if startup cost matters.
- Update README, plan status, and screenshots.

---

## 11. Tests

Implemented in `tests/test_images.py`:

- resolver order, missing files, and paths outside `assets/images`
- aspect-ratio fitting
- `show_images` / `TERMA_IMAGES` switches
- `Picture` mount, render, and alt-text fallback
- inventory icon with the setting on/off
- story-node illustration
- settings round-trip for `show_images`

The image tests use `rich-pixels` only, so CI never probes for Sixel/TGP. A
future native-backend test must force `TERMA_IMAGES=off` or a headless fallback.

---

## 12. Risks and mitigations

| Risk | Mitigation |
|---|---|
| `textual-image` 0.14.4 breaks with Pillow 11.x | Pin `pillow>=12` when adding it, or defer the native backend. |
| Import-time terminal probe hangs or consumes input | Probe once in `main()` before Textual starts; 2 s timeout; skip in `off` mode and tests. |
| Sixel corrupts layout inside `VerticalScroll` | Use native images only in fixed panes; use `rich-pixels` inside scroll. |
| Sixel/TGP unsupported in user's terminal | Automatic fallback to half-cell → Unicode → `rich-pixels` → alt text. |
| 16×16 sprites blur when scaled | Use `rich-pixels` nearest-neighbour, or pre-scale with `NEAREST`. |
| Large art blocks the event loop | Worker-thread decode, LRU cache, resize-only rendering. |
| Windows file locks | Close PIL images promptly; cache bytes/data, not open handles. |
| Scope creep into a full image manager | Ship icons first; story art second; native mode last. |

---

## 13. Open questions

1. ~~Is native Sixel/TGP quality worth the `pillow>=12` bump?~~ Yes: detailed
   scene art (e.g. `a.png`, a 1280² ~256²-grid illustration) is unreadable at
   the 36×36 pixels a half-cell widget can hold, so native graphics is required
   for scene art.
2. Should story art be inline above narration, or toggled with a key to keep the
   reading column clean?
3. Where do new art assets come from, and what is the canonical size/aspect
   ratio (e.g. 32×32 sprites, 16:9 scene art)?
4. Should missing images be silent, logged, or shown as a dim placeholder in
   debug mode?

---

## 14. Definition of done

- `show_images` / `--no-images` work, and `off` reproduces today's UI exactly.
- Item icons appear in inventory and shop; missing icons fail silently.
- A story node with `image:` renders a capped illustration; nodes without one
  are unchanged.
- No image operation blocks input or crashes on an invalid file.
- Tests pass headlessly with images disabled.
- README documents the asset layout and the two backends.

---

## 15. Next steps

The `rich-pixels` path is integrated. Remaining image work:

1. Add real item/weapon/story assets under `terma/assets/images/` (the current
   `img:` names do not all have matching files).
2. Add story-cover support to the story-select/continue screen.
3. Optionally add title/about art.
4. Only then evaluate `textual-image` + `pillow>=12` for fixed-pane native
   rendering.

Run the image tests with:

```bash
uv run pytest tests/test_images.py -q
```
