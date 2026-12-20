$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RootDir = (Resolve-Path (Join-Path $ScriptDir "..")).Path
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"
$Uvicorn = Join-Path $BackendDir ".venv\Scripts\uvicorn.exe"

Write-Host "Starting VIGIL FastAPI backend on http://127.0.0.1:8000 ..."
$BackendProc = Start-Process -FilePath $Uvicorn -ArgumentList "app.main:app --host 127.0.0.1 --port 8000 --reload" -WorkingDirectory $BackendDir -PassThru -NoNewWindow

Write-Host "Starting VIGIL Vite frontend on http://127.0.0.1:5173 ..."
$FrontendProc = Start-Process -FilePath "npm" -ArgumentList "run dev -- --host 127.0.0.1 --port 5173" -WorkingDirectory $FrontendDir -PassThru -NoNewWindow

try {
    Wait-Process -Id @($BackendProc.Id, $FrontendProc.Id)
} finally {
    if ($BackendProc -and -not $BackendProc.HasExited) { Stop-Process -Id $BackendProc.Id -Force -ErrorAction SilentlyContinue }
    if ($FrontendProc -and -not $FrontendProc.HasExited) { Stop-Process -Id $FrontendProc.Id -Force -ErrorAction SilentlyContinue }
}
