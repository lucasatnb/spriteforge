from __future__ import annotations

import uuid
from pathlib import Path

from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QFileDialog, QMainWindow, QMessageBox, QSplitter

from ..core.animation import add_or_update_keyframe, apply_preset, interpolate_pose
from ..core.engine import SpriteForgeEngine
from ..core.errors import SpriteForgeError
from ..core.models import Layer, Project, Vec2
from ..core.project import load_project, save_project
from .panels import AssetsPanel, PropertiesPanel
from .timeline import TimelinePanel
from .viewport import ViewportPanel


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.project_path: Path | None = None
        self.project = Project.default()
        self.engine = SpriteForgeEngine(self.project)
        self.assets = AssetsPanel()
        self.viewport = ViewportPanel()
        self.properties = PropertiesPanel()
        self.timeline = TimelinePanel()
        self._build_ui()
        self._connect_signals()
        self._set_project(self.project)

    def _build_ui(self) -> None:
        self.setWindowTitle("SpriteForge — Novo projeto")
        self.setMinimumSize(1000, 680)
        horizontal = QSplitter(Qt.Orientation.Horizontal)
        horizontal.addWidget(self.assets)
        horizontal.addWidget(self.viewport)
        horizontal.addWidget(self.properties)
        horizontal.setSizes([230, 760, 340])
        horizontal.setStretchFactor(1, 1)
        vertical = QSplitter(Qt.Orientation.Vertical)
        vertical.addWidget(horizontal)
        vertical.addWidget(self.timeline)
        vertical.setSizes([620, 220])
        vertical.setStretchFactor(0, 1)
        self.setCentralWidget(vertical)
        self.statusBar().showMessage("Pronto")
        self._build_menu()

    def _build_menu(self) -> None:
        file_menu = self.menuBar().addMenu("Arquivo")
        new_action = QAction("Novo", self)
        new_action.setShortcut(QKeySequence.StandardKey.New)
        new_action.triggered.connect(self._new_project)
        file_menu.addAction(new_action)
        open_action = QAction("Abrir projeto…", self)
        open_action.setShortcut(QKeySequence.StandardKey.Open)
        open_action.triggered.connect(self._open_project)
        file_menu.addAction(open_action)
        save_action = QAction("Salvar", self)
        save_action.setShortcut(QKeySequence.StandardKey.Save)
        save_action.triggered.connect(self._save)
        file_menu.addAction(save_action)
        save_as_action = QAction("Salvar como…", self)
        save_as_action.setShortcut(QKeySequence.StandardKey.SaveAs)
        save_as_action.triggered.connect(self._save_as)
        file_menu.addAction(save_as_action)
        file_menu.addSeparator()
        export_action = QAction("Exportar agora", self)
        export_action.setShortcut(QKeySequence("Ctrl+E"))
        export_action.triggered.connect(self._export)
        file_menu.addAction(export_action)
        file_menu.addSeparator()
        quit_action = QAction("Sair", self)
        quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)
        help_menu = self.menuBar().addMenu("Ajuda")
        about_action = QAction("Sobre o SpriteForge", self)
        about_action.triggered.connect(
            lambda: QMessageBox.about(
                self,
                "SpriteForge",
                "SpriteForge 0.1.0\n\nAnimação procedural e empacotamento de sprites.\nGUI e CLI compartilham o mesmo Core Engine.",
            )
        )
        help_menu.addAction(about_action)

    def _connect_signals(self) -> None:
        self.assets.files_imported.connect(self._import_files)
        self.assets.layer_selected.connect(self._select_layer)
        self.assets.visibility_changed.connect(self._visibility_changed)
        self.assets.remove_requested.connect(self._remove_layer)
        self.assets.move_requested.connect(self._move_layer)
        self.properties.layer_changed.connect(self._layer_changed)
        self.properties.save_requested.connect(self._save)
        self.properties.export_requested.connect(self._export)
        self.properties.keyframe_requested.connect(self._add_keyframe)
        self.properties.keyframe_removed.connect(self._remove_keyframe)
        self.viewport.frame_changed.connect(self.timeline.set_current_frame)
        self.viewport.frame_changed.connect(self.properties.set_current_frame)
        self.viewport.background_changed.connect(self._background_changed)
        self.timeline.frame_selected.connect(self.viewport.set_frame)
        self.timeline.frame_count_changed.connect(self._frame_count_changed)
        self.timeline.preset_requested.connect(self._apply_preset)
        self.timeline.keyframe_requested.connect(self._add_keyframe)
        self.timeline.error.connect(lambda message: self.statusBar().showMessage(message, 8000))

    def _set_project(self, project: Project, path: Path | None = None) -> None:
        self.project = project
        self.project_path = path
        self.engine = SpriteForgeEngine(project)
        self.assets.set_project(project)
        self.properties.set_project(project)
        self.timeline.set_project(project, self.engine)
        self.viewport.set_project(project)
        if project.layers:
            self.assets.select_layer(0)
            self._select_layer(0)
        else:
            self.properties.set_layer(None)
        self._update_title()

    def _update_title(self) -> None:
        name = str(self.project_path) if self.project_path else "Novo projeto"
        self.setWindowTitle(f"SpriteForge — {name}")

    def _selected_layer(self) -> Layer | None:
        row = self.assets.list.currentRow()
        if 0 <= row < len(self.project.layers):
            return self.project.layers[row]
        return None

    def _select_layer(self, index: int) -> None:
        layer = self.project.layers[index] if 0 <= index < len(self.project.layers) else None
        self.properties.set_layer(layer, index)

    def _import_files(self, paths: list[str]) -> None:
        imported = 0
        for value in paths:
            path = Path(value).expanduser().resolve()
            try:
                with Image.open(path) as image:
                    image.verify()
            except (OSError, ValueError):
                self.statusBar().showMessage(f"Imagem inválida ignorada: {path.name}", 6000)
                continue
            layer = Layer(
                id=uuid.uuid4().hex[:10],
                name=path.stem,
                path=str(path),
                z_index=len(self.project.layers),
                position=Vec2(self.project.canvas_width / 2, self.project.canvas_height / 2),
            )
            self.project.layers.append(layer)
            imported += 1
        if imported:
            self.assets.set_project(self.project)
            self.assets.select_layer(len(self.project.layers) - 1)
            self._select_layer(len(self.project.layers) - 1)
            self._refresh_all()
            self.statusBar().showMessage(f"{imported} sprite(s) importado(s).", 5000)

    def _remove_layer(self, index: int) -> None:
        if not 0 <= index < len(self.project.layers):
            return
        self.project.layers.pop(index)
        self._reindex_layers()
        self.assets.set_project(self.project)
        next_index = min(index, len(self.project.layers) - 1)
        self.assets.select_layer(next_index)
        self._select_layer(next_index)
        self._refresh_all()

    def _move_layer(self, source: int, destination: int) -> None:
        if not 0 <= source < len(self.project.layers) or not 0 <= destination < len(self.project.layers):
            return
        layer = self.project.layers.pop(source)
        self.project.layers.insert(destination, layer)
        self._reindex_layers()
        self.assets.set_project(self.project)
        self.assets.select_layer(destination)
        self._select_layer(destination)
        self._refresh_all()

    def _reindex_layers(self) -> None:
        for index, layer in enumerate(self.project.layers):
            layer.z_index = index

    def _visibility_changed(self, index: int, visible: bool) -> None:
        if 0 <= index < len(self.project.layers):
            self.project.layers[index].visible = visible
            self._refresh_all()

    def _layer_changed(self) -> None:
        self._refresh_all()

    def _background_changed(self) -> None:
        self.viewport.refresh()
        self.timeline.refresh()

    def _frame_count_changed(self, value: int) -> None:
        self.project.frame_count = value
        if self.viewport.current_frame >= value:
            self.viewport.set_frame(value - 1)
        self._refresh_all()

    def _apply_preset(self, preset: str) -> None:
        layer = self._selected_layer()
        if not layer:
            self.statusBar().showMessage("Selecione uma camada para gerar keyframes.", 5000)
            return
        try:
            apply_preset(layer, preset, self.project.frame_count)
            self.properties.set_layer(layer)
            self._refresh_all()
            self.statusBar().showMessage(f"Preset '{preset}' aplicado a {layer.name}.", 5000)
        except ValueError as exc:
            self._show_error(exc)

    def _add_keyframe(self) -> None:
        layer = self._selected_layer()
        if not layer:
            self.statusBar().showMessage("Selecione uma camada para adicionar um keyframe.", 5000)
            return
        pose = interpolate_pose(layer, self.viewport.current_frame)
        add_or_update_keyframe(layer, self.viewport.current_frame, pose, "ease_in_out")
        self.properties.set_layer(layer)
        self._refresh_all()
        self.statusBar().showMessage(f"Keyframe salvo no frame {self.viewport.current_frame + 1}.", 4000)

    def _remove_keyframe(self, frame: int) -> None:
        layer = self._selected_layer()
        if layer:
            layer.keyframes = [keyframe for keyframe in layer.keyframes if keyframe.frame != frame]
            self.properties.set_layer(layer)
            self._refresh_all()

    def _refresh_all(self) -> None:
        self.engine.clear_cache()
        self.viewport.refresh()
        self.timeline.refresh()

    def _new_project(self) -> None:
        self._set_project(Project.default())
        self.statusBar().showMessage("Novo projeto criado.", 4000)

    def _open_project(self) -> None:
        value, _ = QFileDialog.getOpenFileName(self, "Abrir projeto", "", "SpriteForge (*.sforge *.json)")
        if not value:
            return
        try:
            project = load_project(value)
            self._set_project(project, Path(value).resolve())
            self.statusBar().showMessage(f"Projeto aberto: {value}", 5000)
        except (SpriteForgeError, OSError, ValueError) as exc:
            self._show_error(exc)

    def _save(self) -> None:
        if not self.project_path:
            self._save_as()
            return
        try:
            save_project(self.project, self.project_path, copy_assets=True)
            self._set_project(self.project, self.project_path)
            self.statusBar().showMessage(f"Projeto salvo em {self.project_path}", 5000)
        except (SpriteForgeError, OSError, ValueError) as exc:
            self._show_error(exc)

    def _save_as(self) -> None:
        value, _ = QFileDialog.getSaveFileName(self, "Salvar projeto", "projeto.sforge", "SpriteForge (*.sforge)")
        if not value:
            return
        path = Path(value)
        if path.suffix.lower() != ".sforge":
            path = path.with_suffix(".sforge")
        try:
            save_project(self.project, path, copy_assets=True)
            self._set_project(self.project, path.resolve())
            self.statusBar().showMessage(f"Projeto salvo em {path}", 5000)
        except (SpriteForgeError, OSError, ValueError) as exc:
            self._show_error(exc)

    def _export(self) -> None:
        try:
            self.project.validate()
            result = self.engine.export()
            files = "\n".join(str(path) for path in result.files)
            QMessageBox.information(self, "Exportação concluída", f"Arquivos gerados:\n\n{files}")
            self.statusBar().showMessage(f"Exportação concluída em {result.output_dir}", 6000)
        except (SpriteForgeError, OSError, ValueError) as exc:
            self._show_error(exc)

    def _show_error(self, error: Exception) -> None:
        QMessageBox.critical(self, "SpriteForge", str(error))
        self.statusBar().showMessage(str(error), 8000)
