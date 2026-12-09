<div align="center">

<img src="./assets/logo.png" alt="Cultivation Auto" width="104" height="104" />

# Cultivation Auto

**Local-OCR cultivation bar & skill proficiency desktop automator for Windows**

<p>
  <b>English</b> &nbsp;&nbsp;|&nbsp;&nbsp; <a href="./README.zh-CN.md">简体中文</a>
</p>

<p>
  <a href="https://github.com/zylim-project/mc-xiaoxiang-cultivation-auto/releases/latest">
    <img src="https://img.shields.io/github/v/release/zylim-project/mc-xiaoxiang-cultivation-auto?style=flat&labelColor=171a23&color=e5b94c&label=release" alt="Latest Release" />
  </a>
  <a href="https://github.com/zylim-project/mc-xiaoxiang-cultivation-auto/releases">
    <img src="https://img.shields.io/github/downloads/zylim-project/mc-xiaoxiang-cultivation-auto/total?style=flat&labelColor=171a23&color=22c55e&label=downloads" alt="Downloads" />
  </a>
  <a href="https://github.com/zylim-project/mc-xiaoxiang-cultivation-auto/actions/workflows/release.yml">
    <img src="https://img.shields.io/github/actions/workflow/status/zylim-project/mc-xiaoxiang-cultivation-auto/release.yml?style=flat&labelColor=171a23&label=build" alt="Build Status" />
  </a>
  <img src="https://img.shields.io/badge/windows-10%20%2F%2011%20x64-38bdf8?style=flat&labelColor=171a23" alt="Windows 10/11 x64" />
</p>

<br />

<a href="https://github.com/zylim-project/mc-xiaoxiang-cultivation-auto/releases/latest">
  <img src="./assets/download-en.svg" alt="Download Latest EXE" width="248" />
</a>

<br /><br />

<img src="./assets/banner-en.svg" alt="Cultivation Auto Animated Showcase" width="100%" />

</div>

---

## Features

