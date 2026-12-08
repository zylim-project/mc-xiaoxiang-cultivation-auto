# 修为自动化 · Cultivation Auto

基于本地 OCR 的修为条自动挂机工具（支持简体中文 / English、前台 & 后台窗口模式）。
OCR-based cultivation bar automator for Windows (Simplified Chinese / English, Foreground & Background window modes).

## 下载 / Download

无需安装 Python，直接在右侧 **[Releases](../../releases/latest)** 下载最新的 `.exe` 双击即可运行。
No Python required — download the latest `.exe` directly from **[Releases](../../releases/latest)** and double-click to run.

> 首次运行未签名 `.exe` 时若弹出 Windows SmartScreen 提示，点击「更多信息 → 仍要运行」即可。
> 仅支持 64 位 Windows 10/11；若游戏以管理员权限运行，请同样以管理员身份运行本程序。

## 使用方法 / Usage

1. 点击 **框选区域 (`F7`)** / **Select Region (`F7`)** 拖动选中游戏中的修为条（按 `ESC` 或右键取消）。
2. （可选后台模式）在 Minecraft 中按 **`F3 + P`** 关闭失焦暂停，不要最小化游戏窗口，然后按住 **🎯 拖到目标窗口** 拖到游戏窗口上松开。
3. 切回游戏按 **`F6`** 开始 / 暂停，按 **`F8`** 退出。
4. 参数设置自动保存在 `%APPDATA%\CultivationAuto\config.json`；点击左下角 **重置设置** 可恢复默认，点击右下角 **彻底删除** 可同时删除本程序与配置。

## 本地开发与打包 / Local Build

```powershell
uv venv .venv --python 3.12
uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt pyinstaller

# 运行源码 / Run from source
.\.venv\Scripts\python.exe Automate.py

# 打包单文件 EXE / Build single-file EXE
.\.venv\Scripts\pyinstaller.exe --noconfirm Automate.spec
```
