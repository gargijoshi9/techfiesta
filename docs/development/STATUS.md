# Current Handoff

## Dataset-independent clinical UI refinement (ZIP, not pushed)
- Reworked Worklist, Examination Studio, review-order comparison, timed simulation and reliability pages with professional restrained clinical styling, plain-language findings and metrics, explicit unavailable states, clinician priority controls and technical details on demand.
- Modified frontend App, styles, Header, ClinicalPriorityPanel, AnatomyPanel, all four pages plus TimedSimulation and types; added ClinicalUI components, clinicalLanguage helpers and fixture-only render test. No backend routes, ML logic, queue thresholds or schema changed. See docs/guides/CLINICAL_UI_PHASE.md.
- TypeScript/Vite build, static render assertions and archived queue checks passed. Browser executable and full backend test dependencies unavailable, so real interactive workflow/visual and API tests remain local.
- Next: integrate ZIP and follow local acceptance checklist, then implement calibration and evaluation when labelled data arrives.

## Phase 4 — Multi-region routing (ZIP, not pushed)
- Added body-part selection, safe checkpoint routing, anatomy suggestions, reanalysis with audit/versioning, non-destructive migration, regional training and manifest checks.
- Regional results remain manual-review-only; chest AI queue logic and metrics use confirmed chest examinations only.
- 38 dependency-free tests passed, Python compilation and frontend build passed. Full API tests await local dependencies. No trained regional/anatomy checkpoints or clinical validation supplied. See docs/guides/ANATOMY_PHASE4.md.

## Phase 3 — Clinician priority and emergency acknowledgement (ZIP, not pushed)
- Added operator-assigned unassigned/routine/urgent/emergency severity workflow, reasons and audit history, version checks, acknowledgement, pending counters and queue precedence. Model evidence/reliability remains advisory and no urgency is inferred from scores. Additive schema migration preserves rows and legacy emergency flags; no external notification or authenticated clinician role.
- Modified models/database/startup/schemas, priority-aware scheduler/policy, serialization, cases/dashboard routes, API tests, App/API/types and Worklist/Studio/Simulator; added priority state/service/routes/panel/tests. See docs/guides/PRIORITY_PHASE3.md.
- Verification: 12 new pure tests and 17 previous pure tests passed, syntax, frontend production build and archived queue checks passed. Full API/DB migration tests not executable here (missing ML and SQLAlchemy dependencies); run 38-test suite locally and verify priority assignment/acknowledgement, restart and review order. Phase 2 user reports app working and commit is on remote main.
- Next: verify Phase 3 and implement body-part routing/modellers; independent ML evaluation and production validation remain pending.

## Phase 2 — Queue processing (ZIP, not pushed)
- Shared deterministic queue policy, waiting-time protection, stale suggestion rejection, SQLite review serialization, live worklist refresh, timed paired synthetic traces and wait/bypass metrics. No database schema change or ML change. Existing clinician emergency flag preserved.
- Changed backend config, queue/cases/dashboard routes, schemas, ingestion/scheduler, test isolation; added queue policy/simulation and tests. Frontend App/API/types, worklist and simulator updated; added TimedSimulation. See docs/guides/QUEUE_PHASE2.md for installation and verification.
- Verification: 11 queue tests, 6 Phase 1 tests, Python compilation, frontend build (existing bundle-size warning), archived queue checks passed. Full API/model tests unavailable here due to missing dependencies. Phase 1 user reported 9 tests and actual inference smoke test passed and provided frontend comparison screenshot.
- Next exact step: install ZIP, run full suite locally, use Queue Policy timed simulation and verify live worklist; then implement clinician severity/emergency mechanism. No clinical wait guarantees.

## Latest update (manual review count)
- The manual review KPI remains a pending count and now also includes pending examinations whose prediction is unavailable, even if an older record lacks the explicit `needs_manual_review` flag. Reviewed cases leave the pending count.
- Renamed the KPI to “Manual review pending” to make its meaning clear. Added an API regression check that manually reviewing a flagged pending examination decreases the count by one.
- Modified files: `backend/app/api/routes/dashboard.py`, `backend/tests/test_api_and_scheduler.py`, `frontend/src/pages/WorklistPage.tsx`, `docs/development/STATUS.md`.
- Verification: backend pytest `3 passed`; frontend production build passed; archived fallback check passed; `git diff --check` passed.
- Blockers: none. Pytest emitted existing dependency/source-change warnings and Vite emitted its large-bundle advisory.
- Next exact step: run the app, flag a case for manual review, click “Review now,” and confirm the pending count drops by one.

