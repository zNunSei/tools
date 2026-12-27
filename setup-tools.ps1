<#
.SYNOPSIS
    Bootstrap completo do ambiente local de ferramentas (FreeLLMAPI, OmniBridge, ArtCraft bin).
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$ToolsDir = $PSScriptRoot

Write-Host "=== Configurando C:\Agentes\tools ===" -ForegroundColor Cyan

# 1. Baixar binários ArtCraft da GitHub Release se não existirem
$BinCheck = Join-Path $ToolsDir "bin\cadcraft\cadcraft-0.20.1-windows-x64-portable\cadcraft-cli.exe"
if (-not (Test-Path $BinCheck)) {
    Write-Host "Baixando binários ArtCraft da GitHub Release..." -ForegroundColor Yellow
    $ZipPath = Join-Path $ToolsDir "artcraft-bin-win-x64.zip"
    gh release download v1.0.0 --repo zNunSei/tools --pattern "artcraft-bin-win-x64.zip" --dir $ToolsDir --clobber
    Expand-Archive -Path $ZipPath -DestinationPath (Join-Path $ToolsDir "bin") -Force
    Remove-Item $ZipPath -Force
    Write-Host "  [OK] Binários ArtCraft extraídos em $ToolsDir\bin" -ForegroundColor Green
} else {
    Write-Host "  [OK] Binários ArtCraft já presentes." -ForegroundColor DarkGray
}

# 1b. Baixar Obscura CLI (variante padrão com renderização, sem stealth)
$ObscuraVersion = "v0.2.8"
$ObscuraUrl = "https://github.com/h4ckf0r0day/obscura/releases/download/v0.2.8/obscura-x86_64-windows.zip"
$ObscuraExpectedSha256 = "467bce9ce8b3c8dbc5759b0da3aa22737b6d2ceba50c819bb602093768a54417"
$ObscuraDir = Join-Path $ToolsDir "bin\obscura"
$ObscuraExe = Join-Path $ObscuraDir "obscura.exe"
$ObscuraWorkerExe = Join-Path $ObscuraDir "obscura-worker.exe"

