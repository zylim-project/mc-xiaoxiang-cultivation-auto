from datetime import datetime
import os
import sys
from typing import Dict
import webbrowser

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel,
    QMainWindow, QMessageBox, QPlainTextEdit, QProgressBar, QProgressDialog,
    QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from app.config import (
    ACTION_KEY_MAP, CHANGELOG_FILE, HOTKEY_MAP, ICON_FILE, AppConfig, ConfigStore, SkillTaskConfig,
)
from app.i18n import t
from app.ui.theme import STYLESHEET
from app.ui.widgets import (
    ChangelogDialog, RegionOverlay, SkillBlockCard, UpdateDialog, WindowPickerButton,
)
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
        self._skill_cards: Dict[str, SkillBlockCard] = {}

        self.setWindowTitle(t("window_title"))
        self.setMinimumWidth(476)
        self.resize(492, 720)
        WindowHelper.apply_dark_titlebar(self.winId())

        root = QWidget(objectName="root")
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        layout.addLayout(self._build_header())
        layout.addWidget(self._build_control_card())
        layout.addWidget(self._build_blocks_area(), 2)
        layout.addWidget(self._build_log_card(), 1)
        layout.addLayout(self._build_footer())

        self._rebuild_skill_cards()
        self._connect_controls()
        self._apply_cultivation_visibility()
        self._refresh_target_ui()
        self._refresh_status_pill()
        self._refresh_button_labels()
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
        title_box.addWidget(QLabel(t("title"), objectName="title"))
        title_box.addWidget(QLabel(t("subtitle"), objectName="subtitle"))
        hdr.addLayout(title_box)
        hdr.addStretch()

        self.top_cb = QCheckBox(t("pin"))
        self.top_cb.setChecked(self.cfg.always_on_top)
        self.top_cb.toggled.connect(self._on_pin_toggled)
        hdr.addWidget(self.top_cb)

        self.status_pill = QLabel(objectName="pill")
        hdr.addWidget(self.status_pill)
        return hdr

    def _build_control_card(self):
        card = QFrame(objectName="card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 12, 14, 12)
        cl.setSpacing(10)

        self.toggle_btn = QPushButton(objectName="primary")
        self.toggle_btn.setEnabled(False)
        self.toggle_btn.clicked.connect(self.toggle_running)
        cl.addWidget(self.toggle_btn)

        bg_row = QHBoxLayout()
        bg_row.setSpacing(8)
        self.pick_win_btn = WindowPickerButton()
        self.pick_win_btn.window_hovered.connect(self._on_win_hovered)
        self.pick_win_btn.window_picked.connect(self._on_win_picked)
        self.pick_win_btn.pick_canceled.connect(self._refresh_target_ui)
        self.target_lbl = QLabel(objectName="muted")
        self.target_lbl.setMinimumWidth(120)
        self.unbind_btn = QPushButton("×", objectName="clearTarget")
        self.unbind_btn.setToolTip(t("tip_unbind"))
        self.unbind_btn.setVisible(False)
        self.unbind_btn.clicked.connect(self.unbind_target)
        bg_row.addWidget(self.pick_win_btn)
        bg_row.addWidget(self.target_lbl, 1)
        bg_row.addWidget(self.unbind_btn)
        cl.addLayout(bg_row)

        hk_row = QHBoxLayout()
        hk_row.setSpacing(8)
        _, self.hk_toggle_cb = self._hotkey_picker(hk_row, t("hk_toggle"), self.cfg.hotkey_toggle)
        self.hk_region_widget, self.hk_region_cb = self._hotkey_picker(hk_row, t("hk_region"), self.cfg.hotkey_region)
        _, self.hk_quit_cb = self._hotkey_picker(hk_row, t("hk_quit"), self.cfg.hotkey_quit)
        cl.addLayout(hk_row)
        return card

    def _build_blocks_area(self):
        scroll = QScrollArea(objectName="blocksScroll")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        container = QWidget(objectName="blocksContainer")
        vbox = QVBoxLayout(container)
        vbox.setContentsMargins(0, 0, 2, 0)
        vbox.setSpacing(10)

        vbox.addWidget(self._build_cultivation_block_card())
        vbox.addWidget(self._build_skills_block_card())
        vbox.addStretch()

        scroll.setWidget(container)
        return scroll

    def _build_cultivation_block_card(self):
        card = QFrame(objectName="card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 12, 14, 12)
        cl.setSpacing(10)

        hdr = QHBoxLayout()
        self.cult_enable_cb = QCheckBox(t("block_cultivation"), objectName="blockToggle")
        self.cult_enable_cb.setChecked(self.cfg.cultivation_enabled)
        self.region_btn = QPushButton()
        self.region_btn.clicked.connect(self.start_region_select)
        hdr.addWidget(self.cult_enable_cb)
        hdr.addStretch()
        hdr.addWidget(self.region_btn)
        cl.addLayout(hdr)

        self.cult_body = QWidget()
        body = QVBoxLayout(self.cult_body)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(10)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat(t("waiting_bar"))
        body.addWidget(self.progress_bar)

        stats_row = QHBoxLayout()
        self.success_lbl = self._stat_pair(stats_row, t("stat_success"), "0", "#4ade80")
        self.fail_lbl = self._stat_pair(stats_row, t("stat_fail"), "0", "#f87171")
        self.region_lbl = self._stat_pair(stats_row, t("stat_region"), self._region_text(), "#e8ecf4")
        body.addLayout(stats_row)

        opts_row = QHBoxLayout()
        opts_row.setSpacing(12)
        opts_row.addWidget(QLabel(t("lbl_action_key"), objectName="muted"))
        self.action_key_cb = self._combo(ACTION_KEY_MAP, self.cfg.action_key)
        self.action_key_cb.setMinimumWidth(84)
        opts_row.addWidget(self.action_key_cb)
        opts_row.addStretch()
        self.fast_eat_cb = QCheckBox(t("chk_fast_eat"))
        self.fast_eat_cb.setChecked(self.cfg.fast_eat)
        opts_row.addWidget(self.fast_eat_cb)
        body.addLayout(opts_row)

        cl.addWidget(self.cult_body)
        return card

    def _build_skills_block_card(self):
        card = QFrame(objectName="card")
        sl = QVBoxLayout(card)
        sl.setContentsMargins(14, 12, 14, 12)
        sl.setSpacing(8)

        hdr = QHBoxLayout()
        hdr.addWidget(QLabel(t("section_skills"), objectName="section"))
        hdr.addStretch()
        add_btn = QPushButton(t("btn_add_skill"), objectName="addBtn")
        add_btn.clicked.connect(self.add_skill_block)
        hdr.addWidget(add_btn)
        sl.addLayout(hdr)

        self.skills_empty_lbl = QLabel(t("skill_empty"), objectName="muted")
        self.skills_empty_lbl.setWordWrap(True)
        sl.addWidget(self.skills_empty_lbl)

        self.skills_list_layout = QVBoxLayout()
        self.skills_list_layout.setSpacing(6)
        sl.addLayout(self.skills_list_layout)
        return card

    def _build_log_card(self):
        card = QFrame(objectName="card")
        ll = QVBoxLayout(card)
        ll.setContentsMargins(14, 10, 14, 12)
        ll.setSpacing(6)
        log_hdr = QHBoxLayout()
        log_hdr.addWidget(QLabel(t("section_log"), objectName="section"))
        log_hdr.addStretch()
        clear_btn = QPushButton(t("btn_clear"), objectName="ghost")
        clear_btn.clicked.connect(lambda: self.log_box.clear())
        log_hdr.addWidget(clear_btn)
        ll.addLayout(log_hdr)

        self.log_box = QPlainTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setMaximumBlockCount(200)
        self.log_box.setMinimumHeight(96)
        ll.addWidget(self.log_box)
        return card

    def _build_footer(self):
        footer = QHBoxLayout()
        footer.setSpacing(8)
        reset_btn = QPushButton(t("btn_reset"), objectName="ghost")
        reset_btn.clicked.connect(self.reset_settings)
        self.check_upd_btn = QPushButton(t("btn_check_update"), objectName="ghost")
        self.check_upd_btn.clicked.connect(self.check_updates_manual)
        self.ver_btn = QPushButton(f"v{APP_VERSION}", objectName="ghost")
        self.ver_btn.setCursor(Qt.PointingHandCursor)
        self.ver_btn.setToolTip(t("tip_changelog"))
        self.ver_btn.clicked.connect(self.show_changelog)
        delete_btn = QPushButton(t("btn_delete"), objectName="ghostDanger")
        delete_btn.clicked.connect(self.delete_app_and_config)
        footer.addWidget(reset_btn)
        footer.addWidget(self.check_upd_btn)
        footer.addWidget(self.ver_btn)
        footer.addStretch()
        footer.addWidget(delete_btn)
        return footer

    def _connect_controls(self):
        self.cult_enable_cb.toggled.connect(self._on_cult_toggled)
        self.fast_eat_cb.toggled.connect(self._on_settings_changed)
        for w in (self.action_key_cb, self.hk_toggle_cb, self.hk_region_cb, self.hk_quit_cb):
            w.currentTextChanged.connect(self._on_settings_changed)

    # --- Widget Helpers ---
    @staticmethod
    def _combo(key_map, current):
        cb = QComboBox()
        cb.addItems(list(key_map.keys()))
        cb.setCurrentText(current)
        return cb

    @staticmethod
    def _stat_pair(parent_layout, title, value, color):
        box = QVBoxLayout()
        box.setSpacing(1)
        val_lbl = QLabel(value, objectName="statValue")
        val_lbl.setStyleSheet(f"color: {color};")
        box.addWidget(QLabel(title, objectName="muted"))
        box.addWidget(val_lbl)
        parent_layout.addLayout(box)
        return val_lbl

    def _hotkey_picker(self, parent_layout, title, current):
        container = QWidget()
        box = QVBoxLayout(container)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(3)
        cb = self._combo(HOTKEY_MAP, current)
        box.addWidget(QLabel(title, objectName="muted"))
        box.addWidget(cb)
        parent_layout.addWidget(container, 1)
        return container, cb

    def _confirm_dialog(self, title: str, body: str, icon=QMessageBox.Question) -> bool:
        box = QMessageBox(self)
        box.setIcon(icon)
        box.setWindowTitle(title)
        box.setText(body)
        btn_ok = box.addButton(t("btn_confirm"), QMessageBox.AcceptRole)
        btn_cancel = box.addButton(t("btn_cancel"), QMessageBox.RejectRole)
        box.setDefaultButton(btn_cancel)
        box.exec()
        return box.clickedButton() == btn_ok

    def _info_dialog(self, title: str, body: str, icon=QMessageBox.Information) -> None:
        box = QMessageBox(self)
        box.setIcon(icon)
        box.setWindowTitle(title)
        box.setText(body)
        box.addButton(t("btn_confirm"), QMessageBox.AcceptRole)
        box.exec()

    # --- Skill Block Management ---
    def _rebuild_skill_cards(self):
        while self.skills_list_layout.count():
            item = self.skills_list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._skill_cards.clear()
        for idx, task in enumerate(self.cfg.skills, start=1):
            self._append_skill_card(task, idx)
        self.skills_empty_lbl.setVisible(not self.cfg.skills)

    def _append_skill_card(self, task: SkillTaskConfig, idx: int):
        card = SkillBlockCard(task, idx)
        card.changed.connect(self._on_settings_changed)
        card.removed.connect(self.remove_skill_block)
        self._skill_cards[task.id] = card
        self.skills_list_layout.addWidget(card)

    def _renumber_skill_cards(self):
        for idx, task in enumerate(self.cfg.skills, start=1):
            card = self._skill_cards.get(task.id)
            if card is not None:
                card.set_index(idx)
        self.skills_empty_lbl.setVisible(not self.cfg.skills)

    def add_skill_block(self):
        task = SkillTaskConfig()
        self.cfg.skills.append(task)
        self._append_skill_card(task, len(self.cfg.skills))
        self.skills_empty_lbl.setVisible(False)
        self._save_and_sync()

    def remove_skill_block(self, block_id: str):
        card = self._skill_cards.pop(block_id, None)
        if card is not None:
            self.skills_list_layout.removeWidget(card)
            card.deleteLater()
        self.cfg.skills = [s for s in self.cfg.skills if s.id != block_id]
        self._renumber_skill_cards()
        if not self.cfg.has_enabled_task() and hasattr(self, "worker") and self.worker.is_running():
            self.toggle_running()
        self._save_and_sync()

    # --- State & Presentation ---
    def _region_text(self):
        r = self.cfg.region
        return f"{r['width']}×{r['height']}" if r else t("not_set")

    def _set_pill(self, text, bg, fg):
        self.status_pill.setText(text)
        self.status_pill.setStyleSheet(f"background-color: {bg}; color: {fg};")

    def _refresh_status_pill(self):
        if not self.model_loaded:
            self._set_pill(t("status_loading"), "#334155", "#cbd5e1")
        elif hasattr(self, "worker") and self.worker.is_running():
            self._set_pill(t("status_running"), "#133522", "#4ade80")
        else:
            self._set_pill(t("status_paused"), "#3b2f13", "#f5c542")

    def _refresh_button_labels(self):
        running = self.worker.is_running() if hasattr(self, "worker") else False
        self.region_btn.setText(t("btn_region", hk=self.cfg.hotkey_region))
        if running:
            self.toggle_btn.setText(t("btn_pause", hk=self.cfg.hotkey_toggle))
            self.toggle_btn.setObjectName("danger")
        else:
            self.toggle_btn.setText(t("btn_start", hk=self.cfg.hotkey_toggle))
            self.toggle_btn.setObjectName("primary")
        self.toggle_btn.style().unpolish(self.toggle_btn)
        self.toggle_btn.style().polish(self.toggle_btn)

    def _refresh_target_ui(self):
        self.pick_win_btn.setText(t("btn_pick_win"))
        if self.target_hwnd:
            short = (self.target_title[:24] + "…") if len(self.target_title) > 25 else self.target_title
            self.target_lbl.setText(t("mode_bg", title=short))
            self.target_lbl.setStyleSheet("color: #f5d87d; font-weight: 600;")
            self.unbind_btn.setVisible(True)
        else:
            self.target_lbl.setText(t("mode_fg"))
            self.target_lbl.setStyleSheet("color: #8b95a9;")
            self.unbind_btn.setVisible(False)

    def _apply_cultivation_visibility(self):
        enabled = self.cfg.cultivation_enabled
        self.cult_body.setVisible(enabled)
        self.region_btn.setVisible(enabled)
        self.hk_region_widget.setVisible(enabled)

    def _save_and_sync(self):
        self.store.save(self.cfg)
        if hasattr(self, "worker"):
            self.worker.update_config(self.cfg)

    # --- Actions & Slots ---
    def _on_cult_toggled(self, checked: bool):
        self.cfg.cultivation_enabled = checked
        self._apply_cultivation_visibility()
        if not self.cfg.has_enabled_task() and hasattr(self, "worker") and self.worker.is_running():
            self.toggle_running()
        self._save_and_sync()

    def append_log(self, msg: str):
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_box.appendPlainText(f"[{ts}] {msg}")

    def _on_model_ready(self):
        self.model_loaded = True
        self.toggle_btn.setEnabled(True)
        self._refresh_status_pill()
        if self.cfg.cultivation_enabled and not self.cfg.region:
            self.append_log(t("log_need_region_hint"))

    def _on_pin_toggled(self, checked: bool):
        self.cfg.always_on_top = checked
        self.store.save(self.cfg)
        self.setWindowFlag(Qt.WindowStaysOnTopHint, checked)
        WindowHelper.apply_dark_titlebar(self.winId())
        self.show()

    def _on_settings_changed(self):
        self.cfg.action_key = self.action_key_cb.currentText()
        self.cfg.fast_eat = self.fast_eat_cb.isChecked()
        self.cfg.hotkey_toggle = self.hk_toggle_cb.currentText()
        self.cfg.hotkey_region = self.hk_region_cb.currentText()
        self.cfg.hotkey_quit = self.hk_quit_cb.currentText()
        self.cfg.skills = [
            self._skill_cards[s.id].to_config()
            for s in self.cfg.skills
            if s.id in self._skill_cards
        ]
        if not self.cfg.has_enabled_task() and hasattr(self, "worker") and self.worker.is_running():
            self.toggle_running()
        self._save_and_sync()
        self._refresh_button_labels()

    def _on_progress(self, cur: int, mx: int):
        pct = min(100, int(cur * 100 / mx)) if mx > 0 else 0
        self.progress_bar.setValue(pct)
        self.progress_bar.setFormat(f"{cur:,} / {mx:,}  ({pct}%)")

    def _on_stats(self, ok: int, fail: int):
        self.success_lbl.setText(str(ok))
        self.fail_lbl.setText(str(fail))

    def _on_casts(self, block_id: str, count: int):
        card = self._skill_cards.get(block_id)
        if card is not None:
            card.set_casts(count)

    def _on_test_read(self, val):
        if val:
            self._on_progress(val[0], val[1])
            self.append_log(t("log_test_ok", cur=val[0], mx=val[1]))
        else:
            self.append_log(t("log_test_fail"))

    def _on_win_hovered(self, title: str):
        self.pick_win_btn.setText(t("btn_pick_dragging"))
        if title:
            short = (title[:24] + "…") if len(title) > 25 else title
            self.target_lbl.setText(short)
            self.target_lbl.setStyleSheet("color: #4ade80; font-weight: 600;")

    def _on_win_picked(self, hwnd: int, title: str):
        self.target_hwnd = hwnd
        self.target_title = title
        if self.cfg.region:
            self.cfg.win_region = WindowHelper.to_window_region(hwnd, self.cfg.region)
            self._save_and_sync()
        self.worker.set_target_hwnd(hwnd)
        self._refresh_target_ui()
        self.append_log(t("log_bg_bound", title=title))
        if self.model_loaded and self.cfg.cultivation_enabled and self.cfg.region:
            self.worker.request_test_read(self.cfg.region)

    def unbind_target(self):
        self.target_hwnd = None
        self.target_title = ""
        self.worker.set_target_hwnd(None)
        self._refresh_target_ui()
        self.append_log(t("log_bg_unbound"))

    def _on_target_lost(self):
        self.target_hwnd = None
        self.target_title = ""
        self._refresh_target_ui()
        self._refresh_status_pill()
        self._refresh_button_labels()

    def toggle_running(self):
        if not self.model_loaded:
            return
        new_state = not self.worker.is_running()
        if new_state:
            if not self.cfg.has_enabled_task():
                self.append_log(t("log_need_task"))
                return
            if self.cfg.cultivation_enabled and not self.cfg.region:
                self.append_log(t("log_need_region"))
                self.start_region_select()
                return
        self.worker.set_running(new_state)
        self._refresh_status_pill()
        self._refresh_button_labels()
        self.append_log(t("log_started" if new_state else "log_paused"))

    def start_region_select(self):
        if self.overlay is not None:
            return
        if self.worker.is_running():
            self.toggle_running()
        self.hide()
        self.keys.pressed(0x1B)  # clear stale ESC state before polling
        self.overlay = RegionOverlay(t("overlay_hint"))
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
        self._save_and_sync()
        self.region_lbl.setText(self._region_text())
        self.append_log(t("log_region_saved", **region))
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
            if self.cfg.cultivation_enabled:
                self.start_region_select()
            return
        if self.keys.pressed(HOTKEY_MAP[self.cfg.hotkey_toggle]):
            self.toggle_running()

    def reset_settings(self):
        if self.worker.is_running():
            self.toggle_running()
        self.store.clear_dir()
        self.target_hwnd = None
        self.target_title = ""
        self.worker.set_target_hwnd(None)
        self.worker.reset_sessions()
        self.cfg = AppConfig()
        self.worker.update_config(self.cfg)

        widgets = (
            self.cult_enable_cb, self.action_key_cb, self.hk_toggle_cb,
            self.hk_region_cb, self.hk_quit_cb, self.fast_eat_cb, self.top_cb,
        )
        for w in widgets:
            w.blockSignals(True)
        self.cult_enable_cb.setChecked(self.cfg.cultivation_enabled)
        self.action_key_cb.setCurrentText(self.cfg.action_key)
        self.fast_eat_cb.setChecked(self.cfg.fast_eat)
        self.hk_toggle_cb.setCurrentText(self.cfg.hotkey_toggle)
        self.hk_region_cb.setCurrentText(self.cfg.hotkey_region)
        self.hk_quit_cb.setCurrentText(self.cfg.hotkey_quit)
        self.top_cb.setChecked(False)
        for w in widgets:
            w.blockSignals(False)

        self._rebuild_skill_cards()
        self.success_lbl.setText("0")
        self.fail_lbl.setText("0")
        self.region_lbl.setText(self._region_text())
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat(t("waiting_bar"))
        self._apply_cultivation_visibility()
        self._refresh_target_ui()
        self._refresh_status_pill()
        self._refresh_button_labels()
        self.append_log(t("log_reset"))

    def delete_app_and_config(self):
        if self.worker.is_running():
            self.toggle_running()
        is_exe = getattr(sys, "frozen", False)
        body = t("del_body_exe" if is_exe else "del_body_dev")
        if not self._confirm_dialog(t("del_title"), body):
            return
        self.store.clear_dir()
        if is_exe:
            ConfigStore.schedule_self_delete(sys.executable)
        self.close()

    def show_changelog(self):
        text = ""
        if os.path.exists(CHANGELOG_FILE):
            try:
                with open(CHANGELOG_FILE, encoding="utf-8") as f:
                    text = f.read()
            except OSError:
                text = ""
        ChangelogDialog(text, APP_VERSION, parent=self).exec()

    def check_updates_manual(self):
        if self._update_checker.isRunning():
            return
        self.check_upd_btn.setEnabled(False)
        self.check_upd_btn.setText(t("btn_checking_update"))
        checker = UpdateCheckWorker(GITHUB_REPO, APP_VERSION)
        checker.update_available.connect(self._on_manual_update_found)
        checker.up_to_date.connect(self._on_manual_up_to_date)
        checker.check_failed.connect(self._on_manual_check_failed)
        self._update_checker = checker
        checker.start()

    def _restore_check_btn(self):
        self.check_upd_btn.setEnabled(True)
        self.check_upd_btn.setText(t("btn_check_update"))

    def _on_manual_update_found(self, release: ReleaseInfo):
        self._restore_check_btn()
        self._on_update_available(release)

    def _on_manual_up_to_date(self):
        self._restore_check_btn()
        self._info_dialog(t("upd_up_to_date_title"), t("upd_up_to_date_body", cur=APP_VERSION))

    def _on_manual_check_failed(self, err: str):
        self._restore_check_btn()
        self._info_dialog(t("upd_failed_title"), t("upd_check_failed_body", err=err), QMessageBox.Warning)

    def _on_update_available(self, release: ReleaseInfo):
        self.append_log(t("log_upd_found", tag=release.tag, cur=APP_VERSION))
        can_self_update = getattr(sys, "frozen", False) and bool(release.asset_url)
        dlg = UpdateDialog(release, APP_VERSION, can_self_update, parent=self)
        dlg.exec()
        if dlg.choice == "now":
            self._start_update_download(release)
        elif dlg.choice == "web":
            webbrowser.open(release.html_url)

    def _start_update_download(self, release: ReleaseInfo):
        if self.worker.is_running():
            self.toggle_running()
        dest_path = f"{sys.executable}.new"
        self.append_log(t("log_upd_downloading", tag=release.tag))

        dlg = QProgressDialog(t("upd_downloading", tag=release.tag), t("btn_cancel"), 0, 100, self)
        dlg.setWindowTitle(t("upd_title", tag=release.tag))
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
                t("upd_progress", tag=tag, done=done / 1048576, total=total / 1048576)
            )

    def _on_update_downloaded(self, new_path: str):
        if self._dl_dialog is not None:
            self._dl_dialog.close()
            self._dl_dialog = None
        self.append_log(t("log_upd_applying"))
        schedule_exe_replace(new_path, sys.executable, relaunch=True)
        self.close()

    def _on_update_failed(self, release: ReleaseInfo, err: str):
        if self._dl_dialog is not None:
            self._dl_dialog.close()
            self._dl_dialog = None
        if self._confirm_dialog(t("upd_failed_title"), t("upd_failed_body", err=err), QMessageBox.Warning):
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
