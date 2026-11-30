import pipeline.geo_overlay  # noqa: F401  (loads geo_overlay_build in the right order)
from pipeline.entities_resolve import empire_bbox as _empire_bbox
from pipeline.geo_overlay_build import mention_from_entity
from pipeline.run import MAX_SHORT_SEC, MAX_TEMPO, cap_tempo


def test_cap_tempo():
    assert cap_tempo([20.0, 20.0], [0.2, 0.2]) == 1.0                      # fits: untouched
    t = cap_tempo([31.0, 31.0], [0.5, 0.5])                                # 63 s -> just under the cap
    assert 1.0 < t <= MAX_TEMPO and abs(62.0 / t + 1.0 - MAX_SHORT_SEC) < 1e-6
    assert cap_tempo([50.0, 50.0], [0.2]) == MAX_TEMPO                     # far too long: capped, never rushed


def test_empire_bbox_sizes_the_area():
    assert _empire_bbox(None) is None and _empire_bbox([1, 2, 3]) is None
    assert _empire_bbox([40, 10, 30, 20]) is None                          # south > north
    e = {"type": "empire", "name_ar": "الخلافة الأموية", "name_en": "Umayyad Caliphate", "lat": 33.5, "lon": 36.3,
         "bbox": [22, -9, 44, 72], "span": [0, 1], "text": "الخلافة الأموية"}
    m = mention_from_entity(e, [{"t": "الخلافة", "s": 0.0, "e": 0.4}, {"t": "الأموية", "s": 0.4, "e": 0.8}])[0]
    assert m["feature"]["half_w"] > 30 and abs(m["lon"] - 31.5) < 1e-6     # Iberia-to-Indus, centred on the empire
    e.pop("bbox")
    m = mention_from_entity(e, [{"t": "الخلافة", "s": 0.0, "e": 0.4}])[0]
    assert m["feature"]["half_w"] == 10.0                                  # no bbox: old fallback disc
