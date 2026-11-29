"""Split from `pipeline/direct.py` (re-exported there); see that module."""
from typing import Any, Callable, Dict, List, Optional
from .geo import ISO3_TO_COUNTRY_EN, detect_city_in_text
from . import areamap
import copy
import re
from .config import MAPS_ONLY, map_only, record_fallback
from .direct import BEAT_RULES, CAMERAS, _number_in_text, _words, detect_photo_beat, fallback_beat, guard_beat, normalize_beat, photo_to_text, sentences, validate_beat  # noqa: E402


MAX_CUSTOM_RUN = 2  # protocol 5.2: never more than ~3 near-equal scenes in a row; photo/map/area_map render natively


MAX_MAPS = 2  # a map is the place's establishing shot: twice per video at most (seen: 7 of 8 scenes the same Los Angeles map)

# خرائط فقط (config.MAPS_ONLY): الخريطة هي أساس الفيديو، فالمشاهد المتتالية للخريطة مسموحة بشرط تغيير المشهد
MAPS_ONLY_MAX_MAP_RUN = 4
MAPS_ONLY_MAX_MAPS = 7


def _scene_kind(beats: Any) -> str:
    kinds = [b.get("kind") for b in beats if isinstance(b, dict)] if isinstance(beats, list) else []
    if not kinds:
        return ""
    return "map" if any(k in ("map", "map_pin", "area_map") for k in kinds) else ("custom_scene" if all(k == "custom_scene" for k in kinds) else kinds[0])


def variety_reasons(got: Dict[str, Any], scene_ids: List[str], photos_allowed: Optional[bool] = None) -> List[str]:
    """Runs of more than MAX_CUSTOM_RUN consecutive scenes of the SAME kind (all drawn, all maps, all photos...), and more
    than MAX_MAPS map scenes in the video. Both read as one template repeated.
    In maps-only mode maps are the backbone: a longer map run is the point, so only a repeated view is rejected and the
    hints ask for another map view instead of a photo."""
    if photos_allowed is None:
        photos_allowed = not MAPS_ONLY
    out: List[str] = []
    if map_only():  # map videos: every scene is a map by design
        return out
    kinds = [(sid, _scene_kind(got.get(sid))) for sid in scene_ids]
    run: List[str] = []
    for i, (sid, k) in enumerate(kinds):
        run = run + [sid] if run and k and k == kinds[i - 1][1] else ([sid] if k else [])
        nxt = kinds[i + 1][1] if i + 1 < len(kinds) else None
        limit = MAX_CUSTOM_RUN if (photos_allowed or k != "map") else MAPS_ONLY_MAX_MAP_RUN
        if len(run) > limit and nxt != k:
            if not photos_allowed and k == "map":
                hint = "keep the maps (they are the backbone) but change each view: another country, other points, another zoom or camera"
            elif not photos_allowed:
                hint = "turn the ones that name a real place into kind map or area_map, and vary the rest with stat, timeline, line_chart or a drawn custom_scene"
            elif k == "custom_scene":
                hint = "turn the ones that name a real place, landmark, person or event into kind photo or map"
            else:
                hint = "vary them: a photo of the subject, a drawn custom_scene of the mechanism, a stat or a timeline"
            out.append(f"{', '.join(run)}: {len(run)} consecutive scenes are all {k} (max {limit}): {hint}")
    maps = [sid for sid, k in kinds if k == "map"]
    max_maps = MAX_MAPS if photos_allowed else MAPS_ONLY_MAX_MAPS
    if len(maps) > max_maps:
        tail = ("keep the map where the place is introduced and where its borders matter; show the other scenes as drawn custom_scenes"
                if photos_allowed else
                "maps are the backbone, but each one must show a different place or view: fold the repeats into the strongest map")
        out.append(f"{', '.join(maps)}: {len(maps)} map scenes (max {max_maps} per video): {tail}")
    return out


