from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication, QStyleFactory

from .main_window import MainWindow


DARK_STYLE = """
QWidget { background: #171b23; color: #e5e9f0; font-family: 'Segoe UI', sans-serif; font-size: 12px; }
QMainWindow, QSplitter { background: #11151c; }
QMenuBar, QMenu { background: #1d232d; }
QMenuBar::item:selected, QMenu::item:selected { background: #35445b; }
QLabel#panelTitle { color: #9eabc0; font-weight: 700; letter-spacing: 1px; padding: 4px; }
QLabel#muted { color: #8995a8; padding: 4px; }
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QListWidget, QTabWidget::pane, QScrollArea {
    background: #202631; border: 1px solid #354052; border-radius: 4px; padding: 3px;
}
QListWidget::item { padding: 5px; border-radius: 3px; }
QListWidget::item:selected { background: #354b68; color: #ffffff; }
QListWidget::item:hover { background: #2b3748; }
QPushButton { background: #2a3443; border: 1px solid #43516a; border-radius: 4px; padding: 6px 9px; }
QPushButton:hover { background: #35445a; }
QPushButton:pressed { background: #202a38; }
QPushButton#primaryButton { background: #3478c9; border-color: #5b9be0; color: white; font-weight: 600; }
QPushButton#primaryButton:hover { background: #438bd8; }
QCheckBox { spacing: 6px; }
QGroupBox { border: 1px solid #354052; border-radius: 5px; margin-top: 8px; padding-top: 8px; }
QGroupBox::title { subcontrol-origin: margin; left: 8px; padding: 0 4px; color: #b7c3d5; }
QTabBar::tab { background: #202631; padding: 7px 12px; border: 1px solid #354052; }
QTabBar::tab:selected { background: #354b68; }
QStatusBar { background: #1d232d; color: #aab6c8; }
QToolTip { background: #202631; color: #e5e9f0; border: 1px solid #53627a; }
"""


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("SpriteForge")
    app.setOrganizationName("SpriteForge")
    app.setStyle(QStyleFactory.create("Fusion"))
    app.setStyleSheet(DARK_STYLE)
    window = MainWindow()
    window.resize(1440, 900)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
