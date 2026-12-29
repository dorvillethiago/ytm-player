"""The bottom bars must use the terminal's palette under the ANSI themes."""

from __future__ import annotations

import pytest
from rich.color import ColorType
from textual.app import App, ComposeResult

from ytm_player.services.tuning import Tuning
from ytm_player.ui import playback_bar
from ytm_player.ui.playback_bar import FooterBar, PlaybackBar
from ytm_player.ui.theme import ThemeColors


class _BarsApp(App):
    def get_css_variables(self) -> dict[str, str]:
        return {**super().get_css_variables(), "playback-bar-bg": "ansi_default"}

    def compose(self) -> ComposeResult:
        yield PlaybackBar(id="playback-bar")
        yield FooterBar(id="app-footer")


@pytest.mark.parametrize("theme", ["ansi-dark", "ansi-light"])
async def test_bottom_bars_use_the_terminal_palette(monkeypatch, theme):
    app = _BarsApp()
    app.theme = theme
    # What the app resolves for these themes.
    colors = ThemeColors(
        foreground="ansi_default",
        primary="ansi_blue",
        secondary="ansi_cyan",
        accent="ansi_green",
        warning="ansi_yellow",
        muted_text="ansi_cyan",
        progress_filled="ansi_blue",
        progress_empty="ansi_default",
    )
    monkeypatch.setattr("ytm_player.ui.theme._theme", colors)
    async with app.run_test(size=(120, 12)) as pilot:
        bar = app.query_one(PlaybackBar)
        bar.update_tuning(Tuning(0.85), False)
        bar.update_like_status("LIKE")
        app.query_one(FooterBar).set_active_page("library")
        await pilot.pause()
        fixed = {
            segment.text
            for widget in [*bar.query("*"), *app.query("_FooterButton")]
            if widget.id != "pb-art" and widget.size.height
            for segment in widget.render_line(0)
            if segment.style
            and segment.style.color
            and segment.style.color.type is ColorType.TRUECOLOR
        }
        assert not fixed


def test_css_only_colors_are_left_to_textual():
    assert playback_bar._styled("x", "auto 60%").style == "auto 60%"
