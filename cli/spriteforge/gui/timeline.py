from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QListView,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..core.engine import SpriteForgeEngine
from ..core.errors import SpriteForgeError
from ..core.models import Project
from .utils import pil_to_pixmap, thumbnail


class TimelinePanel(QWidget):
    frame_selected = Signal(int)
    frame_count_changed = Signal(int)
    preset_requested = Signal(str)
    keyframe_requested = Signal()
    error = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.project: Project | None = None
        self.engine: SpriteForgeEngine | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 8)
        controls = QHBoxLayout()
        controls.addWidget(QLabel("Frames"))
        self.frame_count = QSpinBox()
        self.frame_count.setRange(1, 9999)
        self.frame_count.valueChanged.connect(self.frame_count_changed.emit)
        controls.addWidget(self.frame_count)
        controls.addSpacing(12)
        controls.addWidget(QLabel("Gerador automático"))
        self.preset = QComboBox()
        for label, value in [
            ("Respiração", "breathe"),
            ("Flutuação", "float"),
            ("Pulo", "jump"),
            ("Rotação suave", "rotate"),
            ("Pulso", "pulse"),
            ("Vento / sway", "sway"),
        ]:
            self.preset.addItem(label, value)
        controls.addWidget(self.preset)
        generate = QPushButton("Gerar keyframes")
        generate.clicked.connect(lambda: self.preset_requested.emit(self.preset.currentData()))
        controls.addWidget(generate)
        add_keyframe = QPushButton("Adicionar keyframe no frame atual")
        add_keyframe.clicked.connect(self.keyframe_requested.emit)
        controls.addWidget(add_keyframe)
        controls.addStretch(1)
        layout.addLayout(controls)
        self.frames = QListWidget()
        self.frames.setViewMode(QListView.ViewMode.IconMode)
        self.frames.setResizeMode(QListView.ResizeMode.Adjust)
        self.frames.setMovement(QListView.Movement.Static)
        self.frames.setWrapping(False)
        self.frames.setFlow(QListView.Flow.LeftToRight)
        self.frames.setIconSize(QSize(104, 76))
        self.frames.setGridSize(QSize(120, 108))
        self.frames.setSpacing(4)
        self.frames.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.frames.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.frames.currentRowChanged.connect(self._row_changed)
        layout.addWidget(self.frames)

    def set_project(self, project: Project, engine: SpriteForgeEngine) -> None:
        self.project = project
        self.engine = engine
        self.frame_count.blockSignals(True)
        self.frame_count.setValue(project.frame_count)
        self.frame_count.blockSignals(False)
        self.refresh()

    def refresh(self) -> None:
        if not self.project or not self.engine:
            return
        current = self.frames.currentRow()
        self.frames.blockSignals(True)
        self.frames.clear()
        for index in range(self.project.frame_count):
            item = QListWidgetItem(f"{index + 1:03d}")
            item.setData(Qt.ItemDataRole.UserRole, index)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            try:
                image = self.engine.render_frame(index)
                item.setIcon(QIcon(pil_to_pixmap(thumbnail(image))))
            except SpriteForgeError as exc:
                item.setToolTip(str(exc))
                self.error.emit(str(exc))
            self.frames.addItem(item)
        self.frames.blockSignals(False)
        self.set_current_frame(min(max(0, current), self.project.frame_count - 1))

    def set_current_frame(self, frame: int) -> None:
        if not self.project:
            return
        self.frames.blockSignals(True)
        self.frames.setCurrentRow(max(0, min(self.project.frame_count - 1, frame)))
        self.frames.blockSignals(False)

    def _row_changed(self, row: int) -> None:
        if row >= 0:
            self.frame_selected.emit(row)
