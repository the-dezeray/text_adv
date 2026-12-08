"""Temporary Phase 0 compatibility spike for Textual + textualeffects + TTE.

Run interactively::

    uv run python -m terma.app.spike

Run the benchmark suite (headless)::

    uv run python -m terma.app.spike --bench

Use the upstream ``Text.from_ansi`` renderer instead of the direct renderer::

    uv run python -m terma.app.spike --ansi

Check that every effect exposed by textualeffects can initialize on the
installed TTE version::

    uv run python -m terma.app.spike --check-effects

This module is temporary and is deleted in Phase 6.
"""

from __future__ import annotations

import argparse
import asyncio
import statistics
import time
from dataclasses import dataclass, field

from rich.text import Text
from textual import on
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.color import Color
from textual.containers import Vertical
from textual.content import Content, Span
from textual.style import Style
from textual.widgets import Static

from textualeffects.effects import effects
from textualeffects.widgets import EffectLabel

SPIKE_TEXT = "TermA"
FPS = 30
BENCH_WIDTH = 70
BENCH_HEIGHT = 15

BENCH_LINES = [
    "The old road bends west beneath a sky the colour of wet slate.",
    "Somewhere past the ridge a bell is ringing, slow and out of tune.",
    "You have walked since dawn. Your boots are heavy with river clay.",
    "A crow watches from the milestone and does not move when you pass.",
    "The inn ahead has one lit window and a door that hangs crooked.",
    "Smoke rises from its chimney, thin and grey against the rain.",
    "You can hear voices inside, low and careful, and the clink of cups.",
    "On the step a cat is sleeping with its tail wrapped over its nose.",
    "A sign above the door reads: THE HOLLOW CROWN - ROOMS TO LET.",
    "The paint is peeling, but someone has scrubbed the brass handle.",
    "Your pack shifts on your shoulder. The road behind you is empty.",
    "Ahead, the road continues into the dark line of the pines.",
    "You could go in, or keep walking while there is still light.",
    "The rain is getting heavier. The lit window looks warm.",
    "Whatever you decide, the evening is already closing in around you.",
]


def bench_text() -> str:
    """Return exactly BENCH_HEIGHT lines of BENCH_WIDTH characters."""
    lines: list[str] = []
    for line in BENCH_LINES[:BENCH_HEIGHT]:
        lines.append((line + " " * BENCH_WIDTH)[:BENCH_WIDTH])
    return "\n".join(lines)


@dataclass
class Timing:
    """Small timing summary in milliseconds."""

    count: int
    mean: float
    p50: float
    p95: float
    maximum: float
    total: float

    @classmethod
    def from_seconds(cls, samples: list[float]) -> Timing:
        if not samples:
            return cls(0, 0.0, 0.0, 0.0, 0.0, 0.0)
        ms = sorted(value * 1000 for value in samples)
        return cls(
            count=len(ms),
            mean=statistics.fmean(ms),
            p50=_percentile(ms, 0.50),
            p95=_percentile(ms, 0.95),
            maximum=ms[-1],
            total=sum(ms),
        )

    def format(self, label: str) -> str:
        return (
            f"{label:<22} n={self.count:<5} mean={self.mean:7.2f}ms "
            f"p50={self.p50:7.2f}ms p95={self.p95:7.2f}ms max={self.maximum:7.2f}ms"
        )


def _percentile(sorted_values: list[float], fraction: float) -> float:
    if not sorted_values:
        return 0.0
    index = min(len(sorted_values) - 1, max(0, round(fraction * (len(sorted_values) - 1))))
    return sorted_values[index]


@dataclass
class EffectStats:
    name: str
    frames: int = 0
    generation: list[float] = field(default_factory=list)
    parse: list[float] = field(default_factory=list)
    update: list[float] = field(default_factory=list)
    frame_length: list[int] = field(default_factory=list)
    elapsed: float = 0.0
    error: str | None = None


_STYLE_CACHE: dict[tuple, Style] = {}


def _color_from_code(code: str | int | None) -> Color | None:
    if code is None:
        return None
    if isinstance(code, int):
        return Color.from_ansi(code)
    return Color.parse(f"#{code}")


