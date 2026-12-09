from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Callable, Optional

import numpy as np

from app.config import ACTION_KEY_MAP, MOUSE_LEFT_KEY, AppConfig
from app.i18n import tr
from app.ocr import ProgressReader
from app.win32 import InputController, WindowHelper


@dataclass
class ModeContext:
    cfg: AppConfig
    target_hwnd: Optional[int]
    sct: object
    reader: ProgressReader
    input_ctrl: InputController
    emit_log: Callable[[str], None]
    emit_progress: Callable[[int, int], None]
    emit_stats: Callable[[int, int], None]
    emit_casts: Callable[[int], None]


class AutomationMode(ABC):
    """Base strategy for an automation mode. Return delay (seconds) until next step."""

    name: str = ""
    requires_region: bool = False

    def reset_session(self) -> None:
        pass

    @abstractmethod
    def step(self, ctx: ModeContext) -> float:
        ...


class CultivationMode(AutomationMode):
    name = "cultivation"
    requires_region = True

    def __init__(self):
        self._last_val = None
        self._last_miss = None
        self._pending_k_max = None
        self._success = 0
        self._fail = 0

    def reset_tracking(self) -> None:
        self._last_val = None
        self._last_miss = None
        self._pending_k_max = None

    def reset_session(self) -> None:
        self.reset_tracking()
        self._success = 0
        self._fail = 0

    def _capture_frame(self, ctx: ModeContext):
        if ctx.target_hwnd:
            wr = ctx.cfg.win_region
            return WindowHelper.capture_region(ctx.target_hwnd, wr or ctx.cfg.region, is_relative=bool(wr))
        return np.array(ctx.sct.grab(ctx.cfg.region))[:, :, :3]

    def step(self, ctx: ModeContext) -> float:
        lang = ctx.cfg.lang
        frame = self._capture_frame(ctx)
        if frame is None:
            return 0.2

        val = ctx.reader.read(frame)
        if not val:
            raw = ctx.reader.last_raw or "<empty>"
            if raw != self._last_miss:
                ctx.emit_log(tr(lang, "log_miss", raw=raw))
                self._last_miss = raw
            return 0.2
        self._last_miss = None

        cur, mx = val
        if self._pending_k_max is not None and cur < mx:
            if mx > self._pending_k_max:
                self._success += 1
                ctx.emit_log(tr(lang, "log_success", old=self._pending_k_max, new=mx))
            else:
                self._fail += 1
                ctx.emit_log(tr(lang, "log_fail", cur=cur, mx=mx))
            ctx.emit_stats(self._success, self._fail)
            self._pending_k_max = None

        if val != self._last_val:
            ctx.emit_progress(cur, mx)
            ctx.emit_log(tr(lang, "log_progress", cur=cur, mx=mx))
            self._last_val = val

        if cur >= mx:
            key_name = ctx.cfg.action_key
            vk = ACTION_KEY_MAP[key_name]
            hold_sec = max(0.02, ctx.cfg.key_hold_ms / 1000.0)
            ctx.emit_log(tr(lang, "log_max", cur=cur, mx=mx, key=key_name))
            ctx.input_ctrl.press_key(vk, hold_sec=hold_sec, hwnd=ctx.target_hwnd)
            self._pending_k_max = mx
            self._last_val = None
            return ctx.cfg.post_k_delay

        ctx.input_ctrl.right_click(hwnd=ctx.target_hwnd)
        return ctx.cfg.click_interval


class SkillProficiencyMode(AutomationMode):
    name = "skill"
    requires_region = False

    def __init__(self):
        self._casts = 0

    def reset_session(self) -> None:
        self._casts = 0

    def step(self, ctx: ModeContext) -> float:
        key_name = ctx.cfg.skill_key
        hold_sec = max(0.02, ctx.cfg.key_hold_ms / 1000.0)
        if key_name == MOUSE_LEFT_KEY:
            ctx.input_ctrl.left_click(hold_sec=hold_sec, hwnd=ctx.target_hwnd)
        else:
            ctx.input_ctrl.press_key(ACTION_KEY_MAP[key_name], hold_sec=hold_sec, hwnd=ctx.target_hwnd)
        self._casts += 1
        ctx.emit_casts(self._casts)
        ctx.emit_log(tr(ctx.cfg.lang, "log_skill_cast", key=key_name, count=self._casts))
        return ctx.cfg.skill_interval
