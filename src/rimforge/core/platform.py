"""Platform helpers shared by services and the bridge."""

from __future__ import annotations

import os
import subprocess

# 窗口化打包(PyInstaller --noconsole)后,派生控制台子进程(tasklist/todds/steamcmd)
# 会各自弹出一个一闪而过的命令行黑框;CREATE_NO_WINDOW 仅在 Windows 上有定义。
CREATE_NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