def _style_from_visual(visual) -> Style:
    key = (
        visual._fg_color_code,
        visual._bg_color_code,
        visual.bold,
        visual.dim,
        visual.italic,
        visual.underline,
        visual.reverse,
        visual.strike,
    )
    style = _STYLE_CACHE.get(key)
    if style is None:
        style = Style(
            foreground=_color_from_code(visual._fg_color_code),
            background=_color_from_code(visual._bg_color_code),
            bold=visual.bold,
            dim=visual.dim,
            italic=visual.italic,
            underline=visual.underline,
            reverse=visual.reverse,
            strike=visual.strike,
        )
        _STYLE_CACHE[key] = style
    return style


def render_terminal_content(terminal) -> Content:
    """Convert TTE's current terminal state directly to Textual Content.

    This avoids ``Text.from_ansi`` on ~17 KB of per-character truecolor ANSI.
    It reads the same ``CharacterVisual`` objects TTE would serialize.
    """
    width = terminal.visible_right
    height = terminal.visible_top
    cells: list[list[tuple[str, Style | None]]] = [
        [(" ", None) for _ in range(width)] for _ in range(height)
    ]
    for character in sorted(terminal._visible_characters, key=lambda c: c.layer):
        row = character.motion.current_coord.row + terminal.canvas_row_offset
        column = character.motion.current_coord.column + terminal.canvas_column_offset
        if (
            terminal.visible_bottom <= row <= terminal.visible_top
            and terminal.visible_left <= column <= terminal.visible_right
        ):
            visual = character.animation.current_character_visual
            cells[row - 1][column - 1] = (visual.symbol, _style_from_visual(visual))

    parts: list[str] = []
    spans: list[Span] = []
    offset = 0
    for row_index, row in enumerate(cells):
        if row_index:
            parts.append("\n")
            offset += 1
        run_start = offset
        run_style: Style | None = None
        run: list[str] = []
        for symbol, style in row:
            if style != run_style and run:
                text = "".join(run)
                parts.append(text)
                if run_style is not None:
                    spans.append(Span(run_start, run_start + len(text), run_style))
                offset += len(text)
                run_start = offset
                run = []
            run_style = style
            run.append(symbol)
        if run:
            text = "".join(run)
            parts.append(text)
            if run_style is not None:
                spans.append(Span(run_start, run_start + len(text), run_style))
            offset += len(text)
    return Content("".join(parts), spans=spans)


def _drain_final_frame(iterator, fast: bool) -> Content | Text | None:
    """Consume the rest of an effect and render its final frame.

    Runs in a worker thread so the synchronous TTE drain never blocks the
    Textual event loop.
    """
    last: str | None = None
    try:
        for frame in iterator:
            last = frame
    except Exception:
        return None
    if last is None:
        return None
    if fast:
        return render_terminal_content(iterator.terminal)
    return Text.from_ansi(last)


