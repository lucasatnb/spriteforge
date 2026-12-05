from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..core.models import Layer, Project


class AssetListWidget(QListWidget):
    files_dropped = Signal(list)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event) -> None:
        paths = [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
        if paths:
            self.files_dropped.emit(paths)
            event.acceptProposedAction()


class AssetsPanel(QWidget):
    files_imported = Signal(list)
    layer_selected = Signal(int)
    visibility_changed = Signal(int, bool)
    remove_requested = Signal(int)
    move_requested = Signal(int, int)

    def __init__(self) -> None:
        super().__init__()
        self.project: Project | None = None
        layout = QVBoxLayout(self)
        title = QLabel("ASSETS")
        title.setObjectName("panelTitle")
        layout.addWidget(title)
        self.list = AssetListWidget()
        self.list.setAcceptDrops(True)
        self.list.setToolTip("Arraste PNGs com transparência para esta lista")
        self.list.files_dropped.connect(self.files_imported.emit)
        self.list.currentRowChanged.connect(self.layer_selected.emit)
        self.list.itemChanged.connect(self._item_changed)
        layout.addWidget(self.list, 1)
        buttons = QHBoxLayout()
        import_button = QPushButton("Importar")
        import_button.clicked.connect(self._open_files)
        buttons.addWidget(import_button)
        remove_button = QPushButton("Remover")
        remove_button.clicked.connect(lambda: self.remove_requested.emit(self.list.currentRow()))
        buttons.addWidget(remove_button)
        layout.addLayout(buttons)
        order_buttons = QHBoxLayout()
        up_button = QPushButton("Subir Z")
        up_button.clicked.connect(lambda: self._move(-1))
        order_buttons.addWidget(up_button)
        down_button = QPushButton("Descer Z")
        down_button.clicked.connect(lambda: self._move(1))
        order_buttons.addWidget(down_button)
        layout.addLayout(order_buttons)
        hint = QLabel("PNG, WebP ou imagens RGBA\nDrag & drop suportado")
        hint.setObjectName("muted")
        layout.addWidget(hint)

    def _open_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Importar sprites", "", "Imagens (*.png *.webp *.jpg *.jpeg)")
        if paths:
            self.files_imported.emit(paths)

    def _move(self, delta: int) -> None:
        row = self.list.currentRow()
        if row >= 0:
            self.move_requested.emit(row, row + delta)

    def _item_changed(self, item: QListWidgetItem) -> None:
        index = item.data(Qt.ItemDataRole.UserRole)
        if index is not None:
            self.visibility_changed.emit(index, item.checkState() == Qt.CheckState.Checked)

    def set_project(self, project: Project) -> None:
        self.project = project
        self.list.blockSignals(True)
        self.list.clear()
        for index, layer in enumerate(project.layers):
            item = QListWidgetItem(f"{layer.name}\n{Path(layer.path).name}")
            item.setData(Qt.ItemDataRole.UserRole, index)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if layer.visible else Qt.CheckState.Unchecked)
            if layer.preview_only:
                item.setToolTip("Camada apenas de preview: ignorada na exportação")
            self.list.addItem(item)
        self.list.blockSignals(False)

    def select_layer(self, index: int) -> None:
        self.list.setCurrentRow(index)


