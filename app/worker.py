import threading
import time
from typing import Dict, List

import mss
import numpy as np
from PySide6.QtCore import QThread, Signal

from app.config import AppConfig
from app.i18n import t
from app.modes import CultivationBlock, SkillBlock, TaskBlock, TaskContext
from app.ocr import ProgressReader
from app.win32 import InputController, WindowHelper


class AutoWorker(QThread):
    """Single-loop scheduler running all enabled TaskBlocks without conflicting inputs."""

    model_ready = Signal()
    progress_updated = Signal(int, int)
    stats_updated = Signal(int, int)
    casts_updated = Signal(str, int)  # block_id, count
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
        self._pending_test_region = None
        self._input = InputController()
        self._cult_block = CultivationBlock()
        self._skill_blocks: Dict[str, SkillBlock] = {}
        self._sync_blocks_locked()

    def _sync_blocks_locked(self) -> None:
        new_map: Dict[str, SkillBlock] = {}
        for task in self._cfg.skills:
            existing = self._skill_blocks.get(task.id)
            if existing is not None:
                existing.update_task(task)
                new_map[task.id] = existing
            else:
                new_map[task.id] = SkillBlock(task)
        self._skill_blocks = new_map

    def _ordered_blocks_locked(self) -> List[TaskBlock]:
        # CultivationBlock runs first when multiple blocks are due simultaneously so K is never starved
        return [self._cult_block, *[self._skill_blocks[s.id] for s in self._cfg.skills if s.id in self._skill_blocks]]

    def update_config(self, cfg: AppConfig) -> None:
        with self._lock:
            self._cfg = cfg.copy()
            self._sync_blocks_locked()

    def set_target_hwnd(self, hwnd) -> None:
        with self._lock:
            self._target_hwnd = hwnd

    def set_running(self, flag: bool) -> None:
        with self._lock:
            self._running = flag
            if flag:
                for blk in self._ordered_blocks_locked():
                    blk.reset_schedule()

    def is_running(self) -> bool:
        with self._lock:
            return self._running

    def request_test_read(self, region: dict) -> None:
        with self._lock:
            self._pending_test_region = dict(region)

    def reset_sessions(self) -> None:
        with self._lock:
            self._cult_block.reset_session()
            for blk in self._skill_blocks.values():
                blk.reset_session()

    def stop(self) -> None:
        with self._lock:
            self._running = False
            self._stop = True

    def _run_test_read(self, sct, reader: ProgressReader, cfg: AppConfig, target_hwnd, region: dict):
        if target_hwnd and WindowHelper.is_valid(target_hwnd) and not WindowHelper.is_minimized(target_hwnd):
            wr = cfg.win_region
            frame = WindowHelper.capture_region(target_hwnd, wr or region, is_relative=bool(wr))
        else:
            frame = np.array(sct.grab(region))[:, :, :3]
        val = reader.read(frame) if frame is not None else None
        self.test_read_done.emit(val)
        self._cult_block.reset_tracking()

    def run(self):
        self.log_message.emit(t("log_loading"))
        reader = ProgressReader()
        self.model_ready.emit()
        self.log_message.emit(t("log_ready"))

        warned_min = False
        with mss.MSS() as sct:
            while True:
                with self._lock:
                    if self._stop:
                        break
                    cfg = self._cfg.copy()
                    target_hwnd = self._target_hwnd
                    running = self._running
                    test_region = self._pending_test_region
                    self._pending_test_region = None
                    blocks = self._ordered_blocks_locked()

                if test_region is not None:
                    self._run_test_read(sct, reader, cfg, target_hwnd, test_region)

                if not running:
                    time.sleep(0.03)
                    continue

                now = time.monotonic()
                due = [b for b in blocks if b.is_enabled(cfg) and now >= b.next_run_at]
                if not due:
                    time.sleep(0.03)
                    continue

                try:
                    if target_hwnd:
                        if not WindowHelper.is_valid(target_hwnd):
                            with self._lock:
                                self._running = False
                                self._target_hwnd = None
                            self.log_message.emit(t("log_bg_closed"))
                            self.target_lost.emit()
                            continue
                        if WindowHelper.is_minimized(target_hwnd):
                            if not warned_min:
                                self.log_message.emit(t("log_bg_minimized"))
                                warned_min = True
                            time.sleep(0.5)
                            continue
                        warned_min = False

                    ctx = TaskContext(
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
                    block = due[0]
                    delay = block.step(ctx)
                    block.next_run_at = time.monotonic() + delay
                except Exception as exc:
                    self.log_message.emit(f"[错误] {exc}")
                    time.sleep(0.5)
