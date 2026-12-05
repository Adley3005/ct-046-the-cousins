# Detiene solo los procesos de este proyecto que escuchan en 8000 (uvicorn) y 5190 (vite). Uso: .\stop.ps1
$root = $PSScriptRoot
foreach ($port in 8000, 5190) {
    $conns = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    foreach ($procId in ($conns.OwningProcess | Sort-Object -Unique)) {
        $cmd = (Get-CimInstance Win32_Process -Filter "ProcessId=$procId").CommandLine
        if ($cmd -match "uvicorn|vite" -or $cmd -like "*$root*") {
            Stop-Process -Id $procId -Force -Confirm:$false
            Write-Host "Detenido :$port (pid $procId)"
        } else {
            Write-Warning ":$port lo usa otro programa (pid $procId); no se toca."
        }
    }
}
