# VIGIL Setup Guide

## Prerequisites
- macOS (Apple Silicon MPS or CPU), Linux, or Windows
- Python 3.11–3.13 (`/usr/local/bin/python3.13` verified on macOS arm64)
- Node.js 20+ and npm

## 1. Backend Environment
```bash
python3.13 -m venv backend/.venv
backend/.venv/bin/pip install --upgrade pip
backend/.venv/bin/pip install -r backend/requirements.txt
cp backend/.env.example backend/.env
```

## 2. Frontend Environment
```bash
cd frontend
npm install
cd ..
```

## 3. Download Real Public Chest X-Rays & Prepare Reference Set
```bash
backend/.venv/bin/python backend/scripts/download_samples.py
backend/.venv/bin/python backend/scripts/verify_model.py
backend/.venv/bin/python backend/scripts/prepare_reference.py
```

## 4. Start Both Servers
From any directory:
```bash
./scripts/run_dev.sh
```
Or manually in two terminals from the repository root:
```bash
# Terminal 1 (Backend on :8000)
cd backend && .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2 (Frontend on :5173)
cd frontend && npm run dev -- --host 127.0.0.1 --port 5173
```

## 5. Run Tests
```bash
backend/.venv/bin/pytest backend/tests -v
cd frontend && npm run build
node archive/prototype/test.cjs
```
