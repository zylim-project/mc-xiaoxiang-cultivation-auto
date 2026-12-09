import threading
import time

import mss
import numpy as np
from PySide6.QtCore import QThread, Signal

from app.config import AppConfig
from app.i18n import tr
from app.modes import CultivationMode, ModeContext, SkillProficiencyMode
from app.ocr import ProgressReader
from app.win32 import InputController, WindowHelper


class AutoWorker(QThread):
    """Background worker thread running the active AutomationMode strategy."""

    model_ready = Signal()
    progress_updated = Signal(int, int)
    stats_updated = Signal(int, int)
    casts_updated = Signal(int)
    log_message = Signal(str)
    test_read_done = Signal(object)
    target_lost = Signal()

    def __init__(self, initial_cfg: AppConfig):
        super().__init__()
        self._lock = threading.Lock()
        self._cfg = initial_cfg.copy()
        self._target_hwnd = None
        self._running = False
        self._stop = False
        self._next_action_at = 0.0
        self._pending_test_region = None
        self._input = InputController()
        self._cult_mode = CultivationMode()
        self._skill_mode = SkillProficiencyMode()
        self._modes = {
            self._cult_mode.name: self._cult_mode,
            self._skill_mode.name: self._skill_mode,
        }

    def update_config(self, cfg: AppConfig) -> None:
        with self._lock:
            self._cfg = cfg.copy()

    def set_target_hwnd(self, hwnd) -> None:
        with self._lock:
            self._target_hwnd = hwnd

    def set_running(self, flag: bool) -> None:
        with self._lock:
            self._running = flag
            self._next_action_at = 0.0

    def is_running(self) -> bool:
        with self._lock:
            return self._running

    def request_test_read(self, region: dict) -> None:
        with self._lock:
            self._pending_test_region = dict(region)

    def reset_sessions(self) -> None:
        with self._lock:
            for mode in self._modes.values():
                mode.reset_session()

    def stop(self) -> None:
        with self._lock:
            self._running = False
            self._stop = True

    def _lang(self) -> str:
        with self._lock:
            return self._cfg.lang

    def _run_test_read(self, sct, reader: ProgressReader, cfg: AppConfig, target_hwnd, region: dict):
        if target_hwnd and WindowHelper.is_valid(target_hwnd) and not WindowHelper.is_minimized(target_hwnd):
            wr = cfg.win_region
            frame = WindowHelper.capture_region(target_hwnd, wr or region, is_relative=bool(wr))
        else:
            frame = np.array(sct.grab(region))[:, :, :3]
        val = reader.read(frame) if frame is not None else None
        self.test_read_done.emit(val)
        self._cult_mode.reset_tracking()

    def run(self):
        self.log_message.emit(tr(self._lang(), "log_loading"))
        reader = ProgressReader()
        self.model_ready.emit()
        self.log_message.emit(tr(self._lang(), "log_ready"))

        warned_min = False
        with mss.MSS() as sct:
            while True:
                with self._lock:
                    if self._stop:
                        break
                    cfg = self._cfg.copy()
                    target_hwnd = self._target_hwnd
                    running = self._running
                    next_at = self._next_action_at
                    test_region = self._pending_test_region
                    self._pending_test_region = None

                if test_region is not None:
                    self._run_test_read(sct, reader, cfg, target_hwnd, test_region)

                mode = self._modes[cfg.mode]
                if not running or (mode.requires_region and not cfg.region) or time.monotonic() < next_at:
                    time.sleep(0.03)
                    continue

                try:
                    if target_hwnd:
                        if not WindowHelper.is_valid(target_hwnd):
                            with self._lock:
                                self._running = False
                                self._target_hwnd = None
                            self.log_message.emit(tr(cfg.lang, "log_bg_closed"))
                            self.target_lost.emit()
                            continue
                        if WindowHelper.is_minimized(target_hwnd):
                            if not warned_min:
                                self.log_message.emit(tr(cfg.lang, "log_bg_minimized"))
                                warned_min = True
                            time.sleep(0.5)
                            continue
                        warned_min = False

                    ctx = ModeContext(
                        cfg=cfg,
                        target_hwnd=target_hwnd,
                        sct=sct,
                        reader=reader,
                        input_ctrl=self._input,
                        emit_log=self.log_message.emit,
                        emit_progress=self.progress_updated.emit,
                        emit_stats=self.stats_updated.emit,
                        emit_casts=self.casts_updated.emit,
                    )
                    delay = mode.step(ctx)
                    with self._lock:
                        self._next_action_at = time.monotonic() + delay
                except Exception as exc:
                    self.log_message.emit(f"[Error] {exc}")
                    time.sleep(0.5)
