Write-Host "Stopping FreeLLMAPI server..." -ForegroundColor Cyan
python C:\Projetos\agent-toolkit\freellmapi-router\scripts\call_freellmapi.py --stop
$conns = Get-NetTCPConnection -LocalPort 3001 -ErrorAction SilentlyContinue
if ($conns) {
    foreach ($c in $conns) {
        Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue
    }
}
Write-Host "FreeLLMAPI stopped." -ForegroundColor Green
