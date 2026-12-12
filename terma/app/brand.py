"""Shared ASCII wordmark for the TermA presentation layer.

The wordmark is the original figlet output the game used for its menu,
generated with ``art.text2art("TERMA", font="tarty2")``.  Keeping the
rendered text here means the splash, menu, and about screen share one
source without importing the optional art renderer at startup.
"""

from __future__ import annotations

WORDMARK = """\
 ▀█▀ █▀▀ █▀█ █▀▄▀█ ▄▀█
  █  ██▄ █▀▄ █ ▀ █ █▀█"""
