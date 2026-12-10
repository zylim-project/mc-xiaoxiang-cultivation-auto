from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Callable, Optional

import numpy as np

from app.config import ACTION_KEY_MAP, MOUSE_LEFT_KEY, AppConfig, SkillTaskConfig
from app.i18n import t
from app.ocr import ProgressReader
from app.win32 import InputController, WindowHelper


@dataclass
class TaskContext:
    cfg: AppConfig
    target_hwnd: Optional[int]
    sct: object
    reader: ProgressReader
    input_ctrl: InputController
    emit_log: Callable[[str], None]
    emit_progress: Callable[[int, int], None]
    emit_stats: Callable[[int, int], None]
    emit_casts: Callable[[str, int], None]


class TaskBlock(ABC):
    """Composable automation task block scheduled inside a single worker loop."""

    requires_region: bool = False

    def __init__(self, block_id: str):
        self.block_id = block_id
        self.next_run_at = 0.0

    def reset_schedule(self) -> None:
        self.next_run_at = 0.0

    def reset_session(self) -> None:
        self.next_run_at = 0.0

    @abstractmethod
    def is_enabled(self, cfg: AppConfig) -> bool:
        ...

    @abstractmethod
    def step(self, ctx: TaskContext) -> float:
        ...


class CultivationBlock(TaskBlock):
    requires_region = True
    CLICK_INTERVAL = 1.1
    POST_K_DELAY = 2.2

    def __init__(self):
        super().__init__("cultivation")
        self._last_val = None
        self._last_miss = None
        self._pending_k_max = None
        self._success = 0
        self._fail = 0

    def is_enabled(self, cfg: AppConfig) -> bool:
        return cfg.cultivation_enabled and bool(cfg.region)

    def reset_tracking(self) -> None:
        self._last_val = None
        self._last_miss = None
        self._pending_k_max = None

    def reset_session(self) -> None:
        super().reset_session()
        self.reset_tracking()
        self._success = 0
        self._fail = 0

    def _capture_frame(self, ctx: TaskContext):
        if ctx.target_hwnd:
            wr = ctx.cfg.win_region
            return WindowHelper.capture_region(ctx.target_hwnd, wr or ctx.cfg.region, is_relative=bool(wr))
        return np.array(ctx.sct.grab(ctx.cfg.region))[:, :, :3]

    def step(self, ctx: TaskContext) -> float:
        frame = self._capture_frame(ctx)
        if frame is None:
            return 0.2

        val = ctx.reader.read(frame)
        if not val:
            raw = ctx.reader.last_raw or "<空>"
            if raw != self._last_miss:
                ctx.emit_log(t("log_miss", raw=raw))
                self._last_miss = raw
            return 0.2
        self._last_miss = None

        cur, mx = val
        if self._pending_k_max is not None and cur < mx:
            if mx > self._pending_k_max:
                self._success += 1
                ctx.emit_log(t("log_success", old=self._pending_k_max, new=mx))
            else:
                self._fail += 1
                ctx.emit_log(t("log_fail", cur=cur, mx=mx))
            ctx.emit_stats(self._success, self._fail)
            self._pending_k_max = None

        if val != self._last_val:
            ctx.emit_progress(cur, mx)
            ctx.emit_log(t("log_progress", cur=cur, mx=mx))
            self._last_val = val

        if cur >= mx:
            key_name = ctx.cfg.action_key
            vk = ACTION_KEY_MAP[key_name]
            ctx.emit_log(t("log_max", cur=cur, mx=mx, key=key_name))
            ctx.input_ctrl.press_key(vk, hold_sec=0.05, hwnd=ctx.target_hwnd)
            self._pending_k_max = mx
            self._last_val = None
            return self.POST_K_DELAY

        hold_sec = (0.05 if ctx.target_hwnd else 0.02) if ctx.cfg.fast_eat else 1.0
        ctx.input_ctrl.right_click(hold_sec=hold_sec, hwnd=ctx.target_hwnd)
        return self.CLICK_INTERVAL


class SkillBlock(TaskBlock):
    requires_region = False

    def __init__(self, task: SkillTaskConfig):
        super().__init__(task.id)
        self.task = task
        self._casts = 0

    def update_task(self, task: SkillTaskConfig) -> None:
        self.task = task

    def is_enabled(self, _cfg: AppConfig) -> bool:
        return self.task.enabled

    def reset_session(self) -> None:
        super().reset_session()
        self._casts = 0

    def step(self, ctx: TaskContext) -> float:
        key_name = self.task.key
        if key_name == MOUSE_LEFT_KEY:
            ctx.input_ctrl.left_click(hold_sec=0.05 if ctx.target_hwnd else 0.02, hwnd=ctx.target_hwnd)
        else:
            ctx.input_ctrl.press_key(ACTION_KEY_MAP[key_name], hold_sec=0.05, hwnd=ctx.target_hwnd)
        self._casts += 1
        ctx.emit_casts(self.block_id, self._casts)
        ctx.emit_log(t("log_skill_cast", key=key_name, count=self._casts))
        return self.task.interval
