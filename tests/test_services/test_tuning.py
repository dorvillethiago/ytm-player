"""Tests for speed/pitch settings, their storage, and how Player applies them."""

from __future__ import annotations

import json
from unittest.mock import MagicMock

import pytest

from ytm_player.services.player import Player, PlayerEvent
from ytm_player.services.tuning import NORMAL, Tuning, TuningPreferences


class TestTuning:
    def test_linked_pitch_follows_speed(self):
        assert Tuning(0.5).semitones == -12

    def test_unlinking_keeps_the_sound_and_relinking_follows_speed(self):
        slowed = Tuning(0.85)
        unlinked = slowed.toggle_linked()
        assert not unlinked.linked
        assert unlinked.semitones == pytest.approx(slowed.semitones, abs=0.01)
        assert unlinked.toggle_linked() == slowed

    def test_pitch_step_unlinks_and_leaves_speed(self):
        assert Tuning(1.0).change_pitch(-1) == Tuning(1.0, -0.5, linked=False)
        assert Tuning(1.0).change_pitch(3) == Tuning(1.0, 1.5, linked=False)

    def test_pitch_steps_land_on_half_semitones(self):
        assert Tuning(0.85).change_pitch(-1).pitch == -3.0
        assert Tuning(0.85).change_pitch(1).pitch == -2.5

    def test_speed_steps_do_not_drift(self):
        tuning = NORMAL
        for _ in range(3):
            tuning = tuning.change_speed(-1)
        assert tuning.speed == 0.85
        assert tuning.change_speed(3) == NORMAL

    def test_limits(self):
        assert NORMAL.change_speed(-1000).speed == 0.25
        assert NORMAL.change_speed(1000).speed == 4.0
        assert NORMAL.change_pitch(-1000).pitch == -24

    def test_labels(self):
        assert Tuning(0.85).label() == "0.85x"
        assert Tuning(0.85, -2.0, linked=False).label() == "0.85x -2st"


class TestTuningPreferences:
    def test_change_applies_to_all_songs_and_survives_a_reload(self, tmp_path):
        path = tmp_path / "tuning.json"
        TuningPreferences(path).update("a", Tuning(0.9))
        again = TuningPreferences(path)
        assert again.get("a") == again.get("b") == again.get(None) == Tuning(0.9)
        assert not again.has_own("a")

    def test_kept_song_is_separate_until_forgotten(self, tmp_path):
        path = tmp_path / "tuning.json"
        prefs = TuningPreferences(path)
        prefs.update("a", Tuning(0.9))
        prefs.keep("a")
        prefs.update("b", Tuning(0.7))
        prefs.update("a", NORMAL)

        prefs = TuningPreferences(path)
        assert prefs.has_own("a")
        assert prefs.get("a") == NORMAL
        assert prefs.get("b") == Tuning(0.7)
        prefs.forget("a")
        assert TuningPreferences(path).get("a") == Tuning(0.7)

    @pytest.mark.parametrize("text", ["", "[]", '{"default": 1, "songs": {}}', "{nope"])
    def test_malformed_file_falls_back_to_normal(self, tmp_path, text):
        path = tmp_path / "tuning.json"
        path.write_text(text)
        assert TuningPreferences(path).get("a") == NORMAL

    def test_out_of_range_values_are_clamped(self, tmp_path):
        path = tmp_path / "tuning.json"
        bad = {"speed": 0, "pitch": 99, "linked": False}
        path.write_text(json.dumps({"default": bad, "songs": {}}))
        assert TuningPreferences(path).get(None) == Tuning(0.25, 24.0, linked=False)


class _FakeMpv:
    """Records property writes; optionally rejects filters."""

    def __init__(self):
        self.props = {}
        self.reject_filters = False
        self.speed_at_load = None

    def __getattr__(self, _name):
        return MagicMock()

    def __setitem__(self, name, value):
        if name == "af" and value and self.reject_filters:
            raise TypeError("no such filter")
        self.props[name] = value

    def command(self, *_args, **_kwargs):
        self.speed_at_load = self.props.get("speed")
        return {"playlist_entry_id": 10}


@pytest.fixture
def player(monkeypatch):
    Player._instance = None
    fakes = []

    def make(**_kwargs):
        fakes.append(_FakeMpv())
        return fakes[-1]

    monkeypatch.setattr("ytm_player.services.player.mpv.MPV", make)
    p = Player()
    yield p
    Player._instance = None


class TestPlayerTuning:
    def test_linked_disables_pitch_correction(self, player):
        assert player.set_tuning(Tuning(0.85))
        assert player._mpv.props["speed"] == 0.85
        assert player._mpv.props["audio-pitch-correction"] is False
        assert player._mpv.props["af"] == ""

    def test_independent_uses_rubberband(self, player):
        assert player.set_tuning(Tuning(0.85, -12.0, linked=False))
        assert player._mpv.props["af"] == "rubberband=pitch-scale=0.500000"
        assert player._mpv.props["audio-pitch-correction"] is True

    def test_slowing_without_a_pitch_shift_uses_rubberband(self, player):
        assert player.set_tuning(Tuning(0.8, 0.0, linked=False))
        assert player._mpv.props["af"] == "rubberband=pitch-scale=1.000000"

    def test_slowing_still_works_without_rubberband(self, player):
        player._mpv.reject_filters = True
        assert player.set_tuning(Tuning(0.8, 0.0, linked=False))
        assert player._mpv.props["af"] == ""
        assert player._mpv.props["speed"] == 0.8

    def test_rejected_filter_keeps_the_old_tuning(self, player):
        player.set_tuning(Tuning(0.85))
        player._mpv.reject_filters = True
        assert not player.set_tuning(Tuning(0.85, -2.0, linked=False))
        assert player.tuning == Tuning(0.85)
        assert player._mpv.props["audio-pitch-correction"] is False

    async def test_each_song_loads_with_its_own_tuning(self, player):
        player.tuning_for = lambda t: Tuning(0.8) if t["video_id"] == "slow" else NORMAL
        await player.play("u1", {"video_id": "slow"})
        assert player._mpv.speed_at_load == 0.8
        await player.play("u2", {"video_id": "other"})
        assert player._mpv.speed_at_load == 1.0

    def test_change_is_announced_once(self, player, monkeypatch):
        dispatch = MagicMock()
        monkeypatch.setattr(player, "_dispatch", dispatch)
        player.set_tuning(Tuning(0.85))
        player.set_tuning(Tuning(0.85))
        dispatch.assert_called_once_with(PlayerEvent.TUNING_CHANGE, Tuning(0.85))

    def test_tuning_survives_mpv_recovery(self, player):
        player.set_tuning(Tuning(0.85))
        old = player._mpv
        assert player._try_recover()
        assert player._mpv is not old
        assert player._mpv.props["speed"] == 0.85
