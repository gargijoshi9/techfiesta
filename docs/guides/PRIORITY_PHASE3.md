# Phase 3 — Clinician priority, severity workflow and escalation

Baseline: gargijoshi9/techfiesta main da29ce8b693efdc9f012cf567843fe45e237ed45. Phase 1 ML and Phase 2 routine protection retained. This is a local research demo, not a clinical severity classifier or emergency dispatch system.

## Install
Stop both servers. Back up the repository and SQLite database (including WAL/SHM if they exist; copy after shutdown). Extract this ZIP into the repository root, preserving paths and replacing listed files only. Keep backend/.env, scripts/run_dev.ps1, samples, weights and all runtime data. No new dependencies.

The first backend startup adds five columns to examinations for priority level, reason, change time, emergency acknowledgement time and optimistic version. The migration preserves rows, review history, bypass counts, and existing emergency flags (mapped to emergency with migration reason, no invented historical time). New cases default to unassigned, never normal. Tests of actual SQLAlchemy migration require your installed backend. If startup fails, stop the app and preserve the DB backup; do not delete the database.

## Workflow
1. Upload/import de-identified research sample images. On Worklist or Examination Studio, select a pending examination.
2. The Clinician priority / severity panel displays the existing urgency assignment and model reliability concerns, including individual finding disagreement/insufficient model evidence. Model outputs, scores, Grad-CAM, quality and distribution warnings never assign clinical priority automatically.
3. Choose Unassigned, Routine, Urgent or Emergency and enter a reason (1–500 characters, no patient identifiers). Save; emergency assignment/removal requires confirmation in the UI. These are illustrative operator urgency categories, not validated radiographic severity grades.
4. Emergency becomes first in queue, ahead of urgent, then the Phase 2 routine algorithm. Equal clinician priority is FIFO by upload timestamp and stable ID. Clinician priority takes precedence over routine bypass/wait protection, and does not consume routine bypass counts. A routine case may still wait under emergency load; no guaranteed maximum wait.
5. Worklist displays emergency, unacknowledged emergency, urgent and unassigned counts for pending cases. Emergency requires explicit acknowledgement. Acknowledgement is local/in-app only, does not mark reviewed or lower priority. Actual review closes the pending alert; reassignment resets acknowledgement. Reviewed cases cannot be reprioritized.
6. Priority history displays latest 100 scoped audit events plus latest assignment and acknowledgement timestamp. Stale updates/acknowledgements return 409; refresh before making a new decision. The previous emergency toggle API is compatible, only mapping the emergency boolean to explicit operator action. The UI now requires rationale and uses the new versioned endpoint. There is no verified clinician identity, access control, messaging, external alert or clinical escalation protocol.

## Verify
From repository root (Windows PowerShell with existing venv):
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m pytest tests -v
cd ../frontend
npm run build
cd ..
.\scripts\run_dev.ps1
```
Expect 38 tests in the full suite (23 Phase 2, 12 new pure priority tests, 3 new API/migration tests). Tests use a temporary database and no genuine ML inference; use scripts/verify_multimodel.py separately. In this packaging environment 29 isolated tests (12+11+6), Python compilation, frontend build and archived prototype checks passed; SQLAlchemy/PyTorch dependencies unavailable, so full API/migration execution and interactive UI tests not run.

Manual test: keep at least three pending cases; mark later one Urgent and last Emergency, with explicitly fictional operator rationale. Verify next suggestion changes to Emergency; acknowledge it and verify it remains next, unacknowledged count decreases, and priority history shows both events. Review it; Urgent should move next. Review urgent and verify routine bypass counts did not increase. Change a pending emergency to Routine with reason and check the emergency count, schedule and history. Restart and confirm persisted state. Do not infer real clinical urgency from any image/model output. Timed synthetic simulator keeps the Phase 2 workload unchanged; recorded-case rank replay honors assigned emergency and urgent priority under all three policies.

## API
POST /api/cases/{id}/priority: {"level":"urgent","reason":"Demo operator decision","expected_version":0}
POST /api/cases/{id}/priority/acknowledge: {"expected_version":1}
GET /api/cases/{id}/priority/history: scoped audit entries.
Version starts at 0 and increments for assignment and acknowledgement. Invalid level or empty reason rejected; stale versions, no-op priority changes, reviewed rows and duplicate/non-emergency acknowledgement return 409 as applicable. API uses existing local unauthenticated demo design, not a clinical security model.

## Remaining
Phase 4 anatomical routing and body-part-specific medical models; EfficientNet training, calibration, independent model/segmentation benchmarks and reference fitting; authenticated clinician workflows and notification delivery; final docs. No automatic severity prediction implemented or claimed.

## ZIP contents
Modified:
- `backend/app/api/routes/cases.py`
- `backend/app/api/routes/dashboard.py`
- `backend/app/db/database.py`
- `backend/app/main.py`
- `backend/app/models/__init__.py`
- `backend/app/schemas/__init__.py`
- `backend/app/services/ingestion.py`
- `backend/app/services/queue_policy.py`
- `backend/app/services/scheduler.py`
- `backend/tests/test_api_and_scheduler.py`
- `docs/development/STATUS.md`
- `frontend/src/App.tsx`
- `frontend/src/pages/SimulatorPage.tsx`
- `frontend/src/pages/StudioPage.tsx`
- `frontend/src/pages/WorklistPage.tsx`
- `frontend/src/services/api.ts`
- `frontend/src/types/vigil.ts`

New:
- `backend/app/api/routes/triage.py`
- `backend/app/services/clinical_priority.py`
- `backend/app/services/clinical_triage.py`
- `backend/tests/test_clinical_priority.py`
- `docs/guides/PRIORITY_PHASE3.md`
- `frontend/src/components/ClinicalPriorityPanel.tsx`