def _retry_failed_plan(geo, got, llm_retry_fn, s, scenes_of):
    """Phase of `apply_beats`."""
    # Pre-check LLM beat plan against BEAT_RULES; allow max 1 retry to the LLM before forcing fallbacks
    if got and callable(llm_retry_fn):
        failed_reasons: List[str] = []
        for sc in scenes_of(s):
            raw_list = got.get(sc["id"])
            if not isinstance(raw_list, list):
                continue
            sents = sentences(sc["narration"])
            for i, s_txt in enumerate(sents):
                if i < len(raw_list) and isinstance(raw_list[i], dict):
                    rk = raw_list[i].get("kind")
                    rule = BEAT_RULES.get(rk)
                    if not rule or not rule["predicate"](raw_list[i], s_txt, geo):
                        failed_reasons.append(f"{sc['id']}[{i}] ({rk}): {rule['reason'] if rule else 'unknown kind'}")
            failed_reasons += areamap.missing_reasons(sc["id"], raw_list[:len(sents)])
        failed_reasons += variety_reasons(got, [sc["id"] for sc in scenes_of(s)])
        try:
            from . import entities as _ent
            failed_reasons += _ent.plan_errors(s, got, _ent.ensure_plan(s, geo))
        except Exception as _e:  # noqa: BLE001 - never silent
            record_fallback(f"entity validation of the director plan unavailable: {_e}", beat_id="entities")
        if failed_reasons:
            try:
                retry_res = llm_retry_fn(failed_reasons)
                if isinstance(retry_res, dict) and retry_res.get("scenes"):
                    got = {x.get("id"): x.get("beats") for x in (retry_res.get("scenes") or []) if isinstance(x, dict)}
            except Exception:
                pass
    return got


def _assign_scene_beats(geo, got, s, scenes_of):
    """Phase of `apply_beats`."""
    targets = []
    for sc in scenes_of(s):
        target = s.get(sc["id"])
        if not target:
            continue
        raw = got.get(sc["id"])
        sents = sentences(sc["narration"])
        raw = raw if isinstance(raw, list) else []
        # قاعدة المساحة: جملة تذكر مساحة مكان بلا مقطع area_map (حتى بعد إعادة المحاولة) => بديل مرئي مُعلَّم
        claims = [areamap.claim_of(raw[i]) if i < len(raw) else None for i in range(len(sents))]
        target["beats"] = [
            areamap.fallback_beat(claims[i], sc["id"], i) if claims[i] and raw[i].get("kind") != "area_map"
            else guard_beat(raw[i], sc, i, sents[i], geo) if i < len(raw)
            else validate_beat(normalize_beat(fallback_beat(sc, i, sents[i]), sents[i], geo))
            for i in range(len(sents))
        ]
        # إذا كان المشهد يحمل visual.type == "map" أو يذكر مدينة/عاصمة معروفة ولم يضع المخرج خريطة،
        # نضمن وجود مقطع خريطة حقيقي (map) للمدينة أو الدولة في أول جملة من المشهد
        vis = sc.get("visual") if isinstance(sc.get("visual"), dict) else {}
        det_city, det_info = detect_city_in_text(sc.get("on_screen", ""))
        if not det_city:
            det_city, det_info = detect_city_in_text(sc.get("narration", ""))

        has_map_beat = any(b.get("kind") in ("map", "map_pin", "area_map") for b in target["beats"])
        if not has_map_beat and sc.get("role") in ("body", "lead") and target["beats"]:
            orig_concept = target["beats"][0].get("concept")
            if vis.get("type") == "map" and (vis.get("countries") or vis.get("points")):
                map_cand = normalize_beat({
                    "kind": "map",
                    "title": sc.get("on_screen") or _words(sents[0], 5),
                    "countries": vis.get("countries") or [],
                    "highlight": vis.get("highlight") or vis.get("countries") or [],
                    "points": vis.get("points") or [],
                    "camera": "zoom-in",
                }, sents[0], geo)
                if map_cand.get("kind") == "map":
                    if orig_concept:
                        map_cand["concept"] = orig_concept
                    target["beats"][0] = map_cand
            elif det_city and det_info:
                map_cand = normalize_beat({
                    "kind": "map",
                    "title": sc.get("on_screen") or det_city,
                    "countries": [det_info["iso"]],
                    "highlight": [det_info["iso"]],
                    "points": [{"name": det_city, "lat": det_info["lat"], "lon": det_info["lon"], "dot": True}],
                    "camera": "zoom-in",
                }, sents[0], geo)
                if map_cand.get("kind") == "map":
                    if orig_concept:
                        map_cand["concept"] = orig_concept
                    target["beats"][0] = map_cand
        targets.append(target)
    return targets


