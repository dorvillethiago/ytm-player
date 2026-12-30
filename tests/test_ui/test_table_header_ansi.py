"""Table headers must stay readable under the ANSI themes."""

from __future__ import annotations

import pytest
from textual.app import App, ComposeResult
from textual.widgets import DataTable

from ytm_player.app._app import YTMPlayerApp
from ytm_player.ui.widgets.track_table import TrackTable


class _TableApp(App):
    CSS = YTMPlayerApp.CSS

    def get_css_variables(self) -> dict[str, str]:
        return {**super().get_css_variables(), "selected-item": "ansi_default"}

    def compose(self) -> ComposeResult:
        yield TrackTable()
        yield DataTable()


@pytest.mark.parametrize("theme", ["ansi-dark", "ansi-light"])
async def test_header_has_no_solid_background(theme):
    app = _TableApp()
    app.theme = theme
    async with app.run_test() as pilot:
        await pilot.pause()
        for table in app.query(DataTable):
            for focused in (False, True):
                app.set_focus(table if focused else None)
                await pilot.pause()
                for part in ("datatable--header", "datatable--header-hover"):
                    style = table.get_component_styles(part).rich_style
                    assert style.bgcolor is None or style.bgcolor.is_default, (part, focused)
                header = table.get_component_styles("datatable--header").rich_style
                assert header.color is not None and not header.color.is_default


@pytest.mark.parametrize("theme", ["ansi-dark", "ansi-light"])
async def test_highlighted_row_is_marked_without_focus(theme):
    app = _TableApp()
    app.theme = theme
    async with app.run_test() as pilot:
        for table in app.query(DataTable):
            app.set_focus(None)
            await pilot.pause()
            cursor = table.get_component_styles("datatable--cursor").rich_style
            assert cursor.underline and cursor.bold
