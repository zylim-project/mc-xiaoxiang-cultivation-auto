from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFrame, QHBoxLayout,
    QLabel, QPushButton, QTextBrowser, QVBoxLayout, QWidget,
)

from app.config import SKILL_KEY_MAP, SkillTaskConfig
from app.i18n import t
from app.updater import ReleaseInfo
from app.win32 import WindowHelper


class SkillBlockCard(QFrame):
    """Self-contained UI card representing one repeatable SkillBlock task."""

    changed = Signal()
    removed = Signal(str)

    def __init__(self, task: SkillTaskConfig, index: int):
        super().__init__(objectName="skillItem")
        self.block_id = task.id

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.enable_cb = QCheckBox(t("skill_title", idx=index))
        self.enable_cb.setChecked(task.enabled)
        self.enable_cb.toggled.connect(lambda _: self.changed.emit())
        top.addWidget(self.enable_cb)
        top.addStretch()

        self.casts_lbl = QLabel(t("skill_casts", count=0), objectName="castBadge")
        top.addWidget(self.casts_lbl)

        del_btn = QPushButton("×", objectName="clearTarget")
        del_btn.setToolTip(t("tip_remove_skill"))
        del_btn.clicked.connect(lambda: self.removed.emit(self.block_id))
        top.addWidget(del_btn)
        root.addLayout(top)

        fields = QHBoxLayout()
        fields.setSpacing(8)
        fields.addWidget(QLabel(t("lbl_skill_key"), objectName="muted"))
        self.key_cb = QComboBox()
        self.key_cb.addItems(list(SKILL_KEY_MAP.keys()))
        self.key_cb.setCurrentText(task.key)
        self.key_cb.setMinimumWidth(96)
        self.key_cb.currentTextChanged.connect(lambda _: self.changed.emit())
        fields.addWidget(self.key_cb)

        fields.addSpacing(6)
        fields.addWidget(QLabel(t("lbl_skill_delay"), objectName="muted"))
        self.delay_spin = QDoubleSpinBox()
        self.delay_spin.setButtonSymbols(QDoubleSpinBox.NoButtons)
        self.delay_spin.setRange(0.05, 60.0)
        self.delay_spin.setSingleStep(0.1)
        self.delay_spin.setDecimals(2)
        self.delay_spin.setSuffix(" 秒")
        self.delay_spin.setValue(float(task.interval))
        self.delay_spin.setMinimumWidth(92)
        self.delay_spin.valueChanged.connect(lambda _: self.changed.emit())
        fields.addWidget(self.delay_spin)
        fields.addStretch()
        root.addLayout(fields)

    def set_index(self, index: int) -> None:
        self.enable_cb.setText(t("skill_title", idx=index))

    def set_casts(self, count: int) -> None:
        self.casts_lbl.setText(t("skill_casts", count=count))

    def to_config(self) -> SkillTaskConfig:
        return SkillTaskConfig(
            id=self.block_id,
            enabled=self.enable_cb.isChecked(),
            key=self.key_cb.currentText(),
            interval=round(self.delay_spin.value(), 2),
        )


class WindowPickerButton(QPushButton):
    """Drag-and-drop button that binds any top-level Win32 window under the cursor."""

    window_hovered = Signal(str)
    window_picked = Signal(int, str)
    pick_canceled = Signal()

    def __init__(self):
        super().__init__(objectName="pickBtn")
        self._dragging = False

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._dragging = True
            self.grabMouse(Qt.CrossCursor)
            self.window_hovered.emit("")
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging:
            _, title = WindowHelper.window_at_cursor(ignore_hwnd=int(self.window().winId()))
            self.window_hovered.emit(title)

    def mouseReleaseEvent(self, event):
        if self._dragging and event.button() == Qt.LeftButton:
            self._dragging = False
            self.releaseMouse()
            hwnd, title = WindowHelper.window_at_cursor(ignore_hwnd=int(self.window().winId()))
            if hwnd:
                self.window_picked.emit(hwnd, title)
            else:
                self.pick_canceled.emit()
        super().mouseReleaseEvent(event)


