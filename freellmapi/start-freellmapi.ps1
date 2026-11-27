param(
    [switch]$Dev
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSCommandPath
$NodeDir = Join-Path $Root '.tools\node'

if (Test-Path -LiteralPath $NodeDir) {
    $env:PATH = "$NodeDir;$env:PATH"
}

Push-Location $Root
try {
    if ($Dev) {
        Write-Host 'Iniciando FreeLLMAPI em modo desenvolvimento (API :3001 + Vite :5173)...' -ForegroundColor Cyan
        & npm run dev
    } else {
        Write-Host 'Iniciando FreeLLMAPI (API + Dashboard em http://localhost:3001)...' -ForegroundColor Cyan
        & node server/dist/index.js
    }
} finally {
    Pop-Location
}