class SpikeEffectLabel(EffectLabel):
    """EffectLabel with the Phase 2 fixes applied, so the spike measures the
    approach we actually intend to ship."""

    FPS = FPS

    def __init__(
        self,
        text: str = SPIKE_TEXT,
        effect: str = "Beams",
        config: dict | None = None,
        animate: bool = True,
        fast: bool = True,
    ) -> None:
        super().__init__(text, effect, config or {})
        # The upstream widget sizes itself to the longest input line. Use the
        # widget's own content region instead.
        self.styles.width = BENCH_WIDTH
        self.styles.height = BENCH_HEIGHT
        self._skip = False
        self._playing = False
        self.animate = animate
        self.fast = fast
        self._worker = None
        self.stats = EffectStats(name=effect)

    # -- public API -----------------------------------------------------

    def play(
        self,
        text: str | None = None,
        effect: str | None = None,
        config: dict | None = None,
    ) -> None:
        if text is not None:
            self.text = text
        if effect is not None:
            self.effect = effect
        if config is not None:
            self.config = config
        self._skip = False
        self.stats = EffectStats(name=self.effect)
        self._worker = self.run_worker(
            self._run(), exclusive=True, group="spike-effect"
        )

    def skip(self) -> None:
        if self._playing:
            self._skip = True

    def cancel(self) -> None:
        if self._worker is not None:
            self._worker.cancel()

    # -- internals ------------------------------------------------------

    async def run_effect(self) -> None:
        """Textual dispatches handlers from every class in the MRO, so
        EffectLabel.on_mount will always call this method. Override it here
        rather than defining another on_mount (which would run twice)."""
        if self.animate:
            await self._run()
        else:
            self.update("Animation disabled (baseline mode)")

    async def _run(self) -> None:
        self._playing = True
        stats = self.stats
        started = time.perf_counter()

        # TTE raises EmptyInputError for empty input; fall back to a blank label.
        if not self.text.strip():
            self.update("")
            self._playing = False
            self.post_message(EffectLabel.EffectFinished(self.effect))
            return

        try:
            effect = effects[self.effect](self.text)
        except Exception as exc:  # pragma: no cover - diagnostic path
            stats.error = f"{type(exc).__name__}: {exc}"
            self.update(Text(f"Effect init failed: {stats.error}", style="bold red"))
            self._playing = False
            self.post_message(EffectLabel.EffectFinished(self.effect))
            return

        terminal = effect.terminal_config
        # Never let TTE sleep inside Textual's event loop.
        terminal.frame_rate = 0
        terminal.wrap_text = True
        terminal.ignore_terminal_dimensions = True
        terminal.canvas_width = max(20, self.size.width or BENCH_WIDTH)
        terminal.canvas_height = max(5, self.size.height or BENCH_HEIGHT)

        for key, value in self.config.items():
            if hasattr(effect.effect_config, key):
                try:
                    setattr(effect.effect_config, key, value)
                except Exception as exc:  # pragma: no cover - diagnostic path
                    stats.error = f"config {key!r}: {type(exc).__name__}: {exc}"

        iterator = iter(effect)
        frame_budget = 1 / self.FPS
        next_frame_at = time.perf_counter()
        skipped = False
        while True:
            t0 = time.perf_counter()
            try:
                frame = next(iterator)
            except StopIteration:
                break
            t1 = time.perf_counter()

            if self.fast:
                display = render_terminal_content(iterator.terminal)
            else:
                display = Text.from_ansi(frame)
            t2 = time.perf_counter()

            self.update(display, layout=False)
            t3 = time.perf_counter()

            stats.frames += 1
            stats.generation.append(t1 - t0)
            stats.parse.append(t2 - t1)
            stats.update.append(t3 - t2)
            stats.frame_length.append(len(frame))

            if self._skip:
                skipped = True
                break

            # Pace against absolute deadlines so render cost doesn't stack on
            # top of the full frame interval (important on Windows, where the
            # timer granularity is ~15.6 ms).
            next_frame_at += frame_budget
            now = time.perf_counter()
            if now - next_frame_at > frame_budget:
                # We are badly behind (long render / GC); don't try to catch up
                # in a tight loop.
                next_frame_at = now
            delay = next_frame_at - now
            # Always yield (sleep(0) when behind) so Textual can process input
            # and timers even when rendering is slower than the target FPS.
            await asyncio.sleep(max(0.0, delay))

        if skipped:
            # Show the finished text immediately. Draining the remaining
            # frames inline would stall input for hundreds of milliseconds;
            # callers that need TTE's exact final colours can use
            # ``render_final_frame()`` off the event loop.
            self.update(Content.from_markup(self.text), layout=False)

        stats.elapsed = time.perf_counter() - started
        self._playing = False
        self.post_message(EffectLabel.EffectFinished(self.effect))

    @classmethod
    def render_final_frame(
        cls,
        text: str,
        effect: str = "Beams",
        config: dict | None = None,
        fast: bool = True,
    ) -> Content | Text:
        """Build the final frame without animating (used by tests / --no-anim)."""
        if not text.strip():
            return Content("")
        instance = effects[effect](text)
        terminal = instance.terminal_config
        terminal.frame_rate = 0
        terminal.wrap_text = True
        terminal.ignore_terminal_dimensions = True
        terminal.canvas_width = max(20, BENCH_WIDTH)
        terminal.canvas_height = max(5, BENCH_HEIGHT)
        for key, value in (config or {}).items():
            if hasattr(instance.effect_config, key):
                setattr(instance.effect_config, key, value)
        final = _drain_final_frame(iter(instance), fast)
        if final is None:
            return Content.from_markup(text)
        return final


