$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RootDir = (Resolve-Path (Join-Path $ScriptDir "..")).Path
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"
$VenvDir = Join-Path $BackendDir ".venv"

function Find-Python {
    foreach ($cmd in @("py -3.13", "py -3.12", "py -3.11", "python")) {
        try {
            $parts = $cmd -split " "
            $exe = $parts[0]
            $args = if ($parts.Length -gt 1) { $parts[1..($parts.Length - 1)] } else { @() }
            $ver = & $exe @args -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null
            if ($ver -in @("3.11", "3.12", "3.13")) {
                return @{ Exe = $exe; Args = $args; Ver = $ver }
            }
        } catch {}
    }
    throw "Python 3.11, 3.12, or 3.13 is required."
}

$Py = Find-Python
Write-Host "==> Using Python $($Py.Ver)"

if (-not (Test-Path $VenvDir)) {
    Write-Host "==> Creating virtual environment at $VenvDir"
    & $Py.Exe @($Py.Args) -m venv $VenvDir
} else {
    Write-Host "==> Reusing existing virtual environment at $VenvDir"
}

$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
$VenvPip = Join-Path $VenvDir "Scripts\pip.exe"

Write-Host "==> Installing backend Python dependencies..."
& $VenvPython -m pip install --upgrade pip
& $VenvPip install -r (Join-Path $BackendDir "requirements.txt")

$EnvFile = Join-Path $BackendDir ".env"
$EnvExample = Join-Path $BackendDir ".env.example"
if (-not (Test-Path $EnvFile)) {
    Write-Host "==> Creating backend/.env from backend/.env.example"
    Copy-Item $EnvExample $EnvFile
} else {
    Write-Host "==> Preserving existing backend/.env"
}

Write-Host "==> Installing frontend Node dependencies..."
Push-Location $FrontendDir
try {
    if (Test-Path "package-lock.json") { npm ci } else { npm install }
} finally {
    Pop-Location
}

Write-Host "==> Initializing SQLite database (preserving existing records)..."
Push-Location $BackendDir
try {
    & $VenvPython -c "from app.db.database import Base, engine; import app.models; Base.metadata.create_all(bind=engine); print('Database initialized.')"
} finally {
    Pop-Location
}

Write-Host "==> Acquiring permitted public chest X-ray samples..."
& $VenvPython (Join-Path $BackendDir "scripts\download_samples.py")

Write-Host "==> Downloading/verifying official TorchXRayVision weights..."
& $VenvPython (Join-Path $BackendDir "scripts\verify_model.py")

Write-Host "==> Preparing reference embeddings for distribution monitoring..."
& $VenvPython (Join-Path $BackendDir "scripts\prepare_reference.py")

Write-Host ""
Write-Host "Setup complete! Start VIGIL with:"
Write-Host "  .\scripts\run_dev.ps1"
