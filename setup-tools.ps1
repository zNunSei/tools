<#
.SYNOPSIS
    Bootstrap completo do ambiente local de ferramentas (FreeLLMAPI, OmniBridge, ArtCraft bin).
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$ToolsDir = $PSScriptRoot

Write-Host "=== Configurando C:\Projetos\tools ===" -ForegroundColor Cyan

# 1. Baixar binários ArtCraft da GitHub Release se não existirem
$BinCheck = Join-Path $ToolsDir "bin\cadcraft\cadcraft-0.20.1-windows-x64-portable\cadcraft-cli.exe"
if (-not (Test-Path $BinCheck)) {
    Write-Host "Baixando binários ArtCraft da GitHub Release..." -ForegroundColor Yellow
    $ZipPath = Join-Path $ToolsDir "artcraft-bin-win-x64.zip"
    gh release download v1.0.0 --repo zNunSei/projetos-tools --pattern "artcraft-bin-win-x64.zip" --dir $ToolsDir --clobber
    Expand-Archive -Path $ZipPath -DestinationPath (Join-Path $ToolsDir "bin") -Force
    Remove-Item $ZipPath -Force
    Write-Host "  [OK] Binários ArtCraft extraídos em $ToolsDir\bin" -ForegroundColor Green
} else {
    Write-Host "  [OK] Binários ArtCraft já presentes." -ForegroundColor DarkGray
}

# 2. Instalar OmniBridge MCP
Write-Host "Instalando omnibridge-mcp..." -ForegroundColor Yellow
pip install -e (Join-Path $ToolsDir "omnibridge-mcp") --quiet
Write-Host "  [OK] omnibridge-mcp instalado." -ForegroundColor Green

# 3. Instalar dependências do FreeLLMAPI (se node_modules não existir)
$FreeLlmDir = Join-Path $ToolsDir "freellmapi"
if (-not (Test-Path (Join-Path $FreeLlmDir "node_modules"))) {
    Write-Host "Instalando dependências do FreeLLMAPI..." -ForegroundColor Yellow
    $NpmCmd = Join-Path $FreeLlmDir ".tools\node\npm.cmd"
    if (-not (Test-Path $NpmCmd)) { $NpmCmd = "npm" }
    Push-Location $FreeLlmDir
    try {
        & $NpmCmd install --no-audit --no-fund
        & $NpmCmd run build
    } finally {
        Pop-Location
    }
    Write-Host "  [OK] FreeLLMAPI pronto." -ForegroundColor Green
} else {
    Write-Host "  [OK] FreeLLMAPI node_modules já presente." -ForegroundColor DarkGray
}

$EnvPath = Join-Path $FreeLlmDir ".env"
if (-not (Test-Path $EnvPath)) {
    Write-Host "`n[AÇÃO NECESSÁRIA / AVISO AO ANTIGRAVITY]" -ForegroundColor Red
    Write-Host "O arquivo $EnvPath não existe! Peça ao usuário para criar este arquivo com FREELLMAPI_API_KEY=... antes de iniciar o FreeLLMAPI." -ForegroundColor Yellow
} else {
    Write-Host "`nSetup concluído com sucesso! (.env já configurado)" -ForegroundColor Cyan
}
