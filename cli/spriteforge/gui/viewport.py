from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSizeF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..core.engine import SpriteForgeEngine
from ..core.errors import SpriteForgeError
from ..core.models import Project
from .utils import pil_to_pixmap


class CanvasWidget(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._pixmap = QPixmap()
        self._zoom = 1.0
        self._pan = QPointF(0, 0)
        self._last_mouse = QPointF()
        self._panning = False
        self.setMinimumSize(320, 260)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def set_image(self, image) -> None:
        self._pixmap = pil_to_pixmap(image)
        self.update()

    def reset_view(self) -> None:
        self._zoom = 1.0
        self._pan = QPointF(0, 0)
        self.update()

    def zoom_by(self, factor: float) -> None:
        self._zoom = max(0.1, min(16.0, self._zoom * factor))
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#11151c"))
        if self._pixmap.isNull():
            painter.setPen(QColor("#778295"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Importe um sprite para começar")
            return
        width = self._pixmap.width() * self._zoom
        height = self._pixmap.height() * self._zoom
        origin = QPointF((self.width() - width) / 2, (self.height() - height) / 2) + self._pan
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.save()
        painter.translate(origin)
        painter.scale(self._zoom, self._zoom)
        painter.drawPixmap(0, 0, self._pixmap)
        painter.restore()
        painter.setPen(QColor("#596578"))
        painter.drawRect(QRectF(origin, QSizeF(width, height)))

    def wheelEvent(self, event) -> None:
        old_zoom = self._zoom
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        new_zoom = max(0.1, min(16.0, old_zoom * factor))
        center = QPointF(self.width() / 2, self.height() / 2)
        relative = event.position() - center - self._pan
        self._pan = event.position() - center - relative * (new_zoom / old_zoom)
        self._zoom = new_zoom
        self.update()
        event.accept()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._panning = True
            self._last_mouse = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, event) -> None:
        if self._panning:
            self._pan += event.position() - self._last_mouse
            self._last_mouse = event.position()
            self.update()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._panning = False
            self.unsetCursor()


class ViewportPanel(QWidget):
    frame_changed = Signal(int)
    fps_changed = Signal(int)
    loop_changed = Signal(bool)
    background_changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.project: Project | None = None
        self.engine: SpriteForgeEngine | None = None
        self.current_frame = 0
        self.canvas = CanvasWidget()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._advance)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        toolbar = QHBoxLayout()
        toolbar.addWidget(QLabel("Fundo"))
        self.background_combo = QComboBox()
        self.background_combo.addItem("Grid xadrez", "checker")
        self.background_combo.addItem("Cor sólida", "solid")
        self.background_combo.addItem("Imagem de cenário", "image")
        self.background_combo.currentIndexChanged.connect(self._background_mode_changed)
        toolbar.addWidget(self.background_combo)
        self.color_button = QPushButton("Cor")
        self.color_button.clicked.connect(self._choose_color)
        toolbar.addWidget(self.color_button)
        self.image_button = QPushButton("Escolher imagem")
        self.image_button.clicked.connect(self._choose_image)
        toolbar.addWidget(self.image_button)
        self.ignore_export = QCheckBox("Ignorar na exportação")
        self.ignore_export.setChecked(True)
        self.ignore_export.toggled.connect(self._ignore_changed)
        toolbar.addWidget(self.ignore_export)
        toolbar.addStretch(1)
        zoom_out = QPushButton("−")
        zoom_out.setToolTip("Reduzir zoom")
        zoom_out.clicked.connect(lambda: self.canvas.zoom_by(1 / 1.25))
        toolbar.addWidget(zoom_out)
        zoom_in = QPushButton("+")
        zoom_in.setToolTip("Aumentar zoom")
        zoom_in.clicked.connect(lambda: self.canvas.zoom_by(1.25))
        toolbar.addWidget(zoom_in)
        reset = QPushButton("Ajustar")
        reset.clicked.connect(self.canvas.reset_view)
        toolbar.addWidget(reset)
        layout.addLayout(toolbar)
        layout.addWidget(self.canvas, 1)
        self.error_label = QLabel()
        self.error_label.setStyleSheet("color: #f38b8b;")
        self.error_label.setWordWrap(True)
        layout.addWidget(self.error_label)
        controls = QHBoxLayout()
        self.play_button = QPushButton("Play")
        self.play_button.setCheckable(True)
        self.play_button.clicked.connect(self._toggle_play)
        controls.addWidget(self.play_button)
        self.loop_check = QCheckBox("Loop")
        self.loop_check.setChecked(True)
        self.loop_check.toggled.connect(self._loop_changed)
        controls.addWidget(self.loop_check)
        controls.addWidget(QLabel("FPS"))
        self.fps_spin = QSpinBox()
        self.fps_spin.setRange(1, 240)
        self.fps_spin.setValue(12)
        self.fps_spin.valueChanged.connect(self._fps_changed)
        controls.addWidget(self.fps_spin)
        self.frame_label = QLabel("Frame 1 / 1")
        controls.addWidget(self.frame_label)
        controls.addStretch(1)
        layout.addLayout(controls)

    def set_project(self, project: Project) -> None:
        self.timer.stop()
        self.play_button.setChecked(False)
        self.play_button.setText("Play")
        self.project = project
        self.engine = SpriteForgeEngine(project)
        self.current_frame = 0
        self.fps_spin.blockSignals(True)
        self.fps_spin.setValue(project.fps)
        self.fps_spin.blockSignals(False)
        self.loop_check.blockSignals(True)
        self.loop_check.setChecked(project.loop)
        self.loop_check.blockSignals(False)
        self.background_combo.blockSignals(True)
        index = self.background_combo.findData(project.background.mode)
        self.background_combo.setCurrentIndex(max(0, index))
        self.background_combo.blockSignals(False)
        self.ignore_export.blockSignals(True)
        self.ignore_export.setChecked(not project.background.include_in_export)
        self.ignore_export.blockSignals(False)
        self.canvas.reset_view()
        self.refresh()
        self.frame_changed.emit(self.current_frame)

    def refresh(self) -> None:
        if not self.engine or not self.project:
            return
        try:
            image = self.engine.render_frame(self.current_frame)
            self.canvas.set_image(image)
            self.error_label.clear()
        except SpriteForgeError as exc:
            self.error_label.setText(str(exc))
        self.frame_label.setText(f"Frame {self.current_frame + 1} / {self.project.frame_count}")

    def set_frame(self, frame: int) -> None:
        if not self.project:
            return
        self.current_frame = max(0, min(self.project.frame_count - 1, frame))
        self.refresh()
        self.frame_changed.emit(self.current_frame)

    def _advance(self) -> None:
        if not self.project:
            return
        if self.current_frame >= self.project.frame_count - 1:
            if self.project.loop:
                self.set_frame(0)
            else:
                self.timer.stop()
                self.play_button.setChecked(False)
                self.play_button.setText("Play")
            return
        self.set_frame(self.current_frame + 1)

    def _toggle_play(self, checked: bool) -> None:
        if not self.project:
            return
        if checked:
            self.play_button.setText("Pause")
            self.timer.start(max(1, round(1000 / self.project.fps)))
        else:
            self.play_button.setText("Play")
            self.timer.stop()

    def _fps_changed(self, value: int) -> None:
        if self.project:
            self.project.fps = value
            self.timer.setInterval(max(1, round(1000 / value)))
            self.fps_changed.emit(value)

    def _loop_changed(self, value: bool) -> None:
        if self.project:
            self.project.loop = value
            self.loop_changed.emit(value)

    def _background_mode_changed(self) -> None:
        if self.project:
            self.project.background.mode = self.background_combo.currentData()
            self.refresh()
            self.background_changed.emit()

    def _choose_color(self) -> None:
        if not self.project:
            return
        color = QColorDialog.getColor(QColor(self.project.background.color), self, "Cor do fundo")
        if color.isValid():
            self.project.background.color = color.name(QColor.NameFormat.HexRgb)
            self.project.background.mode = "solid"
            self.background_combo.setCurrentIndex(self.background_combo.findData("solid"))
            self.refresh()
            self.background_changed.emit()

    def _choose_image(self) -> None:
        if not self.project:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Imagem de cenário", "", "Imagens (*.png *.jpg *.jpeg *.webp)")
        if path:
            self.project.background.image = str(Path(path).resolve())
            self.project.background.mode = "image"
            self.background_combo.setCurrentIndex(self.background_combo.findData("image"))
            self.refresh()
            self.background_changed.emit()

    def _ignore_changed(self, ignored: bool) -> None:
        if self.project:
            self.project.background.include_in_export = not ignored
            self.background_changed.emit()
