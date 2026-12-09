from dataclasses import dataclass
import hashlib
import json
import os
import re
import subprocess
from typing import Optional
import urllib.request

from PySide6.QtCore import QThread, Signal

VERSION_RE = re.compile(r"\d+")


@dataclass
class ReleaseInfo:
    tag: str
    version: str
    html_url: str
    asset_url: Optional[str]
    asset_size: int
    asset_sha256: Optional[str] = None
    notes: str = ""


class UpdateChecker:
    """Checks GitHub Releases API for a newer version without external dependencies."""

    @staticmethod
    def parse_version(text: str) -> tuple[int, ...]:
        nums = [int(n) for n in VERSION_RE.findall(text or "")]
        return tuple(nums) if nums else (0,)

    @classmethod
    def is_newer(cls, remote_tag: str, current_version: str) -> bool:
        r = list(cls.parse_version(remote_tag))
        c = list(cls.parse_version(current_version))
        width = max(len(r), len(c))
        r.extend([0] * (width - len(r)))
        c.extend([0] * (width - len(c)))
        return tuple(r) > tuple(c)

    @classmethod
    def parse_release_payload(cls, data: dict, current_version: str) -> Optional[ReleaseInfo]:
        tag = str(data.get("tag_name") or "").strip()
        html_url = str(data.get("html_url") or "").strip()
        if not tag or not html_url.startswith("https://"):
            return None
        if not cls.is_newer(tag, current_version):
            return None

        asset_url = None
        asset_size = 0
        asset_sha256 = None
        for asset in data.get("assets") or []:
            name = str(asset.get("name") or "")
            url = str(asset.get("browser_download_url") or "")
            if name.lower().endswith(".exe") and url.startswith("https://"):
                asset_url = url
                asset_size = int(asset.get("size") or 0)
                digest = str(asset.get("digest") or "")
                if digest.lower().startswith("sha256:"):
                    asset_sha256 = digest.split(":", 1)[1].strip().lower()
                break

        return ReleaseInfo(
            tag=tag,
            version=tag.lstrip("vV"),
            html_url=html_url,
            asset_url=asset_url,
            asset_size=asset_size,
            asset_sha256=asset_sha256,
            notes=str(data.get("body") or "").strip(),
        )

    @classmethod
    def fetch_latest(cls, repo: str, current_version: str, timeout: float = 6.0) -> Optional[ReleaseInfo]:
        api_url = f"https://api.github.com/repos/{repo}/releases/latest"
        req = urllib.request.Request(
            api_url,
            headers={"Accept": "application/vnd.github+json", "User-Agent": "CultivationAuto-Updater"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return cls.parse_release_payload(data, current_version)


class UpdateCheckWorker(QThread):
    update_available = Signal(object)  # ReleaseInfo
    up_to_date = Signal()
    check_failed = Signal(str)

    def __init__(self, repo: str, current_version: str):
        super().__init__()
        self._repo = repo
        self._current_version = current_version

    def run(self):
        try:
            info = UpdateChecker.fetch_latest(self._repo, self._current_version)
            if info is not None:
                self.update_available.emit(info)
            else:
                self.up_to_date.emit()
        except Exception as exc:
            self.check_failed.emit(str(exc))


class UpdateDownloadWorker(QThread):
    progress = Signal(int, int)       # downloaded_bytes, total_bytes
    finished_path = Signal(str)
    failed = Signal(str)

    def __init__(self, release: ReleaseInfo, dest_path: str):
        super().__init__()
        self._release = release
        self._dest_path = dest_path
        self._canceled = False

    def cancel(self):
        self._canceled = True

    def run(self):
        if not self._release.asset_url:
            self.failed.emit("No downloadable .exe asset found.")
            return
        try:
            req = urllib.request.Request(
                self._release.asset_url,
                headers={"User-Agent": "CultivationAuto-Updater"},
            )
            hasher = hashlib.sha256()
            downloaded = 0
            with urllib.request.urlopen(req, timeout=30) as resp:
                total = self._release.asset_size or int(resp.headers.get("Content-Length") or 0)
                with open(self._dest_path, "wb") as out:
                    while True:
                        if self._canceled:
                            out.close()
                            _safe_remove(self._dest_path)
                            return
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        out.write(chunk)
                        hasher.update(chunk)
                        downloaded += len(chunk)
                        self.progress.emit(downloaded, total)

            if downloaded <= 0 or (self._release.asset_size and downloaded != self._release.asset_size):
                _safe_remove(self._dest_path)
                self.failed.emit("Incomplete download (file size mismatch).")
                return
            if self._release.asset_sha256 and hasher.hexdigest().lower() != self._release.asset_sha256:
                _safe_remove(self._dest_path)
                self.failed.emit("Integrity check failed (SHA-256 mismatch).")
                return
            self.finished_path.emit(self._dest_path)
        except Exception as exc:
            _safe_remove(self._dest_path)
            if not self._canceled:
                self.failed.emit(str(exc))


def _safe_remove(path: str) -> None:
    try:
        if os.path.exists(path):
            os.remove(path)
    except Exception:
        pass


def clean_relaunch_env(base_env: Optional[dict] = None, meipass: Optional[str] = None) -> dict:
    """Strip PyInstaller bootloader vars so a relaunched --onefile exe unpacks a fresh _MEI dir."""
    src = os.environ if base_env is None else base_env
    env = {
        k: v for k, v in src.items()
        if not k.upper().startswith(("_MEI", "_PYI_", "PYINSTALLER_"))
    }
    if meipass:
        norm = os.path.normcase(os.path.normpath(meipass))
        for k in list(env):
            if k.upper() == "PATH":
                parts = [p for p in env[k].split(os.pathsep) if os.path.normcase(os.path.normpath(p)) != norm]
                env[k] = os.pathsep.join(parts)
    return env


def schedule_exe_replace(new_path: str, current_exe: str, relaunch: bool = True) -> None:
    """Wait for current .exe to exit, atomically replace it with new_path, and optionally relaunch."""
    import sys

    env = clean_relaunch_env(meipass=getattr(sys, "_MEIPASS", None))
    env["UPD_SRC"] = new_path
    env["UPD_DST"] = current_exe
    relaunch_cmd = "Start-Process -FilePath $env:UPD_DST" if relaunch else ""
    ps_cmd = (
        "for ($i=0; $i -lt 30; $i++) { "
        "try { Move-Item -LiteralPath $env:UPD_SRC -Destination $env:UPD_DST -Force -ErrorAction Stop; "
        f"{relaunch_cmd}; break }} catch {{ Start-Sleep -Milliseconds 500 }} }}"
    )
    subprocess.Popen(
        ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_cmd],
        env=env,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        close_fds=True,
    )
