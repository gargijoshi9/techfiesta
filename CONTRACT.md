# Behavior and proposed local API
Synthetic cases use id, s (fixture score 0–100), b (AI bypass count) and pos (ground truth visible only to evaluation). All arrive together in input order. Three minutes per service. Flag threshold 70 is illustrative. Select the first flagged scan strictly before the first protected case, otherwise select the oldest. Each earlier pending case gains one bypass. A manual selection adds none. No clock guarantee. At cap 0 this is FIFO. Ground truth never enters selection.

Future endpoint POST /api/analyze, multipart field file, permitted de-identified frontal chest PNG/JPEG under 10 MB. Check decoded format, dimensions and pixel budget before inference. No retention. Use one same-origin local service bound to loopback. Return JSON with these fields:
- source = live or cached, model_id, finding = pneumothorax, score (number with explicit score_type), calibrated (boolean), latency_ms, warnings (string array), shift_status (unavailable, within_reference or warning), overlay_png_base64 (nullable).
- Cached results require matching image digest and model version. Keep all outputs outside synthetic queue. No endpoint exists yet.
- 413 oversized, 415 unsupported, 422 invalid, 503 unavailable. Clear stale outputs, show manual review and retry. Test offline, malformed input and rapid file switching.
