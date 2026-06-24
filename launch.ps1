$BackendDir = $PSScriptRoot
$FrontendDir = Join-Path $PSScriptRoot "frontend-vue"

Write-Host "Cleaning up old processes..."
$ports = @(8003, 5173)
foreach ($port in $ports) {
    Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue | ForEach-Object {
        Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue
    }
}
Start-Sleep -Seconds 1

Write-Host "Starting Backend (port 8003)..."
Start-Process -FilePath "python" -ArgumentList "-m uvicorn backend.main:app --host 127.0.0.1 --port 8003" -WorkingDirectory $BackendDir -WindowStyle Normal
Write-Host "  Backend started."

Start-Sleep -Seconds 3

Write-Host "Starting Frontend (port 5173)..."
Start-Process -FilePath "cmd" -ArgumentList "/k cd /d `"$FrontendDir`" && npm run dev" -WindowStyle Normal
Write-Host "  Frontend started."

Start-Sleep -Seconds 3

$check = Get-NetTCPConnection -LocalPort 8003,5173 -ErrorAction SilentlyContinue
$listening = $check | Where-Object {$_.State -eq 'Listen'}
if ($listening) {
    Write-Host ""
    Write-Host "================================"
    Write-Host "  All started!"
    Write-Host "  Backend: http://127.0.0.1:8003"
    Write-Host "  Frontend: http://localhost:5173"
    Write-Host "================================"
}