if (-not ((Test-Path $ObscuraExe) -and (Test-Path $ObscuraWorkerExe))) {
    Write-Host "Baixando Obscura $ObscuraVersion (Windows x64)..." -ForegroundColor Yellow
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $ProgressPreference = "SilentlyContinue"
    $ObscuraZip = Join-Path $env:TEMP "obscura-$ObscuraVersion-windows.zip"
    try {
        Invoke-WebRequest -Uri $ObscuraUrl -OutFile $ObscuraZip -UseBasicParsing
        $ActualSha256 = (Get-FileHash -Path $ObscuraZip -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($ActualSha256 -ne $ObscuraExpectedSha256) {
            throw "Falha na verificação SHA256 do Obscura. Esperado: $ObscuraExpectedSha256 | Obtido: $ActualSha256"
        }
        if (-not (Test-Path $ObscuraDir)) {
            New-Item -ItemType Directory -Path $ObscuraDir -Force | Out-Null
        }
        Expand-Archive -Path $ObscuraZip -DestinationPath $ObscuraDir -Force

        if (-not ((Test-Path $ObscuraExe) -and (Test-Path $ObscuraWorkerExe))) {
            $SubDirs = @(Get-ChildItem -Path $ObscuraDir -Directory)
            if ($SubDirs.Count -eq 1) {
                Get-ChildItem -Path $SubDirs[0].FullName -Force | Move-Item -Destination $ObscuraDir -Force
                Remove-Item -Path $SubDirs[0].FullName -Force -Recurse
            }
        }
        if (-not ((Test-Path $ObscuraExe) -and (Test-Path $ObscuraWorkerExe))) {
            throw "obscura.exe ou obscura-worker.exe não encontrado após extração em $ObscuraDir"
        }
        Write-Host "  [OK] Obscura $ObscuraVersion instalado e verificado (SHA256)." -ForegroundColor Green
    } finally {
        Remove-Item $ObscuraZip -Force -ErrorAction SilentlyContinue
    }
} else {
    Write-Host "  [OK] Obscura já presente em $ObscuraDir." -ForegroundColor DarkGray
}

$UserPath = [Environment]::GetEnvironmentVariable("Path", "User")
$UserPathEntries = @()
if ($UserPath) {
    $UserPathEntries = @($UserPath -split ";" | ForEach-Object { $_.Trim() } | Where-Object { $_ -ne "" })
}
if (-not ($UserPathEntries | Where-Object { $_.TrimEnd("\").Equals($ObscuraDir.TrimEnd("\"), [System.StringComparison]::OrdinalIgnoreCase) })) {
    $NewUserPath = ($UserPathEntries + $ObscuraDir) -join ";"
    [Environment]::SetEnvironmentVariable("Path", $NewUserPath, "User")
    Write-Host "  [OK] $ObscuraDir adicionado ao PATH do usuário." -ForegroundColor Green
}
$SessionPathEntries = @($env:Path -split ";" | ForEach-Object { $_.Trim() } | Where-Object { $_ -ne "" })
if (-not ($SessionPathEntries | Where-Object { $_.TrimEnd("\").Equals($ObscuraDir.TrimEnd("\"), [System.StringComparison]::OrdinalIgnoreCase) })) {
    $env:Path = "$env:Path;$ObscuraDir"
}

# 1c. Baixar Rust Anything CLI (v5.1.1, modo CLI-only sem MCP)
$RustAnythingVersion = "v5.1.1"
$RustAnythingUrl = "https://github.com/erkamyaman/rust-anything/releases/download/v5.1.1/rust-anything-v5.1.1-x86_64-pc-windows-msvc.zip"
$RustAnythingExpectedSha256 = "cc363391d5f7bc785cc06431e7f2dfa38e08fa8c63a25be960963d62ccf65ee9"
$RustAnythingDir = Join-Path $ToolsDir "bin\rust-anything"
$RustAnythingExe = Join-Path $RustAnythingDir "rust-anything.exe"

if (-not (Test-Path $RustAnythingExe)) {
    Write-Host "Baixando Rust Anything $RustAnythingVersion (Windows x64)..." -ForegroundColor Yellow
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $ProgressPreference = "SilentlyContinue"
    $RustAnythingZip = Join-Path $env:TEMP "rust-anything-$RustAnythingVersion-windows.zip"
    try {
        Invoke-WebRequest -Uri $RustAnythingUrl -OutFile $RustAnythingZip -UseBasicParsing
        $ActualSha256 = (Get-FileHash -Path $RustAnythingZip -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($ActualSha256 -ne $RustAnythingExpectedSha256) {
            throw "Falha na verificação SHA256 do Rust Anything. Esperado: $RustAnythingExpectedSha256 | Obtido: $ActualSha256"
        }
        if (-not (Test-Path $RustAnythingDir)) {
            New-Item -ItemType Directory -Path $RustAnythingDir -Force | Out-Null
        }
        Expand-Archive -Path $RustAnythingZip -DestinationPath $RustAnythingDir -Force

        if (-not (Test-Path $RustAnythingExe)) {
            $SubDirs = @(Get-ChildItem -Path $RustAnythingDir -Directory)
            if ($SubDirs.Count -eq 1) {
                Get-ChildItem -Path $SubDirs[0].FullName -Force | Move-Item -Destination $RustAnythingDir -Force
                Remove-Item -Path $SubDirs[0].FullName -Force -Recurse
            }
        }
        if (-not (Test-Path $RustAnythingExe)) {
            throw "rust-anything.exe não encontrado após extração em $RustAnythingDir"
        }
        Write-Host "  [OK] Rust Anything $RustAnythingVersion instalado e verificado (SHA256)." -ForegroundColor Green
    } finally {
        Remove-Item $RustAnythingZip -Force -ErrorAction SilentlyContinue
    }
} else {
    Write-Host "  [OK] Rust Anything já presente em $RustAnythingDir." -ForegroundColor DarkGray
}

$UserPath = [Environment]::GetEnvironmentVariable("Path", "User")
$UserPathEntries = @()
if ($UserPath) {
    $UserPathEntries = @($UserPath -split ";" | ForEach-Object { $_.Trim() } | Where-Object { $_ -ne "" })
}
if (-not ($UserPathEntries | Where-Object { $_.TrimEnd("\").Equals($RustAnythingDir.TrimEnd("\"), [System.StringComparison]::OrdinalIgnoreCase) })) {
    $NewUserPath = ($UserPathEntries + $RustAnythingDir) -join ";"
    [Environment]::SetEnvironmentVariable("Path", $NewUserPath, "User")
    Write-Host "  [OK] $RustAnythingDir adicionado ao PATH do usuário." -ForegroundColor Green
}
$SessionPathEntries = @($env:Path -split ";" | ForEach-Object { $_.Trim() } | Where-Object { $_ -ne "" })
if (-not ($SessionPathEntries | Where-Object { $_.TrimEnd("\").Equals($RustAnythingDir.TrimEnd("\"), [System.StringComparison]::OrdinalIgnoreCase) })) {
    $env:Path = "$env:Path;$RustAnythingDir"
}

# 1d. Baixar codebase-memory-mcp CLI (v0.13.0, modo CLI-only sem MCP)
$CbmVersion = "v0.13.0"
$CbmUrl = "https://github.com/DeusData/codebase-memory-mcp/releases/download/v0.13.0/codebase-memory-mcp-windows-amd64.zip"
$CbmExpectedSha256 = "8b73424bf60e94f74ab8a87476d69f999c6285400ef9e3e42cf391e7ad5f5f1e"
$CbmExe = Join-Path $ToolsDir "bin\codebase-memory-mcp.exe"

if (-not (Test-Path $CbmExe)) {
    Write-Host "Baixando codebase-memory-mcp $CbmVersion (Windows x64, CLI-only)..." -ForegroundColor Yellow
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $ProgressPreference = "SilentlyContinue"
    $CbmZip = Join-Path $env:TEMP "codebase-memory-mcp-$CbmVersion-windows.zip"
    $CbmTmp = Join-Path $env:TEMP "codebase-memory-mcp-$CbmVersion-extract"
    try {
        Invoke-WebRequest -Uri $CbmUrl -OutFile $CbmZip -UseBasicParsing
        $ActualSha256 = (Get-FileHash -Path $CbmZip -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($ActualSha256 -ne $CbmExpectedSha256) {
            throw "Falha na verificação SHA256 do codebase-memory-mcp. Esperado: $CbmExpectedSha256 | Obtido: $ActualSha256"
        }
        if (Test-Path $CbmTmp) { Remove-Item $CbmTmp -Recurse -Force }
        Expand-Archive -Path $CbmZip -DestinationPath $CbmTmp -Force
        $FoundExe = Get-ChildItem -Path $CbmTmp -Recurse -Filter "codebase-memory-mcp.exe" | Select-Object -First 1
        if (-not $FoundExe) {
            throw "codebase-memory-mcp.exe não encontrado após extração"
        }
        $BinDir = Join-Path $ToolsDir "bin"
        if (-not (Test-Path $BinDir)) { New-Item -ItemType Directory -Path $BinDir -Force | Out-Null }
        Copy-Item -Path $FoundExe.FullName -Destination $CbmExe -Force
        Unblock-File -Path $CbmExe -ErrorAction SilentlyContinue
        Write-Host "  [OK] codebase-memory-mcp $CbmVersion instalado e verificado (SHA256)." -ForegroundColor Green
    } finally {
        Remove-Item $CbmZip -Force -ErrorAction SilentlyContinue
        Remove-Item $CbmTmp -Recurse -Force -ErrorAction SilentlyContinue
    }
} else {
    Write-Host "  [OK] codebase-memory-mcp já presente em $CbmExe." -ForegroundColor DarkGray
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
