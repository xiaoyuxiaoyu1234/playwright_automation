# kill_old.ps1 - 清理本项目旧进程
$projectPath = $PSScriptRoot

# 通过端口找进程并杀掉
$ports = @(8003, 5173)
foreach ($port in $ports) {
    $connections = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue
    foreach ($conn in $connections) {
        Stop-Process -Id $conn.OwningProcess -Force -ErrorAction SilentlyContinue
        Write-Host "Killed PID $($conn.OwningProcess) on port $port"
    }
}

# 等待一下
Start-Sleep -Seconds 1
Write-Host "Cleanup done."
