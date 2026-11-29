"""MAP_ONLY (default on): every scene of the video is a map."""
import pipeline.direct as direct
from pipeline.direct_apply import variety_reasons
from pipeline.scriptspec import scenes_of


def test_map_only_turns_every_beat_into_a_map(monkeypatch):
    monkeypatch.setenv("MAP_ONLY", "1")
    from pipeline.geo import get_geo
    from pipeline.config import SAMPLE
    import json
    script = json.loads(SAMPLE.read_text(encoding="utf-8"))
    out = direct.auto_beats(script, get_geo())
    kinds = {b["kind"] for sc in scenes_of(out) for b in out[sc["id"]]["beats"]}
    assert kinds <= {"map", "map_pin", "area_map"}, kinds
    assert "Map-video rule" in direct.director_system(True)
    assert variety_reasons({i: [{"kind": "map"}] for i in "abcd"}, list("abcd")) == []


def test_map_only_off_keeps_mixed_scenes(monkeypatch):
    monkeypatch.setenv("MAP_ONLY", "0")
    assert "Map-video rule" not in direct.director_system(True)