class PropertiesPanel(QWidget):
    layer_changed = Signal()
    export_changed = Signal()
    save_requested = Signal()
    export_requested = Signal()
    keyframe_requested = Signal()
    keyframe_removed = Signal(int)

    def __init__(self) -> None:
        super().__init__()
        self.project: Project | None = None
        self.layer: Layer | None = None
        self._loading = False
        layout = QVBoxLayout(self)
        title = QLabel("PROPRIEDADES")
        title.setObjectName("panelTitle")
        layout.addWidget(title)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        self._build_layer_tab()
        self._build_export_tab()

    def _double(self, minimum: float, maximum: float, step: float = 0.1) -> QDoubleSpinBox:
        widget = QDoubleSpinBox()
        widget.setRange(minimum, maximum)
        widget.setSingleStep(step)
        widget.setDecimals(3)
        widget.setKeyboardTracking(False)
        widget.valueChanged.connect(self._layer_edited)
        return widget

    def _build_layer_tab(self) -> None:
        content = QWidget()
        layout = QVBoxLayout(content)
        form = QFormLayout()
        self.layer_name = QLineEdit()
        self.layer_name.editingFinished.connect(self._layer_edited)
        form.addRow("Nome", self.layer_name)
        self.z_index = QSpinBox()
        self.z_index.setRange(-9999, 9999)
        self.z_index.valueChanged.connect(self._layer_edited)
        form.addRow("Z-index", self.z_index)
        self.pos_x = self._double(-100000, 100000, 1)
        self.pos_y = self._double(-100000, 100000, 1)
        form.addRow("Posição X", self.pos_x)
        form.addRow("Posição Y", self.pos_y)
        self.anchor_x = self._double(0, 1, 0.05)
        self.anchor_y = self._double(0, 1, 0.05)
        form.addRow("Pivô X (0–1)", self.anchor_x)
        form.addRow("Pivô Y (0–1)", self.anchor_y)
        self.scale_x = self._double(-20, 20, 0.05)
        self.scale_y = self._double(-20, 20, 0.05)
        form.addRow("Escala X", self.scale_x)
        form.addRow("Escala Y", self.scale_y)
        self.rotation = self._double(-3600, 3600, 1)
        form.addRow("Rotação (graus)", self.rotation)
        self.opacity = self._double(0, 1, 0.05)
        form.addRow("Opacidade", self.opacity)
        self.preview_only = QCheckBox("Apenas preview (não exportar)")
        self.preview_only.toggled.connect(self._layer_edited)
        form.addRow(self.preview_only)
        layout.addLayout(form)
        sway_group = QGroupBox("Deformação senoidal / sway")
        sway_form = QFormLayout(sway_group)
        self.sway_enabled = QCheckBox("Ativar sway")
        self.sway_enabled.toggled.connect(self._layer_edited)
        sway_form.addRow(self.sway_enabled)
        self.sway_amplitude = self._double(0, 100, 0.5)
        self.sway_frequency = self._double(0, 20, 0.1)
        self.sway_phase = self._double(-100, 100, 0.1)
        self.sway_vertical_phase = self._double(-100, 100, 0.1)
        sway_form.addRow("Amplitude (px)", self.sway_amplitude)
        sway_form.addRow("Frequência (Hz)", self.sway_frequency)
        sway_form.addRow("Fase", self.sway_phase)
        sway_form.addRow("Fase vertical", self.sway_vertical_phase)
        layout.addWidget(sway_group)
        keyframe_header = QHBoxLayout()
        keyframe_header.addWidget(QLabel("Keyframes"))
        self.current_frame_label = QLabel("Frame atual: 1")
        keyframe_header.addWidget(self.current_frame_label)
        layout.addLayout(keyframe_header)
        self.keyframes = QListWidget()
        self.keyframes.setMaximumHeight(130)
        layout.addWidget(self.keyframes)
        keyframe_buttons = QHBoxLayout()
        add_button = QPushButton("Adicionar/atualizar")
        add_button.clicked.connect(self.keyframe_requested.emit)
        keyframe_buttons.addWidget(add_button)
        remove_button = QPushButton("Remover")
        remove_button.clicked.connect(self._remove_keyframe)
        keyframe_buttons.addWidget(remove_button)
        layout.addLayout(keyframe_buttons)
        layout.addStretch(1)
        self.layer_scroll = QScrollArea()
        self.layer_scroll.setWidgetResizable(True)
        self.layer_scroll.setWidget(content)
        self.tabs.addTab(self.layer_scroll, "Camada")

    def _build_export_tab(self) -> None:
        content = QWidget()
        layout = QVBoxLayout(content)
        form = QFormLayout()
        self.format = QComboBox()
        self.format.addItem("Sprite sheet PNG + JSON", "sheet")
        self.format.addItem("GIF animado", "gif")
        self.format.addItem("Sequência de PNGs", "frames")
        self.format.currentIndexChanged.connect(self._export_edited)
        form.addRow("Formato", self.format)
        self.output = QLineEdit()
        self.output.editingFinished.connect(self._export_edited)
        output_row = QHBoxLayout()
        output_row.addWidget(self.output)
        browse = QPushButton("…")
        browse.clicked.connect(self._browse_output)
        output_row.addWidget(browse)
        form.addRow("Pasta de saída", output_row)
        self.name = QLineEdit()
        self.name.editingFinished.connect(self._export_edited)
        form.addRow("Nome base", self.name)
        self.padding = QSpinBox()
        self.padding.setRange(0, 256)
        self.padding.valueChanged.connect(self._export_edited)
        form.addRow("Padding", self.padding)
        self.max_width = QSpinBox()
        self.max_width.setRange(1, 32768)
        self.max_width.valueChanged.connect(self._export_edited)
        form.addRow("Atlas máx. largura", self.max_width)
        self.max_height = QSpinBox()
        self.max_height.setRange(1, 32768)
        self.max_height.valueChanged.connect(self._export_edited)
        form.addRow("Atlas máx. altura", self.max_height)
        self.columns = QSpinBox()
        self.columns.setRange(0, 9999)
        self.columns.setSpecialValueText("Automático")
        self.columns.valueChanged.connect(self._export_edited)
        form.addRow("Colunas", self.columns)
        layout.addLayout(form)
        self.save_button = QPushButton("Salvar Projeto (.sforge)")
        self.save_button.clicked.connect(self.save_requested.emit)
        layout.addWidget(self.save_button)
        self.export_button = QPushButton("Exportar agora")
        self.export_button.setObjectName("primaryButton")
        self.export_button.clicked.connect(self.export_requested.emit)
        layout.addWidget(self.export_button)
        layout.addStretch(1)
        self.tabs.addTab(content, "Exportação")

    def set_project(self, project: Project) -> None:
        self.project = project
        self._loading = True
        settings = project.export
        self.format.setCurrentIndex(max(0, self.format.findData(settings.format)))
        self.output.setText(settings.output_dir)
        self.name.setText(settings.name)
        self.padding.setValue(settings.padding)
        self.max_width.setValue(settings.max_atlas_width)
        self.max_height.setValue(settings.max_atlas_height)
        self.columns.setValue(settings.columns)
        self._loading = False
        self.set_layer(None)

    def set_layer(self, layer: Layer | None, index: int = -1) -> None:
        self.layer = layer
        self._loading = True
        self.layer_scroll.setEnabled(layer is not None)
        self.keyframes.clear()
        if layer:
            self.layer_name.setText(layer.name)
            self.z_index.setValue(layer.z_index)
            self.pos_x.setValue(layer.position.x)
            self.pos_y.setValue(layer.position.y)
            self.anchor_x.setValue(layer.anchor.x)
            self.anchor_y.setValue(layer.anchor.y)
            self.scale_x.setValue(layer.scale.x)
            self.scale_y.setValue(layer.scale.y)
            self.rotation.setValue(layer.rotation)
            self.opacity.setValue(layer.opacity)
            self.preview_only.setChecked(layer.preview_only)
            self.sway_enabled.setChecked(layer.sway.enabled)
            self.sway_amplitude.setValue(layer.sway.amplitude)
            self.sway_frequency.setValue(layer.sway.frequency)
            self.sway_phase.setValue(layer.sway.phase)
            self.sway_vertical_phase.setValue(layer.sway.vertical_phase)
            for keyframe in sorted(layer.keyframes, key=lambda item: item.frame):
                item = QListWidgetItem(f"Frame {keyframe.frame + 1} · {keyframe.easing}")
                item.setData(Qt.ItemDataRole.UserRole, keyframe.frame)
                self.keyframes.addItem(item)
        self._loading = False

    def set_current_frame(self, frame: int) -> None:
        self.current_frame_label.setText(f"Frame atual: {frame + 1}")

    def _layer_edited(self) -> None:
        if self._loading or not self.layer:
            return
        layer = self.layer
        layer.name = self.layer_name.text() or layer.id
        layer.z_index = self.z_index.value()
        layer.position.x = self.pos_x.value()
        layer.position.y = self.pos_y.value()
        layer.anchor.x = self.anchor_x.value()
        layer.anchor.y = self.anchor_y.value()
        layer.scale.x = self.scale_x.value()
        layer.scale.y = self.scale_y.value()
        layer.rotation = self.rotation.value()
        layer.opacity = self.opacity.value()
        layer.preview_only = self.preview_only.isChecked()
        layer.sway.enabled = self.sway_enabled.isChecked()
        layer.sway.amplitude = self.sway_amplitude.value()
        layer.sway.frequency = self.sway_frequency.value()
        layer.sway.phase = self.sway_phase.value()
        layer.sway.vertical_phase = self.sway_vertical_phase.value()
        self.layer_changed.emit()

    def _export_edited(self) -> None:
        if self._loading or not self.project:
            return
        settings = self.project.export
        settings.format = self.format.currentData()
        settings.output_dir = self.output.text() or "dist"
        settings.name = self.name.text() or "sprite"
        settings.padding = self.padding.value()
        settings.max_atlas_width = self.max_width.value()
        settings.max_atlas_height = self.max_height.value()
        settings.columns = self.columns.value()
        self.export_changed.emit()

    def _browse_output(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Pasta de saída")
        if path:
            self.output.setText(path)
            self._export_edited()

    def _remove_keyframe(self) -> None:
        item = self.keyframes.currentItem()
        if item:
            self.keyframe_removed.emit(item.data(Qt.ItemDataRole.UserRole))
