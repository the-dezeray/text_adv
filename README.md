# TermA ![License](https://img.shields.io/github/license/the-dezeray/text_adv)

![TermA](docs/assets/terma-high-resolution-logo-transparent(1).png "TermA")

**TermA (Terminal Adventure)** is a rich text-based adventure game built with Python and the Textual library. It features an interactive story system with configurable chapters, sound effects, and a modern terminal interface.

## Demo
https://github.com/the-dezeray/text_adv/blob/main/docs/assets/demo_vid.mp4

![Fight Demo](docs/assets/demo.gif "Demo")
![Fight Demo](docs/assets/fight_demo.png "Combat System Demo")

## Features

- **Textual Interface**: Restrained, keyboard-first terminal UI with a centred reading column, text choices and a status line
- **Inventory & Shop**: Inspect and use items, drop gear, and buy or sell at story shops
- **Settings**: Persisted mute, music/effects volume, read-width, vim-key and key-hint preferences
- **Configurable Story System**: YAML-based story files for easy content management
- **Chapter-based Progression**: Start from any chapter with configurable story paths
- **Sound Integration**: Background music and story-driven audio cues (can be muted)
- **Tank Mode**: Special gameplay mode for enhanced player capabilities
- **Menu System**: Optional menu interface
- **Debug Mode**: Development tools for testing and debugging

## Requirements

- **Python**: 3.13 or higher
- **UV**: Python package manager (required for dependency management)

## Installation

### 1. Clone the Repository

```bash
git clone https://github.com/the-dezeray/text_adv.git
cd text_adv
```

### 2. Install Dependencies

The project uses UV for dependency management. Install all required packages:

```bash
uv sync
```

## Usage

### Basic Game Launch

Launch the Textual app with the default story:

```bash
uv run python -m terma
```

Choose **New Game** to start from the first node, or **Continue** to resume the
most recent save recorded in `terma/assets/config/config.yaml`.

### Options

| Option | Description | Example |
|--------|-------------|---------|
| `--story` | Story YAML file from `terma/assets/stories` | `uv run python -m terma --story gemini_story.yaml` |
| `--no-images` | Disable icons and illustrations for the session | `uv run python -m terma --no-images` |
| `--image-backend` | Force an image renderer: `auto`, `blocks`, `native`, `tgp` or `sixel` | `uv run python -m terma --image-backend blocks` |

### Keys

| Key | Action |
|-----|--------|
| `Enter` / `Space` | Select a choice |
| `Esc` | Back (story → menu → title) |
| `q` / `Ctrl+Q` | Quit |
| `Ctrl+P` | Command palette |
| `i` | Open inventory |
| `s` | Open settings |
| `j` / `k` | Move choices when vim keys are enabled |
| `?` / `F1` | Key help |

In the inventory, `Enter` uses a consumable and `d` drops an item. In a shop,
`Tab` switches between buying and selling and `Enter` completes a trade.

### Configuration

The game reads its data from `terma/assets/`:

- `config/config.yaml` — game configuration, UI settings, keymaps and save indexes
- `stories/` — story YAML files (for example `gemini_story.yaml`)
- `world/` — items, weapons, entities, areas and interactions
- `saves/` — save-game YAML

## Story Format

TermA uses YAML files to define interactive stories. Here's an example of the story format:

```yaml
0:
  location: "The Brink of Awareness"
  text: "A jolt, and you're tumbling into consciousness. Your hand closes around something small and cool on the uneven ground – a [red1]Dimly Glowing Stone[/]. It offers little light, but a faint warmth. Before you can ponder its origin, the world solidifies..."
  choices:
    - text: "Open your eyes fully."
      next_node: 1
      function: "receive_item(item='sword', core=core)"

1:
  location: "The Obsidian Labyrinth - Genesis Point"
  text: "You awaken with a gasp, cold stone beneath you. Jagged obsidian walls pulse with faint, internal light, like veins of molten ore. Strange, sibilant whispers echo, too faint to discern, yet chillingly close. Where are you? How did you get here?"
  choices:
    - text: "Trace the glowing veins deeper into the rock."
      next_node: 2
      function: "apply_effect(effect='cold', duration='medium', core=core, str='you are charmed and cannot resist the cold')"
    - text: "Focus, try to understand the whispers."
      next_node: 3
      function: "skill_check(skill='hp',limit=2, core=core)"

2:
  location: "The Pulsing Vein Tunnels"
  text: "The passage narrows, the air growing warm and metallic. The glowing veins in the obsidian cast dancing shadows. Ahead, you see ancient murals etched into the walls, depicting beings of shadow and light locked in an eternal struggle."
  choices:
    - text: "Examine the murals closely."
      next_node: 4
      function: "explore(area='creek', core=core)"
    - text: "Press on, the murals are just distractions."
      next_node: 5
      function: null
```

### Story Structure

Each story node contains:
- **`location`**: The current location name
- **`text`**: The narrative text (supports Rich formatting like `[red1]text[/]`)
- **`choices`**: Array of player choices with:
  - **`text`**: Choice description
  - **`next_node`**: ID of the next story node
  - **`function`**: Optional function call (can be `null`)

## Development

### Project Structure

```
text_adv/
├── terma/
│   ├── app/        # Textual app, screens, widgets and media helpers
│   ├── core/       # Story engine, events and AI helpers
│   ├── game/       # Game session and save handling
│   ├── objects/    # Player, items, weapons and entities
│   ├── util/       # Paths, config, logging and sound helpers
│   └── assets/     # Stories, world data, saves, images and sounds
├── tests/          # Test suite
└── docs/           # Screenshots, demo media and design notes
```

### Running Tests

```bash
uv run pytest
```

## Dependencies

Key dependencies include:

- **Textual**: Terminal UI framework
- **Rich**: Terminal formatting and layout
- **PyYAML**: Story and configuration parsing
- **Pygame**: Audio support
- **textual-image / rich-pixels / Pillow**: Native and block-art image rendering
- **Google Generative AI**: Optional AI-powered content helpers

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

This project is licensed under the terms specified in the LICENSE file.

## Roadmap

### Planned Features

- [ ] Enhanced AI story generation
- [ ] More interactive NPCs
- [ ] Advanced combat system
- [x] Save/load functionality
- [ ] User-generated content support
- [ ] Multiplayer capabilities

### Current Status

- ✅ Core game engine
- ✅ Textual terminal interface
- ✅ YAML-based story system
- ✅ Inventory, shop and settings screens
- ✅ Image rendering (Sixel/TGP with block-art fallback)
- ✅ Sound integration
- ✅ Save/load
- ✅ Debug tools
- 🔄 AI generation (disabled, coming soon)

For the latest updates, check the project roadmap at [terma.com/roadmap](http://terma.com/roadmap).
