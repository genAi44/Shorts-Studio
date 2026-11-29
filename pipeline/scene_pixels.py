"""Split from `pipeline/scene_author.py` (re-exported there): pixel measurements of rendered test frames."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

FLAT_STD = 6.0


def _flat(path: Path) -> bool:
    import numpy as np
    from PIL import Image
    arr = np.asarray(Image.open(path).convert("L"), dtype="float32")
    return float(arr[280:1380, :].std()) < FLAT_STD


def _ink_ratio(path: Path, box: Any) -> Optional[float]:
    """Share of a screen box that is actually painted (pixels that differ from the box's dominant colour).
    A hero SVG of one empty outline plus two dots paints ~5%; a real illustration paints well over 20%.
    None when the box is too small to measure (the other hero checks already report that)."""
    import numpy as np
    from PIL import Image
    try:
        x0, y0, x1, y1 = (int(round(float(v))) for v in list(box)[:4])
        arr = np.asarray(Image.open(path).convert("RGB"), dtype=np.int16)
        h, w = arr.shape[:2]
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
        if x1 - x0 < 40 or y1 - y0 < 40:
            return None
        flat = arr[y0:y1, x0:x1].reshape(-1, 3)
        q = flat // 16
        codes = q[:, 0] * 256 + q[:, 1] * 16 + q[:, 2]
        bg_code = int(np.bincount(codes, minlength=4096).argmax())
        bg = flat[codes == bg_code].mean(axis=0)
        return float((np.abs(flat - bg).max(axis=1) > 24).mean())
    except Exception:  # noqa: BLE001 - a failed measurement must not fail the scene on its own
        return None
