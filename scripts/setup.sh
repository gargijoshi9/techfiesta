#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
VENV_DIR="$BACKEND_DIR/.venv"

find_python() {
  for candidate in python3.13 python3.12 python3.11 /usr/local/bin/python3.13 /opt/homebrew/bin/python3.13 python3; do
    if command -v "$candidate" >/dev/null 2>&1; then
      local ver
      ver="$("$candidate" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
      if [[ "$ver" == "3.11" || "$ver" == "3.12" || "$ver" == "3.13" ]]; then
        command -v "$candidate"
        return 0
      fi
    fi
  done
  return 1
}

PYTHON_BIN="$(find_python || true)"
if [[ -z "$PYTHON_BIN" ]]; then
  echo "ERROR: Python 3.11, 3.12, or 3.13 is required (PyTorch/TorchXRayVision wheels)." >&2
  exit 1
fi

if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
  echo "ERROR: Node.js 20+ and npm are required." >&2
  exit 1
fi

echo "==> Using Python: $PYTHON_BIN ($("$PYTHON_BIN" --version))"
if [[ ! -d "$VENV_DIR" ]]; then
  echo "==> Creating virtual environment at $VENV_DIR"
  "$PYTHON_BIN" -m venv "$VENV_DIR"
else
  echo "==> Reusing existing virtual environment at $VENV_DIR"
fi

echo "==> Installing backend Python dependencies..."
"$VENV_DIR/bin/python" -m pip install --upgrade pip --quiet
"$VENV_DIR/bin/pip" install -r "$BACKEND_DIR/requirements.txt"

if [[ ! -f "$BACKEND_DIR/.env" ]]; then
  echo "==> Creating backend/.env from backend/.env.example"
  cp "$BACKEND_DIR/.env.example" "$BACKEND_DIR/.env"
else
  echo "==> Preserving existing backend/.env"
fi

echo "==> Installing frontend Node dependencies..."
if [[ -f "$FRONTEND_DIR/package-lock.json" ]]; then
  (cd "$FRONTEND_DIR" && npm ci)
else
  (cd "$FRONTEND_DIR" && npm install)
fi

echo "==> Initializing SQLite database (preserving existing records)..."
(
  cd "$BACKEND_DIR"
  "$VENV_DIR/bin/python" -c "from app.db.database import Base, engine; import app.models; Base.metadata.create_all(bind=engine); print('Database initialized.')"
)

echo "==> Acquiring permitted public chest X-ray samples..."
"$VENV_DIR/bin/python" "$BACKEND_DIR/scripts/download_samples.py"

echo "==> Downloading/verifying official TorchXRayVision weights..."
"$VENV_DIR/bin/python" "$BACKEND_DIR/scripts/verify_model.py"

echo "==> Preparing reference embeddings for distribution monitoring..."
"$VENV_DIR/bin/python" "$BACKEND_DIR/scripts/prepare_reference.py"

echo ""
echo "Setup complete! Start VIGIL with:"
echo "  $ROOT_DIR/scripts/run_dev.sh"
