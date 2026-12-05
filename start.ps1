# Levanta backend (8000) y frontend (5173) y abre el navegador. Uso: .\start.ps1
$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$logs = Join-Path $root "out"
New-Item -ItemType Directory -Force $logs | Out-Null

function Test-Port($port) {
    [bool](Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
}

if (-not (Test-Path (Join-Path $root "backend\.env"))) {
    Write-Warning "Falta backend\.env (copia backend\.env.example y completa GROQ_API_KEY)."
}

if (Test-Port 8000) { Write-Host "Backend ya corre en :8000" } else {
    Start-Process -FilePath (Join-Path $root "backend\.venv\Scripts\python.exe") `
        -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
        -WorkingDirectory (Join-Path $root "backend") -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $logs "backend.log") -RedirectStandardError (Join-Path $logs "backend.err.log")
    Write-Host "Backend iniciando en http://127.0.0.1:8000"
}

if (Test-Port 5173) { Write-Host "Frontend ya corre en :5173" } else {
    Start-Process -FilePath "cmd.exe" -ArgumentList "/c", "npm run dev -- --port 5173 --strictPort" `
        -WorkingDirectory (Join-Path $root "frontend") -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $logs "frontend.log") -RedirectStandardError (Join-Path $logs "frontend.err.log")
    Write-Host "Frontend iniciando en http://localhost:5173"
}

# Espera a que ambos respondan (máx. 40 s)
$ok = $false
for ($i = 0; $i -lt 40; $i++) {
    try {
        Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 "http://127.0.0.1:8000/health" | Out-Null
        Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 "http://localhost:5173/" | Out-Null
        $ok = $true; break
    } catch { Start-Sleep -Seconds 1 }
}
if ($ok) {
    Write-Host "Listo. Abriendo http://localhost:5173"
    Start-Process "http://localhost:5173"
} else {
    Write-Warning "No respondieron a tiempo. Revisa out\backend.err.log y out\frontend.err.log"
}