class SpikeApp(App[None]):
    """Minimal app that proves a TTE effect can run inside Textual."""

    CSS = """
    Screen {
        align: center middle;
    }

    #frame {
        width: 74;
        height: 19;
        border: round $accent;
        padding: 1;
    }

    SpikeEffectLabel {
        width: 70;
        height: 15;
    }

    #hint {
        dock: bottom;
        height: 1;
        padding: 0 1;
        color: $text-muted;
    }
    """

    BINDINGS = [
        Binding("escape", "quit", "Quit"),
        Binding("q", "quit", "Quit"),
        Binding("enter", "skip", "Skip"),
        Binding("space", "skip", "Skip"),
        Binding("r", "replay", "Replay"),
    ]

    def __init__(
        self,
        animate: bool = True,
        text: str = SPIKE_TEXT,
        effect: str = "Beams",
        fast: bool = True,
    ):
        super().__init__()
        self.animate = animate
        self.spike_text = text
        self.spike_effect = effect
        self.fast = fast
        self.quit_called_at: float | None = None
        self.loop_gaps: list[float] = []
        self._last_loop_tick: float | None = None
        self._sampling = True

    def compose(self) -> ComposeResult:
        with Vertical(id="frame"):
            yield SpikeEffectLabel(
                self.spike_text,
                self.spike_effect,
                animate=self.animate,
                fast=self.fast,
            )
        yield Static(
            "ESC quit  |  Enter skip  |  R replay",
            id="hint",
        )

    def on_mount(self) -> None:
        self.set_interval(0.02, self._sample_loop)
        if not self.animate:
            label = self.query_one(SpikeEffectLabel)
            label.update("Animation disabled (baseline mode)")

    def _sample_loop(self) -> None:
        now = time.perf_counter()
        if self._sampling and self._last_loop_tick is not None:
            self.loop_gaps.append(now - self._last_loop_tick)
        self._last_loop_tick = now

    def reset_loop_sampling(self) -> None:
        self.loop_gaps.clear()
        self._last_loop_tick = None

    def action_skip(self) -> None:
        self.query_one(SpikeEffectLabel).skip()

    def action_replay(self) -> None:
        self.query_one(SpikeEffectLabel).play()

    async def action_quit(self) -> None:
        self.quit_called_at = time.perf_counter()
        await super().action_quit()

    @on(EffectLabel.EffectFinished)
    def show_stats(self, message: EffectLabel.EffectFinished) -> None:
        label = self.query_one(SpikeEffectLabel)
        stats = label.stats
        if stats.error:
            summary = f"{message.effect}: {stats.error}"
        else:
            generation = Timing.from_seconds(stats.generation)
            parse = Timing.from_seconds(stats.parse)
            renderer = "direct" if label.fast else "ANSI"
            summary = (
                f"{message.effect}: {stats.frames} frames in {stats.elapsed:.2f}s | "
                f"TTE gen {generation.mean:.2f}ms p95 {generation.p95:.2f}ms | "
                f"{renderer} render {parse.mean:.2f}ms p95 {parse.p95:.2f}ms"
            )
        self.query_one("#hint", Static).update(summary)


# ---------------------------------------------------------------------------
# Headless benchmarks
# ---------------------------------------------------------------------------


def make_ansi_frame(width: int = BENCH_WIDTH, height: int = BENCH_HEIGHT) -> str:
    """Build a colourful 70x15 ANSI frame similar to a TTE output frame."""
    lines: list[str] = []
    for y in range(height):
        parts: list[str] = []
        for x in range(width):
            r = (x * 5 + y * 11) % 256
            g = (x * 3 + y * 17) % 256
            b = (x * 7 + y * 2) % 256
            char = chr(33 + ((x * 13 + y * 7) % 90))
            parts.append(f"\x1b[38;2;{r};{g};{b}m{char}")
        parts.append("\x1b[0m")
        lines.append("".join(parts))
    return "\n".join(lines)


def bench_from_ansi(width: int = BENCH_WIDTH, height: int = BENCH_HEIGHT, frames: int = 300) -> Timing:
    frame = make_ansi_frame(width, height)
    for _ in range(5):
        Text.from_ansi(frame)
    samples: list[float] = []
    for _ in range(frames):
        started = time.perf_counter()
        Text.from_ansi(frame)
        samples.append(time.perf_counter() - started)
    return Timing.from_seconds(samples)


