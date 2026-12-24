# VIGIL — Uncertainty-Aware Medical Imaging Triage

**PICT TechFiesta 2027 · Problem Statement HC-05 (AI-Powered Medical Imaging Triage)**

VIGIL is a radiologist triage workstation prototype combining pretrained chest radiograph inference, genuine Grad-CAM attribution, test-time augmentation (TTA) stability, reference-based distribution shift monitoring, and a **bounded-displacement scheduling engine** that prevents false-negative cases from being indefinitely overtaken by routine AI flags.

> **Research Prototype Disclaimer**: For research and hackathon demonstration only using de-identified public radiographs. Not for autonomous diagnosis, clinical decision-making, or deployment. Every examination requires human radiologist review.

## Core Features
- **Radiologist Worklist**: Backend-driven queue (`SQLite` + `FastAPI`), single/batch X-ray upload, real public sample import, manual override, and clinician emergency priority.
- **Bounded-Displacement Scheduler**: Caps routine AI promotions (`cap = 2` default), protects waiting cases from repeated overtaking, and records displaced case IDs and reasons in an audit log.
- **AI Examination Studio**: Interactive dark radiograph viewer with zoom, pan, brightness/contrast windowing, and coordinate-aligned Grad-CAM opacity overlay.
- **Uncertainty & Shift Monitoring**: 5-pass intensity-only TTA stability proxy and k-NN (`k=3`) cosine distance check against patient-disjoint reference embeddings.
- **Retrospective Queue Policy Comparison**: Compares FIFO, unbounded AI flags-first, and VIGIL bounded displacement on recorded database examinations.
- **Model Reliability Centre**: Live device telemetry, inference latency, TTA stability distribution, honest `Evaluation pending` state, and persistent audit trail.

## Technology Stack
- **Backend**: Python 3.13, FastAPI, Uvicorn, SQLAlchemy, Alembic, `psycopg` 3 (Neon PostgreSQL) / SQLite (local/test), Pydantic
- **ML / Vision**: PyTorch, TorchVision, TorchXRayVision (`densenet121-res224-chex`), OpenCV, NumPy, Pillow, scikit-learn
- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Lucide Icons, Recharts

## Architecture
`React + Vite Frontend (5173)` → `/api/*` proxy → `FastAPI Routes` → `Scheduler & Ingestion Services` + `TorchXRayVision ML Pipeline (MPS/CUDA/CPU)` → `SQLite (data/database/vigil.db)` & `Local Storage (data/uploads, data/heatmaps)`

## Repository Structure
```text
techfiesta/
├── backend/                # FastAPI app, ML pipeline, services, scripts, pytest suite
│   ├── app/
│   │   ├── api/routes/     # HTTP endpoints (cases, queue, dashboard, analysis, health)
│   │   ├── core/           # Centralized pathlib configuration
│   │   ├── db/             # SQLAlchemy engine & session management
│   │   ├── ml/             # Inference, preprocessing, Grad-CAM, TTA, shift monitoring
│   │   ├── models/         # SQLAlchemy ORM models
│   │   ├── schemas/        # Pydantic request/response schemas
│   │   ├── services/       # Bounded-displacement scheduler & ingestion pipeline
│   │   └── utils/          # Image validation & safe file storage
│   ├── scripts/            # Dataset download, reference prep, model verification, eval
│   └── tests/              # Backend API & scheduler pytest suite
├── frontend/               # React + TypeScript + Vite workstation
│   └── src/
│       ├── components/     # Layout & shared UI components
│       ├── pages/          # Worklist, Studio, Queue Policy, Reliability
│       ├── services/       # Centralized API client
│       ├── types/          # TypeScript domain interfaces
│       └── utils/          # Formatting helpers
├── data/                   # Datasets, weights, uploads, heatmaps, SQLite DB (gitignored)
├── docs/                   # Product, technical, guide, and development documentation
├── scripts/                # Local dev launcher (scripts/run_dev.sh)
├── tests/                  # Repository-level test directory
└── archive/prototype/      # Preserved standalone offline prototype (index.html, test.cjs, smoke.py)
```

## Quick Start
```bash
# 1. Fresh-clone setup (macOS/Linux) — installs deps, DB, model weights, and 22 public samples
./scripts/setup.sh
./scripts/run_dev.sh

# Windows (PowerShell):
# .\scripts\setup.ps1
# .\scripts\run_dev.ps1

# 2. Run verification suites
backend/.venv/bin/pytest backend/tests -v
cd frontend && npm test && npm run build
node archive/prototype/test.cjs
```
For manual setup and troubleshooting, see [docs/guides/SETUP.md](docs/guides/SETUP.md).

## Documentation
- **Setup & Demo**: [Setup Guide](docs/guides/SETUP.md) · [Demo Guide](docs/guides/DEMO_GUIDE.md)
- **Product & Design**: [PRD](docs/product/PRD.md) · [Design System](docs/product/DESIGN.md) · [Plan](docs/product/PLAN.md)
- **Technical & ML**: [API Contract](docs/technical/CONTRACT.md) · [Neon Setup](docs/technical/NEON_SETUP.md) · [Model Card](docs/technical/MODEL_CARD.md) · [Dataset Manifest](docs/technical/DATASET.md) · [Model Evaluation](docs/technical/evaluation/MODEL_EVALUATION.md)
- **Development**: [Status](docs/development/STATUS.md) · [Test Results](docs/development/TEST_RESULTS.md)

## Dataset & Model Attribution
- **Model**: TorchXRayVision `densenet121-res224-chex` (Apache-2.0, `mlmed/torchxrayvision`).
- **Samples**: De-identified public frontal chest radiographs from TorchXRayVision public test samples and `ieee8023/covid-chestxray-dataset` (patient-disjoint sample and reference splits).
