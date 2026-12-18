from terma.util.file_handler import load_yaml_file
from terma.util.paths import world_asset
from terma.util.logger import logger
from terma.ui.options import Option , ui_text_panel
from typing import TYPE_CHECKING
from terma.core.function_runner import execute_string
if TYPE_CHECKING:
    from terma.core.core import Core


def _get_node(interaction: dict, node_id) -> dict | None:
    """Look up a node in the interaction dict by its ID (str/int)."""
    if node_id in interaction:
        return interaction[node_id]
    if isinstance(node_id, int) and str(node_id) in interaction:
        return interaction[str(node_id)]
    return None


def _show_node(core: "Core", interaction: dict, node_id: str) -> None:
    """Show a dialogue node and its responses."""
    node = _get_node(interaction, node_id)
    if node is None:
        core.console.print(
            ui_text_panel(
                text=f"[red]The dialogue has no node: '{node_id}'[/red]"
            )
        )
        core.console.print(Option(text="Proceed", func=lambda: core.goto_next()))
        return

    core.console.print(ui_text_panel(text=node.get("text", "")))
    responses = node.get("responses", [])
    for response in responses:
        if not isinstance(response, dict):
            continue
        resp_text = response.get("text", "...")
        next_node = response.get("next_node")
        rfunction = response.get("function")

        if next_node and _get_node(interaction, next_node):
            callback = lambda n=next_node: _show_node(core, interaction, n)
            core.console.print(Option(text=resp_text, func=callback))
        elif rfunction:
            callback = lambda f=rfunction: execute_string(core, f)
            core.console.print(Option(text=resp_text, func=callback))
        else:
            core.console.print(Option(text=resp_text, func=lambda: core.goto_next()))


def interact(core: "Core", entity: str = "", node: str = "greeting") -> None:
    """Interact with an entity via YAML-defined dialogue."""
    interactions_dict = load_yaml_file(world_asset("interactions.yaml"))

    if interactions_dict is None:
        core.console.print(
            ui_text_panel(
                text="[red]Interactions file could not be loaded.[/red]"
            )
        )
        core.console.print(Option(text="Proceed", func=lambda: core.goto_next()))
        return

    # Case-insensitive lookup: exact key first, then lower/strip fallback
    interaction = None
    if entity in interactions_dict:
        interaction = interactions_dict[entity]
    else:
        lookup_key = entity.lower().strip() if entity else ""
        for key in interactions_dict:
            if key.lower() == lookup_key:
                interaction = interactions_dict[key]
                break

    if interaction is None or not isinstance(interaction, dict):
        core.console.print(
            ui_text_panel(
                text=f"[red]Interaction for entity '{entity}' not found in interactions.yaml.[/red]"
            )
        )
        core.console.print(Option(text="Proceed", func=lambda: core.goto_next()))
        return

    # Show the requested node
    _show_node(core, interaction, node)

        

