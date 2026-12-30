"""Theme system integrating Textual's native theming with app-specific colors."""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, fields
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:
    # Python 3.10 backport via PyPI
    import tomli as tomllib  # pyright: ignore[reportMissingImports]

if sys.version_info >= (3, 11):
    from typing import Self
else:
    # Python 3.10 backport via PyPI
    from typing_extensions import Self  # pyright: ignore[reportMissingImports]

from textual.theme import Theme

from ytm_player.config.paths import IRO_THEME_FILE, THEME_FILE

# Default lyric-current color used when a theme defines no accent/primary.
# Single source of truth: the dataclass default, the from_css_variables
# fallback, and the two _app.py fallbacks (get_css_variables, watch_theme)
# all derive from this constant.  Matches ytm-dark's accent.
DEFAULT_LYRIC_CURRENT = "#ff4e45"


def rich_safe_color(color: str) -> str:
    """Translate Textual-only ANSI color tokens into Rich-parseable names.

    Textual's ansi-dark/ansi-light themes (8.2.5+) use tokens like
    ``ansi_cyan`` that Textual CSS understands but Rich markup rejects,
    crashing any widget that interpolates theme colors into Rich text
    (#89).  Rich accepts the bare ANSI names (``cyan``, ``bright_red``,
    ``default``), which preserve the terminal-palette behaviour.
    """
    return color[5:] if color.startswith("ansi_") else color


# ── App-specific CSS variable names (not provided by Textual themes) ───

_APP_VARS = (
    "playback_bar_bg",
    "active_tab",
    "inactive_tab",
    "selected_item",
    "progress_filled",
    "progress_empty",
    "lyrics_played",
    "lyrics_current",
    "lyrics_upcoming",
)

# ── YTM dark theme — YouTube Music-inspired defaults ──────────────────

YTM_DARK = Theme(
    name="ytm-dark",
    primary="#ff0000",
    secondary="#aaaaaa",
    accent="#ff4e45",
    success="#2ecc71",
    warning="#f39c12",
    error="#e74c3c",
    foreground="#ffffff",
    background="#0f0f0f",
    surface="#1a1a1a",
    dark=True,
    variables={
        "playback-bar-bg": "#1a1a1a",
        "active-tab": "#ffffff",
        "inactive-tab": "#999999",
        "selected-item": "#2a2a2a",
        "progress-filled": "#ff0000",
        "progress-empty": "#555555",
        # Note: lyrics-* vars intentionally NOT hardcoded here so they
        # derive from the active theme via from_css_variables fallbacks
        # (played → text-muted, current → accent, upcoming → text).
        # This keeps lyric coloring theme-aware on every theme.
    },
)

# ── Iro theme — follows the desktop's palette ─────────────────────────

# Iro Shell's own default palette, for any color its file does not give.
_IRO_DEFAULTS = {
    "background": "#121212",
    "foreground": "#e8e8e8",
    "foreground_muted": "#9e9e9e",
    "selection_bg": "#2e2e2e",
    "accent": "#569dff",
    "accent_text": "#111111",
    "support_color": "#bfaaef",
    "urgent": "#ed756e",
    "success": "#5bb661",
    "warning": "#dcbc33",
}


def iro_mtime() -> int | None:
    """Return when the Iro palette last changed, or None without one."""
    try:
        return IRO_THEME_FILE.stat().st_mtime_ns
    except OSError:
        return None


def _blend(color: str, other: str, amount: float) -> str:
    """Mix *amount* of *other* into *color* (both ``#rrggbb``)."""
    pairs = ((int(color[i : i + 2], 16), int(other[i : i + 2], 16)) for i in (1, 3, 5))
    return "#" + "".join(f"{round(a + (b - a) * amount):02x}" for a, b in pairs)


