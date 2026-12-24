# VIGIL Setup Guide

## Prerequisites
- macOS (Apple Silicon MPS or CPU), Linux, or Windows
- Python **3.11, 3.12, or 3.13** (`PyTorch` & `TorchXRayVision` wheel compatibility)
- Node.js **20+** and `npm`
- Internet access on first setup to install packages, download `densenet121-res224-chex` weights, and fetch the 22 public chest radiographs listed in `data/samples/manifest.json`

## Automated Setup (Recommended)

### macOS / Linux
```bash
./scripts/setup.sh
./scripts/run_dev.sh
```

### Windows (PowerShell)
```powershell
.\scripts\setup.ps1
.\scripts\run_dev.ps1
```

Both setup scripts are **idempotent** and preserve existing `.env`, database records, and downloaded files. They:
1. Create `backend/.venv` and install `backend/requirements.txt`.
2. Copy `backend/.env.example` to `backend/.env` if missing.
3. Install `frontend/` packages via `npm ci`.
4. Run Alembic migrations (`cd backend && .venv/bin/alembic upgrade head`) when using Neon PostgreSQL, or initialize local SQLite tables in `data/database/vigil.db`. See [docs/technical/NEON_SETUP.md](../technical/NEON_SETUP.md) for Neon configuration.
5. Download the exact 22 public radiographs (`14` sample + `8` reference) from `data/samples/manifest.json` with SHA-256 verification.
6. Download/verify `densenet121-res224-chex` weights and build `data/reference/reference_embeddings.npz`.

## Manual Setup (Alternative)

### 1. Backend Environment
```bash
python3.13 -m venv backend/.venv
backend/.venv/bin/pip install --upgrade pip
backend/.venv/bin/pip install -r backend/requirements.txt
cp backend/.env.example backend/.env
```

### 2. Frontend Environment
```bash
cd frontend && npm ci && cd ..
```

### 3. Initialize Database, Datasets, Model & Reference Set
```bash
cd backend && .venv/bin/python -c "from app.db.database import Base, engine; import app.models; Base.metadata.create_all(bind=engine)" && cd ..
backend/.venv/bin/python backend/scripts/download_samples.py
backend/.venv/bin/python backend/scripts/verify_model.py
backend/.venv/bin/python backend/scripts/prepare_reference.py
```

### 4. Start Both Servers
```bash
./scripts/run_dev.sh
```
Or manually in two terminals from the repository root:
```bash
# Terminal 1 (Backend on :8000)
cd backend && .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 (Frontend on :5173)
cd frontend && npm run dev -- --host 127.0.0.1 --port 5173
```

## Run Tests
```bash
backend/.venv/bin/pytest backend/tests -v
cd frontend && npm test && npm run build
node archive/prototype/test.cjs
```

## Calibration, Held-Out Evaluation & Isolated Queue Demonstration
```bash
backend/.venv/bin/python backend/scripts/run_batch_inference.py --split calibration
backend/.venv/bin/python backend/scripts/calibrate_model.py
backend/.venv/bin/python backend/scripts/run_batch_inference.py --split evaluation
backend/.venv/bin/python backend/scripts/evaluate_model.py
backend/.venv/bin/python backend/scripts/demonstrate_queue_policies.py
```
