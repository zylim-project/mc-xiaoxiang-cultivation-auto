from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QPushButton, QWidget

from app.win32 import WindowHelper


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
