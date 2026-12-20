# Current Handoff

Done (Full End-to-End Implementation):
- **Backend (`backend/`)**: FastAPI + SQLAlchemy + SQLite (`vigil.db`), TorchXRayVision `densenet121-res224-chex` on Apple `mps` (~25.4 ms avg latency), genuine coordinate-aligned Grad-CAM (`gradcam.py`), intensity-only TTA prediction stability (`uncertainty.py`), k-NN cosine distance distribution shift monitor (`distribution_shift.py`), and atomic VIGIL bounded-displacement scheduler (`scheduler.py`).
- **Dataset (`data/`)**: Acquired `22` real de-identified frontal chest X-rays (`14` samples + `8` patient-disjoint reference images) with `data/samples/manifest.json` and `data/reference/reference_embeddings.npz`.
- **Frontend (`frontend/`)**: React + TypeScript + Vite + Tailwind CSS + Lucide + Recharts workstation with 4 backend-driven screens (Radiologist Worklist, AI Examination Studio with zoom/pan/windowing/Grad-CAM opacity, Retrospective Queue Policy Comparison, and Model Reliability Centre).
- **Offline Fallback**: Original self-contained `index.html` preserved at root and archived at `archive/index_offline_fallback.html`.

Verification:
- `node test.cjs` passed (`Queue checks passed`).
- `backend/.venv/bin/pytest backend/tests -v` passed (`3 passed`).
- `cd frontend && npm run build` passed (`tsc -b && vite build`).
- `verify_model.py`, `prepare_reference.py`, and end-to-end `POST /api/cases/import-samples` (14 real radiographs) all passed.
- Skipped: Playwright/Chrome DevTools browser visual checks (Playwright and Chrome remote debugging unavailable in this environment) and SIIM-ACR Kaggle download/evaluation (no `~/.kaggle` credentials configured).

Next exact step:
- Run `./run_dev.sh` and open `http://127.0.0.1:5173` in a browser for live visual inspection and hackathon demonstration.