def bench_effect(
    text: str,
    effect_name: str = "Beams",
    width: int = BENCH_WIDTH,
    height: int = BENCH_HEIGHT,
    max_frames: int = 600,
    fast: bool = True,
) -> EffectStats:
    stats = EffectStats(name=effect_name)
    try:
        effect = effects[effect_name](text)
    except Exception as exc:
        stats.error = f"{type(exc).__name__}: {exc}"
        return stats

    terminal = effect.terminal_config
    terminal.frame_rate = 0
    terminal.wrap_text = True
    terminal.ignore_terminal_dimensions = True
    terminal.canvas_width = width
    terminal.canvas_height = height

    started = time.perf_counter()
    iterator = iter(effect)
    while stats.frames < max_frames:
        t0 = time.perf_counter()
        try:
            frame = next(iterator)
        except StopIteration:
            break
        t1 = time.perf_counter()
        try:
            if fast:
                render_terminal_content(iterator.terminal)
            else:
                Text.from_ansi(frame)
        except Exception as exc:
            renderer = "direct render" if fast else "Text.from_ansi"
            stats.error = f"{renderer}: {type(exc).__name__}: {exc}"
            break
        t2 = time.perf_counter()
        stats.frames += 1
        stats.generation.append(t1 - t0)
        stats.parse.append(t2 - t1)
        stats.frame_length.append(len(frame))
    stats.elapsed = time.perf_counter() - started
    return stats


def check_effects() -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """Probe every discovered effect with normal and short input.

    Returns ``(normal_failures, short_failures)``. Effects that raise
    ``StopIteration`` on their first frame for a short string are recorded as
    short-input limitations rather than hard failures.
    """
    normal_failures: list[tuple[str, str]] = []
    short_failures: list[tuple[str, str]] = []

    def probe(name: str, text: str) -> str | None:
        effect = effects[name](text)
        terminal = effect.terminal_config
        terminal.frame_rate = 0
        terminal.wrap_text = True
        terminal.ignore_terminal_dimensions = True
        terminal.canvas_width = 20
        terminal.canvas_height = 5
        iterator = iter(effect)
        try:
            frame = next(iterator)
        except StopIteration:
            return "no frames"
        if not isinstance(frame, str):
            return f"frame is {type(frame).__name__}, not str"
        render_terminal_content(iterator.terminal)
        return None

    for name in sorted(effects):
        try:
            problem = probe(name, bench_text())
        except Exception as exc:
            problem = f"{type(exc).__name__}: {exc}"
        if problem:
            normal_failures.append((name, problem))

        try:
            problem = probe(name, SPIKE_TEXT)
        except Exception as exc:
            problem = f"{type(exc).__name__}: {exc}"
        if problem:
            short_failures.append((name, problem))

    return normal_failures, short_failures


async def measure_loop_lag(
    animate: bool, text: str, fast: bool = True, seconds: float = 2.0
) -> tuple[Timing, int]:
    # Start the app idle, then start the effect *after* run_test has yielded.
    # run_test's setup waits for the screen to be idle, which never happens
    # while an effect is refreshing the screen.
    app = SpikeApp(animate=False, text=text, fast=fast)
    effect_frames = 0
    async with app.run_test(size=(100, 30)):
        label = app.query_one(SpikeEffectLabel)
        if animate:
            label.play()
        await asyncio.sleep(0.2)
        app.reset_loop_sampling()
        await asyncio.sleep(seconds)
        effect_frames = label.stats.frames
        app._sampling = False
        label.cancel()
    return Timing.from_seconds(app.loop_gaps), effect_frames


async def measure_escape_latency(text: str, fast: bool = True) -> float | None:
    app = SpikeApp(animate=False, text=text, fast=fast)
    pressed_at: float | None = None
    try:
        async with app.run_test(size=(100, 30)) as pilot:
            app.query_one(SpikeEffectLabel).play()
            await asyncio.sleep(0.35)
            pressed_at = time.perf_counter()
            await pilot.press("escape")
    except Exception:
        # Some Textual versions tear the run_test context down abruptly on exit.
        pass
    if app.quit_called_at is None or pressed_at is None:
        return None
    return (app.quit_called_at - pressed_at) * 1000


