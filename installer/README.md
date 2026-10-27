# RimForge 安装包构建

目标产物：`dist\RimForge-0.1.0-Setup.exe`（单文件安装器，含开始菜单/桌面快捷方式与卸载项）。

## 1. 安装 Inno Setup 6

本机尚未安装，二选一：

```powershell
winget install --id JRSoftware.InnoSetup -e --accept-source-agreements --accept-package-agreements
```

或从 <https://jrsoftware.org/isdl.php> 下载安装。默认路径为
`C:\Program Files (x86)\Inno Setup 6\ISCC.exe`。

## 2. 一键构建

```powershell
powershell -ExecutionPolicy Bypass -File installer\build_installer.ps1
```

脚本依次执行：

1. `ui/` → `bun run build`，产物写入 `ui/dist`；
2. PyInstaller 打包 `dist/RimForge.exe`（onefile、无控制台、带 `assets/rimforge.ico`）；
3. Inno Setup 编译 `installer/RimForge.iss` → `dist/RimForge-0.1.0-Setup.exe`。

已有前端或 exe 时可跳过对应步骤：

```powershell
powershell -ExecutionPolicy Bypass -File installer\build_installer.ps1 -SkipUi
powershell -ExecutionPolicy Bypass -File installer\build_installer.ps1 -SkipUi -SkipExe
```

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