## Latest update (worklist order and Grad-CAM)
- Pending cases are now returned and displayed in simulated scheduler review order. The queue replays bypass counts on detached examination copies, preserving database state; reviewed cases remain after pending cases in the all-cases view.
- Heatmap root cause: Grad-CAM applied ReLU to the class contribution map. For 19 of 22 existing predictions the signed map was entirely negative, so it was treated as empty and marked unavailable. The overlay now uses absolute class-contribution magnitude; it shows strength but does not encode contribution direction. `14/14` public sample images now generated available overlays in a direct model check.
- Modified files: `backend/app/api/routes/queue.py`, `backend/app/ml/gradcam.py`, `backend/tests/test_api_and_scheduler.py`, `frontend/src/pages/WorklistPage.tsx`, `docs/technical/MODEL_CARD.md`, `docs/development/STATUS.md`.
- Verification: backend pytest `3 passed`; frontend production build passed; archived fallback check passed (`Queue checks passed`); direct Grad-CAM check `14/14 available`.
- Blockers: none. Existing pytest and PyTorch emitted dependency/source-change warnings; the frontend build emitted its existing large-chunk advisory.
- Next exact step: start backend and frontend locally, then confirm a flagged case appears at the top of the pending table and heatmap overlays load in Studio.

Done (Repository Restructuring & Refactoring):
- **Root Cleanup**: Organized root to `backend/`, `frontend/`, `data/`, `docs/`, `scripts/`, `tests/`, `archive/`, `.gitignore`, `AGENTS.md`, `CLAUDE.md`, `LICENSE`, `README.md`.
- **Documentation (`docs/`)**: Grouped into `docs/product/` (`PRD.md`, `DESIGN.md`, `PLAN.md`), `docs/technical/` (`CONTRACT.md`, `DATASET.md`, `MODEL_CARD.md`), `docs/guides/` (`SETUP.md`, `DEMO_GUIDE.md`), and `docs/development/` (`STATUS.md`, `TEST_RESULTS.md`). Updated `AGENTS.md`, `CLAUDE.md`, and `README.md`.
- **Data & Runtime Storage (`data/`)**: Consolidated `samples/`, `reference/`, `evaluation/`, `weights/`, `uploads/`, `heatmaps/`, and `database/vigil.db` under `data/` using centralized `pathlib.Path` settings in `backend/app/core/config.py` (CWD-independent, auto-creates missing runtime dirs).
- **Backend (`backend/app/`)**: Refactored into `api/routes/`, `core/`, `db/`, `models/`, `schemas/`, `services/` (`scheduler.py`, `ingestion.py`), `ml/` (`inference.py`, `preprocessing.py`, `gradcam.py`, `uncertainty.py`, `distribution_shift.py`), and `utils/`.
- **Frontend (`frontend/src/`)**: Extracted `components/layout/Header.tsx` and `utils/format.ts` while preserving the exact UI, Tailwind styling, and centralized `services/api.ts`.
- **Fresh-Clone Reproducibility**: Added cross-platform idempotent `scripts/setup.sh` & `scripts/setup.ps1`, plus `scripts/run_dev.ps1` alongside `scripts/run_dev.sh`. Updated `backend/scripts/download_samples.py` to deterministically reproduce the 22 verified images from `data/samples/manifest.json` with SHA-256 verification, and updated `backend/.env.example` to default to CWD-independent `REPO_ROOT` paths.
- **Step 3 — Labelled Dataset Acquisition & Splitting**: Acquired `738` unique-patient frontal NIH ChestX-ray14 radiographs (`140` Pneumothorax+, `598` Pneumothorax−, `99 MB` on disk) via `backend/scripts/download_labelled_dataset.py`, split into patient-disjoint `calibration` (`200`), `evaluation` (`498`), and `demonstration` (`40`) under `data/labelled/` (`prepare_labelled_dataset.py`), and verified (`validate_dataset.py`: `0` duplicates, `0` patient overlap, inference compatibility confirmed; `56` backend tests passed). Documented in `docs/technical/LABELLED_DATASET_REPORT.md`.
- **ML Inference, Agreement & Reference Dataset Phase 1**: Audited `densenet121-res224-chex` (`op_thresh` Pneumothorax `0.0531`) vs `resnet50-res512-all` (`op_thresh` `0.5072`) via `backend/scripts/diagnose_model_agreement.py` (`docs/technical/model_agreement_diagnostics.csv`), proving `op_norm` scale mismatch + global 3-finding gating caused 12/14 disagreements (10/14 agree on Pneumothorax alone). Added `classify_reliability_gates()` and `experimental_finding_specific_eligible()` in `model_agreement.py` (experimental only; live scheduler unchanged). Built 100-image patient-disjoint `data/reference_v2/` (`reference_embeddings_v2.npz`, LOO p95 `0.1601`, sample warnings reduced from `4/14` to `2/14`). Documented in `docs/technical/MODEL_AGREEMENT_AUDIT.md` and `docs/technical/REFERENCE_DATASET_REPORT.md`.
- **Neon PostgreSQL & Alembic Migration**: Configured `DATABASE_URL` (pooled runtime) and `DIRECT_DATABASE_URL` (direct Alembic) with `psycopg` 3 (`pool_pre_ping=True`, `pool_size=5`), initialized Alembic (`0001_initial_schema` stamped on Neon with 0 drift), added PostgreSQL `FOR UPDATE` row locking in `scheduler.py` and `clinical_triage.py`, prepared `STORAGE_BACKEND=local|s3` in `storage.py`, backed up `data/database/vigil.db` to `data/database/vigil.db.backup_20261223`, and verified `backend/scripts/migrate_sqlite_to_neon.py --dry-run` (`14` exams, `0` sensitive warnings). Documented in `docs/technical/NEON_SETUP.md`.
- **UI/UX Refinement (`frontend/`)**: Bundled `@fontsource-variable/inter` locally, standardized `#F5F7F9` / `#102F39` / `#73DFCA` clinical hierarchy and sentence case, added accessible `InfoTooltip` component, preserved Worklist search/filter/scroll across navigation, added `Upload X-ray` dropdown and 10-per-page pagination across Worklist/Queue Policy/Activity History, added Previous/Next/Back navigation and `Technical details` disclosure in Examination Studio, simplified Queue Policy and Model Reliability labels, and compacted footer to one line.
- **Scripts & Legacy Archive**: Moved `run_dev.sh` to `scripts/run_dev.sh` (resolves repo root from script location) and archived `index.html`, `test.cjs`, and `smoke.py` in `archive/prototype/`.

