from pathlib import Path
from typing import TYPE_CHECKING, List

from terma.ui.layouts.factory import LayoutType
from terma.ui.options import MinimalMenuOption, StoryTextOption
from terma.ui.window import window
from terma.util.paths import asset

if TYPE_CHECKING:
    from terma.core.core import Core


@window
def show_story_selection_menu(core: "Core"):
    console = core.console

    def get_user_stories() -> List[str]:
        stories_dir = asset("stories")
        if not stories_dir.exists():
            return []
        files = [p for p in stories_dir.iterdir() if p.is_file() and p.suffix.lower() in (".yaml", ".yml")]
        files.sort(key=lambda p: p.name.lower())
        return [p.name for p in files]

    def start_story(file_name: str) -> None:
        loaded = core.game_engine.load_story_file(file_name, current_node="0")
        if not loaded:
            console.clear_display()
            console.print(f"Could not load story: {file_name}")
            console.print(
                MinimalMenuOption(
                    text="Back",
                    func=lambda: core.console.back(),
                    next_node=None,
                    type="menu",
                    selected=True,
                )
            )
            return

        core.menu = False
        core.console.clear_display()
        core.console._transtion_layout(LayoutType.IN_GAME)

    stories = get_user_stories()
    menu = []

    if not stories:
        menu.append(
            MinimalMenuOption(
                text="No stories found in assets/stories",
                func=lambda: None,
                next_node=None,
                type="menu",
                selectable=False,
            )
        )
    else:
        for story_file in stories:
            label = Path(story_file).stem.replace("_", " ").replace("-", " ").strip() or story_file
            menu.append(
                StoryTextOption(
                    text=label,
                    func=lambda file_name=story_file: start_story(file_name),
                    next_node=None,
                    type="menu",
                )
            )

    menu.append(
        MinimalMenuOption(
            text="Back",
            func=lambda: core.console.back(),
            next_node=None,
            type="menu",
        )
    )

    for option in menu:
        if getattr(option, "selectable", True):
            option.selected = True
            break

    console.clear_display()
    console.print(menu)
