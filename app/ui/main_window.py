from datetime import datetime
import os
import sys
import webbrowser

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFrame,
    QGridLayout, QHBoxLayout, QLabel, QMainWindow, QMessageBox,
    QPlainTextEdit, QProgressBar, QProgressDialog, QPushButton,
    QSpinBox, QVBoxLayout, QWidget,
)

from app.config import ACTION_KEY_MAP, HOTKEY_MAP, ICON_FILE, SKILL_KEY_MAP, AppConfig, ConfigStore
from app.i18n import tr
from app.ui.theme import STYLESHEET
from app.ui.widgets import RegionOverlay, WindowPickerButton
from app.updater import ReleaseInfo, UpdateCheckWorker, UpdateDownloadWorker, schedule_exe_replace
from app.version import APP_VERSION, GITHUB_REPO
from app.win32 import KeyWatcher, WindowHelper
from app.worker import AutoWorker


class MainWindow(QMainWindow):
    def __init__(self, store: ConfigStore):
        super().__init__()
        self.store = store
        self.cfg = store.load()
        self.keys = KeyWatcher()
        self.overlay = None
        self.model_loaded = False
        self.target_hwnd = None
        self.target_title = ""
        self._has_progress = False

        self.setMinimumWidth(452)
        self.resize(468, 665)
        WindowHelper.apply_dark_titlebar(self.winId())

        root = QWidget(objectName="root")
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(12)

        layout.addLayout(self._build_header())
        layout.addWidget(self._build_mode_bar())
        layout.addWidget(self._build_action_card())
        layout.addWidget(self._build_settings_card())
        layout.addWidget(self._build_log_card(), 1)
        layout.addLayout(self._build_footer())

        self._connect_settings()
        self.apply_language()
        self._apply_mode_ui()
        if self.cfg.always_on_top:
            self.setWindowFlag(Qt.WindowStaysOnTopHint, True)

        self.worker = AutoWorker(self.cfg)
        self.worker.model_ready.connect(self._on_model_ready)
        self.worker.progress_updated.connect(self._on_progress)
        self.worker.stats_updated.connect(self._on_stats)
        self.worker.casts_updated.connect(self._on_casts)
        self.worker.log_message.connect(self.append_log)
        self.worker.test_read_done.connect(self._on_test_read)
        self.worker.target_lost.connect(self._on_target_lost)
        self.worker.start()

        self.hk_timer = QTimer(self)
        self.hk_timer.timeout.connect(self._poll_hotkeys)
        self.hk_timer.start(30)

        self._dl_worker = None
        self._dl_dialog = None
        self._update_checker = UpdateCheckWorker(GITHUB_REPO, APP_VERSION)
        self._update_checker.update_available.connect(self._on_update_available)
        self._update_checker.start()

    # --- UI Builders ---
    def _build_header(self):
        hdr = QHBoxLayout()
        hdr.setSpacing(8)
        if os.path.exists(ICON_FILE):
            logo_lbl = QLabel()
            logo_lbl.setPixmap(QIcon(ICON_FILE).pixmap(36, 36))
            hdr.addWidget(logo_lbl)
        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        self.title_lbl = QLabel(objectName="title")
        self.subtitle_lbl = QLabel(objectName="subtitle")
        title_box.addWidget(self.title_lbl)
        title_box.addWidget(self.subtitle_lbl)
        hdr.addLayout(title_box)
        hdr.addStretch()

        self.lang_btn = QPushButton(objectName="langBtn")
        self.lang_btn.clicked.connect(self.toggle_language)
        hdr.addWidget(self.lang_btn)

        self.top_cb = QCheckBox()
        self.top_cb.setChecked(self.cfg.always_on_top)
        self.top_cb.toggled.connect(self._on_pin_toggled)
        hdr.addWidget(self.top_cb)

        self.status_pill = QLabel(objectName="pill")
        hdr.addWidget(self.status_pill)
        return hdr

    def _build_mode_bar(self):
        bar = QFrame(objectName="modeBar")
        row = QHBoxLayout(bar)
        row.setContentsMargins(4, 4, 4, 4)
        row.setSpacing(4)
        self.tab_cult_btn = QPushButton(objectName="modeTab")
        self.tab_cult_btn.setCheckable(True)
        self.tab_cult_btn.clicked.connect(lambda: self.set_mode("cultivation"))
        self.tab_skill_btn = QPushButton(objectName="modeTab")
        self.tab_skill_btn.setCheckable(True)
        self.tab_skill_btn.clicked.connect(lambda: self.set_mode("skill"))
        row.addWidget(self.tab_cult_btn, 1)
        row.addWidget(self.tab_skill_btn, 1)
        return bar

    def _build_action_card(self):
        card = QFrame(objectName="card")
        pl = QVBoxLayout(card)
        pl.setContentsMargins(14, 12, 14, 12)
        pl.setSpacing(10)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        pl.addWidget(self.progress_bar)

        self.cult_stats_widget = QWidget()
        stats_row = QHBoxLayout(self.cult_stats_widget)
        stats_row.setContentsMargins(0, 0, 0, 0)
        self.success_title_lbl, self.success_lbl = self._stat_pair(stats_row, "0", "#4ade80")
        self.fail_title_lbl, self.fail_lbl = self._stat_pair(stats_row, "0", "#f87171")
        self.region_title_lbl, self.region_lbl = self._stat_pair(stats_row, "", "#e8ecf4")
        pl.addWidget(self.cult_stats_widget)

        self.skill_stats_widget = QWidget()
        skill_row = QHBoxLayout(self.skill_stats_widget)
        skill_row.setContentsMargins(0, 0, 0, 0)
        self.casts_title_lbl, self.casts_lbl = self._stat_pair(skill_row, "0", "#4ade80")
        self.skill_key_stat_title, self.skill_key_stat_lbl = self._stat_pair(skill_row, self.cfg.skill_key, "#f5d87d")
        self.skill_delay_stat_title, self.skill_delay_stat_lbl = self._stat_pair(
            skill_row, f"{self.cfg.skill_interval:.2f} s", "#e8ecf4",
        )
        pl.addWidget(self.skill_stats_widget)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.toggle_btn = QPushButton(objectName="primary")
        self.toggle_btn.setEnabled(False)
        self.toggle_btn.clicked.connect(self.toggle_running)
        self.region_btn = QPushButton()
        self.region_btn.clicked.connect(self.start_region_select)
        btn_row.addWidget(self.toggle_btn, 3)
        btn_row.addWidget(self.region_btn, 2)
        pl.addLayout(btn_row)

        bg_row = QHBoxLayout()
        bg_row.setSpacing(8)
        self.pick_win_btn = WindowPickerButton()
        self.pick_win_btn.window_hovered.connect(self._on_win_hovered)
        self.pick_win_btn.window_picked.connect(self._on_win_picked)
        self.pick_win_btn.pick_canceled.connect(self._refresh_target_ui)
        self.target_lbl = QLabel(objectName="muted")
        self.target_lbl.setMinimumWidth(120)
        self.unbind_btn = QPushButton("×", objectName="clearTarget")
        self.unbind_btn.setVisible(False)
        self.unbind_btn.clicked.connect(self.unbind_target)
        bg_row.addWidget(self.pick_win_btn)
        bg_row.addWidget(self.target_lbl, 1)
        bg_row.addWidget(self.unbind_btn)
        pl.addLayout(bg_row)
        return card

    def _build_settings_card(self):
        card = QFrame(objectName="card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 12, 14, 12)
        cl.setSpacing(10)
        self.settings_sec_lbl = QLabel(objectName="section")
        cl.addWidget(self.settings_sec_lbl)

        self.settings_grid = QGridLayout()
        self.settings_grid.setHorizontalSpacing(10)
        self.settings_grid.setVerticalSpacing(8)

        self.action_key_cb = self._combo(ACTION_KEY_MAP, self.cfg.action_key)
        self.click_spin = self._double_spin(0.05, 30.0, self.cfg.click_interval)
        self.post_k_spin = self._double_spin(0.1, 30.0, self.cfg.post_k_delay)
        self.skill_key_cb = self._combo(SKILL_KEY_MAP, self.cfg.skill_key)
        self.skill_delay_spin = self._double_spin(0.05, 60.0, self.cfg.skill_interval)

        self.hold_spin = QSpinBox()
        self.hold_spin.setRange(20, 500)
        self.hold_spin.setSingleStep(10)
        self.hold_spin.setSuffix(" ms")
        self.hold_spin.setValue(int(self.cfg.key_hold_ms))

        self.lbl_action_key = QLabel(objectName="muted")
        self.lbl_click_delay = QLabel(objectName="muted")
        self.lbl_post_k_delay = QLabel(objectName="muted")
        self.lbl_key_hold = QLabel(objectName="muted")
        self.lbl_skill_key = QLabel(objectName="muted")
        self.lbl_skill_delay = QLabel(objectName="muted")

        g = self.settings_grid
        g.addWidget(self.lbl_action_key, 0, 0)
        g.addWidget(self.action_key_cb, 1, 0)
        g.addWidget(self.lbl_click_delay, 0, 1)
        g.addWidget(self.click_spin, 1, 1)
        g.addWidget(self.lbl_skill_key, 0, 0)
        g.addWidget(self.skill_key_cb, 1, 0)
        g.addWidget(self.lbl_skill_delay, 0, 1)
        g.addWidget(self.skill_delay_spin, 1, 1)
        g.addWidget(self.lbl_post_k_delay, 2, 0)
        g.addWidget(self.post_k_spin, 3, 0)
        g.addWidget(self.lbl_key_hold, 2, 1)
        g.addWidget(self.hold_spin, 3, 1)

        hk_row = QHBoxLayout()
        hk_row.setSpacing(8)
        self.hk_toggle_lbl, self.hk_toggle_cb = self._hotkey_picker(hk_row, self.cfg.hotkey_toggle)
        self.hk_region_lbl, self.hk_region_cb = self._hotkey_picker(hk_row, self.cfg.hotkey_region)
        self.hk_quit_lbl, self.hk_quit_cb = self._hotkey_picker(hk_row, self.cfg.hotkey_quit)

        cl.addLayout(self.settings_grid)
        cl.addLayout(hk_row)
        return card

    def _build_log_card(self):
        card = QFrame(objectName="card")
        ll = QVBoxLayout(card)
        ll.setContentsMargins(14, 10, 14, 12)
        ll.setSpacing(6)
        log_hdr = QHBoxLayout()
        self.log_sec_lbl = QLabel(objectName="section")
        log_hdr.addWidget(self.log_sec_lbl)
        log_hdr.addStretch()
        self.clear_btn = QPushButton(objectName="ghost")
        self.clear_btn.clicked.connect(lambda: self.log_box.clear())
        log_hdr.addWidget(self.clear_btn)
        ll.addLayout(log_hdr)

        self.log_box = QPlainTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setMaximumBlockCount(200)
        self.log_box.setMinimumHeight(110)
        ll.addWidget(self.log_box)
        return card

    def _build_footer(self):
        footer = QHBoxLayout()
        footer.setSpacing(8)
        self.reset_btn = QPushButton(objectName="ghost")
        self.reset_btn.clicked.connect(self.reset_settings)
        self.check_upd_btn = QPushButton(objectName="ghost")
        self.check_upd_btn.clicked.connect(self.check_updates_manual)
        self.delete_btn = QPushButton(objectName="ghostDanger")
        self.delete_btn.clicked.connect(self.delete_app_and_config)
        footer.addWidget(self.reset_btn)
        footer.addWidget(self.check_upd_btn)
        footer.addStretch()
        footer.addWidget(self.delete_btn)
        return footer

    def _connect_settings(self):
        for w in (self.action_key_cb, self.skill_key_cb, self.hk_toggle_cb, self.hk_region_cb, self.hk_quit_cb):
            w.currentTextChanged.connect(self._on_settings_changed)
        for w in (self.click_spin, self.post_k_spin, self.hold_spin, self.skill_delay_spin):
            w.valueChanged.connect(self._on_settings_changed)

    # --- Widget Helpers ---
    @staticmethod
    def _combo(key_map, current):
        cb = QComboBox()
        cb.addItems(list(key_map.keys()))
        cb.setCurrentText(current)
        return cb

    @staticmethod
    def _double_spin(lo, hi, value):
        sp = QDoubleSpinBox()
        sp.setRange(lo, hi)
        sp.setSingleStep(0.1)
        sp.setDecimals(2)
        sp.setSuffix(" s")
        sp.setValue(float(value))
        return sp

    @staticmethod
    def _stat_pair(parent_layout, value, color):
        box = QVBoxLayout()
        box.setSpacing(1)
        title_lbl = QLabel(objectName="muted")
        val_lbl = QLabel(value, objectName="statValue")
        val_lbl.setStyleSheet(f"color: {color};")
        box.addWidget(title_lbl)
        box.addWidget(val_lbl)
        parent_layout.addLayout(box)
        return title_lbl, val_lbl

    def _hotkey_picker(self, parent_layout, current):
        box = QVBoxLayout()
        box.setSpacing(3)
        title_lbl = QLabel(objectName="muted")
        cb = self._combo(HOTKEY_MAP, current)
        box.addWidget(title_lbl)
        box.addWidget(cb)
        parent_layout.addLayout(box)
        return title_lbl, cb

    # --- State & Presentation ---
    def _t(self, key, **kw):
        return tr(self.cfg.lang, key, **kw)

    def _region_text(self):
        r = self.cfg.region
        return f"{r['width']}×{r['height']}" if r else self._t("not_set")

    def _set_pill(self, text, bg, fg):
        self.status_pill.setText(text)
        self.status_pill.setStyleSheet(f"background-color: {bg}; color: {fg};")

    def _refresh_status_pill(self):
        if not self.model_loaded:
            self._set_pill(self._t("status_loading"), "#334155", "#cbd5e1")
        elif hasattr(self, "worker") and self.worker.is_running():
            self._set_pill(self._t("status_running"), "#133522", "#4ade80")
        else:
            self._set_pill(self._t("status_paused"), "#3b2f13", "#f5c542")

    def _refresh_button_labels(self):
        running = self.worker.is_running() if hasattr(self, "worker") else False
        self.region_btn.setText(self._t("btn_region", hk=self.cfg.hotkey_region))
        if running:
            self.toggle_btn.setText(self._t("btn_pause", hk=self.cfg.hotkey_toggle))
            self.toggle_btn.setObjectName("danger")
        else:
            self.toggle_btn.setText(self._t("btn_start", hk=self.cfg.hotkey_toggle))
            self.toggle_btn.setObjectName("primary")
        self.toggle_btn.style().unpolish(self.toggle_btn)
        self.toggle_btn.style().polish(self.toggle_btn)

    def _refresh_target_ui(self):
        self.pick_win_btn.setText(self._t("btn_pick_win"))
        self.unbind_btn.setToolTip(self._t("tip_unbind"))
        if self.target_hwnd:
            short = (self.target_title[:24] + "…") if len(self.target_title) > 25 else self.target_title
            self.target_lbl.setText(self._t("mode_bg", title=short))
            self.target_lbl.setStyleSheet("color: #f5d87d; font-weight: 600;")
            self.unbind_btn.setVisible(True)
        else:
            self.target_lbl.setText(self._t("mode_fg"))
            self.target_lbl.setStyleSheet("color: #8b95a9;")
            self.unbind_btn.setVisible(False)

    def apply_language(self):
        self.setWindowTitle(f"{self._t('window_title')} v{APP_VERSION}")
        self.title_lbl.setText(self._t("title"))
        self.subtitle_lbl.setText(f"{self._t('subtitle')}  ·  v{APP_VERSION}")
        self.lang_btn.setText(self._t("lang_btn"))
        self.top_cb.setText(self._t("pin"))
        self.tab_cult_btn.setText(self._t("tab_cultivation"))
        self.tab_skill_btn.setText(self._t("tab_skill"))
        self.success_title_lbl.setText(self._t("stat_success"))
        self.fail_title_lbl.setText(self._t("stat_fail"))
        self.region_title_lbl.setText(self._t("stat_region"))
        self.region_lbl.setText(self._region_text())
        self.casts_title_lbl.setText(self._t("stat_casts"))
        self.skill_key_stat_title.setText(self._t("stat_skill_key"))
        self.skill_delay_stat_title.setText(self._t("stat_skill_delay"))
        if not self._has_progress:
            self.progress_bar.setFormat(self._t("waiting_bar"))
        self.settings_sec_lbl.setText(self._t("section_settings"))
        self.lbl_action_key.setText(self._t("lbl_action_key"))
        self.lbl_click_delay.setText(self._t("lbl_click_delay"))
        self.lbl_post_k_delay.setText(self._t("lbl_post_k_delay"))
        self.lbl_key_hold.setText(self._t("lbl_key_hold"))
        self.lbl_skill_key.setText(self._t("lbl_skill_key"))
        self.lbl_skill_delay.setText(self._t("lbl_skill_delay"))
        self.hk_toggle_lbl.setText(self._t("hk_toggle"))
        self.hk_region_lbl.setText(self._t("hk_region"))
        self.hk_quit_lbl.setText(self._t("hk_quit"))
        self.log_sec_lbl.setText(self._t("section_log"))
        self.clear_btn.setText(self._t("btn_clear"))
        self.reset_btn.setText(self._t("btn_reset"))
        self.check_upd_btn.setText(
            self._t("btn_checking_update") if not self.check_upd_btn.isEnabled() else self._t("btn_check_update")
        )
        self.delete_btn.setText(self._t("btn_delete"))
        self._refresh_target_ui()
        self._refresh_status_pill()
        self._refresh_button_labels()

    def _apply_mode_ui(self):
        is_cult = self.cfg.mode == "cultivation"
        self.tab_cult_btn.setChecked(is_cult)
        self.tab_skill_btn.setChecked(not is_cult)
        for w in (self.progress_bar, self.cult_stats_widget, self.region_btn,
                  self.lbl_action_key, self.action_key_cb,
                  self.lbl_click_delay, self.click_spin,
                  self.lbl_post_k_delay, self.post_k_spin):
            w.setVisible(is_cult)
        for w in (self.skill_stats_widget, self.lbl_skill_key, self.skill_key_cb,
                  self.lbl_skill_delay, self.skill_delay_spin):
            w.setVisible(not is_cult)
        hold_col = 1 if is_cult else 0
        self.settings_grid.addWidget(self.lbl_key_hold, 2, hold_col)
        self.settings_grid.addWidget(self.hold_spin, 3, hold_col)

    # --- Actions & Slots ---
    def set_mode(self, mode: str):
        if self.cfg.mode == mode:
            self._apply_mode_ui()
            return
        if hasattr(self, "worker") and self.worker.is_running():
            self.toggle_running()
        self.cfg.mode = mode
        self.store.save(self.cfg)
        self.worker.update_config(self.cfg)
        self._apply_mode_ui()

    def toggle_language(self):
        self.cfg.lang = "en" if self.cfg.lang == "zh" else "zh"
        self.store.save(self.cfg)
        self.worker.update_config(self.cfg)
        self.apply_language()

    def append_log(self, msg: str):
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_box.appendPlainText(f"[{ts}] {msg}")

    def _on_model_ready(self):
        self.model_loaded = True
        self.toggle_btn.setEnabled(True)
        self._refresh_status_pill()
        if self.cfg.mode == "cultivation" and not self.cfg.region:
            self.append_log(self._t("log_need_region_hint"))

    def _on_pin_toggled(self, checked: bool):
        self.cfg.always_on_top = checked
        self.store.save(self.cfg)
        self.setWindowFlag(Qt.WindowStaysOnTopHint, checked)
        WindowHelper.apply_dark_titlebar(self.winId())
        self.show()

    def _on_settings_changed(self):
        self.cfg.action_key = self.action_key_cb.currentText()
        self.cfg.click_interval = round(self.click_spin.value(), 2)
        self.cfg.post_k_delay = round(self.post_k_spin.value(), 2)
        self.cfg.key_hold_ms = int(self.hold_spin.value())
        self.cfg.skill_key = self.skill_key_cb.currentText()
        self.cfg.skill_interval = round(self.skill_delay_spin.value(), 2)
        self.cfg.hotkey_toggle = self.hk_toggle_cb.currentText()
        self.cfg.hotkey_region = self.hk_region_cb.currentText()
        self.cfg.hotkey_quit = self.hk_quit_cb.currentText()
        self.skill_key_stat_lbl.setText(self.cfg.skill_key)
        self.skill_delay_stat_lbl.setText(f"{self.cfg.skill_interval:.2f} s")
        self.store.save(self.cfg)
        self.worker.update_config(self.cfg)
        self._refresh_button_labels()

    def _on_progress(self, cur: int, mx: int):
        self._has_progress = True
        pct = min(100, int(cur * 100 / mx)) if mx > 0 else 0
        self.progress_bar.setValue(pct)
        self.progress_bar.setFormat(f"{cur:,} / {mx:,}  ({pct}%)")

    def _on_stats(self, ok: int, fail: int):
        self.success_lbl.setText(str(ok))
        self.fail_lbl.setText(str(fail))

    def _on_casts(self, count: int):
        self.casts_lbl.setText(str(count))

    def _on_test_read(self, val):
        if val:
            self._on_progress(val[0], val[1])
            self.append_log(self._t("log_test_ok", cur=val[0], mx=val[1]))
        else:
            self.append_log(self._t("log_test_fail"))

    def _on_win_hovered(self, title: str):
        self.pick_win_btn.setText(self._t("btn_pick_dragging"))
        if title:
            short = (title[:24] + "…") if len(title) > 25 else title
            self.target_lbl.setText(short)
            self.target_lbl.setStyleSheet("color: #4ade80; font-weight: 600;")

    def _on_win_picked(self, hwnd: int, title: str):
        self.target_hwnd = hwnd
        self.target_title = title
        if self.cfg.region:
            self.cfg.win_region = WindowHelper.to_window_region(hwnd, self.cfg.region)
            self.store.save(self.cfg)
            self.worker.update_config(self.cfg)
        self.worker.set_target_hwnd(hwnd)
        self._refresh_target_ui()
        self.append_log(self._t("log_bg_bound", title=title))
        if self.model_loaded and self.cfg.mode == "cultivation" and self.cfg.region:
            self.worker.request_test_read(self.cfg.region)

    def unbind_target(self):
        self.target_hwnd = None
        self.target_title = ""
        self.worker.set_target_hwnd(None)
        self._refresh_target_ui()
        self.append_log(self._t("log_bg_unbound"))

    def _on_target_lost(self):
        self.target_hwnd = None
        self.target_title = ""
        self._refresh_target_ui()
        self._refresh_status_pill()
        self._refresh_button_labels()

    def toggle_running(self):
        if not self.model_loaded:
            return
        if self.cfg.mode == "cultivation" and not self.cfg.region:
            self.append_log(self._t("log_need_region"))
            self.start_region_select()
            return
        new_state = not self.worker.is_running()
        self.worker.set_running(new_state)
        self._refresh_status_pill()
        self._refresh_button_labels()
        self.append_log(self._t("log_started" if new_state else "log_paused"))

    def start_region_select(self):
        if self.overlay is not None:
            return
        if self.worker.is_running():
            self.toggle_running()
        self.hide()
        self.keys.pressed(0x1B)  # clear stale ESC state before polling
        self.overlay = RegionOverlay(self._t("overlay_hint"))
        self.overlay.region_selected.connect(self._on_region_selected)
        self.overlay.canceled.connect(self._on_region_canceled)
        self.overlay.show()
        self.overlay.raise_()
        self.overlay.activateWindow()
        self.overlay.setFocus()

    def _on_region_selected(self, region: dict):
        self.overlay = None
        self.cfg.region = region
        self.cfg.win_region = WindowHelper.to_window_region(self.target_hwnd, region) if self.target_hwnd else None
        self.store.save(self.cfg)
        self.worker.update_config(self.cfg)
        self.region_lbl.setText(self._region_text())
        self.append_log(self._t("log_region_saved", **region))
        self.show()
        if self.model_loaded:
            self.worker.request_test_read(region)

    def _on_region_canceled(self):
        self.overlay = None
        self.show()

    def _poll_hotkeys(self):
        if self.overlay is not None:
            # Global ESC check works even if the game held keyboard focus when overlay opened
            if self.keys.pressed(0x1B):
                self.overlay.cancel()
            return
        if self.keys.pressed(HOTKEY_MAP[self.cfg.hotkey_quit]):
            self.close()
            return
        if self.keys.pressed(HOTKEY_MAP[self.cfg.hotkey_region]):
            if self.cfg.mode == "cultivation":
                self.start_region_select()
            return
        if self.keys.pressed(HOTKEY_MAP[self.cfg.hotkey_toggle]):
            self.toggle_running()

    def reset_settings(self):
        if self.worker.is_running():
            self.toggle_running()
        keep_lang = self.cfg.lang
        self.store.clear_dir()
        self.target_hwnd = None
        self.target_title = ""
        self.worker.set_target_hwnd(None)
        self.worker.reset_sessions()
        self.cfg = AppConfig(lang=keep_lang)
        self.worker.update_config(self.cfg)

        widgets = (
            self.action_key_cb, self.skill_key_cb, self.hk_toggle_cb, self.hk_region_cb,
            self.hk_quit_cb, self.click_spin, self.post_k_spin, self.hold_spin,
            self.skill_delay_spin, self.top_cb,
        )
        for w in widgets:
            w.blockSignals(True)
        self.action_key_cb.setCurrentText(self.cfg.action_key)
        self.click_spin.setValue(self.cfg.click_interval)
        self.post_k_spin.setValue(self.cfg.post_k_delay)
        self.hold_spin.setValue(self.cfg.key_hold_ms)
        self.skill_key_cb.setCurrentText(self.cfg.skill_key)
        self.skill_delay_spin.setValue(self.cfg.skill_interval)
        self.hk_toggle_cb.setCurrentText(self.cfg.hotkey_toggle)
        self.hk_region_cb.setCurrentText(self.cfg.hotkey_region)
        self.hk_quit_cb.setCurrentText(self.cfg.hotkey_quit)
        self.top_cb.setChecked(False)
        for w in widgets:
            w.blockSignals(False)

        self.success_lbl.setText("0")
        self.fail_lbl.setText("0")
        self.casts_lbl.setText("0")
        self.skill_key_stat_lbl.setText(self.cfg.skill_key)
        self.skill_delay_stat_lbl.setText(f"{self.cfg.skill_interval:.2f} s")
        self._has_progress = False
        self.progress_bar.setValue(0)
        self._apply_mode_ui()
        self.apply_language()
        self.append_log(self._t("log_reset"))

    def delete_app_and_config(self):
        if self.worker.is_running():
            self.toggle_running()
        is_exe = getattr(sys, "frozen", False)
        body = self._t("del_body_exe" if is_exe else "del_body_dev")
        ans = QMessageBox.question(
            self, self._t("del_title"), body,
            QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel,
        )
        if ans != QMessageBox.Yes:
            return
        self.store.clear_dir()
        if is_exe:
            ConfigStore.schedule_self_delete(sys.executable)
        self.close()

    def check_updates_manual(self):
        if self._update_checker.isRunning():
            return
        self.check_upd_btn.setEnabled(False)
        self.check_upd_btn.setText(self._t("btn_checking_update"))
        checker = UpdateCheckWorker(GITHUB_REPO, APP_VERSION)
        checker.update_available.connect(self._on_manual_update_found)
        checker.up_to_date.connect(self._on_manual_up_to_date)
        checker.check_failed.connect(self._on_manual_check_failed)
        self._update_checker = checker
        checker.start()

    def _restore_check_btn(self):
        self.check_upd_btn.setEnabled(True)
        self.check_upd_btn.setText(self._t("btn_check_update"))

    def _on_manual_update_found(self, release: ReleaseInfo):
        self._restore_check_btn()
        self._on_update_available(release)

    def _on_manual_up_to_date(self):
        self._restore_check_btn()
        QMessageBox.information(
            self,
            self._t("upd_up_to_date_title"),
            self._t("upd_up_to_date_body", cur=APP_VERSION),
        )

    def _on_manual_check_failed(self, err: str):
        self._restore_check_btn()
        QMessageBox.warning(
            self,
            self._t("upd_failed_title"),
            self._t("upd_check_failed_body", err=err),
        )

    def _on_update_available(self, release: ReleaseInfo):
        self.append_log(self._t("log_upd_found", tag=release.tag, cur=APP_VERSION))
        box = QMessageBox(self)
        box.setWindowTitle(self._t("upd_title", tag=release.tag))
        box.setText(self._t("upd_body", tag=release.tag, cur=APP_VERSION))
        box.setIcon(QMessageBox.Information)

        can_self_update = getattr(sys, "frozen", False) and bool(release.asset_url)
        btn_now = box.addButton(self._t("upd_btn_now"), QMessageBox.AcceptRole) if can_self_update else None
        btn_web = box.addButton(self._t("upd_btn_web"), QMessageBox.ActionRole)
        box.addButton(self._t("upd_btn_later"), QMessageBox.RejectRole)
        box.exec()

        clicked = box.clickedButton()
        if btn_now is not None and clicked == btn_now:
            self._start_update_download(release)
        elif clicked == btn_web:
            webbrowser.open(release.html_url)

    def _start_update_download(self, release: ReleaseInfo):
        if self.worker.is_running():
            self.toggle_running()
        dest_path = f"{sys.executable}.new"
        self.append_log(self._t("log_upd_downloading", tag=release.tag))

        dlg = QProgressDialog(self._t("upd_downloading", tag=release.tag), self._t("upd_cancel"), 0, 100, self)
        dlg.setWindowTitle(self._t("upd_title", tag=release.tag))
        dlg.setWindowModality(Qt.WindowModal)
        dlg.setMinimumDuration(0)
        dlg.setValue(0)
        self._dl_dialog = dlg

        dl = UpdateDownloadWorker(release, dest_path)
        dl.progress.connect(lambda done, total: self._on_update_progress(release.tag, done, total))
        dl.finished_path.connect(self._on_update_downloaded)
        dl.failed.connect(lambda err: self._on_update_failed(release, err))
        dlg.canceled.connect(dl.cancel)
        self._dl_worker = dl
        dl.start()

    def _on_update_progress(self, tag: str, done: int, total: int):
        if self._dl_dialog is None:
            return
        if total > 0:
            self._dl_dialog.setValue(min(100, int(done * 100 / total)))
            self._dl_dialog.setLabelText(
                self._t("upd_progress", tag=tag, done=done / 1048576, total=total / 1048576)
            )

    def _on_update_downloaded(self, new_path: str):
        if self._dl_dialog is not None:
            self._dl_dialog.close()
            self._dl_dialog = None
        self.append_log(self._t("log_upd_applying"))
        schedule_exe_replace(new_path, sys.executable, relaunch=True)
        self.close()

    def _on_update_failed(self, release: ReleaseInfo, err: str):
        if self._dl_dialog is not None:
            self._dl_dialog.close()
            self._dl_dialog = None
        ans = QMessageBox.warning(
            self,
            self._t("upd_failed_title"),
            self._t("upd_failed_body", err=err),
            QMessageBox.Yes | QMessageBox.Cancel,
            QMessageBox.Yes,
        )
        if ans == QMessageBox.Yes:
            webbrowser.open(release.html_url)

    def closeEvent(self, event):
        self.hk_timer.stop()
        if self._dl_worker is not None and self._dl_worker.isRunning():
            self._dl_worker.cancel()
            self._dl_worker.wait(1000)
        if self._update_checker.isRunning():
            self._update_checker.wait(500)
        self.worker.stop()
        self.worker.wait(1500)
        event.accept()


def run_app():
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w")

    WindowHelper.set_app_user_model_id("CultivationAuto.App")
    app = QApplication(sys.argv)
    if os.path.exists(ICON_FILE):
        app.setWindowIcon(QIcon(ICON_FILE))
    app.setStyle("Fusion")
    app.setStyleSheet(STYLESHEET)

    win = MainWindow(ConfigStore())
    win.show()
    sys.exit(app.exec())
