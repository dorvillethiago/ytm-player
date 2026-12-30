"""Icon sets: standard Unicode, or Nerd Font glyphs with ``[ui] nerd_fonts``.

Many terminals draw some of the standard symbols as color emoji, which ignore
the theme. Nerd Font glyphs are plain text, but need a patched font.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Icons:
    play: str
    pause: str
    stop: str
    play_pause: str
    previous: str
    next: str
    volume: str
    repeat_off: str
    repeat_all: str
    repeat_one: str
    shuffle_off: str
    shuffle_on: str
    heart: str
    heart_empty: str
    menu: str
    back: str
    forward: str
    lyrics: str
    liked: str
    history: str
    discovery: str


STANDARD = Icons(
    play="\u25b6",
    pause="\u23f8",
    stop="\u25a0",
    play_pause="\u23ef",
    previous="\u23ee",
    next="\u23ed",
    volume="\U0001f50a",
    repeat_off="\U0001f501",
    repeat_all="\U0001f501",
    repeat_one="\U0001f502",
    shuffle_off="\U0001f500",
    shuffle_on="\U0001f500",
    heart="\u2764",
    heart_empty="\u2764",
    menu="\u2630",
    back="\u2190",
    forward="\u2192",
    lyrics="\u266b",
    liked="\u2665",
    history="\u23f1",
    discovery="\u266b",
)

# Material Design glyphs, Nerd Fonts v3 code points.
NERD = Icons(
    play="\U000f040a",
    pause="\U000f03e4",
    stop="\U000f04db",
    play_pause="\U000f040e",
    previous="\U000f04ae",
    next="\U000f04ad",
    volume="\U000f057e",
    repeat_off="\U000f0457",
    repeat_all="\U000f0456",
    repeat_one="\U000f0458",
    shuffle_off="\U000f049e",
    shuffle_on="\U000f049d",
    heart="\U000f02d1",
    heart_empty="\U000f02d5",
    menu="\U000f035c",
    back="\U000f004d",
    forward="\U000f0054",
    lyrics="\U000f0387",
    liked="\U000f02d1",
    history="\U000f02da",
    discovery="\U000f076e",
)


def get_icons() -> Icons:
    from ytm_player.config.settings import get_settings

    return NERD if get_settings().ui.nerd_fonts else STANDARD
