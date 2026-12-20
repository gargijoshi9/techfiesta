# VIGIL — Uncertainty-Aware Medical Imaging Triage (HC-05)

Research prototype for **PICT TechFiesta 2027 (Problem Statement HC-05)**: bounded-displacement radiologist worklist triage with real pretrained chest X-ray inference, Grad-CAM attribution, TTA prediction stability, and reference-based distribution shift monitoring.

> **Research use only**: Not for autonomous diagnosis, patient-facing advice, or clinical deployment. Every radiograph requires human radiologist review.

## Quick Start

### 1. Environment & Dependencies
```bash
python3.13 -m venv backend/.venv
backend/.venv/bin/pip install --upgrade pip
backend/.venv/bin/pip install -r backend/requirements.txt
cp backend/.env.example backend/.env

cd frontend && npm install && cd ..
```

### 2. Acquire Real Public Samples & Verify Model
```bash
backend/.venv/bin/python backend/scripts/download_samples.py
backend/.venv/bin/python backend/scripts/verify_model.py
backend/.venv/bin/python backend/scripts/prepare_reference.py
```

### 3. Run Backend & Frontend
```bash
./run_dev.sh
```
- **Frontend**: `http://127.0.0.1:5173`
- **Backend API & Docs**: `http://127.0.0.1:8000/docs`

### 4. Run Tests
```bash
node test.cjs
backend/.venv/bin/pytest backend/tests -v
cd frontend && npm run build
```

### Offline Fallback
The original self-contained offline prototype remains preserved at `index.html` and `archive/index_offline_fallback.html`.
