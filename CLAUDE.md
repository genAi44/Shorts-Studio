# shorts-studio — project rules

This repo (Python pipeline + `remotion/`) makes **map videos only**: every scene is a map (`map`, `map_pin`, `area_map`).
It is separate from the vector-only `remotion-studio/` protocol described in `~/Desktop/CLAUDE.md`.

- **No images.** The engine never fetches or imports photos (the Wikimedia/Pexels layer `pipeline/media.py` was removed).
  No raster files in the repo; textures are generated SVG (`remotion/public/grain.svg`). Banned: photos, AI-generated
  images, real-brand logos.
- `MAP_ONLY` in `.env` (default on, `config.map_only()` / `MAPS_ONLY`): the director, studio and authoring stages keep
  every scene a map. `MAP_ONLY=0` restores mixed drawn scenes (still no photos).
- Every number shown on screen must appear in the scene narration (`direct.py::_number_in_text`).
- A flag badge is shown only when the scene concerns exactly one country (`visual_tools.py`).
- Rule 1.2 (no text-only scenes) still applies (`visual_qa.py`).