class RegionOverlay(QWidget):
    """Fullscreen translucent drag-to-select overlay returning physical screen coordinates."""

    region_selected = Signal(dict)
    canceled = Signal()

    def __init__(self, hint_text: str):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.CrossCursor)
        self.setGeometry(QGuiApplication.primaryScreen().virtualGeometry())
        self._hint_text = hint_text
        self._p1 = None
        self._p2 = None
        self._phys1 = None
        self._done = False

    def cancel(self):
        if not self._done:
            self._done = True
            self.close()
            self.canceled.emit()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.cancel()

    def mousePressEvent(self, event):
        if event.button() == Qt.RightButton:
            self.cancel()
        elif event.button() == Qt.LeftButton:
            self._p1 = event.position().toPoint()
            self._p2 = self._p1
            # Capture physical screen coordinates directly via Win32 so mss matches at any DPI
            self._phys1 = WindowHelper.cursor_pos()
            self.update()

    def mouseMoveEvent(self, event):
        if self._p1 is not None:
            self._p2 = event.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._phys1 is not None and not self._done:
            self._done = True
            x1, y1 = self._phys1
            x2, y2 = WindowHelper.cursor_pos()
            self.close()
            w, h = abs(x2 - x1), abs(y2 - y1)
            if w >= 10 and h >= 8:
                self.region_selected.emit({
                    "left": min(x1, x2), "top": min(y1, y2), "width": w, "height": h,
                })
            else:
                self.canceled.emit()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(10, 12, 18, 125))

        banner = QRect(0, 28, self.width(), 38)
        painter.setPen(QColor("#f8fafc"))
        painter.setFont(QFont("Microsoft YaHei UI", 13, QFont.Bold))
        painter.drawText(banner, Qt.AlignCenter, self._hint_text)

        if self._p1 and self._p2:
            rect = QRect(self._p1, self._p2).normalized()
            painter.setCompositionMode(QPainter.CompositionMode_Clear)
            painter.fillRect(rect, Qt.transparent)
            painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
            painter.setPen(QPen(QColor("#e5b94c"), 2, Qt.DashLine))
            painter.drawRect(rect)
            label = f"{rect.width()} × {rect.height()}"
            painter.setFont(QFont("Segoe UI", 10, QFont.Bold))
            painter.setPen(QColor("#f5d87d"))
            painter.drawText(QPoint(rect.left(), max(20, rect.top() - 8)), label)


class UpdateDialog(QDialog):
    """Dark-themed update prompt displaying Markdown release notes in Simplified Chinese."""

    def __init__(self, release: ReleaseInfo, current_version: str, can_self_update: bool, parent=None):
        super().__init__(parent)
        self.choice = "later"
        self.setWindowTitle(t("upd_title", tag=release.tag))
        self.setMinimumSize(420, 320)
        self.resize(450, 360)
        WindowHelper.apply_dark_titlebar(self.winId())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        layout.addWidget(QLabel(t("upd_title", tag=release.tag), objectName="title"))
        layout.addWidget(QLabel(t("upd_body", tag=release.tag, cur=current_version), objectName="muted"))
        layout.addWidget(QLabel(t("upd_notes_label"), objectName="section"))

        notes_view = QTextBrowser(objectName="releaseNotes")
        notes_view.setOpenExternalLinks(True)
        notes = (release.notes or "").strip().replace("**Full Changelog**:", "**完整变更记录**：")
        if notes:
            notes_view.setMarkdown(notes)
        else:
            notes_view.setPlainText(t("upd_notes_empty"))
        layout.addWidget(notes_view, 1)

        btns = QHBoxLayout()
        btns.setSpacing(8)
        btns.addStretch()

        btn_later = QPushButton(t("upd_btn_later"))
        btn_later.clicked.connect(self.reject)
        btns.addWidget(btn_later)

        btn_web = QPushButton(t("upd_btn_web"))
        btn_web.clicked.connect(lambda: self._choose("web"))
        btns.addWidget(btn_web)

        if can_self_update:
            btn_now = QPushButton(t("upd_btn_now"), objectName="primary")
            btn_now.setDefault(True)
            btn_now.clicked.connect(lambda: self._choose("now"))
            btns.addWidget(btn_now)

        layout.addLayout(btns)

    def _choose(self, action: str) -> None:
        self.choice = action
        self.accept()


class ChangelogDialog(QDialog):
    """Read-only dark dialog displaying bundled CHANGELOG.md at any time."""

    def __init__(self, markdown_text: str, current_version: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"{t('changelog_title')} · v{current_version}")
        self.setMinimumSize(440, 380)
        self.resize(470, 440)
        WindowHelper.apply_dark_titlebar(self.winId())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        view = QTextBrowser(objectName="releaseNotes")
        view.setOpenExternalLinks(True)
        text = (markdown_text or "").strip()
        if text:
            view.setMarkdown(text)
        else:
            view.setPlainText(t("upd_notes_empty"))
        layout.addWidget(view, 1)

        btns = QHBoxLayout()
        btns.addStretch()
        btn_close = QPushButton(t("btn_close"), objectName="primary")
        btn_close.clicked.connect(self.accept)
        btns.addWidget(btn_close)
        layout.addLayout(btns)