async def run_benchmarks() -> None:
    import textual
    from importlib.metadata import version

    print("=" * 78)
    print("TermA Textual/TTE Phase 0 benchmark")
    print("=" * 78)
    print(f"python      : {__import__('sys').version.split()[0]}")
    print(f"textual     : {textual.__version__}")
    print(f"textualeffects: {version('textualeffects')}")
    print(f"terminaltexteffects: {version('terminaltexteffects')}")
    print(f"rich        : {version('rich')}")
    print(f"effects discovered: {len(effects)}")
    print()

    ansi = bench_from_ansi()
    print(ansi.format("Text.from_ansi 70x15"))

    for fast, label in ((False, "ANSI"), (True, "direct")):
        print(f"-- Beams, {label} renderer --")
        effect_stats = bench_effect(bench_text(), "Beams", fast=fast)
        if effect_stats.error:
            print(f"Beams/{label} effect failed: {effect_stats.error}")
            continue
        gen = Timing.from_seconds(effect_stats.generation)
        parse = Timing.from_seconds(effect_stats.parse)
        total = Timing.from_seconds(
            [g + p for g, p in zip(effect_stats.generation, effect_stats.parse)]
        )
        print(gen.format(f"TTE gen ({label})"))
        print(parse.format(f"TTE render ({label})"))
        print(total.format(f"TTE total ({label})"))
        print(
            f"Beams/{label}: {effect_stats.frames} frames, "
            f"{effect_stats.elapsed:.2f}s to generate, "
            f"{effect_stats.frames / FPS:.2f}s at {FPS} FPS, "
            f"avg ANSI length {statistics.fmean(effect_stats.frame_length):.0f} chars"
        )
    print()

    print("-- per-effect render cost (direct, first 60 frames) --")
    for effect_name in (
        "Print",
        "Decrypt",
        "Slide",
        "Wipe",
        "Burn",
        "Fireworks",
        "Unstable",
        "Expand",
        "ErrorCorrect",
        "BinaryPath",
    ):
        sample = bench_effect(bench_text(), effect_name, fast=True, max_frames=60)
        if sample.error:
            print(f"  {effect_name:<14} FAIL {sample.error}")
            continue
        gen = Timing.from_seconds(sample.generation)
        render = Timing.from_seconds(sample.parse)
        print(
            f"  {effect_name:<14} gen {gen.mean:6.2f}ms  render {render.mean:6.2f}ms  "
            f"frames {sample.frames}"
        )
    print()

    baseline, _ = await measure_loop_lag(False, bench_text())
    during_ansi, frames_ansi = await measure_loop_lag(True, bench_text(), fast=False)
    during_direct, frames_direct = await measure_loop_lag(True, bench_text(), fast=True)
    print(baseline.format("loop lag baseline"))
    print(during_ansi.format("loop lag Beams/ANSI"))
    print(during_direct.format("loop lag Beams/direct"))
    print(f"frames observed: ANSI={frames_ansi}, direct={frames_direct}")
    print()

    for fast, label in ((False, "ANSI"), (True, "direct")):
        latency = await measure_escape_latency(bench_text(), fast=fast)
        if latency is None:
            print(f"ESC latency ({label}): could not measure (app did not report quit)")
        else:
            print(f"ESC latency ({label}): {latency:.2f}ms")

    normal_failures, short_failures = check_effects()
    print()
    print(
        f"effect compatibility (70x15 text): "
        f"{len(effects) - len(normal_failures)}/{len(effects)} OK"
    )
    for name, error in normal_failures:
        print(f"  FAIL {name}: {error}")
    print(
        f"short-input compatibility (5 chars): "
        f"{len(effects) - len(short_failures)}/{len(effects)} OK"
    )
    for name, error in short_failures:
        print(f"  SHORT {name}: {error}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bench", action="store_true", help="run headless benchmark suite")
    parser.add_argument("--check-effects", action="store_true", help="probe every TTE effect")
    parser.add_argument("--effect", default="Beams", help="effect for the interactive spike")
    parser.add_argument("--text", default=SPIKE_TEXT, help="text for the interactive spike")
    parser.add_argument(
        "--ansi",
        action="store_true",
        help="use Text.from_ansi instead of the direct TTE-visual renderer",
    )
    args = parser.parse_args()

    if args.check_effects:
        normal_failures, short_failures = check_effects()
        print(
            f"70x15 text: {len(effects) - len(normal_failures)}/{len(effects)} OK"
        )
        for name, error in normal_failures:
            print(f"  FAIL {name}: {error}")
        print(
            f"5-char text: {len(effects) - len(short_failures)}/{len(effects)} OK"
        )
        for name, error in short_failures:
            print(f"  SHORT {name}: {error}")
        return

    if args.bench:
        asyncio.run(run_benchmarks())
        return

    SpikeApp(text=args.text, effect=args.effect, fast=not args.ansi).run()


if __name__ == "__main__":
    main()
