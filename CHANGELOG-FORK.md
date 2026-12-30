# Fork changelog

What this fork changes on top of [ytm-player](https://github.com/peternaame-boop/ytm-player). Changes from upstream are in [CHANGELOG.md](CHANGELOG.md).

## New features

- **Speed and pitch control**: `[` / `]` change speed and pitch together, `{` / `}` shift pitch alone in half-semitone steps, and `|` links or unlinks the two. The setting stays on across songs and restarts, `\` returns to normal, and `=` lets the playing song keep its own. Independent pitch needs an mpv built with rubberband.
- **Nerd Font icons**: `[ui] nerd_fonts = true` replaces the Unicode symbols and emoji in the header, sidebar, playback bar and footer.
- **Iro theme**: `[ui] theme = "iro"` takes its colors from the palette [Iro Shell](https://github.com/dorvillethiago/iro-shell) generates for the desktop, keeps the terminal's own background and opacity, and recolors while running when the desktop theme changes.

## Fixes

- ANSI themes: the playback bar and footer now use the terminal's palette instead of fixed `#00ffff` / `#0000ff`, table headers are no longer default-colored text on solid bright blue, and the highlighted row stays visible while another pane has the focus.
- One long artist or album name no longer squeezes the Title column. Artist and Album share the space with Title unless `col_artist` / `col_album` set a width.
