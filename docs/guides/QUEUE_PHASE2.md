# Phase 2: queue processing and timed research simulation

Baseline: gargijoshi9/techfiesta main 1c5704a51f028da4a69585289cc8a4e2af00d825; Phase 1 code retained. Does not replace the locally fixed run_dev.ps1. No changes to ML weights or database schema.

## Install
Stop both servers, back up the project and data/database (including any WAL files), extract the ZIP into the repository root preserving paths, replace listed files only. Keep private backend/.env, runtime data, local startup fixes and all other files. No new dependencies.
Optional private backend/.env settings (defaults shown):
```dotenv
VIGIL_BYPASS_CAP=2
VIGIL_WAIT_PROTECTION_SECONDS=600
```
The wait threshold is an illustrative research configuration, not a clinical target. Keep cap 2 for the live project demo. Restart the app after configuration changes.

## Live queue
At a single clock instant, sort pending cases by upload timestamp and stable ID. Clinician-marked emergency first (existing flag only; no new emergency classification). Otherwise, select the first eligible AI-flagged case strictly before the first protected case. A case is protected after reaching the bypass cap or waiting threshold. If no such eligible flag exists, select the earliest arrival. Cap zero disables routine promotion. Reliability concerns and unavailable predictions cannot be routinely promoted. Waiting-time protection and bypass limit do not guarantee a maximum actual wait, particularly under overload or clinician overrides.
Queue preview uses detached pure cases with simulated bypass counts, no writes. Actual review recomputes the suggestion at decision time; a stale/out-of-order suggested review is HTTP 409 and requires refresh or an explicit override. Only an actual routine AI promotion consumes bypasses. Emergency and manual override are separate; neither consumes routine bypasses. SQLite serializes review decisions with BEGIN IMMEDIATE; other database deployments and concurrent multi-user workflows have not been validated. Worklist refreshes roughly every 15 seconds when idle. No background inference processing or distributed worker queue introduced.

## Timed simulation
Queue Policy > Timed hospital queue simulation > Run paired simulation. Synthetic trace is generated from a seed, with variable arrival gaps and reviewer service durations; a single non-preemptive reviewer processes every case. The same trace is reused by FIFO (with existing clinician priority), unbounded model flags first, and VIGIL. Ground truth fixture labels are used only for evaluation, never selection; positive rate, flag behavior and clinician priorities are illustrative random parameters, not measured hospital or model characteristics. Results pool cases across repeated paired workloads (seed increments per run). Mean, nearest-rank p95, max wait, positive wait, missed-positive wait, manual-review wait and routine bypass counts are computed from the traces. Missed positive = synthetic positive without an eligible flag, including reliability gating. Zero VIGIL protection violations counts routine promotions across protected cases; does not measure actual clinical safety. Recorded-case rank replay remains separate and treats all cases as available at once. No clinical accuracy or actual hospital outcome claims.

## Verify
From an activated backend venv, repository root PowerShell:
```powershell
cd backend
python -m pytest tests -v
python scripts/verify_multimodel.py
cd ../frontend
npm run build
cd ..
.\scripts\run_dev.ps1
```
API tests now use an isolated temporary SQLite DB and test images. They deliberately disable model loading, so use the separate smoke test for genuine ML. In the full test suite expect 23 tests (9 previous + 11 pure + 3 API tests). Tests of this ZIP: 11 pure queue tests, 6 Phase 1 tests, syntax, UI build and archived prototype test passed; full ML/API tests could not be rerun in the packaging environment because PyTorch and SQLAlchemy were not installed. Run on your Windows installation.

Open http://127.0.0.1:5173, import several unused approved sample images through Worklist, choose Review next and inspect audit; use explicit Review now for overrides. With cases pending longer than the configured wait threshold, check Protected and reason. The live queue may contain zero eligible model flags if reliability gates (e.g. insufficient reference data) are active; do not bypass the gates to demonstrate the algorithm. Use synthetic simulation for controlled comparisons.
Open Queue Policy, select cap 2, click Run paired simulation; default 5 × 60 = 300 reviewed fixture cases per policy, with zero VIGIL protection violations and maximum routine bypasses <= 2. Cap 0 produces the same timed result as FIFO; change seed, arrival/service rate and cap, rerun. Endpoint GET /api/queue/simulate is read-only: query params seed,count,arrival_mean,service_mean,cap,max_wait,repeats. Existing GET /api/queue/compare is recorded-case rank replay.

## Pending
Phase 3 clinician-authored severity and emergency escalation, Phase 4 anatomical routing and models, EfficientNet training, reference embedding fitting and independent evaluation, calibration, segmentation, production multi-user security and clinical validation. User's earlier locally corrected Windows startup script stays unchanged.

## Exact ZIP contents

Modified:
- `backend/.env.example`
- `backend/app/api/routes/cases.py`
- `backend/app/api/routes/dashboard.py`
- `backend/app/api/routes/queue.py`
- `backend/app/core/config.py`
- `backend/app/schemas/__init__.py`
- `backend/app/services/ingestion.py`
- `backend/app/services/scheduler.py`
- `backend/tests/test_api_and_scheduler.py`
- `docs/development/STATUS.md`
- `frontend/src/App.tsx`
- `frontend/src/pages/SimulatorPage.tsx`
- `frontend/src/pages/WorklistPage.tsx`
- `frontend/src/services/api.ts`
- `frontend/src/types/vigil.ts`

New:
- `backend/app/services/queue_policy.py`
- `backend/app/services/queue_simulation.py`
- `backend/tests/test_queue_policy.py`
- `docs/guides/QUEUE_PHASE2.md`
- `frontend/src/pages/TimedSimulation.tsx`
