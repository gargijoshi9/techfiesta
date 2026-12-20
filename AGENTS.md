# Instructions for coding assistants
Read `docs/product/PRD.md`, `docs/development/STATUS.md`, `docs/product/PLAN.md`, `docs/product/DESIGN.md`, and `docs/technical/CONTRACT.md` before editing. Follow the user's latest request first.
- Preserve the archived offline fallback in `archive/prototype/index.html` (`node archive/prototype/test.cjs`).
- Run `backend/.venv/bin/pytest backend/tests -v` and `cd frontend && npm run build` after changes. Report skipped checks honestly.
- No secrets, private medical data, invented results, fake heatmaps, or fallback from inference errors to synthetic output. No external image APIs. Do not log image data.
- Preserve keyboard access, responsive layout, manual radiologist override, and bounded displacement protection (`cap = 2`).
- Document model ID, weights source, license, preprocessing, and limitations in `docs/technical/MODEL_CARD.md` before claiming inference.
- Update `docs/development/STATUS.md` after changes with modified files, verification evidence, blockers, and the next exact step.