MAP_KINDS = ("map", "map_pin", "area_map")


def _place_of(text):
    """(countries ISO3, points) of the first city, else the countries, named in text."""
    city, info = detect_city_in_text(text)
    if city and info:
        return [info["iso"]], [{"name": city, "lat": info["lat"], "lon": info["lon"], "dot": True}]
    from .storyteller import _extract_countries_from_text
    return _extract_countries_from_text(text)[:3], []


def _force_maps(geo, s, targets, scenes_of):
    """MAP_ONLY: a beat that is not a map becomes a map of the place its sentence names, else its scene, else the video."""
    video = _place_of(" ".join([str(s.get("title") or "")] + [sc.get("narration", "") for sc in scenes_of(s)]))
    for t in targets:
        sents = sentences(t.get("narration", ""))
        scene = _place_of(f"{t.get('on_screen', '')} {t.get('narration', '')}")
        for i, b in enumerate(t.get("beats") or []):
            if not isinstance(b, dict) or b.get("kind") in MAP_KINDS:
                continue
            sent = sents[i] if i < len(sents) else t.get("narration", "")
            cs, pts = next((p for p in (_place_of(sent), scene, video) if p[0] or p[1]), ([], []))
            m = normalize_beat({"kind": "map", "title": b.get("title") or _words(sent, 5), "countries": cs, "highlight": cs,
                                "points": pts, "camera": b.get("camera") or "zoom-in"}, sent, geo)
            if m.get("kind") != "map":
                record_fallback(f"map-only: no place found for a {b.get('kind')} beat", beat_id=f"{t.get('id')}[{i}]")
                continue
            if b.get("concept"):
                m["concept"] = b["concept"]
            t["beats"][i] = validate_beat(m)


def _merge_visual_plan(geo, result, s, targets):
    """Phase of `apply_beats`."""
    # دمج خطة محرك الذكاء البصري (Visual Intelligence Engine) لتوحيد السياق التاريخي والجغرافي عبر المشاهد
    try:
        from .visual_intelligence import analyze_script_visual_intelligence
        vi_plan = s.get("_visual_intelligence")
        if not isinstance(vi_plan, dict) or not vi_plan.get("scenes"):
            vi_plan = analyze_script_visual_intelligence(s, geo=geo, use_llm=bool(result))
            s["_visual_intelligence"] = vi_plan
        vi_by_id = {sc_v["id"]: sc_v for sc_v in (vi_plan.get("scenes") or []) if isinstance(sc_v, dict)}
        for t in targets:
            sc_vi = vi_by_id.get(t.get("id"))
            if not sc_vi:
                continue
            t["_vi"] = sc_vi
            for b in (t.get("beats") or []):
                if isinstance(b, dict):
                    b["visual_intelligence"] = {
                        "semantic_goal": sc_vi.get("semantic_goal"),
                        "historical_era": sc_vi.get("historical_era"),
                        "is_historical": sc_vi.get("is_historical"),
                        "visual_mode": sc_vi.get("visual_mode"),
                        "entities": [e.get("name") for e in (sc_vi.get("entities") or [])[:6]],
                        "relationships": sc_vi.get("relationships") or [],
                        "avoid": sc_vi.get("avoid"),
                    }
                    if b.get("kind") == "photo":
                        if not b.get("query") and sc_vi.get("media_query_en"):
                            b["query"] = sc_vi["media_query_en"]
                        if not b.get("must_show") and sc_vi.get("must_show"):
                            b["must_show"] = sc_vi["must_show"]
                        if not b.get("avoid") and sc_vi.get("avoid"):
                            b["avoid"] = sc_vi["avoid"]
    except Exception:
        pass