Verification:
- `backend/.venv/bin/pytest backend/tests -v` passed (`3 passed`).
- `cd frontend && npm run build` passed (`tsc -b && vite build`).
- `node archive/prototype/test.cjs` passed (`Queue checks passed`).
- `verify_model.py`, end-to-end sample import (`14` real radiographs), heatmap retrieval, scheduling, and `scripts/run_dev.sh` startup verified.
- Skipped: Playwright/Chrome DevTools browser visual checks (Playwright and Chrome remote debugging unavailable in this environment).

Next exact step:
- Start the backend and frontend locally, then confirm a flagged case appears first in the pending table and heatmap overlays load in Studio.

## Dataset-independent clinical UI refinement
- Reworked frontend App, global CSS, Header, WorklistPage, StudioPage, SimulatorPage, TimedSimulation, ReliabilityPage, ClinicalPriorityPanel, AnatomyPanel and the model prediction type; added ClinicalUI components, clinicalLanguage helpers, and a fixture render test.
- Preserved existing APIs and rules; no ML, DB or scheduling changes. Metrics without evidence are unavailable, synthetic simulation is explicitly identified, and uncalibrated model scores are not presented as probabilities or severity.
- Verification: production TypeScript/Vite build, frontend fixture render/wording checks, and archived offline queue checks passed. Browser visual and live API checks unavailable; backend test environment not installed.
- Next exact step: run the local visual/interaction checklist in `docs/guides/CLINICAL_UI_PHASE.md` before committing. Actual calibration and evaluation still require the labelled datasets.

## Phase 6 — Shared research media (ZIP, not pushed)
- Added database binary storage with scoped media references, SHA-256/size/type checks, and transactional upload/reanalysis/delete. SQLite local mode retained, no fallback on shared failures.
- Added Alembic 0004, repaired old SQLite reference_version startup migration, expanded health fields, added legacy Neon media backfill script (dry-run default), and storage validation / isolated database / API tests.
- Files: backend config, database, models, main, ingestion, cases and health routes, schemas, storage, .env.example, API test; new media_validation, migration, script, tests, and docs/guides/SHARED_MEDIA_PHASE6.md.
- Evidence: 44 pure tests passed, compileall passed, clinical frontend build and archived queue checks passed. Database integration and actual Neon operations not verified here (missing dependencies and no credentials used).
- Next exact step: configure matching isolated Neon test DB on both laptops, migrate once, run locally, then follow two-laptop acceptance test. Local-only SQLite examination history is not automatically merged.
