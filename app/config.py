from dataclasses import asdict, dataclass, field
import json
import os
import shutil
import subprocess
import sys
from typing import Optional

from app.i18n import STRINGS, default_lang

# Project root when running from source; executable directory when frozen by PyInstaller
APP_DIR = (
    os.path.dirname(sys.executable)
    if getattr(sys, "frozen", False)
    else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
RESOURCE_DIR = getattr(sys, "_MEIPASS", APP_DIR)
CONFIG_DIR = os.path.join(os.environ.get("APPDATA") or APP_DIR, "CultivationAuto")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")
LEGACY_CONFIG_FILE = os.path.join(APP_DIR, "config.json")
LEGACY_REGION_FILE = os.path.join(APP_DIR, "region.json")
ICON_FILE = os.path.join(RESOURCE_DIR, "app.ico")

VALID_MODES = ("cultivation", "skill")
HOTKEY_MAP = {f"F{i}": 0x6F + i for i in range(1, 13)}
ACTION_KEY_MAP = {
    **{c: ord(c) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"},
    "Space": 0x20,
    "Enter": 0x0D,
    "Tab": 0x09,
}
MOUSE_LEFT_KEY = "Left Click"
SKILL_KEY_MAP = {MOUSE_LEFT_KEY: None, **ACTION_KEY_MAP}


@dataclass
class AppConfig:
    lang: str = field(default_factory=default_lang)
    mode: str = "cultivation"
    click_interval: float = 1.1
    post_k_delay: float = 2.2
    key_hold_ms: int = 100
    action_key: str = "K"
    skill_key: str = "R"
    skill_interval: float = 1.0
    hotkey_toggle: str = "F6"
    hotkey_region: str = "F7"
    hotkey_quit: str = "F8"
    always_on_top: bool = False
    region: Optional[dict] = None
    win_region: Optional[dict] = None

    def copy(self) -> "AppConfig":
        data = asdict(self)
        return AppConfig(**data)

    def sanitize(self) -> "AppConfig":
        defaults = AppConfig()
        if self.lang not in STRINGS:
            self.lang = defaults.lang
        if self.mode not in VALID_MODES:
            self.mode = defaults.mode
        if self.action_key not in ACTION_KEY_MAP:
            self.action_key = defaults.action_key
        if self.skill_key not in SKILL_KEY_MAP:
            self.skill_key = defaults.skill_key
        for attr in ("hotkey_toggle", "hotkey_region", "hotkey_quit"):
            if getattr(self, attr) not in HOTKEY_MAP:
                setattr(self, attr, getattr(defaults, attr))
        return self

    def to_dict(self) -> dict:
        return asdict(self)


class ConfigStore:
    def __init__(self, path: str = CONFIG_FILE):
        self.path = path

    def load(self) -> AppConfig:
        cfg = AppConfig()
        src = self.path
        if not os.path.exists(src) and self.path == CONFIG_FILE:
            if os.path.exists(LEGACY_CONFIG_FILE):
                src = LEGACY_CONFIG_FILE
            elif os.path.exists(LEGACY_REGION_FILE):
                try:
                    with open(LEGACY_REGION_FILE, encoding="utf-8") as f:
                        cfg.region = json.load(f)
                except Exception:
                    pass
        if os.path.exists(src):
            try:
                with open(src, encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    valid_fields = set(AppConfig.__dataclass_fields__)
                    for k, v in data.items():
                        if k in valid_fields:
                            setattr(cfg, k, v)
            except Exception:
                pass
        return cfg.sanitize()

    def save(self, cfg: AppConfig) -> None:
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(cfg.to_dict(), f, indent=2)

    def clear_dir(self) -> None:
        shutil.rmtree(os.path.dirname(self.path), ignore_errors=True)

    @staticmethod
    def schedule_self_delete(exe_path: str) -> None:
        """Retry-delete the .exe after exit (passes path via env var for full Unicode safety)."""
        env = {**os.environ, "DEL_TARGET": exe_path}
        subprocess.Popen(
            [
                "powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command",
                "for ($i=0; $i -lt 20; $i++) { "
                "if (-not (Test-Path -LiteralPath $env:DEL_TARGET)) { break }; "
                "Remove-Item -LiteralPath $env:DEL_TARGET -Force -ErrorAction SilentlyContinue; "
                "Start-Sleep -Milliseconds 500 }",
            ],
            env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            close_fds=True,
        )
