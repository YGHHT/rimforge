# RimForge 安装包构建脚本（Windows PowerShell 5.1+）
#
# 用法：
#   powershell -ExecutionPolicy Bypass -File installer\build_installer.ps1
#   powershell -ExecutionPolicy Bypass -File installer\build_installer.ps1 -SkipUi
#
# 前置：uv、bun（或 npm）可用；Inno Setup 6 已安装（ISCC.exe）。
# 产物：dist\RimForge-<version>-Setup.exe

param(
    [switch]$SkipUi,
    [switch]$SkipExe
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$dist = Join-Path $root 'dist'
$exe = Join-Path $dist 'RimForge.exe'

function Find-Tool {
    param([string]$Name, [string[]]$Candidates)
    $cmd = Get-Command $Name -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    foreach ($candidate in $Candidates) {
        if ($candidate -and (Test-Path $candidate)) { return $candidate }
    }
    return $null
}

$bun = Find-Tool 'bun' @(
    (Join-Path $env:USERPROFILE '.cherrystudio\bin\bun.exe'),
    (Join-Path $env:LOCALAPPDATA 'Programs\bun\bun.exe')
)
$uv = Find-Tool 'uv' @(
    (Join-Path $env:USERPROFILE '.cherrystudio\bin\uv.exe'),
    (Join-Path $env:USERPROFILE '.cargo\bin\uv.exe')
)
$iscc = Find-Tool 'iscc' @(
    'D:\app\I7\Inno Setup 7\ISCC.exe',
    'D:\app\I7\ISCC.exe',
    'D:\SDK\I7\Inno Setup 7\ISCC.exe',
    'C:\Program Files (x86)\Inno Setup 6\ISCC.exe',
    'C:\Program Files\Inno Setup 6\ISCC.exe',
    'C:\Program Files\Inno Setup 7\ISCC.exe',
    (Join-Path $env:LOCALAPPDATA 'Programs\Inno Setup 6\ISCC.exe'),
    (Join-Path $env:LOCALAPPDATA 'Programs\Inno Setup 7\ISCC.exe')
)

if (-not $SkipUi) {
    if (-not $bun) { throw '未找到 bun：请安装 bun，或改用 npm run build 手动构建前端。' }
    Write-Host '[1/3] 构建前端…' -ForegroundColor Cyan
    Push-Location (Join-Path $root 'ui')
    try { & $bun run build; if ($LASTEXITCODE -ne 0) { throw '前端构建失败' } }
    finally { Pop-Location }
} else {
    Write-Host '[1/3] 跳过前端构建' -ForegroundColor DarkGray
}

if (-not $SkipExe) {
    if (-not $uv) { throw '未找到 uv：请安装 uv（https://docs.astral.sh/uv/）。' }
    Write-Host '[2/3] 打包 RimForge.exe…' -ForegroundColor Cyan
    Push-Location $root
    try {
        & $uv run pyinstaller --noconfirm --onefile --noconsole --name RimForge `
            --icon 'assets\rimforge.ico' `
            --paths src `
            --add-data 'ui/dist;ui/dist' `
            --collect-submodules mcp `
            --collect-submodules uvicorn `
            --collect-all webview `
            --collect-all pythonnet `
            --collect-all clr_loader `
            --hidden-import rimforge.cli `
            --hidden-import rimforge.api.desktop `
            launcher.py
        if ($LASTEXITCODE -ne 0) { throw 'PyInstaller 打包失败' }
    }
    finally { Pop-Location }
} else {
    Write-Host '[2/3] 跳过 exe 打包' -ForegroundColor DarkGray
}

if (-not (Test-Path $exe)) {
    throw "未找到 $exe。请先完成 exe 打包（去掉 -SkipExe），或手动运行 PyInstaller。"
}

if (-not $iscc) {
    Write-Host ''
    Write-Host '[3/3] 未找到 Inno Setup 6 (ISCC.exe)。' -ForegroundColor Yellow
    Write-Host '安装方式（任选其一）：' -ForegroundColor Yellow
    Write-Host '  winget install --id JRSoftware.InnoSetup -e --accept-source-agreements --accept-package-agreements'
    Write-Host '  https://jrsoftware.org/isdl.php'
    Write-Host ''
    Write-Host "exe 已就绪：$exe" -ForegroundColor Green
    Write-Host '安装 Inno Setup 后重新运行本脚本即可生成安装包。' -ForegroundColor Yellow
    exit 2
}

Write-Host '[3/3] 编译安装包…' -ForegroundColor Cyan
& $iscc '/Qp' (Join-Path $PSScriptRoot 'RimForge.iss')
if ($LASTEXITCODE -ne 0) { throw 'Inno Setup 编译失败' }

$setup = Get-ChildItem $dist -Filter 'RimForge-*-Setup.exe' |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
Write-Host ''
Write-Host "完成：$($setup.FullName)  ($([math]::Round($setup.Length / 1MB, 1)) MB)" -ForegroundColor Green
