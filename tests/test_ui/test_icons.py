"""Icon sets."""

from __future__ import annotations

from dataclasses import astuple

from rich.cells import cell_len

from ytm_player.config.settings import get_settings
from ytm_player.ui.icons import NERD, STANDARD, get_icons


def test_setting_selects_the_set(monkeypatch):
    monkeypatch.setattr(get_settings().ui, "nerd_fonts", False)
    assert get_icons() is STANDARD
    monkeypatch.setattr(get_settings().ui, "nerd_fonts", True)
    assert get_icons() is NERD


def test_nerd_glyphs_are_single_private_use_cells():
    for glyph in astuple(NERD):
        assert 0xF0000 <= ord(glyph) <= 0xFFFFD
        assert cell_len(glyph) == 1
