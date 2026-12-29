"""Speed and pitch keys, pressed in a running app with the real playback bar."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from textual.app import App, ComposeResult

from ytm_player.app._keys import KeyHandlingMixin
from ytm_player.app._playback import PlaybackMixin
from ytm_player.config.keymap import KeyMap
from ytm_player.services.player import Player, PlayerEvent
from ytm_player.services.queue import QueueManager
from ytm_player.services.tuning import NORMAL, Tuning, TuningPreferences
from ytm_player.ui.playback_bar import PlaybackBar


class _TuningApp(KeyHandlingMixin, App):
    _refresh_tuning_display = PlaybackMixin._refresh_tuning_display

    def __init__(self, player: Player, prefs: TuningPreferences) -> None:
        super().__init__()
        self.keymap = KeyMap()
        self.keymap._load_defaults()
        self._key_buffer = []
        self._count_buffer = ""
        self.player = player
        self.queue = QueueManager()
        self.tuning_prefs = prefs

    def get_css_variables(self) -> dict[str, str]:
        return {**super().get_css_variables(), "playback-bar-bg": "#000000"}

    def compose(self) -> ComposeResult:
        yield PlaybackBar(id="playback-bar")

    def on_mount(self) -> None:
        import asyncio

        self.player.set_event_loop(asyncio.get_running_loop())
        self.player.on(PlayerEvent.TUNING_CHANGE, self._refresh_tuning_display)


@pytest.fixture
def app(monkeypatch, tmp_path):
    Player._instance = None
    monkeypatch.setattr("ytm_player.services.player.mpv.MPV", lambda **_k: MagicMock())
    player = Player()
    player._current_track = {"video_id": "song", "title": "Song"}
    yield _TuningApp(player, TuningPreferences(tmp_path / "tuning.json"))
    Player._instance = None


async def test_keys_change_and_show_tuning_for_all_songs(app):
    async with app.run_test(size=(120, 10)) as pilot:
        display = app.query_one("#pb-tuning")
        assert not display.display

        await pilot.press("3", "left_square_bracket")
        await pilot.pause()
        assert app.tuning_prefs.get("another") == Tuning(0.85)
        assert display.display
        assert str(display.render()) == " 0.85x"
        assert display.size.width == len(" 0.85x")

        await pilot.press("left_curly_bracket", "left_curly_bracket")
        await pilot.pause()
        assert app.player.tuning == Tuning(0.85, -3.5, linked=False)
        assert str(display.render()) == " 0.85x -3.5st"

        await pilot.press("backslash")
        await pilot.pause()
        assert app.tuning_prefs.get("another") == NORMAL
        assert not display.display


async def test_song_can_keep_its_own_tuning(app):
    async with app.run_test(size=(120, 10)) as pilot:
        display = app.query_one("#pb-tuning")
        await pilot.press("equals_sign", "left_curly_bracket")
        await pilot.pause()
        assert app.tuning_prefs.get("song") == Tuning(1.0, -0.5, linked=False)
        assert app.tuning_prefs.get("another") == NORMAL
        assert str(display.render()) == " 1.00x -0.5st (this song)"

        await pilot.press("equals_sign")
        await pilot.pause()
        assert app.player.tuning == NORMAL
        assert not display.display


async def test_works_before_anything_plays(app):
    app.player._current_track = None
    async with app.run_test(size=(120, 10)) as pilot:
        await pilot.press("left_square_bracket")
        await pilot.pause()
        assert app.player.tuning == app.tuning_prefs.get("any") == Tuning(0.95)


async def test_rejected_change_is_not_remembered(app, monkeypatch):
    monkeypatch.setattr(app.player, "_apply_tuning", lambda _t: False)
    async with app.run_test(size=(120, 10)) as pilot:
        await pilot.press("left_curly_bracket")
        await pilot.pause()
        assert app.tuning_prefs.get("song") == NORMAL
