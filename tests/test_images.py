"""Image resolution, rendering, and screen integration tests."""

from __future__ import annotations

import asyncio
from pathlib import Path

from PIL import Image
from textual.app import App

import terma.app.media as media
from terma.app.app import TermAApp
from terma.app.screens.inventory import InventoryScreen
from terma.app.screens.story import StoryScreen
from terma.app.settings import load_settings, save_settings
from terma.app.widgets.picture import Icon, Picture
from terma.game.session import GameSession
from terma.objects.item import Item
from terma.objects.weapon import WeaponItem
from terma.util.file_handler import load_yaml_file, write_yaml_file


def _write_png(path: Path, size: tuple[int, int] = (16, 16)) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", size, (90, 200, 120, 255)).save(path)


def test_resolve_image_prefers_kind_directory(tmp_path, monkeypatch):
    image_path = tmp_path / "items" / "potion.png"
    _write_png(image_path)
    monkeypatch.setattr(media, "IMAGE_ROOT", tmp_path)
    media.clear_cache()

    assert media.resolve_image("potion", kind="items") == image_path.resolve()
    assert media.resolve_image("missing", kind="items") is None


def test_resolve_image_rejects_paths_outside_the_asset_tree(tmp_path, monkeypatch):
    root = tmp_path / "images"
    outside = tmp_path / "outside.png"
    _write_png(outside)
    root.mkdir()
    monkeypatch.setattr(media, "IMAGE_ROOT", root)
    media.clear_cache()

    assert media.resolve_image(outside) is None


def test_fit_cells_preserves_image_aspect(tmp_path):
    path = tmp_path / "art.png"
    _write_png(path, (100, 50))

    # 2:1 pixels fill 40 x 10 cells because a cell is about 2x as tall as wide.
    assert media.fit_cells(path, 40, 10) == (40, 10)


def test_weapon_keeps_its_image_id():
    weapon = WeaponItem(name="test blade", damage=1, img="icon1")
    assert media.item_image_source(weapon) == ("icon1", "weapons")


def test_images_enabled_respects_setting_and_environment(monkeypatch):
    monkeypatch.delenv("TERMA_IMAGES", raising=False)
    assert media.images_enabled({"show_images": True}) is True
    assert media.images_enabled({"show_images": False}) is False

    monkeypatch.setenv("TERMA_IMAGES", "off")
    assert media.images_enabled({"show_images": True}) is False


def test_picture_renders_an_image_and_falls_back_to_alt_text(monkeypatch):
    monkeypatch.delenv("TERMA_IMAGES", raising=False)

    async def run() -> None:
        app = App()
        async with app.run_test(size=(80, 24)) as pilot:
            picture = Picture("icon1", cells=(16, 8), id="picture")
            await app.screen.mount(picture)
            await pilot.pause(0.2)

            assert picture.display is True
            assert picture.styles.width.value == 16
            assert picture.styles.height.value == 8
            assert type(picture.visual).__name__ == "RichVisual"

            missing = Picture(
                "not-a-real-image",
                cells=(16, 8),
                alt="missing illustration",
                id="missing",
            )
            await app.screen.mount(missing)
            await pilot.pause(0.2)
            assert missing.display is True
            assert "missing illustration" in missing.visual.plain

    asyncio.run(run())


def test_inventory_icon_follows_images_setting(monkeypatch):
    monkeypatch.delenv("TERMA_IMAGES", raising=False)
    monkeypatch.setattr("terma.app.app.save_settings", lambda settings: None)

    async def run() -> None:
        app = TermAApp()
        async with app.run_test(size=(80, 24)) as pilot:
            session = GameSession()
            session.start_new()
            item = Item(
                name="test icon",
                type="consumable",
                amount=1,
                description="A test item with an icon.",
                img="icon1",
            )
            session.player.inventory.add(item)
            app.push_screen(InventoryScreen(session))
            await pilot.pause(0.2)

            screen = app.screen
            assert isinstance(screen, InventoryScreen)
            screen._selected = session.player.inventory.items.index(item)
            screen._refresh_view()
            await pilot.pause(0.1)
            icon = screen.query_one("#inventory-icon", Icon)
            assert icon.display is True

            app.settings["show_images"] = False
            screen._refresh_view()
            await pilot.pause(0.1)
            assert icon.display is False

    asyncio.run(run())


def test_story_image_is_rendered_for_a_node(monkeypatch):
    monkeypatch.delenv("TERMA_IMAGES", raising=False)

    async def run() -> None:
        app = TermAApp()
        async with app.run_test(size=(80, 24)) as pilot:
            session = GameSession()
            session.start_new()
            node = session.node
            assert node is not None
            node.image = "sdf"
            node.image_alt = "A dark hall"

            app.push_screen(StoryScreen(session))
            await pilot.pause(0.3)

            screen = app.screen
            assert isinstance(screen, StoryScreen)
            image = screen.query_one("#story-image", Picture)
            assert image.display is True
            assert image.styles.width.value > 0

    asyncio.run(run())


def test_configure_image_backend_can_be_turned_off(monkeypatch):
    monkeypatch.setenv("TERMA_IMAGES", "off")
    monkeypatch.delenv("TERMA_IMAGE_BACKEND", raising=False)
    try:
        assert media.configure_image_backend({"image_backend": "auto"}) == "off"
        assert media.native_backend_name() is None
    finally:
        media.reset_image_backend()


def test_configure_image_backend_blocks_skips_native_probe(monkeypatch):
    monkeypatch.delenv("TERMA_IMAGES", raising=False)
    monkeypatch.delenv("TERMA_IMAGE_BACKEND", raising=False)
    try:
        assert media.configure_image_backend({"image_backend": "blocks"}) == "blocks"
        assert media.native_backend_name() is None
    finally:
        media.reset_image_backend()


def test_render_picture_falls_back_to_block_art():
    media.reset_image_backend()
    path = media.resolve_image("icon1")
    assert path is not None
    renderable = media.render_picture(path, (16, 8))
    assert type(renderable).__name__ == "Pixels"


def test_large_art_downscales_to_a_small_cell_box():
    path = media.IMAGE_ROOT / "a.png"
    if not path.is_file():
        return
    assert media.render_pixels(path, (36, 18)) is not None


def test_settings_round_trip_preserves_image_backend(tmp_path, monkeypatch):
    import terma.app.settings as settings_module

    config_path = tmp_path / "config.yaml"
    write_yaml_file(config_path, {"settings": {"image_backend": "native"}})
    monkeypatch.setattr(settings_module, "CONFIG_FILE", config_path)

    assert load_settings()["image_backend"] == "native"
    save_settings({"image_backend": "blocks"})
    assert load_yaml_file(config_path)["settings"]["image_backend"] == "blocks"


def test_settings_round_trip_preserves_show_images(tmp_path, monkeypatch):
    import terma.app.settings as settings_module

    config_path = tmp_path / "config.yaml"
    write_yaml_file(config_path, {"settings": {"show_images": False}})
    monkeypatch.setattr(settings_module, "CONFIG_FILE", config_path)

    assert load_settings()["show_images"] is False

    save_settings({"show_images": True})
    assert load_yaml_file(config_path)["settings"]["show_images"] is True
