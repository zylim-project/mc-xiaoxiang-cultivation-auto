# 修为自动化 · Cultivation Auto

基于本地 OCR 的修为条自动挂机 & 法术熟练度训练工具（支持简体中文 / English、前台 & 后台窗口模式）。
OCR-based cultivation bar & skill proficiency automator for Windows (Simplified Chinese / English, Foreground & Background window modes).

## 下载 / Download

无需安装 Python，直接在 **[Releases](../../releases/latest)** 下载 `Cultivation-Auto.exe` 双击即可运行。
No Python required — download `Cultivation-Auto.exe` directly from **[Releases](../../releases/latest)** and double-click to run.

> - 首次运行未签名 `.exe` 时若弹出 Windows SmartScreen 提示，点击「更多信息 → 仍要运行」即可。
>   *(If Windows SmartScreen warns on first run, click **More info → Run anyway**.)*
> - 仅支持 64 位 Windows 10/11；若游戏以管理员权限运行，请同样以管理员身份运行本程序。
>   *(64-bit Windows 10/11 only; if your game runs as Administrator, run this app as Administrator too.)*

## 使用方法（中文）

顶部标签可在两种独立模式之间切换（切换时会自动暂停）：

### 模式一：修为挂机
1. **关闭游戏失焦暂停**：先在 Minecraft 中按一次 **`F3 + P`** 关闭「失焦自动暂停」——否则按 `F7` 框选区域或切出窗口时游戏会自动弹出暂停菜单，遮挡修为条。
2. **框选修为条**：点击 **框选区域 (`F7`)**，拖动鼠标框选游戏中的修为条（按 `ESC` 或右键可取消），松开后会自动测试识别一次。
3. **后台窗口模式（可选 — 拖放绑定窗口）**：
   - 保持游戏窗口**不要最小化**（可被浏览器等其他窗口遮挡）。
   - 按住界面上的 **🎯 拖到目标窗口** 按钮，将鼠标拖到游戏窗口上松开即可绑定后台模式（标签变为 `后台：窗口名`）。
   - 绑定后程序将在后台读取该窗口并发送右键与突破按键，你可以自由操作其他软件；点击窗口名右侧的 **`×`** 可随时切回前台模式。
4. **开始挂机**：按 **`F6`** 开始 / 暂停，按 **`F8`** 退出程序（修为未满时持续右键，修为满后自动按下突破键，突破成功上限增加或失败归零后都会自动继续）。

### 模式二：法术熟练度（放法术刷熟练度）
1. 切换到顶部 **法术熟练度** 标签（无需框选区域）。
2. 设置 **法术按键**（默认 `R`）与 **释放间隔**（默认 `1.00 s`）；同样支持 **🎯 拖到目标窗口** 后台运行。
3. 按 **`F6`** 开始 / 暂停自动重复释放法术，界面会实时统计已释放次数。

### 个性化设置与清理
- 支持自定义 **满修为按键**、**右键延迟**、**等待突破时间**、**法术按键**、**释放间隔**、**按键按住时长**、**快捷键 (`F1`–`F12`)**、**窗口置顶** 及顶部 **`中文 / EN`** 语言切换。
- 配置自动保存在 `%APPDATA%\CultivationAuto\config.json`（不会弄乱桌面）；点击左下角 **重置设置** 可恢复默认，点击右下角 **彻底删除** 可一键删除本程序与全部配置。

## Usage (English)

Switch between two independent modes using the top tab bar (auto-pauses when switching):

### Mode 1: Cultivation
1. **Disable Pause on Lost Focus**: In Minecraft, press **`F3 + P`** once first — otherwise pressing `F7` to select the bar (or switching windows) will pop up the in-game pause menu over the cultivation bar.
2. **Select the bar**: Click **Select Region (`F7`)** and drag a box over the in-game cultivation bar (`ESC` or Right-Click to cancel). An automatic OCR test read runs immediately after selection.
3. **Background Window Mode (Optional — Drag to Bind)**:
   - Keep the game window **un-minimized** (it is fine if other windows cover it).
   - Press and hold **🎯 Drag to Window**, drag onto your game window, and release to bind it (label turns gold as `BG: <window>`).
   - While bound, the app captures and sends inputs to that window in the background so you can use other apps. Click **`×`** next to the bound window name anytime to switch back to Foreground mode.
4. **Run**: Press **`F6`** to Start / Pause and **`F8`** to Quit. It right-clicks while the bar is below max, presses your Breakthrough Key when full, and automatically resumes after both success (+max) and fail (reset to 0).

### Mode 2: Skill Proficiency (Auto-Cast)
1. Switch to the **Skill Proficiency** tab (no screen region selection required).
2. Set **Skill Key** (default `R`) and **Cast Delay** (default `1.00 s`); also works with **🎯 Drag to Window** background mode.
3. Press **`F6`** to Start / Pause repeated casting with a live cast counter.

### Personalize & Clean Up
- Customize **Breakthrough Key**, **Right-Click Delay**, **Breakthrough Wait**, **Skill Key**, **Cast Delay**, **Key Hold**, **Hotkeys (`F1`–`F12`)**, **Pin on top**, and **中文 / EN** language toggle.
- Settings save to `%APPDATA%\CultivationAuto\config.json` (keeps your Desktop clean). Click **Reset Settings** to restore defaults, or **Delete** to cleanly remove both the `.exe` and saved config.

## 本地开发与打包 / Local Build

```powershell
uv venv .venv --python 3.12
uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt pyinstaller

# 运行源码 / Run from source
.\.venv\Scripts\python.exe Automate.py

# 打包单文件 EXE / Build single-file EXE
.\.venv\Scripts\pyinstaller.exe --noconfirm Automate.spec
```
