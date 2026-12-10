"""TermA visual system.

One centered terminal document: monospace, left-justified content inside a
narrow stage, a restrained phosphor palette, and no decorative panels.

Colour roles are deliberately narrow:

- green: player agency, focus, selection, current location, healthy state
- body grey: narration, menu labels, item text
- dim grey: metadata, hints, unselected text
- amber: gold and warnings
- red: critical state only

Cyan and blue are intentionally absent from the core UI.
"""

from __future__ import annotations

from rich.errors import MarkupError
from rich.style import Style
from rich.text import Span, Text

# -- palette -----------------------------------------------------------

BG = "#0b0f0d"
TEXT = "#c8d3ca"
DIM = "#6f7f73"
FAINT = "#35423a"
GREEN = "#5be08a"
AMBER = "#d6a545"
RED = "#d9635c"

# Exposed to Textual CSS via TermAApp.get_css_variables().
PALETTE = {
    "bg": BG,
    "text": TEXT,
    "dim": DIM,
    "faint": FAINT,
    "green": GREEN,
    "amber": AMBER,
    "red": RED,
}

# -- layout ------------------------------------------------------------

STORY_WIDTH = 76

# -- story markup ------------------------------------------------------

# Story YAML uses Rich markup. Authors reach for bright colours out of habit;
# map them onto the small role set instead of rendering a rainbow.
_COLOUR_ROLES = {
    # danger / importance
    "red": AMBER,
    "red1": AMBER,
    "bright_red": AMBER,
    "dark_red": AMBER,
    "orange1": AMBER,
    "orange_red1": AMBER,
    "yellow": AMBER,
    "yellow1": AMBER,
    "gold1": AMBER,
    # player / success
    "green": GREEN,
    "green1": GREEN,
    "bright_green": GREEN,
    "spring_green1": GREEN,
    # everything cool becomes quiet metadata
    "cyan": DIM,
    "cyan1": DIM,
    "blue": DIM,
    "blue1": DIM,
    "bright_blue": DIM,
    "magenta": DIM,
    "magenta1": DIM,
}

_EMPHASIS = ("bold", "italic", "underline", "strike", "dim")


def _remap_style(style: str) -> str:
    """Reduce an author's Rich style to the TermA role set."""
    parsed = Style.parse(style)
    parts = [name for name in _EMPHASIS if getattr(parsed, name, False)]
    if parsed.color is not None:
        mapped = _COLOUR_ROLES.get((parsed.color.name or "").lower())
        if mapped:
            parts.append(mapped)
    return " ".join(parts)


def story_text(markup: str) -> Text:
    """Parse story markup and keep only palette colours and emphasis."""
    try:
        text = Text.from_markup(markup)
    except MarkupError:
        return Text(markup)
    text.spans[:] = [
        Span(span.start, span.end, _remap_style(span.style)) for span in text.spans
    ]
    return text


def key_hint(keys: str, action: str) -> Text:
    """Build one dim key hint, e.g. ``esc`` ``menu``."""
    line = Text()
    line.append(keys, style=DIM)
    line.append(" ", style=DIM)
    line.append(action, style=DIM)
    return line


def clip(text: str, width: int) -> str:
    """Truncate text to a single terminal row."""
    if width <= 0:
        return ""
    if len(text) <= width:
        return text
    if width == 1:
        return text[:1]
    return text[: width - 1] + "~"


def hints(*pairs: tuple[str, str]) -> Text:
    """Join key hints with a quiet separator."""
    line = Text()
    for index, (keys, action) in enumerate(pairs):
        if index:
            line.append("   ", style=FAINT)
        line.append_text(key_hint(keys, action))
    return line
