"""Thin wrapper over Textual's OptionList for story choices."""

from __future__ import annotations

from textual.widgets import OptionList
from textual.widgets.option_list import Option


class ChoiceList(OptionList):
    """OptionList that can be repopulated from a list of choice strings."""

    def set_choices(self, choices: list[str]) -> None:
        self.clear_options()
        if not choices:
            self.disabled = True
            return
        self.disabled = False
        self.add_options(
            [Option(text, id=str(index)) for index, text in enumerate(choices)]
        )
        self.highlighted = 0
