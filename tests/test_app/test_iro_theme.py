"""The iro theme follows the palette Iro Shell writes for the desktop."""

from __future__ import annotations

import json
import os
from unittest.mock import MagicMock

import pytest
from textual.app import App
from textual.color import Color

from ytm_player.app._app import YTMPlayerApp
from ytm_player.config.settings import Settings
from ytm_player.ui import theme as theme_module
from ytm_player.ui.theme import get_theme, iro_mtime, load_iro_theme

_PALETTE = {
    "light": False,
    "background": "#0a0b0c",
    "foreground": "#e0e3e8",
    "foreground_muted": "#c1c7ce",
    "selection_bg": "#394856",
    "accent": "#97ccf8",
    "accent_text": "#111111",
    "support_color": "#d0bfe8",
    "urgent": "#e98092",
    "success": "#4cbd88",
    "warning": "#aaab3f",
}


@pytest.fixture
def palette_file(tmp_path, monkeypatch):
    path = tmp_path / "theme.json"
    path.write_text(json.dumps(_PALETTE))
    monkeypatch.setattr(theme_module, "IRO_THEME_FILE", path)
    monkeypatch.setattr(theme_module, "THEME_FILE", tmp_path / "theme.toml")
    monkeypatch.setattr("ytm_player.app._app.THEME_FILE", tmp_path / "theme.toml")
    monkeypatch.setattr(theme_module, "_theme", None)
    return path


def test_uses_the_desktop_colors_on_the_terminal_background(palette_file) -> None:
    theme = load_iro_theme()

    assert theme.primary == "#97ccf8"
    assert theme.accent == "#d0bfe8"
    assert theme.variables["selected-item"] == "#394856"
    assert theme.background == "ansi_default"
    assert theme.ansi and theme.dark


def test_light_palette_makes_a_light_theme(palette_file) -> None:
    palette_file.write_text(json.dumps({**_PALETTE, "light": True}))

    assert not load_iro_theme().dark


@pytest.mark.parametrize("content", [None, "", "{", "[]", '{"accent": 3}', '{"accent": "blue"}'])
def test_missing_or_broken_palette_uses_the_defaults(palette_file, content) -> None:
    if content is None:
        palette_file.unlink()
        assert iro_mtime() is None
    else:
        palette_file.write_text(content)

    assert load_iro_theme().primary == "#569dff"


class _ThemedApp(YTMPlayerApp):
    """The real theme handling without services or pages."""

    def compose(self):
        return iter(())

    async def on_mount(self) -> None:
        pass

    async def on_unmount(self) -> None:
        pass


@pytest.mark.parametrize("active", ["iro", "nord"])
async def test_running_app_follows_a_palette_change(palette_file, monkeypatch, active) -> None:
    # on_mount is dispatched per class, so the services' one has to go too.
    monkeypatch.setattr(YTMPlayerApp, "on_mount", App.__dict__.get("on_mount", lambda self: None))
    monkeypatch.setattr(YTMPlayerApp, "on_unmount", lambda self: None)
    settings = Settings()
    settings.ui.theme = active
    monkeypatch.setattr("ytm_player.app._app.get_settings", lambda: settings)
    monkeypatch.setattr("ytm_player.app._app.get_keymap", MagicMock())

    app = _ThemedApp()
    async with app.run_test() as pilot:
        await pilot.pause()
        before = app.get_css_variables()["primary"]

        palette_file.write_text(json.dumps({**_PALETTE, "accent": "#ff8800"}))
        os.utime(palette_file, ns=(1, 1))
        app._poll_iro_theme()
        await pilot.pause()

        assert app.get_theme("iro").primary == "#ff8800"
        if active == "iro":
            assert Color.parse(app.get_css_variables()["primary"]) == Color.parse("#ff8800")
            assert get_theme().primary == "#ff8800"
        else:
            assert app.theme == "nord"
            assert app.get_css_variables()["primary"] == before
