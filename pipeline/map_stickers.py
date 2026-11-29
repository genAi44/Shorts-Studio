"""Map stickers (map videos): small vector emoji placed ON the map at the place being talked about, popping in on
the word that names them (people, ships, war, oil, money...), plus a big year number when the narration says a year.
Only words of the narration trigger them, so nothing is invented. Assets: remotion/public/emoji (Noto, Apache-2.0)."""
import re

from .config import FPS

# emoji code -> Arabic word stems that call it (matched at the start of a word, after an optional "ال"/"و"/"ب"...)
STICKERS = {
    "1f465": ("سكان", "نسمة", "شعب", "مواطن", "بشر", "ناس", "مهاجر", "لاجئ"),
    "2693": ("سفين", "سفن", "ميناء", "موانئ", "أسطول", "بحار", "ملاح"),
    "2694": ("حرب", "حروب", "معرك", "جيش", "جيوش", "جنود", "غزو", "قتال"),
    "1f6e2": ("نفط", "بترول", "غاز"),
    "1f4b0": ("ثرو", "أموال", "مليار", "اقتصاد", "تجار", "دولار"),
    "1f451": ("ملك", "ملوك", "إمبراطور", "سلطان", "فرعون", "فراعن"),
    "1f3f0": ("قلع", "حصن", "حصون", "أسوار"),
    "1f3d4": ("جبل", "جبال", "قمة"),
    "1f54c": ("مسجد", "مساجد", "جامع"),
    "1f4dc": ("معاهد", "اتفاقي", "دستور", "وثيق"),
    "1f48e": ("ألماس", "كنز", "كنوز", "جواهر"),
}
_PREFIX = r"(?:و|ف)?(?:ب|ل|ك)?(?:ال|ل)?"  # والسفن، للسفن، بالسفن
_RX = {code: re.compile(r"^" + _PREFIX + "(?:" + "|".join(map(re.escape, stems)) + ")") for code, stems in STICKERS.items()}
_YEAR = re.compile(r"^(1[0-9]{3}|20[0-9]{2}|١[٠-٩]{3}|٢٠[٠-٩]{2})$")
_PUNCT = re.compile(r"[^\w٠-٩]+")
MAX_STICKERS = 3


def attach(overlay, words):
    """Adds overlay['stickers'] (emoji on the map) and overlay['years'] (big year numbers) from the scene words."""
    if not overlay or not overlay.get("waypoints"):
        return
    wps = overlay["waypoints"]
    stickers, years, used = [], [], set()
    for w in words or []:
        tok = _PUNCT.sub("", str(w.get("t") or ""))
        if not tok:
            continue
        frame = max(0, int(round(float(w.get("s") or 0) * FPS)) - 3)  # visuals lead their word by a few frames
        if _YEAR.match(tok) and not any(y["text"] == tok for y in years):
            years.append({"text": tok, "trigger_frame": frame})
            continue
        if len(stickers) >= MAX_STICKERS:
            continue
        code = next((c for c, rx in _RX.items() if c not in used and rx.match(tok)), None)
        if not code:
            continue
        vp = overlay.get("viewport") or {}
        inside = [wp for wp in wps if 0 <= wp["x"] <= vp.get("w", 840) and 0 <= wp["y"] <= vp.get("h", 520)]
        if not inside:
            continue  # every place is off the map frame (an ocean far away): no sticker floating in the void
        wp = ([wp for wp in inside if wp.get("trigger_frame", 0) <= frame] or inside[:1])[-1]
        # slot = which side of the place it sits on (the renderer offsets it in screen pixels, whatever the zoom)
        stickers.append({"emoji": code, "x": wp["x"], "y": wp["y"], "slot": len(stickers), "trigger_frame": frame})
        used.add(code)
    if stickers:
        overlay["stickers"] = stickers
    if years:
        overlay["years"] = years[:2]
