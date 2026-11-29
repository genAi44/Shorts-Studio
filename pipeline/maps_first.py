"""خرائط أوّلاً: الصور الفوتوغرافية ملغاة، والخريطة هي أساس كل مشهد.

`map_beat_for()` يحوّل جملة (أو مقطع "photo" قديماً) إلى مقطع `map` حقيقي للبلد/المدينة/المعلم
المذكور فيها، بنفس عنوان المقطع وكاميرته. يعيد None إذا لم تُذكر أي بقعة حقيقية في الجملة.
"""
from typing import Any, Dict, Optional


def _trim(text: str, n: int = 7) -> str:
    words = str(text or "").split()
    return " ".join(words[:n]).strip(".!؟?،:؛\"'»« ")


def map_beat_for(sentence: str, beat: Optional[Dict[str, Any]] = None,
                 title: str = "", geo: Any = None) -> Optional[Dict[str, Any]]:
    """خريطة المكان المذكور في الجملة (ISO3 + إحداثيات حقيقية)، أو None إن لم يُذكر مكان."""
    b = beat if isinstance(beat, dict) else {}
    text = " ".join(str(x or "") for x in (sentence, b.get("text"), b.get("must_show"), b.get("title"))).strip()
    if not text:
        return None
    if geo is None:
        try:
            from .geo import get_geo
            geo = get_geo()
        except Exception:
            geo = None

    countries, points, names_ar = [], [], []
    iso = str(b.get("entity_iso3") or "").upper()
    if iso:
        countries.append(iso)
    try:
        from .geo_overlay import extract_timed_geo_mentions
        mentions = extract_timed_geo_mentions(text, "", [], 150) or []
    except Exception:
        mentions = []
    for m in mentions:
        m_iso = str(m.get("iso3") or "").upper()
        if m_iso and m_iso not in countries:
            countries.append(m_iso)
        try:
            lat, lon = float(m.get("lat")), float(m.get("lon"))
        except (TypeError, ValueError):
            continue
        if len(points) >= 4 or any(abs(lat - p["lat"]) < 0.02 and abs(lon - p["lon"]) < 0.02 for p in points):
            continue
        points.append({"name": str(m.get("name_ar") or m.get("matched_token") or ""),
                       "lat": round(lat, 3), "lon": round(lon, 3), "dot": True})
        if m.get("name_ar") and str(m["name_ar"]) not in names_ar:
            names_ar.append(str(m["name_ar"]))
    if not countries and not points:
        try:
            from .geo import detect_city_in_text
            city, info = detect_city_in_text(text)
        except Exception:
            city, info = None, None
        if city and info:
            iso = str(info.get("iso") or "").upper()
            if iso:
                countries.append(iso)
            try:
                points.append({"name": city, "lat": float(info["lat"]), "lon": float(info["lon"]), "dot": True})
                names_ar.append(city)
            except (KeyError, TypeError, ValueError):
                pass
    if geo is not None:
        countries = [c for c in countries if geo.has(c)]
    if not countries and not points:
        return None
    out = {
        "kind": "map",
        "title": _trim(title or (names_ar[0] if names_ar else "") or b.get("entity_name_ar") or "", 7),
        "countries": countries[:4],
        "highlight": countries[:2],
        "points": points[:4],
        "camera": b.get("camera") or "zoom-in",
    }
    if not out["title"]:
        out["title"] = _trim(b.get("text") or sentence, 7)
    if b.get("concept"):
        out["concept"] = b["concept"]
    return out
