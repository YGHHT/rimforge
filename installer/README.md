# RimForge 打包

目标产物：`dist\RimForge-<version>-Setup.exe`（单文件安装器，含开始菜单/桌面快捷方式与卸载项）。

## 1. 一键打包（推荐）

在仓库根目录执行（CLI 转调 `package.ps1`，开关一一对应）：

```bash
uv run rimforge package
```

或直接调 PowerShell：

```powershell
powershell -ExecutionPolicy Bypass -File package.ps1
```

脚本依次执行：

1. `uv sync --all-extras`，确保 mcp / pywebview / pythonnet 等打包依赖在场；
2. `ui/` → `bun run build`（没有 bun 时回退 `npm run build`），产物写入 `ui/dist`；
3. PyInstaller 打包 `dist/RimForge.exe`（onefile、无控制台、带 `assets/rimforge.ico`，含 `dnfile`）；
4. 找到 Inno Setup 时编译 `installer/RimForge.iss` → `dist/RimForge-<version>-Setup.exe`。

常用开关：

```powershell
# 只打 exe，不重建前端
powershell -ExecutionPolicy Bypass -File package.ps1 -SkipUi

# 只重建前端
powershell -ExecutionPolicy Bypass -File package.ps1 -SkipExe -SkipInstaller

# 已经 uv sync 过，跳过依赖同步
powershell -ExecutionPolicy Bypass -File package.ps1 -NoSync

# 清理 build/RimForge 和旧 RimForge.exe 后重打
powershell -ExecutionPolicy Bypass -File package.ps1 -Clean
```

没有 Inno Setup 时脚本会把 exe 打好并以退出码 2 提示安装方式；只想出 exe 可加 `-SkipInstaller`。

CLI 等价开关：`--skip-ui`、`--skip-exe --skip-installer`、`--no-sync`、`--clean`。

## 2. 安装 Inno Setup（可选）

```powershell
winget install --id JRSoftware.InnoSetup -e --accept-source-agreements --accept-package-agreements
```

或从 <https://jrsoftware.org/isdl.php> 下载安装。默认路径为
`C:\Program Files (x86)\Inno Setup 6\ISCC.exe`。脚本也会扫描 Inno Setup 7 的常见路径。

旧入口 `installer\build_installer.ps1` 仍可用，但它不会自动 `uv sync --all-extras`，建议改用根目录 `package.ps1`。

## 3. 安装行为

- 安装目录：`%LOCALAPPDATA%\Programs\RimForge`（**按用户安装，不需要管理员权限**）。
- 这样 `data\`（设置、快照、密钥、分组、审计）可直接写在 exe 旁边，不会触发 UAC。
- 安装时检查 WebView2 Runtime；缺失会提示下载地址，但允许继续安装。
- 卸载不会删除 `data\`，重装后设置与快照仍在。

## 4. 手动构建（不用脚本）

```powershell
# 前端
cd ui
bun run build

# exe
cd ..
uv run pyinstaller --noconfirm --onefile --noconsole --name RimForge `
  --icon assets/rimforge.ico --paths src --add-data "ui/dist;ui/dist" `
  --collect-submodules mcp --collect-submodules uvicorn `
  --collect-all webview --collect-all pythonnet --collect-all clr_loader `
  --hidden-import rimforge.cli --hidden-import rimforge.api.desktop launcher.py

# 安装包
& "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" /Qp installer\RimForge.iss
```

## 5. 版本号

改 `installer/RimForge.iss` 顶部的 `MyAppVersion`，同时同步
`src/rimforge/__init__.py` 与 `ui/package.json` 的版本号，再重新构建。