| Feature | Description |
| :--- | :--- |
| **Gold-Bar OCR Engine** | Runs `RapidOCR` locally with color-channel white-text isolation, keeping `current/max` numbers readable even at **100% full bright-gold** fill. |
| **Dual Automation Modes** | Switch cleanly between **Cultivation** (OCR bar + right-click + auto-breakthrough) and **Skill Proficiency** (timed auto-casting such as `R` every `1.0 s`) from the top tab bar. |
| **Background Window Mode** | Drag and drop **Drag to Window** onto your game to capture via Win32 `PrintWindow` and send inputs via `PostMessage` — keep using other apps while it runs. |
| **Visual Region Selector** | Press `F7` for a translucent fullscreen drag-to-select overlay (`ESC` or Right-Click to cancel) with DPI-exact coordinates and instant OCR verification. |
| **Built-in Auto-Updater** | Checks GitHub Releases automatically on launch (plus a manual **Check Update** button) with SHA-256 verification, progress bar download, and automatic relaunch. |
| **Clean & Portable** | Dark Qt 6 desktop UI with instant language switching, settings stored cleanly in `%APPDATA%\CultivationAuto\`, plus 1-click **Reset Settings** and **Delete**. |

---

## Download

No Python installation required — download the standalone **`Cultivation-Auto.exe`** from **[GitHub Releases](https://github.com/zylim-project/mc-xiaoxiang-cultivation-auto/releases/latest)** and double-click to launch.

> [!NOTE]
> - **SmartScreen**: On first launch of an unsigned `.exe`, click **More info → Run anyway**.
> - **Permissions**: 64-bit Windows 10/11 only. If your game runs as Administrator, run `Cultivation-Auto.exe` as Administrator as well so Windows allows input and global hotkeys.

---

## Quick Start

> [!IMPORTANT]
> **Step 1 (Minecraft)**: Press **`F3 + P`** once in-game to disable **Pause on Lost Focus** — otherwise pressing `F7` to select the bar (or switching windows) will pop up the pause menu over your cultivation bar.

### Mode 1 · Cultivation
1. Click **Select Region (`F7`)** and drag a box tightly over the in-game cultivation bar (`ESC` or Right-Click to cancel). An OCR test read runs immediately.
2. *(Optional — Background Mode)* Keep the game window **un-minimized** (other windows may cover it), then press and hold **Drag to Window** and release on the game window. Click **`×`** anytime to return to Foreground mode.
3. Press **`F6`** to **Start / Pause** (`F8` to **Quit**). The app right-clicks while below max, presses your Breakthrough Key when full, and automatically resumes after both **Success** (`+max`) and **Fail** (reset to `0`).

### Mode 2 · Skill Proficiency
1. Switch to the **Skill Proficiency** tab at the top *(no screen region required)*.
2. Choose your **Skill Key** (default `R`) and **Cast Delay** (default `1.00 s`). Works in both Foreground and **Drag to Window** Background modes.
3. Press **`F6`** to start auto-casting with a live cast counter.

---

## Settings & Hotkeys

All settings apply live and save automatically to `%APPDATA%\CultivationAuto\config.json`.

| Setting | Default | Description |
| :--- | :---: | :--- |
| **Breakthrough Key** | `K` | Key pressed when cultivation reaches maximum (`A–Z`, `0–9`, `Space`, `Enter`, `Tab`) |
| **Right-Click Delay** | `1.10 s` | Cooldown after each right-click while filling the cultivation bar |
| **Breakthrough Wait** | `2.20 s` | Delay after pressing Breakthrough Key before reading the result |
| **Skill Key** | `R` | Key or `Left Click` pressed repeatedly in Skill Proficiency mode |
| **Cast Delay** | `1.00 s` | Interval between casts in Skill Proficiency mode |
| **Key Hold** | `100 ms` | Key-down duration (spans ≥ 2 Minecraft ticks at 20 TPS) |
| **Start / Pause** | `F6` | Global toggle hotkey (`F1`–`F12`) |
| **Select Region** | `F7` | Opens drag-to-select overlay in Cultivation mode (`F1`–`F12`) |
| **Quit App** | `F8` | Cleanly stops worker and exits (`F1`–`F12`) |

> [!TIP]
> Use **Reset Settings** (bottom-left) to restore defaults, **Check Update** to check GitHub Releases manually, or **Delete** (bottom-right) to cleanly remove both the `.exe` and saved AppData config.

---

## Architecture & Local Build

<details>
<summary><strong>Project Structure (Modular OOP / SOLID)</strong></summary>

```text
├── Automate.py               # Entry point
├── Automate.spec             # PyInstaller single-file Windows spec
├── app.ico                   # Multi-size Windows icon
├── app/
│   ├── version.py            # APP_VERSION & GitHub repo metadata
│   ├── config.py             # AppConfig dataclass & ConfigStore (AppData + self-delete)
│   ├── i18n.py               # Localization strings
│   ├── win32.py              # InputController, WindowHelper (PrintWindow), KeyWatcher
│   ├── ocr.py                # ProgressReader (gold-bar isolation + RapidOCR)
│   ├── modes.py              # AutomationMode strategy -> CultivationMode & SkillProficiencyMode
│   ├── worker.py             # AutoWorker (QThread) orchestrating the active mode
│   ├── updater.py            # GitHub Releases checker, SHA-256 verifier & exe swapper
│   └── ui/
│       ├── theme.py          # Dark Qt 6 stylesheet
│       ├── widgets.py        # WindowPickerButton & RegionOverlay
│       └── main_window.py    # MainWindow UI & event wiring
└── .github/workflows/
    └── release.yml           # Auto-builds & publishes Cultivation-Auto.exe on v* tags
```

</details>

<details>
<summary><strong>Build from Source (Windows PowerShell)</strong></summary>

```powershell
uv venv .venv --python 3.12
uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt pyinstaller

# Run from source
.\.venv\Scripts\python.exe Automate.py

# Build standalone single-file EXE (dist\Cultivation-Auto.exe)
.\.venv\Scripts\pyinstaller.exe --noconfirm Automate.spec
```

</details>