def _enrich_hook_map(s, scenes_of):
    """Phase of `apply_beats`."""
    # إثراء خريطة المشهد الافتتاحي (Hook) بدبابيس جميع المدن/العواصم المذكورة في السكربت إن كانت نقاطها فارغة
    hook_target = s.get("hook")
    if hook_target and hook_target.get("beats"):
        for hb in hook_target["beats"]:
            if hb.get("kind") == "map" and not hb.get("points"):
                all_pts = []
                seen_c = set()
                for other_sc in scenes_of(s):
                    for txt in (other_sc.get("on_screen", ""), other_sc.get("narration", "")):
                        c_name, c_dict = detect_city_in_text(txt)
                        if c_name and c_name not in seen_c and c_dict:
                            seen_c.add(c_name)
                            all_pts.append({"name": c_name, "lat": c_dict["lat"], "lon": c_dict["lon"], "dot": True})
                if all_pts:
                    hb["points"] = all_pts[:6]


def _maps_first_pass(targets):
    """Phase of `apply_beats`: خرائط أوّلاً — كل مقطع "photo" يصبح خريطة المكان المذكور في جملته،
    وإن لم يُذكر مكان يصبح مشهداً مرسوماً. لا صور فوتوغرافية في هذا المشروع."""
    if not MAPS_ONLY:
        return
    from . import maps_first
    for t in targets:
        beats = t.get("beats")
        if not isinstance(beats, list):
            continue
        for i, b in enumerate(beats):
            if not isinstance(b, dict) or b.get("kind") != "photo":
                continue
            sentence = b.get("narration") or t.get("narration") or ""
            nb = maps_first.map_beat_for(sentence, b, b.get("title") or "")
            if nb is None:
                nb = photo_to_text(b, sentence)
                if b.get("title") and not nb.get("title"):
                    nb["title"] = b["title"]
            if b.get("concept") and not nb.get("concept"):
                nb["concept"] = b["concept"]
            for k in ("narration", "role"):
                if b.get(k):
                    nb[k] = b[k]
            beats[i] = nb


def apply_beats(script, result, geo=None, llm_retry_fn: Optional[Callable[[List[str]], dict]] = None):

    """يدمج ناتج المخرج في السكربت بعد فحصه عبر BEAT_RULES (مع إعادة محاولة واحدة كحد أقصى للـ LLM) وتنظيفه."""
    from .scriptspec import scenes_of
    s = copy.deepcopy(script)
    result = result if isinstance(result, dict) else {}
    got = {x.get("id"): x.get("beats") for x in (result.get("scenes") or []) if isinstance(x, dict)}

    got = _retry_failed_plan(geo, got, llm_retry_fn, s, scenes_of)

    targets = _assign_scene_beats(geo, got, s, scenes_of)
    if map_only():
        _force_maps(geo, s, targets, scenes_of)

    _merge_visual_plan(geo, result, s, targets)

    _maps_first_pass(targets)
    _enrich_hook_map(s, scenes_of)
    _diversify_beats(s, targets)
    _storyteller_pass(s)
    s['body'] = [s.get('body1', {}), s.get('body2', {}), s.get('body3', {})]
    s['loop'] = s.get('cta', {})
    return s


def auto_beats(script, geo=None):

    """مقاطع آمنة بلا نموذج (من الـ visual الحالي)."""
    return apply_beats(script, {}, geo)


# Re-exported so `pipeline.direct_apply.<name>` keeps working.
from .direct_apply_passes import (  # noqa: E402,F401
    _diversify_beats,
    _storyteller_pass,
)
