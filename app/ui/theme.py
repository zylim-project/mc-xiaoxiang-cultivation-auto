STYLESHEET = """
QMainWindow, QWidget#root {
    background-color: #0f1117;
    color: #e8ecf4;
    font-family: "Segoe UI", "Microsoft YaHei UI", sans-serif;
    font-size: 13px;
}
QFrame#card {
    background-color: #171a23;
    border: 1px solid #262b38;
    border-radius: 12px;
}
QFrame#skillItem {
    background-color: #12151e;
    border: 1px solid #262c3d;
    border-radius: 9px;
}
QScrollArea#blocksScroll, QWidget#blocksContainer {
    background-color: transparent;
    border: none;
}
QScrollBar:vertical {
    background: #10131a;
    width: 7px;
    border-radius: 3px;
}
QScrollBar::handle:vertical {
    background: #2f3647;
    border-radius: 3px;
    min-height: 24px;
}
QScrollBar::handle:vertical:hover { background: #46506a; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
QLabel#title {
    font-size: 17px;
    font-weight: 700;
    color: #f8fafc;
}
QLabel#subtitle, QLabel#muted {
    color: #8b95a9;
    font-size: 12px;
}
QLabel#section {
    color: #9aa5b8;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.8px;
}
QLabel#pill {
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 700;
}
QLabel#statValue {
    font-size: 15px;
    font-weight: 700;
    color: #f8fafc;
}
QLabel#castBadge {
    color: #4ade80;
    font-size: 12px;
    font-weight: 700;
    min-width: 44px;
}
QProgressBar {
    background-color: #0e1016;
    border: 1px solid #2b3140;
    border-radius: 9px;
    height: 24px;
    text-align: center;
    color: #ffffff;
    font-weight: 700;
    font-size: 12px;
}
QProgressBar::chunk {
    border-radius: 8px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #b98522, stop:0.5 #e5b94c, stop:1 #f5d87d);
}
QPushButton {
    background-color: #232836;
    color: #e8ecf4;
    border: 1px solid #32394c;
    border-radius: 9px;
    padding: 7px 12px;
    font-weight: 600;
}
QPushButton:hover { background-color: #2c3244; border-color: #46506a; }
QPushButton:pressed { background-color: #1d212d; }
QPushButton:disabled { color: #5b6478; background-color: #181c26; border-color: #232836; }
QPushButton#primary {
    background-color: #e5b94c;
    color: #111318;
    border: none;
    padding: 9px 14px;
    font-weight: 700;
}
QPushButton#primary:hover { background-color: #f0c966; }
QPushButton#primary:pressed { background-color: #cf9f32; }
QPushButton#danger {
    background-color: #dc2626;
    color: #ffffff;
    border: none;
    padding: 9px 14px;
    font-weight: 700;
}
QPushButton#danger:hover { background-color: #ef4444; }
QPushButton#addBtn {
    background-color: #241e10;
    border: 1px solid #8a6c25;
    color: #f5d87d;
    border-radius: 7px;
    padding: 4px 10px;
    font-size: 12px;
    font-weight: 700;
}
QPushButton#addBtn:hover { background-color: #332914; border-color: #e5b94c; }
QPushButton#ghost {
    background-color: transparent;
    border: none;
    color: #8b95a9;
    padding: 2px 6px;
    font-size: 11px;
}
QPushButton#ghost:hover { color: #e8ecf4; }
QPushButton#pickBtn {
    background-color: #1c2230;
    border: 1px dashed #475569;
    color: #e2e8f0;
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 12px;
}
QPushButton#pickBtn:hover { border-color: #e5b94c; color: #f5d87d; }
QPushButton#clearTarget {
    background-color: #232836;
    border: 1px solid #32394c;
    color: #94a3b8;
    border-radius: 7px;
    padding: 4px 8px;
    font-size: 12px;
    min-width: 24px;
}
QPushButton#clearTarget:hover { border-color: #ef4444; color: #f87171; }
QPushButton#ghostDanger {
    background-color: transparent;
    border: 1px solid #4c2329;
    color: #f87171;
    border-radius: 7px;
    padding: 4px 10px;
    font-size: 11px;
    font-weight: 600;
}
QPushButton#ghostDanger:hover { background-color: #3a1a1f; border-color: #dc2626; color: #fecaca; }
QDialog, QMessageBox, QProgressDialog { background-color: #171a23; color: #e8ecf4; }
QDialog QLabel, QMessageBox QLabel, QProgressDialog QLabel { color: #e8ecf4; }
QTextBrowser#releaseNotes {
    background-color: #0d0f15;
    color: #d6dde8;
    border: 1px solid #262b38;
    border-radius: 9px;
    padding: 8px 10px;
    font-size: 12px;
}
QDoubleSpinBox, QComboBox {
    background-color: #10131a;
    color: #f1f5f9;
    border: 1px solid #2b3140;
    border-radius: 7px;
    padding: 4px 8px;
    min-height: 20px;
}
QDoubleSpinBox:focus, QComboBox:focus { border-color: #e5b94c; }
QComboBox::drop-down { border: none; width: 20px; }
QComboBox QAbstractItemView {
    background-color: #171a23;
    color: #e8ecf4;
    border: 1px solid #32394c;
    selection-background-color: #e5b94c;
    selection-color: #111318;
}
QCheckBox { color: #c8d0df; spacing: 6px; font-size: 12px; }
QCheckBox#blockToggle { color: #f8fafc; font-size: 13px; font-weight: 700; }
QCheckBox::indicator {
    width: 16px; height: 16px;
    border-radius: 4px;
    border: 1px solid #3c4459;
    background-color: #10131a;
}
QCheckBox::indicator:checked { background-color: #e5b94c; border-color: #e5b94c; }
QPlainTextEdit {
    background-color: #0d0f15;
    color: #b7c2d6;
    border: 1px solid #232836;
    border-radius: 8px;
    font-family: "Cascadia Code", "Consolas", monospace;
    font-size: 11px;
    padding: 6px;
}
"""