def load_iro_theme() -> Theme:
    """Build the ``iro`` theme from the palette Iro Shell writes.

    Backgrounds stay the terminal's own (hence ``ansi=True``), which keeps its
    color, opacity and blur.  Missing or malformed colors use Iro's defaults.
    """
    try:
        data = json.loads(IRO_THEME_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    c = {
        key: value
        if isinstance(value := data.get(key), str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value)
        else default
        for key, default in _IRO_DEFAULTS.items()
    }

    light = data.get("light") is True
    text, accent, selection = c["foreground"], c["accent"], c["selection_bg"]
    muted = c["foreground_muted"]
    dim = muted if light else _blend(muted, c["background"], 0.2)
    line = _blend(c["background"], muted, 0.35)
    return Theme(
        name="iro",
        primary=accent,
        secondary=muted,
        accent=c["support_color"],
        success=c["success"],
        warning=c["warning"],
        error=c["urgent"],
        foreground=text,
        background="ansi_default",
        surface="ansi_default",
        panel="ansi_default",
        boost="ansi_default",
        dark=not light,
        ansi=True,
        variables={
            # Textual's stylesheets need these two in every ANSI theme.
            "ansi-background": line,
            "ansi-foreground": text,
            "text": text,
            "text-muted": dim,
            "text-disabled": line,
            "foreground-muted": dim,
            "border": accent,
            "border-blurred": line,
            "block-cursor-foreground": text,
            "block-cursor-background": selection,
            "block-cursor-blurred-foreground": text,
            "scrollbar": line,
            "scrollbar-hover": dim,
            "scrollbar-active": accent,
            "scrollbar-background": "ansi_default",
            "scrollbar-background-hover": "ansi_default",
            "scrollbar-background-active": "ansi_default",
            "link-color": accent,
            "link-color-hover": c["accent_text"],
            "link-background-hover": accent,
            "footer-key-foreground": accent,
            "input-cursor-background": accent,
            "input-cursor-foreground": c["accent_text"],
            "input-cursor-text-style": "none",
            "input-selection-background": selection,
            "input-selection-foreground": text,
            "screen-selection-background": selection,
            "screen-selection-foreground": text,
            "active-tab": accent,
            "inactive-tab": dim,
            "selected-item": selection,
            "progress-empty": line,
            "lyrics-played": dim,
        },
    )


@dataclass
class ThemeColors:
    """Resolved color values for Rich Text rendering in widget render() methods.

    Base colors come from the active Textual theme.  App-specific colors
    can be overridden via ``theme.toml``.
    """

    # Base colors (populated from Textual theme at runtime).
    background: str = "#0f0f0f"
    foreground: str = "#ffffff"
    primary: str = "#ff0000"
    secondary: str = "#aaaaaa"
    accent: str = "#ff4e45"
    success: str = "#2ecc71"
    warning: str = "#f39c12"
    error: str = "#e74c3c"
    surface: str = "#1a1a1a"
    border: str = "#333333"
    muted_text: str = "#999999"
    text: str = "#ffffff"

    # App-specific colors (customisable via theme.toml).
    playback_bar_bg: str = "#1a1a1a"
    active_tab: str = "#ffffff"
    inactive_tab: str = "#999999"
    selected_item: str = "#2a2a2a"
    progress_filled: str = "#ff0000"
    progress_empty: str = "#555555"
    lyrics_played: str = "#999999"
    lyrics_current: str = DEFAULT_LYRIC_CURRENT
    lyrics_upcoming: str = "#aaaaaa"

    def __post_init__(self) -> None:
        # Normalize Textual-only ANSI tokens on every construction path
        # (watch_theme, from_css_variables, load) — see rich_safe_color.
        for f in fields(self):
            value = getattr(self, f.name)
            if isinstance(value, str):
                setattr(self, f.name, rich_safe_color(value))

    @classmethod
    def from_css_variables(cls, variables: dict[str, str]) -> Self:
        """Build ThemeColors from resolved Textual CSS variables.

        Maps Textual's variable names to our field names and applies any
        app-specific overrides from ``theme.toml``.
        """
        tc = cls(
            background=variables.get("background", cls.background),
            foreground=variables.get("foreground", cls.foreground),
            primary=variables.get("primary", cls.primary),
            secondary=variables.get("secondary", cls.secondary),
            accent=variables.get("accent", cls.accent),
            success=variables.get("success", cls.success),
            warning=variables.get("warning", cls.warning),
            error=variables.get("error", cls.error),
            surface=variables.get("surface", cls.surface),
            border=variables.get("border", cls.border),
            muted_text=variables.get("text-muted", cls.muted_text),
            text=variables.get("text", cls.text),
            # App-specific: use theme value if present, else derive from base.
            playback_bar_bg=variables.get(
                "playback-bar-bg", variables.get("surface", cls.playback_bar_bg)
            ),
            active_tab=variables.get("active-tab", variables.get("text", cls.active_tab)),
            inactive_tab=variables.get(
                "inactive-tab", variables.get("text-muted", cls.inactive_tab)
            ),
            selected_item=variables.get(
                "selected-item", variables.get("surface", cls.selected_item)
            ),
            progress_filled=variables.get(
                "progress-filled", variables.get("primary", cls.progress_filled)
            ),
            progress_empty=variables.get(
                "progress-empty", variables.get("surface", cls.progress_empty)
            ),
            lyrics_played=variables.get(
                "lyrics-played", variables.get("text-muted", cls.lyrics_played)
            ),
            lyrics_current=variables.get(
                "lyrics-current",
                variables.get("accent", variables.get("primary", cls.lyrics_current)),
            ),
            lyrics_upcoming=variables.get(
                "lyrics-upcoming", variables.get("text", cls.lyrics_upcoming)
            ),
        )

        # Apply user overrides from theme.toml (app-specific vars only).
        tc._apply_toml_overrides()
        return tc

    def _apply_toml_overrides(self, path: Path = THEME_FILE) -> None:
        """Load color overrides from theme.toml (any field, not just app-specific)."""
        if not path.exists():
            return
        try:
            with open(path, "rb") as f:
                data = tomllib.load(f)
        except (UnicodeDecodeError, tomllib.TOMLDecodeError):
            return

        colors = data.get("colors", data)
        for f_info in fields(self):
            if f_info.name in colors:
                value = colors[f_info.name]
                if isinstance(value, str):
                    value = rich_safe_color(value)
                setattr(self, f_info.name, value)

    @classmethod
    def load(cls, path: Path = THEME_FILE) -> Self:
        """Load from theme.toml (legacy fallback for non-app contexts)."""
        theme = cls()
        if not path.exists():
            return theme
        try:
            with open(path, "rb") as f:
                data = tomllib.load(f)
        except (UnicodeDecodeError, tomllib.TOMLDecodeError):
            return theme
        colors = data.get("colors", data)
        for f_info in fields(theme):
            if f_info.name in colors:
                setattr(theme, f_info.name, colors[f_info.name])
        return theme

    def save(self, path: Path = THEME_FILE) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        lines = ["[colors]"]
        for f_info in fields(self):
            value = getattr(self, f_info.name)
            lines.append(f'{f_info.name} = "{value}"')
        lines.append("")
        path.write_text("\n".join(lines), encoding="utf-8")


_theme: ThemeColors | None = None


def get_theme() -> ThemeColors:
    global _theme
    if _theme is None:
        _theme = ThemeColors.load()
    return _theme


def set_theme(theme: ThemeColors) -> None:
    """Replace the cached ThemeColors (called when the Textual theme changes)."""
    global _theme
    _theme = theme


def reset_theme() -> None:
    """Invalidate the cached ThemeColors so it's rebuilt on next access."""
    global _theme
    _theme = None
