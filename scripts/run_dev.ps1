$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RootDir = (Resolve-Path (Join-Path $ScriptDir "..")).Path
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"
$Uvicorn = Join-Path $BackendDir ".venv\Scripts\uvicorn.exe"

$BackendProc = $null
$FrontendProc = $null

try {
    Write-Host "Starting VIGIL FastAPI backend on http://127.0.0.1:8000 ..."

    $BackendProc = Start-Process `
        -FilePath $Uvicorn `
        -ArgumentList "app.main:app --host 127.0.0.1 --port 8000 --reload" `
        -WorkingDirectory $BackendDir `
        -PassThru -NoNewWindow

    Write-Host "Starting VIGIL Vite frontend on http://127.0.0.1:5173 ..."

    $FrontendProc = Start-Process `
        -FilePath "cmd.exe" `
        -ArgumentList "/c npm.cmd run dev -- --host 127.0.0.1 --port 5173" `
        -WorkingDirectory $FrontendDir `
        -PassThru -NoNewWindow

    Wait-Process -Id @($BackendProc.Id, $FrontendProc.Id)
}
finally {
    if ($BackendProc -and -not $BackendProc.HasExited) {
        taskkill.exe /F /T /PID $BackendProc.Id
    }

    if ($FrontendProc -and -not $FrontendProc.HasExited) {
        taskkill.exe /F /T /PID $FrontendProc.Id
    }
}