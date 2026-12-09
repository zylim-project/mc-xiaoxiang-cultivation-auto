<div align="center">

<img src="./assets/logo.png" alt="修为自动化" width="104" height="104" />

# 修为自动化

**基于本地文字识别的 Windows 修为条挂机与法术熟练度桌面工具**

<p>
  <a href="./README.md">English</a> &nbsp;&nbsp;|&nbsp;&nbsp; <b>简体中文</b>
</p>

<p>
  <a href="https://github.com/zylim-project/mc-xiaoxiang-cultivation-auto/releases/latest">
    <img src="https://img.shields.io/github/v/release/zylim-project/mc-xiaoxiang-cultivation-auto?style=flat&labelColor=171a23&color=e5b94c&label=%E6%9C%80%E6%96%B0%E7%89%88%E6%9C%AC" alt="最新版本" />
  </a>
  <a href="https://github.com/zylim-project/mc-xiaoxiang-cultivation-auto/releases">
    <img src="https://img.shields.io/github/downloads/zylim-project/mc-xiaoxiang-cultivation-auto/total?style=flat&labelColor=171a23&color=22c55e&label=%E6%80%BB%E4%B8%8B%E8%BD%BD%E9%87%8F" alt="总下载量" />
  </a>
  <a href="https://github.com/zylim-project/mc-xiaoxiang-cultivation-auto/actions/workflows/release.yml">
    <img src="https://img.shields.io/github/actions/workflow/status/zylim-project/mc-xiaoxiang-cultivation-auto/release.yml?style=flat&labelColor=171a23&label=%E8%87%AA%E5%8A%A8%E6%9E%84%E5%BB%BA" alt="构建状态" />
  </a>
  <img src="https://img.shields.io/badge/%E7%B3%BB%E7%BB%9F-Windows%2010%20%2F%2011%20x64-38bdf8?style=flat&labelColor=171a23" alt="Windows 10/11 x64" />
</p>

<br />

<a href="https://github.com/zylim-project/mc-xiaoxiang-cultivation-auto/releases/latest">
  <img src="./assets/download-zh.svg" alt="立即下载最新版程序" width="236" />
</a>

<br /><br />

<img src="./assets/banner-zh.svg" alt="修为自动化动态演示" width="100%" />

</div>

---

## 核心功能

