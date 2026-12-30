#!/usr/bin/env bash
# Install this fork of ytm-player on Fedora, or upgrade it. Safe to run again:
# an existing config.toml and an install from a local checkout are left alone.
set -euo pipefail

SOURCE="git+https://github.com/dorvillethiago/ytm-player@main"

say() { printf '==> %s\n' "$*"; }

install_packages() {
    local missing=() command
    for command in mpv git uv; do
        command -v "$command" >/dev/null || missing+=("$command")
    done
    ((${#missing[@]})) || return 0
    say "Installing ${missing[*]}"
    sudo dnf install -y "${missing[@]}"
}

install_player() {
    local receipt
    receipt="$(uv tool dir)/ytm-player/uv-receipt.toml"
    if grep -qs 'editable = ' "$receipt"; then
        say "ytm runs from a local checkout; update that with git pull"
        return
    fi
    say "Installing ytm-player"
    uv tool install --python 3.15 --upgrade "$SOURCE"
}

write_config() (
    local dir="${XDG_CONFIG_HOME:-$HOME/.config}/ytm-player" nerd_fonts=false
    if [[ -e "$dir/config.toml" ]]; then
        say "Keeping your config.toml"
        exit 0
    fi
    if [[ "$(fc-list 2>/dev/null)" == *"Nerd Font"* ]]; then
        nerd_fonts=true
    fi
    say "Writing config.toml (theme iro, Nerd Font icons: $nerd_fonts)"
    mkdir -p -m 700 "$dir"
    umask 077 # ytm-player keeps this file private too
    printf '[ui]\ntheme = "iro"\nnerd_fonts = %s\n' "$nerd_fonts" >"$dir/config.toml"
)

write_launcher() {
    local ytm="$1" dir="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
    if ! command -v kitty >/dev/null; then
        say "No kitty here, so no app menu entry"
        return
    fi
    say "Adding ytm-player to the app menu"
    mkdir -p "$dir"
    cat >"$dir/ytm-player.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=ytm-player
GenericName=Music Player
Comment=YouTube Music in the terminal
Icon=multimedia-audio-player
Exec=kitty --class ytm-player "$ytm"
Terminal=false
StartupWMClass=ytm-player
Categories=AudioVideo;Audio;Player;
Keywords=music;youtube;ytm;
EOF
}

main() {
    if ((EUID == 0)); then
        echo "Run this as your own user; it asks for sudo when it needs it." >&2
        exit 1
    fi
    if ! command -v dnf >/dev/null; then
        echo "This script needs dnf. See docs/installation.md for other systems." >&2
        exit 1
    fi

    install_packages
    install_player
    write_config

    local bin
    bin="$(uv tool dir --bin)"
    write_launcher "$bin/ytm"

    if [[ ":$PATH:" != *":$bin:"* ]]; then
        say "$bin is not in your PATH: run 'uv tool update-shell' and open a new terminal"
    fi
    say "Done. Sign in once with: ytm setup"
    say "Then run ytm. While music plays, [ and ] change speed, { and } change pitch, \\ resets both"
}

# Called last, so a download that stops half-way runs nothing.
main "$@"
