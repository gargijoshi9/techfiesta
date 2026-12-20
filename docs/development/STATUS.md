# Current Handoff

Done (Repository Restructuring & Refactoring):
- **Root Cleanup**: Organized root to `backend/`, `frontend/`, `data/`, `docs/`, `scripts/`, `tests/`, `archive/`, `.gitignore`, `AGENTS.md`, `CLAUDE.md`, `LICENSE`, `README.md`.
- **Documentation (`docs/`)**: Grouped into `docs/product/` (`PRD.md`, `DESIGN.md`, `PLAN.md`), `docs/technical/` (`CONTRACT.md`, `DATASET.md`, `MODEL_CARD.md`), `docs/guides/` (`SETUP.md`, `DEMO_GUIDE.md`), and `docs/development/` (`STATUS.md`, `TEST_RESULTS.md`). Updated `AGENTS.md`, `CLAUDE.md`, and `README.md`.
- **Data & Runtime Storage (`data/`)**: Consolidated `samples/`, `reference/`, `evaluation/`, `weights/`, `uploads/`, `heatmaps/`, and `database/vigil.db` under `data/` using centralized `pathlib.Path` settings in `backend/app/core/config.py` (CWD-independent, auto-creates missing runtime dirs).
- **Backend (`backend/app/`)**: Refactored into `api/routes/`, `core/`, `db/`, `models/`, `schemas/`, `services/` (`scheduler.py`, `ingestion.py`), `ml/` (`inference.py`, `preprocessing.py`, `gradcam.py`, `uncertainty.py`, `distribution_shift.py`), and `utils/`.
- **Frontend (`frontend/src/`)**: Extracted `components/layout/Header.tsx` and `utils/format.ts` while preserving the exact UI, Tailwind styling, and centralized `services/api.ts`.
- **Fresh-Clone Reproducibility**: Added cross-platform idempotent `scripts/setup.sh` & `scripts/setup.ps1`, plus `scripts/run_dev.ps1` alongside `scripts/run_dev.sh`. Updated `backend/scripts/download_samples.py` to deterministically reproduce the 22 verified images from `data/samples/manifest.json` with SHA-256 verification, and updated `backend/.env.example` to default to CWD-independent `REPO_ROOT` paths.
- **UI/UX Refinement (`frontend/`)**: Bundled `@fontsource-variable/inter` locally, standardized `#F5F7F9` / `#102F39` / `#73DFCA` clinical hierarchy and sentence case, added accessible `InfoTooltip` component, preserved Worklist search/filter/scroll across navigation, added `Upload X-ray` dropdown and 10-per-page pagination across Worklist/Queue Policy/Activity History, added Previous/Next/Back navigation and `Technical details` disclosure in Examination Studio, simplified Queue Policy and Model Reliability labels, and compacted footer to one line.
- **Scripts & Legacy Archive**: Moved `run_dev.sh` to `scripts/run_dev.sh` (resolves repo root from script location) and archived `index.html`, `test.cjs`, and `smoke.py` in `archive/prototype/`.

Verification:
- `backend/.venv/bin/pytest backend/tests -v` passed (`3 passed`).
- `cd frontend && npm run build` passed (`tsc -b && vite build`).
- `node archive/prototype/test.cjs` passed (`Queue checks passed`).
- `verify_model.py`, end-to-end sample import (`14` real radiographs), heatmap retrieval, scheduling, and `scripts/run_dev.sh` startup verified.
- Skipped: Playwright/Chrome DevTools browser visual checks (Playwright and Chrome remote debugging unavailable in this environment).

Next exact step:
- Run `./scripts/run_dev.sh` and open `http://127.0.0.1:5173` for live demonstration.