| 功能 | 说明 |
| :--- | :--- |
| **满金条高对比识别** | 内置本地 `RapidOCR` 与白字去金底提取算法，即使修为条 **100% 满格亮金** 也能精准识别 `当前/上限` 数值。 |
| **双独立挂机模式** | 顶部标签一键切换 **修为挂机**（识别修为条 + 自动右键 + 满修为自动突破）与 **法术熟练度**（如每 `1.0 s` 自动释放 `R`）。 |
| **后台窗口模式** | 按住 **拖到目标窗口** 拖到游戏窗口上即可在后台截屏并发送按键与右键，挂机期间可自由操作其他软件。 |
| **可视化拖框选区** | 按 `F7` 弹出半透明全屏框选层（按 `ESC` 或右键取消），自动适配高分屏缩放并立即测试识别结果。 |
| **内置一键自动更新** | 启动自动检查新版本（并支持底部手动 **检查更新**），内置 SHA-256 完整性校验、进度条下载及自动替换重启。 |
| **简洁无残留设计** | 暗黑桌面界面、支持界面内切换语言，配置保存在 `%APPDATA%\CultivationAuto\` 不弄乱桌面，支持 **重置设置** 与 **彻底删除**。 |

---

## 下载与使用前准备

无需安装 Python，直接在 **[发行版页面](https://github.com/zylim-project/mc-xiaoxiang-cultivation-auto/releases/latest)** 下载单文件 **`Cultivation-Auto.exe`** 双击即可运行。

> [!NOTE]
> - **系统安全提示**：首次运行未签名 `.exe` 若弹出 Windows 安全拦截，点击「更多信息 → 仍要运行」即可。
> - **系统与权限**：仅支持 64 位 Windows 10/11；若游戏以管理员权限运行，请同样以管理员身份运行本程序以确保快捷键与输入正常生效。

---

## 快速上手

> [!IMPORTANT]
> **第一步（Minecraft 必做）**：先在游戏内按一次 **`F3 + P`** 关闭「失焦自动暂停」——否则按 `F7` 框选区域或切出窗口时，游戏会自动弹出暂停菜单并遮挡修为条。

### 模式一 · 修为挂机
1. 点击 **框选区域 (`F7`)**，紧贴游戏中的修为条拖动框选（按 `ESC` 或右键可取消），松开后会自动测试识别一次。
2. **后台模式（可选）**：保持游戏窗口**不要最小化**（允许被浏览器等窗口遮挡），按住 **拖到目标窗口** 拖到游戏窗口上松开；点击窗口名旁的 **`×`** 可随时切回前台模式。
3. 按 **`F6`** **开始 / 暂停**（`F8` **退出**）。修为未满时持续右键，修为满后自动按下突破键，无论突破**成功**（上限提升）或**失败**（归零）都会自动继续。

### 模式二 · 法术熟练度
1. 切换到顶部 **法术熟练度** 标签（无需框选屏幕区域）。
2. 设置 **法术按键**（默认 `R`）与 **释放间隔**（默认 `1.00 s`），同样支持 **拖到目标窗口** 后台挂机。
3. 按 **`F6`** 开始自动重复施法，界面实时统计已释放次数。

---

## 参数与快捷键说明

所有设置修改后立即生效，并自动保存在 `%APPDATA%\CultivationAuto\config.json`。

| 参数 | 默认值 | 说明 |
| :--- | :---: | :--- |
| **满修为按键** | `K` | 修为条满时自动按下的突破键（支持 `A–Z`、`0–9`、`Space`、`Enter`、`Tab`） |
| **右键延迟** | `1.10 s` | 修为挂机模式下每次右键后的等待时间 |
| **等待突破时间** | `2.20 s` | 按下突破键后等待游戏结算的延迟时间 |
| **法术按键** | `R` | 法术熟练度模式下自动重复触发的按键或鼠标左键（`Left Click`） |
| **释放间隔** | `1.00 s` | 每次释放法术之间的间隔时间 |
| **按键按住时长** | `100 ms` | 按键按下保持时长（覆盖 ≥ 2 个 Minecraft 游戏刻） |
| **开始 / 暂停** | `F6` | 全局启停快捷键（`F1`–`F12` 可选） |
| **框选区域** | `F7` | 修为挂机模式下打开框选层（`F1`–`F12` 可选） |
| **退出程序** | `F8` | 安全停止后台线程并退出程序（`F1`–`F12` 可选） |

> [!TIP]
> 点击底部 **重置设置** 可恢复默认参数，点击 **检查更新** 可手动检查新版本，点击 **彻底删除** 可一键删除本程序及全部配置。

---

## 项目架构与本地构建

<details>
<summary><strong>目录结构（面向对象模块化设计）</strong></summary>

```text
├── Automate.py               # 程序入口
├── Automate.spec             # PyInstaller 单文件打包配置
├── app.ico                   # 多尺寸 Windows 图标
├── app/
│   ├── version.py            # 版本号与仓库地址配置
│   ├── config.py             # 配置数据类与持久化管理（AppData 存储与自删除）
│   ├── i18n.py               # 界面多语言文案
│   ├── win32.py              # Win32 输入控制、后台窗口截取与全局热键监听
│   ├── ocr.py                # 进度条识别器（去金底白字提取 + RapidOCR）
│   ├── modes.py              # 自动化策略基类 -> 修为挂机模式 & 法术熟练度模式
│   ├── worker.py             # 后台调度线程
│   ├── updater.py            # 新版本检查、SHA-256 校验与自动替换重启
│   └── ui/
│       ├── theme.py          # 暗黑界面样式表
│       ├── widgets.py        # 窗口拖选按钮与全屏框选层组件
│       └── main_window.py    # 主窗口界面与交互逻辑
└── .github/workflows/
    └── release.yml           # 推送 v* 标签时自动构建并发布单文件程序
```

</details>

<details>
<summary><strong>本地源码运行与打包（Windows PowerShell）</strong></summary>

```powershell
uv venv .venv --python 3.12
uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt pyinstaller

# 从源码运行
.\.venv\Scripts\python.exe Automate.py

# 打包单文件程序（输出至 dist\Cultivation-Auto.exe）
.\.venv\Scripts\pyinstaller.exe --noconfirm Automate.spec
```

</details>
