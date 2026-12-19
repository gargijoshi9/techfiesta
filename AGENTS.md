# Instructions for coding assistants
Read PRD.md, STATUS.md, PLAN.md, DESIGN.md and CONTRACT.md before editing. Follow the user's latest request first. Preserve this starter as an offline fallback. Work on the first unfinished milestone, test it and update STATUS.md with changed files, evidence, blockers and the next exact step. Keep commits small. Never silently change fixtures, thresholds or expected benchmark numbers to make tests pass.
- Run node test.cjs from root after changes. Run python smoke.py with Playwright Chromium when available. Report skipped checks honestly.
- Keep index.html self-contained. If splitting scripts, update the test harness in the same patch. Use a separate analysis page and local Python service for model work.
- No secrets, private medical data, invented results, fake heatmaps or fallback from inference errors to synthetic output. No external image APIs. Do not log image data.
- Keep the synthetic badge, human override, queue reset and original cohort comparison. Preserve keyboard access and responsive layout.
- Avoid rewrites and extra infrastructure during the deadline. Document model ID, weights source, license, preprocessing and limitations in MODEL_CARD.md before claiming inference.
