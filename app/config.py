from dataclasses import asdict, dataclass, field
import json
import os
import shutil
import subprocess
import sys
from typing import List, Optional
import uuid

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
CHANGELOG_FILE = os.path.join(RESOURCE_DIR, "CHANGELOG.md")

HOTKEY_MAP = {f"F{i}": 0x6F + i for i in range(1, 13)}
ACTION_KEY_MAP = {
    **{c: ord(c) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"},
    "空格": 0x20,
    "回车": 0x0D,
    "Tab": 0x09,
}
MOUSE_LEFT_KEY = "鼠标左键"
SKILL_KEY_MAP = {MOUSE_LEFT_KEY: None, **ACTION_KEY_MAP}
_LEGACY_KEY_ALIASES = {"Left Click": MOUSE_LEFT_KEY, "Space": "空格", "Enter": "回车"}


@dataclass
class SkillTaskConfig:
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    enabled: bool = True
    key: str = "R"
    interval: float = 1.0

    def sanitize(self) -> "SkillTaskConfig":
        self.key = _LEGACY_KEY_ALIASES.get(self.key, self.key)
        if self.key not in SKILL_KEY_MAP:
            self.key = "R"
        try:
            self.interval = max(0.05, min(60.0, round(float(self.interval), 2)))
        except (TypeError, ValueError):
            self.interval = 1.0
        self.enabled = bool(self.enabled)
        if not self.id:
            self.id = uuid.uuid4().hex[:8]
        return self


@dataclass
class AppConfig:
    cultivation_enabled: bool = True
    fast_eat: bool = False
    action_key: str = "K"
    skills: List[SkillTaskConfig] = field(default_factory=list)
    hotkey_toggle: str = "F6"
    hotkey_region: str = "F7"
    hotkey_quit: str = "F8"
    always_on_top: bool = False
    region: Optional[dict] = None
    win_region: Optional[dict] = None

    def copy(self) -> "AppConfig":
        data = asdict(self)
        data["skills"] = [SkillTaskConfig(**s) for s in data["skills"]]
        return AppConfig(**data)

    def has_enabled_task(self) -> bool:
        return self.cultivation_enabled or any(s.enabled for s in self.skills)

    def sanitize(self) -> "AppConfig":
        defaults = AppConfig()
        self.cultivation_enabled = bool(self.cultivation_enabled)
        self.fast_eat = bool(self.fast_eat)
        self.action_key = _LEGACY_KEY_ALIASES.get(self.action_key, self.action_key)
        if self.action_key not in ACTION_KEY_MAP:
            self.action_key = defaults.action_key

        clean_skills: List[SkillTaskConfig] = []
        seen_ids = set()
        for item in self.skills or []:
            if isinstance(item, dict):
                valid = {k: v for k, v in item.items() if k in SkillTaskConfig.__dataclass_fields__}
                item = SkillTaskConfig(**valid)
            elif not isinstance(item, SkillTaskConfig):
                continue
            item.sanitize()
            if item.id in seen_ids:
                item.id = uuid.uuid4().hex[:8]
            seen_ids.add(item.id)
            clean_skills.append(item)
        self.skills = clean_skills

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
                    # Migrate legacy v1.2.0 single-mode config into task blocks
                    if "cultivation_enabled" not in data and "skills" not in data and "mode" in data:
                        if data.get("mode") == "skill":
                            cfg.cultivation_enabled = False
                            cfg.skills = [SkillTaskConfig(
                                key=data.get("skill_key", "R"),
                                interval=data.get("skill_interval", 1.0),
                            )]
            except Exception:
                pass
        return cfg.sanitize()

    def save(self, cfg: AppConfig) -> None:
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(cfg.to_dict(), f, indent=2, ensure_ascii=False)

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
