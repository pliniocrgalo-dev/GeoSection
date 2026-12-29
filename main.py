import json
import sys
import csv
import math
import shutil
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("QtAgg")
import matplotlib.pyplot as plt
from matplotlib.backend_bases import MouseButton
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas, NavigationToolbar2QT as NavigationToolbar
from matplotlib.patches import Polygon as MplPolygon, FancyArrowPatch, Patch
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union

from PySide6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QLabel, QMainWindow, QMessageBox,
    QPushButton, QHBoxLayout, QVBoxLayout, QGridLayout, QWidget, QInputDialog, QTableWidget,
    QTableWidgetItem, QDialog, QDialogButtonBox, QFormLayout, QLineEdit,
    QColorDialog, QCheckBox, QTabWidget, QGroupBox
)
from PySide6.QtGui import QColor, QIcon, QIcon, QPixmap, QPainter, QPen, QBrush
from PySide6.QtCore import Qt


class GeoSectionWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("GeoSection — Seções Geológicas")
        self._set_geosection_icon()
        self.resize(1400, 900)
        self.contours = None
        self.sections = None
        self.contour_path = None
        self.dem_path = None
        self.section_path = None
        self.profile = None
        self.deposits = []
        self.structures = []
        self.boreholes = []
        self.borehole_draw_mode = False
        self.layout_config = {"title": "", "xlabel": "Distância ao longo da seção (m)", "ylabel": "Elevação (m)", "show_area": True, "show_grid": True, "show_lithology_labels": True}
        self.structures_path = None
        self.features = []
        self.lithologies = []
        self.dip_lines = []  # Evita AttributeError ao salvar antes de desenhar mergulhos.
        self.profile_base = None
        self.feature_mode = False
        self.current_feature = []
        self.current_feature_type = "Contato"
        self.current_polygon = []
        self.current_lithology_polygon = []
        self.lithology_draw_mode = False
        self.lithology_region_pick_mode = False
        self.lithology_pick_regions = []
        self.snap_enabled = True
        self.snap_tolerance_px = 12
        self.contact_dip_config = None
        self.draw_mode = False
        self.selected_vertex = None
        self.dragging = False
        self.pan_start = None
        self.pan_limits = None
        self.project_path = None
        self.vertical_exaggeration = 1.0
        self.measurement_mode = False
        self.measurement_points = []
        self.feature_edit_mode = False
        self.lithology_edit_mode = False
        self.selected_lithology = None
        self.selected_lithology_vertex = None
        self.selected_feature = None
        self.selected_feature_vertex = None

        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        def make_tab(title, buttons, include_section=False):
            page = QWidget()
            page_layout = QVBoxLayout(page)
            grid = QGridLayout()
            items = ([QLabel('Seção ativa:'), self.section_combo] if include_section else []) + list(buttons)
            for idx, widget in enumerate(items):
                row, col = divmod(idx, 4)
                grid.addWidget(widget, row, col)
                if isinstance(widget, QPushButton):
                    widget.setMinimumHeight(36)
                    widget.setMinimumWidth(175)
                    widget.setToolTip(widget.text())
            for col in range(4): grid.setColumnStretch(col, 1)
            page_layout.addLayout(grid)
            page_layout.addStretch(1)
            self.tabs.addTab(page, title)
        self.btn_contours = QPushButton('Abrir curvas')
        self.btn_dem = QPushButton('Abrir MDE')
        self.btn_sections = QPushButton('Abrir seções')
        self.section_combo = QComboBox()
        self.section_combo.setMinimumWidth(150)
        self.btn_profile = QPushButton('Gerar perfil')
        self.btn_draw = QPushButton('Desenhar depósito')
        self.btn_finish = QPushButton('Concluir polígono')
        self.btn_undo = QPushButton('Desfazer ponto')
        self.btn_edit = QPushButton('Editar depósitos')
        self.btn_delete = QPushButton('Excluir depósito')
        self.btn_project_open = QPushButton('Abrir projeto')
        self.btn_project_save = QPushButton('Salvar projeto')
        self.btn_export = QPushButton('Exportar seção')
        self.btn_structures = QPushButton('Importar estruturas (CSV)')
        self.btn_feature = QPushButton('Desenhar contato / falha / dobra')
        self.btn_finish_feature = QPushButton('Concluir feição')
        self.btn_layout = QPushButton('Exportar prancha: todas em PDF')
        self.btn_scale = QPushButton('Escala / exagero vertical')
        self.btn_measure = QPushButton('Medir distância')
        self.btn_export_geo = QPushButton('Exportar dados vetoriais')
        self.btn_edit_features = QPushButton('Editar feição linear')
        self.btn_delete_feature = QPushButton('Excluir feição linear')
        self.btn_lithology = QPushButton('Delimitar litologias')
        self.btn_base = QPushButton('Definir base do perfil')
        self.btn_dip = QPushButton('Traçar mergulho por ângulo')
        self.btn_borehole = QPushButton('Adicionar furo no perfil')
        self.btn_borehole_csv = QPushButton('Importar furos (CSV)')
        self.btn_layout_edit = QPushButton('Editar layout / rótulos')
        self.btn_edit_boreholes = QPushButton('Editar / excluir furos')
        self.btn_edit_lithologies = QPushButton('Editar litologias')
        self.btn_lithology_vertices = QPushButton('Editar limites das litologias')
        self.btn_draw_lithology = QPushButton('Desenhar litologia manual')
        self.btn_finish_lithology = QPushButton('Concluir litologia')
        self.btn_snap = QPushButton('🧲 Imã: ativado')
        self.btn_snap.setCheckable(True)
        self.btn_snap.setChecked(True)
        self.btn_section_distances = QPushButton('Distância entre seções')
        self.btn_export_png = QPushButton('Exportar prancha em PNG')
        make_tab('Projeto', [self.btn_project_open, self.btn_project_save, self.btn_contours, self.btn_dem, self.btn_sections, self.btn_structures], True)
        make_tab('Desenho', [self.btn_profile, self.btn_draw, self.btn_feature, self.btn_lithology, self.btn_dip, self.btn_draw_lithology, self.btn_finish, self.btn_finish_feature, self.btn_finish_lithology, self.btn_undo, self.btn_base])
        make_tab('Edição', [self.btn_edit, self.btn_delete, self.btn_edit_lithologies, self.btn_lithology_vertices, self.btn_edit_features, self.btn_delete_feature, self.btn_edit_boreholes])
        make_tab('Furo/Trincheira', [self.btn_borehole, self.btn_borehole_csv, self.btn_edit_boreholes])
        make_tab('Medidas', [self.btn_measure, self.btn_section_distances, self.btn_scale])
        make_tab('Exportar', [self.btn_layout_edit, self.btn_layout, self.btn_export_png, self.btn_export, self.btn_export_geo])
        panel = QGroupBox('Painel de controle')
        panel_layout = QHBoxLayout(panel)
        for button in [self.btn_snap, self.btn_finish, self.btn_finish_lithology, self.btn_finish_feature, self.btn_delete_feature, self.btn_edit_features]: panel_layout.addWidget(button)
        layout.addWidget(panel)

        self.status = QLabel("Carregue curvas e seções. Roda = zoom; botão do meio pressionado = deslocar.")
        layout.addWidget(self.status)
        self.figure, self.ax = plt.subplots(figsize=(12, 7))
        self.canvas = FigureCanvas(self.figure)
        self.nav_toolbar = NavigationToolbar(self.canvas, self)
        panel_layout.addWidget(self.nav_toolbar)
        layout.addWidget(self.canvas, 1)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Tipo", "Nome", "Litologia/material", "Área (m²)"])
        self.table.setMaximumHeight(145)
        layout.addWidget(self.table)

        self.btn_contours.clicked.connect(self.load_contours)
        self.btn_dem.clicked.connect(self.load_dem)
        self.btn_sections.clicked.connect(self.load_sections)
        self.btn_profile.clicked.connect(self.plot_profile)
        self.section_combo.currentIndexChanged.connect(self.plot_profile)
        self.btn_draw.clicked.connect(self.start_drawing)
        self.btn_finish.clicked.connect(self.finish_polygon)
        self.btn_undo.clicked.connect(self.undo_point)
        self.btn_edit.clicked.connect(self.toggle_edit)
        self.btn_delete.clicked.connect(self.delete_deposit)
        self.btn_project_open.clicked.connect(self.open_project)
        self.btn_project_save.clicked.connect(self.save_project)
        self.btn_export.clicked.connect(self.export_section)
        self.btn_export_png.clicked.connect(self.export_section_png)
        self.btn_structures.clicked.connect(self.load_structures)
        self.btn_feature.clicked.connect(self.start_feature)
        self.btn_finish_feature.clicked.connect(self.finish_feature)
        self.btn_scale.clicked.connect(self.set_scale)
        self.btn_measure.clicked.connect(self.toggle_measurement)
        self.btn_layout.clicked.connect(self.export_all_sections)
        self.btn_export_geo.clicked.connect(self.export_vector_data)
        self.btn_edit_features.clicked.connect(self.toggle_feature_edit)
        self.btn_delete_feature.clicked.connect(self.delete_feature)
        self.btn_base.clicked.connect(self.define_profile_base)
        self.btn_lithology.clicked.connect(self.build_lithologies)
        self.btn_dip.clicked.connect(self.draw_dip_line)
        self.btn_borehole.clicked.connect(self.start_borehole)
        self.btn_borehole_csv.clicked.connect(self.load_boreholes_csv)
        self.btn_layout_edit.clicked.connect(self.edit_layout)
        self.btn_edit_boreholes.clicked.connect(self.edit_boreholes)
        self.btn_edit_lithologies.clicked.connect(self.edit_lithologies)
        self.btn_lithology_vertices.clicked.connect(self.toggle_lithology_edit)
        self.btn_draw_lithology.clicked.connect(self.start_manual_lithology)
        self.btn_finish_lithology.clicked.connect(self.finish_manual_lithology)
        self.btn_snap.toggled.connect(self.toggle_snap)
        self.btn_section_distances.clicked.connect(self.show_section_distances)
        self.canvas.mpl_connect("button_press_event", self.on_mouse_press)
        self.canvas.mpl_connect("motion_notify_event", self.on_mouse_move)
        self.canvas.mpl_connect("button_release_event", self.on_mouse_release)
        self.canvas.mpl_connect("key_press_event", self.on_key)
        self.canvas.mpl_connect("scroll_event", self.on_scroll)

        self.edit_mode = False
        self.selected_deposit = None
        self._refresh_controls()

    def _set_geosection_icon(self):
        pixmap = QPixmap(64, 64)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QBrush(QColor('#263746')))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(2, 2, 60, 60, 11, 11)
        painter.setPen(QPen(QColor('#ffffff'), 2.2))
        painter.drawLine(9, 52, 55, 52)
        painter.setPen(QPen(QColor('#69c5a1'), 3.5))
        pts = [(9, 43), (18, 35), (25, 39), (34, 20), (42, 28), (55, 12)]
        for p, q in zip(pts, pts[1:]): painter.drawLine(p[0], p[1], q[0], q[1])
        painter.end()
        self.setWindowIcon(QIcon(pixmap))
    def error(self, msg):
        QMessageBox.critical(self, "GeoSection", str(msg))

    def _refresh_controls(self):
        ready = self.contours is not None and self.sections is not None
        self.btn_profile.setEnabled(ready)
        self.btn_draw.setEnabled(self.profile is not None and not self.draw_mode)
        self.btn_finish.setEnabled(self.draw_mode)
        self.btn_finish_feature.setEnabled(self.feature_mode)
        self.btn_undo.setEnabled(self.draw_mode and bool(self.current_polygon))
        self.btn_edit.setEnabled(bool(self.deposits))
        self.btn_delete.setEnabled(bool(self.deposits))

    def load_contours(self):
        path, _ = QFileDialog.getOpenFileName(self, "Curvas de nível", "", "Shapefile (*.shp)")
        if not path:
            return
        try:
            data = gpd.read_file(path, engine="pyogrio")
            if data.empty or data.crs is None:
                raise ValueError("Arquivo vazio ou sem sistema de referência (CRS).")
            if not data.geometry.geom_type.isin(["LineString", "MultiLineString"]).all():
                raise ValueError("As curvas devem ser geometrias lineares.")
            self.contours, self.contour_path = data, path
            self.status.setText(f"Curvas: {len(data)} feições | CRS: {data.crs}")
            self._refresh_controls()
        except Exception as exc:
            self.error(exc)

    def load_dem(self):
        path, _ = QFileDialog.getOpenFileName(self, "Modelo Digital de Elevação", "",
                                               "GeoTIFF (*.tif *.tiff);;Todos os arquivos (*)")
        if not path:
            return
        try:
            import rasterio
            with rasterio.open(path) as src:
                if src.crs is None:
                    raise ValueError("O raster MDE não possui CRS definido.")
                if src.count < 1:
                    raise ValueError("O raster não possui banda de elevação.")
            self.dem_path = path
            self.status.setText(f"MDE carregado: {Path(path).name}")
        except ImportError:
            self.error("A biblioteca rasterio não está instalada. Atualize as dependências do GeoSection.")
        except Exception as exc:
            self.error(f"Falha ao carregar MDE: {exc}")

    def _profile_from_dem(self, line, step):
        import rasterio
        from pyproj import Transformer
        with rasterio.open(self.dem_path) as src:
            transformer = Transformer.from_crs(self.contours.crs, src.crs, always_xy=True)
            length = float(line.length)
            count = max(2, int(math.ceil(length / step)) + 1)
            distances = [min(i * length / (count - 1), length) for i in range(count)]
            coords = []
            for distance in distances:
                p = line.interpolate(distance)
                coords.append(transformer.transform(p.x, p.y))
            values = []
            nodata = src.nodata
            for value in src.sample(coords, indexes=1):
                z = float(value[0])
                values.append(None if (not math.isfinite(z) or (nodata is not None and z == nodata)) else z)
            valid = [(d, z) for d, z in zip(distances, values) if z is not None]
            if len(valid) < 2:
                raise ValueError("O MDE não possui pelo menos duas amostras válidas ao longo da seção.")
            return {"distance": [p[0] for p in valid], "elevation": [p[1] for p in valid],
                    "length": length,
                    "horizontal_to_m": float(self.contours.crs.axis_info[0].unit_conversion_factor)}

    def load_sections(self):
        path, _ = QFileDialog.getOpenFileName(self, "Linhas de seção", "", "Shapefile (*.shp)")
        if not path:
            return
        try:
            data = gpd.read_file(path, engine="pyogrio")
            if data.empty or data.crs is None:
                raise ValueError("Arquivo vazio ou sem CRS.")
            self.sections, self.section_path = data, path
            self.section_combo.clear()
            field = next((f for f in ("nome", "NOME", "name", "NAME", "id", "ID")
                          if f in data.columns), None)
            self.section_rows = []
            for pos, (idx, row) in enumerate(data.iterrows()):
                name = str(row[field]) if field else f"Seção {pos + 1}"
                self.section_rows.append((idx, name))
                self.section_combo.addItem(name, idx)
            self.status.setText(f"Seções: {len(data)} feições | CRS: {data.crs}")
            self._refresh_controls()
        except Exception as exc:
            self.error(exc)

    def _selected_line(self):
        if self.sections is None or self.contours is None or self.section_combo.currentIndex() < 0:
            return None
        idx = self.section_combo.currentData()
        geom = self.sections.loc[idx].geometry
        if self.sections.crs != self.contours.crs:
            geom = gpd.GeoSeries([geom], crs=self.sections.crs).to_crs(self.contours.crs).iloc[0]
        if geom.geom_type == "MultiLineString":
            geom = max(geom.geoms, key=lambda g: g.length)
        if geom.geom_type != "LineString":
            raise ValueError("A feição selecionada não é uma linha.")
        return geom

    def _elevation_field(self):
        return next((f for f in ("ELEV", "elev", "ELEVATION", "elevation", "COTA", "cota", "Z")
                     if f in self.contours.columns), None)

    def plot_profile(self):
        if self.contours is None or self.sections is None:
            return
        try:
            if not self.contours.crs.is_projected:
                raise ValueError("Use um CRS projetado (por exemplo, UTM) para gerar perfis e calcular áreas métricas.")
            line = self._selected_line()
            if self.dem_path:
                step, ok = QInputDialog.getDouble(self, "Amostragem do MDE",
                    "Intervalo entre amostras (unidade do CRS):", 1.0, 0.1, 10000.0, 1)
                if not ok:
                    return
                self.profile = self._profile_from_dem(line, step)
                self.profile["section_name"] = self.section_combo.currentText()
                self._redraw()
                self.status.setText(f"Perfil amostrado no MDE: {len(self.profile['distance'])} pontos.")
                self._refresh_controls()
                return
            field = self._elevation_field()
            if field is None:
                raise ValueError("Campo de altitude não encontrado. Campos: " +
                                 ", ".join(map(str, self.contours.columns)))
            samples = []
            for _, row in self.contours.iterrows():
                geom = row.geometry
                if geom is None or geom.is_empty:
                    continue
                inter = line.intersection(geom)
                pts = []
                if inter.is_empty:
                    continue
                if inter.geom_type == "Point":
                    pts = [inter]
                elif inter.geom_type == "MultiPoint":
                    pts = list(inter.geoms)
                elif inter.geom_type in ("LineString", "MultiLineString"):
                    geoms = [inter] if inter.geom_type == "LineString" else list(inter.geoms)
                    pts = [g.interpolate(0.5, normalized=True) for g in geoms]
                elif inter.geom_type == "GeometryCollection":
                    pts = [g for g in inter.geoms if g.geom_type == "Point"]
                try:
                    z = float(row[field])
                except (TypeError, ValueError):
                    continue
                samples.extend((line.project(p), z) for p in pts)
            if not samples:
                raise ValueError("A seção não intersectou curvas de nível.")
            samples.sort()
            clean = []
            for d, z in samples:
                if not clean or abs(d - clean[-1][0]) > 0.001:
                    clean.append((d, z))
            self.profile = {"distance": [p[0] for p in clean],
                            "elevation": [p[1] for p in clean],
                            "length": float(line.length),
                            "horizontal_to_m": float(self.contours.crs.axis_info[0].unit_conversion_factor),
                            "section_name": self.section_combo.currentText()}
            self._redraw()
            self.status.setText(f"Perfil gerado: {len(clean)} interseções. "
                                f"Extensão: {line.length:.2f} unidades do CRS.")
            self._refresh_controls()
        except Exception as exc:
            self.error(exc)

    def edit_layout(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Editar layout da seção")
        dialog.resize(760, 620)
        outer = QVBoxLayout(dialog)
        form = QFormLayout()
        title_edit = QLineEdit(self.layout_config.get("title") or (self.profile or {}).get("section_name", "Seção geológica"))
        xlabel_edit = QLineEdit(self.layout_config.get("xlabel", "Distância ao longo da seção (m)"))
        ylabel_edit = QLineEdit(self.layout_config.get("ylabel", "Elevação (m)"))
        show_deposit_name = QCheckBox("Exibir nome dos depósitos")
        show_deposit_name.setChecked(bool(self.layout_config.get("show_deposit_labels", True)))
        show_deposit_area = QCheckBox("Exibir área dos depósitos (m²)")
        show_deposit_area.setChecked(bool(self.layout_config.get("show_deposit_area", self.layout_config.get("show_area", True))))
        show_lithology_area = QCheckBox("Exibir área das litologias (m²)")
        show_lithology_area.setChecked(bool(self.layout_config.get("show_lithology_area", True)))
        show_grid = QCheckBox("Exibir grade do gráfico")
        show_grid.setChecked(bool(self.layout_config.get("show_grid", True)))
        show_lithology_labels = QCheckBox("Exibir rótulos/nomes das litologias no perfil")
        show_lithology_labels.setChecked(bool(self.layout_config.get("show_lithology_labels", True)))
        form.addRow("Título/nome do perfil:", title_edit)
        form.addRow("Rótulo do eixo horizontal:", xlabel_edit)
        form.addRow("Rótulo do eixo vertical:", ylabel_edit)
        form.addRow(show_deposit_name)
        form.addRow(show_deposit_area)
        form.addRow(show_lithology_labels)
        form.addRow(show_lithology_area)
        form.addRow(show_grid)
        outer.addLayout(form)
        outer.addWidget(QLabel("Nomes dos elementos da seção ativa (edite a coluna Nome):"))
        table = QTableWidget(0, 3)
        table.setHorizontalHeaderLabels(["Tipo", "Nome atual", "Nome"])
        entries = []
        active = self._active_section_key()
        groups = [("Depósito", self.deposits), ("Estrutura", self.structures), ("Contato/falha/dobra", self.features), ("Litologia", self.lithologies), ("Mergulho", self.dip_lines), ("Sondagem/trincheira", self.boreholes)]
        for kind, collection in groups:
            for obj in collection:
                if obj.get("section", active) != active:
                    continue
                current = obj.get("name", "")
                if not current and kind == "Estrutura":
                    current = "Estrutura " + str(len(entries)+1)
                    obj["name"] = current
                row = table.rowCount()
                table.insertRow(row)
                table.setItem(row, 0, QTableWidgetItem(kind))
                table.setItem(row, 1, QTableWidgetItem(current))
                table.setItem(row, 2, QTableWidgetItem(current))
                entries.append(obj)
        table.resizeColumnsToContents()
        outer.addWidget(table, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        outer.addWidget(buttons)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        for row, obj in enumerate(entries):
            item = table.item(row, 2)
            if item:
                obj["name"] = item.text().strip() or obj.get("name", "")
        self.layout_config = {"title": title_edit.text().strip(), "xlabel": xlabel_edit.text().strip() or "Distância ao longo da seção (m)", "ylabel": ylabel_edit.text().strip() or "Elevação (m)", "show_area": show_deposit_area.isChecked(), "show_deposit_area": show_deposit_area.isChecked(),
            "show_deposit_labels": show_deposit_name.isChecked(), "show_grid": show_grid.isChecked(),
            "show_lithology_labels": show_lithology_labels.isChecked(),
            "show_lithology_area": show_lithology_area.isChecked()}
        if self.profile:
            self.profile["section_name"] = self.layout_config["title"]
        self._redraw()
        self.status.setText("Layout e nomenclatura da seção atualizados.")
    def _active_section_key(self):
        return str(self.section_combo.currentData()) if self.section_combo.currentIndex() >= 0 else "default"

    def _redraw(self):
        self.ax.clear()
        if self.profile:
            x, y = self.profile["distance"], self.profile["elevation"]
            self.ax.plot(x, y, color="#4b6572", marker="o", linewidth=1.8,
                         label="Superfície topográfica", zorder=2)
            self.ax.set_title(self.layout_config.get("title") or self.profile.get("section_name", "Seção geológica"))
            self.ax.set_xlabel(self.layout_config.get("xlabel", "Distância ao longo da seção (m)"))
            self.ax.set_ylabel(self.layout_config.get("ylabel", "Elevação (m)"))
            if self.profile_base is not None:
                self.ax.axhline(float(self.profile_base), color="#6d4c41", linestyle="--", linewidth=1.6, label="_Base geológica", zorder=3)
            if self.layout_config.get("show_grid", True):
                self.ax.grid(True, alpha=0.25)
        active_section = self._active_section_key()
        for lith in self.lithologies:
            if lith.get("section", active_section) != active_section:
                continue
            ring = lith.get("vertices", [])
            if len(ring) >= 3:
                self.ax.add_patch(MplPolygon(ring, closed=True,
                    facecolor=lith.get("color", "#d9e6c3"), edgecolor="#444444",
                    alpha=0.48, linewidth=0.9, zorder=1))
                cx = sum(p[0] for p in ring) / len(ring)
                cy = sum(p[1] for p in ring) / len(ring)
                if self.layout_config.get("show_lithology_labels", True):
                    self.ax.text(cx, cy, lith.get("name", "Litologia"),
                                 ha="center", va="center", fontsize=8, zorder=7)
                if self.layout_config.get("show_lithology_area", True) and lith.get("show_area", True) and self.profile:
                    area_m2 = self._polygon_area_m2(ring)
                    self.ax.text(cx, cy - max(self.ax.get_ylim()[1]-self.ax.get_ylim()[0], 1)*0.035,
                                 f"Área: {area_m2:,.1f} m²",
                                 ha="center", va="top", fontsize=7, zorder=7)
        if self.lithology_region_pick_mode:
            for idx, region in enumerate(self.lithology_pick_regions, 1):
                self.ax.add_patch(MplPolygon(list(region.exterior.coords), closed=True,
                    facecolor="#90caf9", edgecolor="#1565c0", alpha=0.12,
                    linewidth=1.2, linestyle="--", zorder=0))
                rp = region.representative_point()
                self.ax.text(rp.x, rp.y, str(idx), ha="center", va="center",
                    fontsize=9, color="#0d47a1", weight="bold", zorder=8)
        if self.current_lithology_polygon:
            self.ax.plot([p[0] for p in self.current_lithology_polygon],
                         [p[1] for p in self.current_lithology_polygon],
                         color="#2e7d32", linestyle=":", marker="o", zorder=9)
        for feat in self.features:
            if feat.get("section", active_section) != active_section:
                continue
            pts = feat["vertices"]
            if len(pts) >= 2:
                is_fault = feat["type"] in ("Falha normal", "Falha inversa", "Falha")
                style = {"Contato": ("#1f77b4", "-"),
                         "Falha normal": ("#000000", "-"),
                         "Falha inversa": ("#000000", "-"),
                         "Falha": ("#000000", "-"),
                         "Eixo de dobra": ("#9467bd", "-.")}.get(feat["type"], ("#333333", "-"))
                self.ax.plot([p[0] for p in pts], [p[1] for p in pts],
                             color=style[0], linestyle=style[1], linewidth=1.5 if is_fault else 2.2, zorder=5)
                mid = pts[len(pts)//2]
                label = feat["name"]
                if feat["type"] in ("Falha normal", "Falha inversa"):
                    label = feat["type"].title() + " — " + label
                self.ax.annotate(label, mid, fontsize=8, color=style[0])
                if is_fault and len(pts) >= 2:
                    # Duas setas finas e paralelas ao plano, em lados opostos.
                    line = LineString(pts)
                    first, last = pts[0], pts[-1]
                    dx, dy = float(last[0]-first[0]), float(last[1]-first[1])
                    norm = math.hypot(dx, dy) or 1.0
                    ux, uy = dx/norm, dy/norm
                    if uy < 0:
                        ux, uy = -ux, -uy
                    tx, ty = dx/norm, dy/norm
                    nx, ny = ty, -tx
                    offset = max(line.length * 0.045, 0.8)
                    arrow_len = max(line.length * 0.20, 2.0)
                    center = line.interpolate(0.52, normalized=True)
                    rising_side = feat.get("rising_side")
                    if rising_side is None:
                        rising_side = "À direita do sentido do traçado" if feat.get("symbol_side", "À direita") == "À direita" else "À esquerda do sentido do traçado"
                    right_rises = rising_side.startswith("À direita")
                    for side_sign, rises in ((1, right_rises), (-1, not right_rises)):
                        cx = center.x + nx * offset * side_sign
                        cy = center.y + ny * offset * side_sign
                        direction = 1 if rises else -1
                        ex = cx + ux * arrow_len * direction
                        ey = cy + uy * arrow_len * direction
                        self.ax.annotate("", xy=(ex, ey), xytext=(cx, cy),
                            arrowprops={"arrowstyle": "->", "color": "#000000",
                                        "linewidth": 0.9, "mutation_scale": 9},
                            zorder=7)
        if self.current_feature:
            self.ax.plot([p[0] for p in self.current_feature],
                         [p[1] for p in self.current_feature],
                         color="#222222", linestyle=":", marker="o", zorder=8)
        for hole in self.boreholes:
            if hole.get("section", active_section) != active_section:
                continue
            top = float(hole.get("top_elevation", 0.0))
            station = float(hole.get("station", 0.0))
            width = float(hole.get("width", 2.0))
            previous = 0.0
            for layer in hole.get("layers", [])[:6]:
                bottom = float(layer.get("bottom_depth", previous))
                if bottom <= previous:
                    continue
                color = layer.get("color", "#d9e6c3")
                self.ax.add_patch(MplPolygon(
                    [[station-width/2, top-previous], [station+width/2, top-previous],
                     [station+width/2, top-bottom], [station-width/2, top-bottom]],
                    closed=True, facecolor=color, edgecolor="#333333",
                    linewidth=0.8, alpha=0.9, zorder=8))
                self.ax.text(station, top-(previous+bottom)/2,
                             layer.get("lithology", ""), ha="center", va="center",
                             fontsize=6, zorder=9, clip_on=True)
                previous = bottom
            self.ax.plot([station, station], [top, top-previous],
                         color="#222222", linewidth=0.8, zorder=9)
            self.ax.text(station, top+max(1.0, top*0.001), hole.get("name", "Furo"),
                         ha="center", va="bottom", fontsize=7, zorder=10)
        for st in self.structures:
            if st.get("section", active_section) != active_section:
                continue
            x0, z0 = st["station"], st["elevation"]
            half = st.get("half_length", 5.0)
            slope = -math.tan(math.radians(st["apparent_dip"]))
            self.ax.plot([x0-half, x0+half],
                         [z0-slope*half, z0+slope*half],
                         color="#8b1a1a", linewidth=2.0, zorder=5)
            self.ax.scatter([x0], [z0], marker="o", s=22, color="#8b1a1a", zorder=6)
            self.ax.annotate(st.get("name", f'{st["dip"]:.0f}/{st["dip_direction"]:.0f}°'),
                             (x0, z0), xytext=(4, 7), textcoords="offset points",
                             fontsize=7, color="#7a1111")
        for i, dep in enumerate(self.deposits):
            if dep.get("section", active_section) != active_section:
                continue
            coords = dep["vertices"]
            if len(coords) >= 3:
                patch = MplPolygon(coords, closed=True, facecolor=dep.get("color", "#d9a441"),
                                   edgecolor="#222222", alpha=0.48, linewidth=1.5, zorder=4)
                patch.set_label("Polígono: " + dep.get("name", ""))
                self.ax.add_patch(patch)
                cx = sum(p[0] for p in coords) / len(coords)
                cy = sum(p[1] for p in coords) / len(coords)
                if self.layout_config.get("show_deposit_labels", True):
                    self.ax.text(cx, cy, dep.get("name", f"Depósito {i+1}"),
                                 ha="center", va="center", fontsize=9, zorder=6)
                if self.layout_config.get("show_deposit_area", self.layout_config.get("show_area", True)):
                    factor = self.profile.get("horizontal_to_m", 1.0) if self.profile else 1.0
                    area_m2 = self.polygon_area(coords) * factor
                    self.ax.text(cx, cy - max(self.ax.get_ylim()[1]-self.ax.get_ylim()[0], 1)*0.035,
                                 f"Área: {area_m2:,.1f} m²",
                                 ha="center", va="top", fontsize=7, zorder=6)
                if self.edit_mode and i == self.selected_deposit:
                    self.ax.scatter([p[0] for p in coords], [p[1] for p in coords],
                                    s=35, color="#d62728", zorder=7)
        if self.current_polygon:
            xs = [p[0] for p in self.current_polygon]
            ys = [p[1] for p in self.current_polygon]
            self.ax.plot(xs, ys, "r--o", linewidth=1.4, zorder=8)
        if self.measurement_points:
            self.ax.scatter([p[0] for p in self.measurement_points],
                            [p[1] for p in self.measurement_points],
                            color="#ff7f0e", marker="x", s=55, zorder=10)
            if len(self.measurement_points) == 2:
                p1, p2 = self.measurement_points
                self.ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color="#ff7f0e", linestyle=":")
                self.ax.annotate(f"ΔX={abs(p2[0]-p1[0]):.2f} | ΔZ={abs(p2[1]-p1[1]):.2f}",
                                 ((p1[0]+p2[0])/2, (p1[1]+p2[1])/2), fontsize=8)
        if self.profile:
            legend_handles = [plt.Line2D([0], [0], color="#4b6572", marker="o", linewidth=1.8, label="Superfície topográfica")]
            active = self._active_section_key()
            seen_lithologies = set()
            for lith in self.lithologies:
                if lith.get("section", active) == active:
                    name = lith.get("name", "Litologia")
                    if name not in seen_lithologies:
                        legend_handles.append(Patch(facecolor=lith.get("color", "#d9e6c3"), edgecolor="#444444", alpha=0.65, label=name))
                        seen_lithologies.add(name)
            seen_faults = set()
            for feat in self.features:
                if feat.get("section", active) == active and feat.get("type") in ("Falha normal", "Falha inversa", "Falha"):
                    fault_name = feat.get("type", "Falha").title()
                    if fault_name not in seen_faults:
                        legend_handles.append(plt.Line2D([0], [0], color="black", linewidth=1.5, label=fault_name))
                        seen_faults.add(fault_name)
            if any(dep.get("section", active) == active for dep in self.deposits):
                legend_handles.append(Patch(facecolor="#d9a441", edgecolor="#222222", alpha=0.55, label="Depósito"))
            self.ax.legend(handles=legend_handles, loc="best", fontsize=8)
            xmin, xmax = self.ax.get_xlim()
            ymin, ymax = self.ax.get_ylim()
            bar_x = xmin + (xmax-xmin)*0.06
            bar_y = ymin + (ymax-ymin)*0.07
            bar_len = (xmax-xmin)*0.18
            self.ax.plot([bar_x, bar_x+bar_len], [bar_y, bar_y],
                         color="black", linewidth=2.5, zorder=9)
            self.ax.text(bar_x+bar_len/2, bar_y+(ymax-ymin)*0.025,
                         f'{bar_len*self.profile.get("horizontal_to_m",1.0):.0f} m',
                         ha="center", fontsize=8)
            if self.vertical_exaggeration > 0:
                self.ax.set_aspect(1.0 / self.vertical_exaggeration, adjustable="datalim")
        self.figure.tight_layout()
        self.canvas.draw_idle()
        self._update_table()

    def start_drawing(self):
        if not self.profile:
            self.error("Gere o perfil topográfico antes de desenhar.")
            return
        self.draw_mode = True
        self.edit_mode = False
        self.feature_edit_mode = False
        self.current_polygon = []
        self.status.setText("Desenho ativo: clique na seção para adicionar vértices; conclua o polígono.")
        self._refresh_controls()

    def start_borehole(self):
        if not self.profile:
            self.error("Gere o perfil topográfico antes de cadastrar furos.")
            return
        self.borehole_draw_mode = True
        self.status.setText("Clique na posição do furo ao longo do perfil.")

    def _create_borehole_at_station(self, station):
        top = self._interpolate_profile(station)
        if top is None:
            self.error("A posição selecionada está fora do trecho interpolado do perfil.")
            return
        name, ok = QInputDialog.getText(self, "Identificação do furo", "Nome/identificação:")
        if not ok:
            return
        count, ok = QInputDialog.getInt(self, "Camadas", "Quantidade de camadas (máximo 6):", 3, 1, 6)
        if not ok:
            return
        layers = []
        previous = 0.0
        palette = ["#d9e6c3", "#e6d5b8", "#c8d9e8", "#e8c8c8", "#d8c8e8", "#d8d8a8"]
        for i in range(count):
            lith, ok = QInputDialog.getText(self, f"Camada {i+1}", "Descrição litológica:")
            if not ok:
                return
            depth, ok = QInputDialog.getDouble(
                self, f"Camada {i+1}", "Profundidade acumulada até a base (m):",
                previous + 1.0, previous + 0.001, 10000.0, 2)
            if not ok:
                return
            color = QColorDialog.getColor(QColor(palette[i]), self, f"Cor da camada {i+1}")
            layers.append({"lithology": lith.strip() or f"Camada {i+1}",
                           "bottom_depth": depth,
                           "color": color.name() if color.isValid() else palette[i]})
            previous = depth
        self.boreholes.append({"name": name.strip() or f"Furo {len(self.boreholes)+1}",
            "type": "Sondagem", "station": float(station), "top_elevation": float(top),
            "section": self._active_section_key(), "width": 2.0, "layers": layers})
        self._redraw()
        self.status.setText(f"Furo {self.boreholes[-1]['name']} cadastrado no perfil.")

    def load_boreholes_csv(self):
        if self.contours is None or self.sections is None or self.profile is None:
            self.error("Carregue os dados e gere o perfil antes de importar furos.")
            return
        path, _ = QFileDialog.getOpenFileName(self, "Importar furos e trincheiras", "",
                                               "CSV (*.csv *.txt);;Todos os arquivos (*)")
        if not path:
            return
        try:
            line = self._selected_line()
            tolerance, ok = QInputDialog.getDouble(
                self, "Tolerância espacial", "Distância máxima do ponto à linha (m):",
                50.0, 0.1, 10000.0, 1)
            if not ok:
                return
            palette = ["#d9e6c3", "#e6d5b8", "#c8d9e8", "#e8c8c8", "#d8c8e8", "#d8d8a8"]
            imported, skipped = [], 0
            with open(path, "r", encoding="utf-8-sig", newline="") as stream:
                sample = stream.read(4096)
                stream.seek(0)
                try:
                    dialect = csv.Sniffer().sniff(sample, delimiters=",;\\t")
                except csv.Error:
                    dialect = csv.excel
                reader = csv.DictReader(stream, dialect=dialect)
                if not reader.fieldnames:
                    raise ValueError("CSV sem cabeçalho.")
                headers = reader.fieldnames
                fx = self._find_field(headers, ["x", "easting", "este", "coord_x"])
                fy = self._find_field(headers, ["y", "northing", "norte", "coord_y"])
                fid = self._find_field(headers, ["id", "nome", "name", "identificacao"])
                ftype = self._find_field(headers, ["tipo", "type"])
                if not fx or not fy:
                    raise ValueError("O CSV deve conter colunas X e Y no mesmo CRS dos arquivos de curvas/seção.")
                for row in reader:
                    try:
                        x, y = float(row[fx]), float(row[fy])
                        point = Point(x, y)
                        if line.distance(point) > tolerance:
                            skipped += 1
                            continue
                        station = float(line.project(point))
                        top = self._interpolate_profile(station)
                        if top is None:
                            skipped += 1
                            continue
                        layers, previous = [], 0.0
                        for i in range(1, 7):
                            fl = self._find_field(headers, [f"lito{i}", f"litologia{i}", f"layer{i}"])
                            fd = self._find_field(headers, [f"prof{i}", f"profundidade{i}", f"depth{i}"])
                            if not fl or not fd or not row.get(fl) or not row.get(fd):
                                continue
                            bottom = float(str(row[fd]).replace(",", "."))
                            if bottom <= previous:
                                raise ValueError(f"Profundidades acumuladas inválidas no registro {row.get(fid, '')}.")
                            layers.append({"lithology": row[fl].strip(), "bottom_depth": bottom,
                                           "color": palette[i-1]})
                            previous = bottom
                        if not layers:
                            raise ValueError("Nenhuma camada encontrada. Use LITO1/PROF1 até LITO6/PROF6.")
                        imported.append({"name": row.get(fid, "").strip() or f"Furo {len(imported)+1}",
                            "type": row.get(ftype, "Sondagem") if ftype else "Sondagem",
                            "source_x": x, "source_y": y, "station": station,
                            "top_elevation": float(top), "section": self._active_section_key(),
                            "width": 2.0, "layers": layers})
                    except (TypeError, ValueError, KeyError):
                        skipped += 1
            if not imported:
                raise ValueError("Nenhum furo válido foi importado. Confira coordenadas, CRS e colunas.")
            self.boreholes.extend(imported)
            self._redraw()
            self.status.setText(f"{len(imported)} furos importados; {skipped} registros ignorados.")
        except Exception as exc:
            self.error(f"Falha ao importar furos: {exc}")

    def on_mouse_press(self, event):
        if event.inaxes != self.ax:
            return
        if event.button == MouseButton.MIDDLE:
            self.pan_start = (event.x, event.y)
            self.pan_limits = (self.ax.get_xlim(), self.ax.get_ylim())
            return
        if event.xdata is None or event.ydata is None:
            return
        point = (float(event.xdata), float(event.ydata))
        if self.lithology_region_pick_mode and event.button == MouseButton.RIGHT:
            self._assign_lithology_region(point)
            return
        if self.borehole_draw_mode and event.button == MouseButton.LEFT:
            self._create_borehole_at_station(point[0])
            self.borehole_draw_mode = False
            return
        if self.draw_mode and event.button == MouseButton.LEFT:
            point = self._snap_point(point)
            self.current_polygon.append(point)
            self._redraw()
            return
        if getattr(self, "dip_draw_mode", False) and event.button == MouseButton.LEFT:
            point = self._snap_point(point)
            angle, direction, length = self.dip_draw_config
            dx = length if direction == "Para a direita" else -length
            dz = -math.tan(math.radians(angle)) * length
            label, ok = QInputDialog.getText(self, "Identificação da camada",
                                              "Nome/identificação da camada:")
            if ok:
                self.features.append({"type": "Contato", "section": self._active_section_key(),
                    "name": label.strip() or f"Mergulho {angle:.1f}°",
                    "vertices": [[point[0], point[1]], [point[0]+dx, point[1]+dz]],
                    "dip_angle": angle})
            self.dip_draw_mode = False
            self._redraw()
            self._refresh_controls()
            return
        if self.feature_mode and event.button == MouseButton.LEFT:
            point = self._snap_point(point)
            if self.current_feature_type == "Contato" and self.contact_dip_config:
                angle, direction, length = self.contact_dip_config
                dx = length if direction == "Para a direita" else -length
                dz = -math.tan(math.radians(angle)) * length
                label, ok = QInputDialog.getText(self, "Identificação do contato", "Nome/identificação:")
                if ok:
                    self.features.append({"type":"Contato","section":self._active_section_key(),
                        "name":label.strip() or f"Contato {angle:.1f}°",
                        "vertices":[[point[0],point[1]],[point[0]+dx,point[1]+dz]],"dip_angle":angle})
                self.contact_dip_config = None
                self.feature_mode = False
                self._redraw()
                self._refresh_controls()
                return
            self.current_feature.append(point)
            self._redraw()
            return
        if self.measurement_mode and event.button == MouseButton.LEFT:
            self.measurement_points.append(point)
            if len(self.measurement_points) > 2:
                self.measurement_points = [point]
            self._redraw()
            if len(self.measurement_points) == 2:
                p1, p2 = self.measurement_points
                self.status.setText(f"ΔX={abs(p2[0]-p1[0]):.2f}; ΔZ={abs(p2[1]-p1[1]):.2f}; "
                                    f"distância no plano={math.hypot(p2[0]-p1[0], p2[1]-p1[1]):.2f}")
            return
        if self.lithology_draw_mode and event.button == MouseButton.LEFT:
            self.current_lithology_polygon.append(self._snap_point(point))
            self._redraw()
            return
        if self.lithology_edit_mode and event.button == MouseButton.LEFT:
            self._pick_lithology_vertex(point)
            return
        if self.feature_edit_mode and event.button == MouseButton.LEFT:
            self._pick_feature_vertex(point)
            return
        if self.edit_mode and event.button == MouseButton.LEFT:
            self._pick_vertex(point)

    def on_scroll(self, event):
        if event.inaxes != self.ax or event.xdata is None or event.ydata is None:
            return
        factor = 0.8 if event.button == "up" else 1.25
        xlim, ylim = self.ax.get_xlim(), self.ax.get_ylim()
        x, y = float(event.xdata), float(event.ydata)
        self.ax.set_xlim(x - (x-xlim[0])*factor, x + (xlim[1]-x)*factor)
        self.ax.set_ylim(y - (y-ylim[0])*factor, y + (ylim[1]-y)*factor)
        self.canvas.draw_idle()

    def _pick_vertex(self, point):
        if not self.deposits:
            return
        if self.selected_deposit is None:
            self.selected_deposit = len(self.deposits) - 1
        vertices = self.deposits[self.selected_deposit]["vertices"]
        if not vertices:
            return
        distances = [((p[0]-point[0])**2 + (p[1]-point[1])**2, j)
                     for j, p in enumerate(vertices)]
        dist, idx = min(distances)
        xspan = max(self.ax.get_xlim()[1]-self.ax.get_xlim()[0], 1)
        yspan = max(self.ax.get_ylim()[1]-self.ax.get_ylim()[0], 1)
        tolerance = (0.025*xspan)**2 + (0.025*yspan)**2
        if dist <= tolerance:
            self.selected_vertex = idx
            self.dragging = True

    def on_mouse_move(self, event):
        if self.pan_start is not None and self.pan_limits is not None:
            dx, dy = event.x - self.pan_start[0], event.y - self.pan_start[1]
            bbox = self.ax.get_window_extent()
            xlim, ylim = self.pan_limits
            sx = (xlim[1] - xlim[0]) / max(bbox.width, 1)
            sy = (ylim[1] - ylim[0]) / max(bbox.height, 1)
            self.ax.set_xlim(xlim[0] - dx*sx, xlim[1] - dx*sx)
            self.ax.set_ylim(ylim[0] + dy*sy, ylim[1] + dy*sy)
            self.canvas.draw_idle()
            return
        if not self.dragging or event.inaxes != self.ax or event.xdata is None or event.ydata is None:
            return
        if self.lithology_edit_mode:
            if self.selected_lithology is None or self.selected_lithology_vertex is None:
                return
            self.lithologies[self.selected_lithology]["vertices"][self.selected_lithology_vertex] = (float(event.xdata), float(event.ydata))
            self._redraw()
            return
        if self.feature_edit_mode:
            if self.selected_feature is None or self.selected_feature_vertex is None:
                return
            self.features[self.selected_feature]["vertices"][self.selected_feature_vertex] = (
                float(event.xdata), float(event.ydata))
            self._redraw()
            return
        if self.selected_deposit is None or self.selected_vertex is None:
            return
        self.deposits[self.selected_deposit]["vertices"][self.selected_vertex] = (
            float(event.xdata), float(event.ydata))
        self._redraw()

    def on_mouse_release(self, event):
        if event.button == MouseButton.MIDDLE:
            self.pan_start = None
            self.pan_limits = None
        if self.dragging:
            self.dragging = False
            self.selected_vertex = None
            self.selected_feature_vertex = None
            self.selected_lithology_vertex = None
            self._redraw()

    def finish_polygon(self):
        if len(self.current_polygon) < 3:
            self.error("Um polígono precisa de pelo menos três vértices.")
            return
        category, ok = QInputDialog.getItem(self, "Classe do polígono", "Tipo de objeto:", ["Depósito", "Unidade litológica", "Corpo mineralizado"], 0, False)
        if not ok:
            return
        name, ok = QInputDialog.getText(self, "Identificação", "Nome/identificação:")
        if not ok:
            return
        name = name.strip() or f"Depósito {len(self.deposits)+1}"
        lith, ok = QInputDialog.getText(self, "Material", "Litologia/material (opcional):")
        if not ok:
            lith = ""
        color = QColorDialog.getColor(QColor("#d9a441"), self, "Cor do depósito")
        self.deposits.append({"name": name, "category": category, "lithology": lith, "section": self._active_section_key(),
                              "color": color.name() if color.isValid() else "#d9a441",
                              "vertices": [list(p) for p in self.current_polygon]})
        self.current_polygon = []
        self.draw_mode = False
        self.selected_deposit = len(self.deposits) - 1
        self._redraw()
        self.status.setText(f"{name} adicionado à seção.")
        self._refresh_controls()

    def undo_point(self):
        if self.current_polygon:
            self.current_polygon.pop()
            self._redraw()
        self._refresh_controls()

    def toggle_edit(self):
        if self.edit_mode:
            self.edit_mode = False
            self.selected_deposit = None
            self.status.setText("Edição de depósitos desativada.")
            self._redraw()
            return
        if not self.deposits:
            return
        active = self._active_section_key()
        indices = [i for i, d in enumerate(self.deposits) if d.get("section", active) == active]
        if not indices:
            self.error("Não há depósitos cadastrados nesta seção.")
            return
        labels = [f'{self.deposits[i]["name"]} — {self.deposits[i].get("lithology", "")}' for i in indices]
        choice, ok = QInputDialog.getItem(self, "Editar depósito", "Selecione o depósito:", labels, 0, False)
        if not ok:
            return
        self.selected_deposit = indices[labels.index(choice)]
        self.edit_mode = True
        self.feature_edit_mode = False
        self.draw_mode = False
        self.status.setText("Edição de vértices ativa: arraste os pontos vermelhos. Clique novamente para sair.")
        self._redraw()

    def delete_deposit(self):
        if not self.deposits:
            return
        active = self._active_section_key()
        indices = [i for i, d in enumerate(self.deposits) if d.get("section", active) == active]
        labels = [f'{self.deposits[i]["name"]} — {self.deposits[i].get("lithology","")}' for i in indices]
        choice, ok = QInputDialog.getItem(self, "Excluir depósito", "Selecione:", labels, 0, False)
        if ok:
            self.deposits.pop(indices[labels.index(choice)])
            self.selected_deposit = len(self.deposits)-1 if self.deposits else None
            self._redraw()
            self._refresh_controls()

    def start_feature(self):
        if not self.profile:
            self.error("Gere o perfil topográfico antes de desenhar feições.")
            return
        kind, ok = QInputDialog.getItem(self, "Tipo de feição",
                                        "Selecione o elemento geológico:",
                                        ["Contato", "Falha", "Eixo de dobra"], 0, False)
        if not ok:
            return
        if kind == "Falha":
            fault_type, accepted = QInputDialog.getItem(self, "Classificação da falha", "Tipo de falha:", ["Normal", "Inversa"], 0, False)
            if not accepted: return
            kind = "Falha " + fault_type.lower()
            side_label = "bloco abatido" if fault_type == "Normal" else "bloco elevado"
            side, accepted = QInputDialog.getItem(self, "Lado do símbolo cartográfico",
                "Indique o lado do " + side_label + " em relação ao sentido do traçado:",
                ["À direita", "À esquerda"], 0, False)
            if not accepted: return
            self.current_fault_side = side
        self.current_feature_type = kind
        self.contact_dip_config = None
        if kind == "Contato":
            mode, accepted = QInputDialog.getItem(self, "Método de desenho do contato",
                "Como deseja traçar o contato?", ["Desenho livre por vértices", "Traçar por ângulo de mergulho"], 0, False)
            if not accepted:
                return
            if mode == "Traçar por ângulo de mergulho":
                angle, ok = QInputDialog.getDouble(self, "Mergulho do contato", "Ângulo aparente (graus):", 30.0, 0.0, 89.9, 1)
                if not ok: return
                direction, ok = QInputDialog.getItem(self, "Sentido do mergulho", "Sentido no perfil:", ["Para a direita", "Para a esquerda"], 0, False)
                if not ok: return
                length, ok = QInputDialog.getDouble(self, "Extensão do contato", "Comprimento horizontal (unidade do CRS):", 30.0, 0.1, 100000, 1)
                if not ok: return
                self.contact_dip_config = (angle, direction, length)
        self.current_feature = []
        self.feature_mode = True
        self.draw_mode = False
        self.edit_mode = False
        self.feature_edit_mode = False
        self.status.setText(f"Desenho de {kind}: clique para adicionar pontos e conclua a feição.")
        self._refresh_controls()

    def finish_feature(self):
        if len(self.current_feature) < 2:
            self.error("Uma feição linear precisa de pelo menos dois pontos.")
            return
        rising_side = None
        if self.current_feature_type in ("Falha normal", "Falha inversa"):
            rising_side, accepted = QInputDialog.getItem(
                self, "Movimento dos blocos",
                "Indique qual lado da linha sobe (o lado oposto desce):",
                ["À direita do sentido do traçado", "À esquerda do sentido do traçado"], 0, False)
            if not accepted:
                return
        name, ok = QInputDialog.getText(self, "Identificação", "Nome/rótulo da feição:")
        if not ok:
            return
        self.features.append({"type": self.current_feature_type, "section": self._active_section_key(),
                              "name": name.strip() or self.current_feature_type,
                              "vertices": [list(p) for p in self.current_feature],
                              "rising_side": rising_side})
        self.current_feature = []
        self.feature_mode = False
        self._redraw()
        self.status.setText(f"Feição {self.current_feature_type} adicionada.")
        self._refresh_controls()


    def start_manual_lithology(self):
        if not self.profile:
            self.error("Gere o perfil topográfico antes de desenhar litologias.")
            return
        active = self._active_section_key()
        if sum(1 for l in self.lithologies if l.get("section", active) == active) >= 6:
            self.error("O limite de seis litologias por seção foi atingido.")
            return
        self.lithology_draw_mode = True
        self.current_lithology_polygon = []
        self.draw_mode = self.feature_mode = self.edit_mode = self.feature_edit_mode = self.lithology_edit_mode = False
        self.status.setText("Desenho manual de litologia: clique para inserir vértices e use Concluir litologia.")

    def finish_manual_lithology(self):
        if len(self.current_lithology_polygon) < 3:
            self.error("A litologia precisa de pelo menos três vértices.")
            return
        name, ok = QInputDialog.getText(self, "Identificar litologia", "Nome da litologia:")
        if not ok: return
        name = name.strip() or f"Litologia {len(self.lithologies)+1}"
        color = QColorDialog.getColor(QColor("#d9e6c3"), self, f"Cor de {name}")
        vertices = [[float(x), float(y)] for x, y in self.current_lithology_polygon]
        self.lithologies.append({"section":self._active_section_key(), "name":name,
            "color":color.name() if color.isValid() else "#d9e6c3", "vertices":vertices})
        self.current_lithology_polygon = []
        self.lithology_draw_mode = False
        self._redraw()
        self.status.setText(f"Litologia {name} criada. Área: {self._polygon_area_m2(vertices):,.2f} m².")

    def toggle_snap(self, enabled):
        self.snap_enabled = bool(enabled)
        self.btn_snap.setText("Imã: ativado" if enabled else "Imã: desativado")

    def _snap_point(self, point):
        if not self.snap_enabled: return point
        active = self._active_section_key()
        candidates = []
        for group in (self.deposits, self.features, self.lithologies):
            for item in group:
                if item.get("section", active) == active:
                    candidates.extend(tuple(v) for v in item.get("vertices", []))
        if self.profile:
            candidates.extend((float(x), float(z)) for x, z in zip(self.profile.get("distance", []), self.profile.get("elevation", [])))
        for hole in self.boreholes:
            if hole.get("section", active) == active:
                candidates.append((float(hole.get("station", 0.0)), float(hole.get("top_elevation", 0.0))))
        for st in self.structures:
            if st.get("section", active) == active:
                candidates.append((float(st.get("station", 0.0)), float(st.get("elevation", 0.0))))
        if not candidates: return point
        px, py = self.ax.transData.transform(point)
        best, best_dist = None, float("inf")
        for candidate in candidates:
            cx, cy = self.ax.transData.transform(candidate)
            dist = math.hypot(px-cx, py-cy)
            if dist < best_dist: best, best_dist = candidate, dist
        return tuple(best) if best is not None and best_dist <= self.snap_tolerance_px else point

    def _polygon_area_m2(self, vertices):
        factor = (self.profile or {}).get("horizontal_to_m", 1.0)
        return self.polygon_area(vertices) * factor

    def show_section_distances(self):
        if self.sections is None or self.contours is None:
            self.error("Carregue as linhas de seção antes de calcular as distâncias.")
            return
        try:
            data = self.sections.to_crs(self.contours.crs) if self.sections.crs != self.contours.crs else self.sections
            if not self.contours.crs.is_projected:
                raise ValueError("Use um CRS projetado para obter distâncias métricas.")
            geoms = []
            for pos, (_, row) in enumerate(data.iterrows()):
                geom = row.geometry
                if geom.geom_type == "MultiLineString": geom = unary_union(geom)
                name = str(row.get("nome", row.get("NOME", row.get("name", f"Seção {pos+1}"))))
                geoms.append((name, geom))
            dialog = QDialog(self)
            dialog.setWindowTitle("Distâncias entre seções")
            dialog.resize(650, 420)
            layout = QVBoxLayout(dialog)
            table = QTableWidget(0, 3)
            table.setHorizontalHeaderLabels(["Seção 1", "Seção 2", "Distância mínima (m)"])
            for i in range(len(geoms)):
                for j in range(i+1, len(geoms)):
                    a, b = geoms[i], geoms[j]
                    row = table.rowCount()
                    table.insertRow(row)
                    for col, val in enumerate([a[0], b[0], f"{a[1].distance(b[1]) * float(self.contours.crs.axis_info[0].unit_conversion_factor):,.2f}"]):
                        table.setItem(row, col, QTableWidgetItem(val))
            layout.addWidget(table)
            buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
            buttons.rejected.connect(dialog.reject)
            layout.addWidget(buttons)
            dialog.exec()
        except Exception as exc:
            self.error(f"Falha ao calcular distâncias entre seções: {exc}")

    def define_profile_base(self):
        if not self.profile:
            self.error("Gere o perfil topográfico antes de definir a base.")
            return
        default_z = min(self.profile["elevation"]) - 20
        value, ok = QInputDialog.getDouble(self, "Base do perfil",
            "Elevação da base geológica (m):", default_z, -10000, 100000, 2)
        if ok:
            self.profile_base = float(value)
            self.status.setText(f"Base do perfil definida em {value:.2f} m.")
            self._redraw()

    def build_lithologies(self):
        """Prepara regiões fechadas; cada região é cadastrada com clique direito."""
        if not self.profile:
            self.error("Gere o perfil topográfico antes de delimitar litologias.")
            return
        if self.profile_base is None:
            self.error("Defina primeiro a base do perfil.")
            return
        active = self._active_section_key()
        existing = sum(1 for lith in self.lithologies if lith.get("section", active) == active)
        if existing >= 6:
            self.error("O limite de seis litologias por seção foi atingido.")
            return
        contacts = [f for f in self.features
                    if f.get("section", active) == active and f.get("type") == "Contato"
                    and "dip_angle" not in f]
        top_coords = list(zip(self.profile["distance"], self.profile["elevation"]))
        if len(top_coords) < 2:
            self.error("O perfil topográfico não possui pontos suficientes.")
            return
        x0, x1 = min(self.profile["distance"]), max(self.profile["distance"])
        top = LineString(top_coords)
        base = LineString([(x0, self.profile_base), (x1, self.profile_base)])
        left_wall = LineString([(x0, self.profile_base), top_coords[0]])
        right_wall = LineString([top_coords[-1], (x1, self.profile_base)])
        boundaries = [top, base, left_wall, right_wall]
        for feat in contacts:
            pts = feat.get("vertices", [])
            if len(pts) >= 2:
                boundaries.append(LineString(pts))
        try:
            regions = list(polygonize(unary_union(boundaries)))
            regions = [p for p in regions if p.area > 0.01
                       and p.representative_point().y >= self.profile_base - 1e-6]
            if not regions:
                raise ValueError("Não foi possível fechar regiões. Os contatos devem conectar a topografia, outros contatos ou a base.")
            self.lithology_pick_regions = regions
            self.lithology_region_pick_mode = True
            self.lithology_draw_mode = self.draw_mode = self.feature_mode = False
            self.status.setText(
                f"{len(regions)} regiões fechadas identificadas. Clique com o BOTÃO DIREITO dentro de cada região para cadastrar sua litologia; pressione Esc para sair.")
            self._redraw()
        except Exception as exc:
            self.error(f"Falha ao preparar regiões litológicas: {exc}")

    def _assign_lithology_region(self, point):
        active = self._active_section_key()
        if sum(1 for lith in self.lithologies if lith.get("section", active) == active) >= 6:
            self.lithology_region_pick_mode = False
            self.error("O limite de seis litologias por seção foi atingido.")
            self._redraw()
            return
        selected = next((poly for poly in self.lithology_pick_regions
                         if poly.buffer(1e-9).covers(Point(point))), None)
        if selected is None:
            self.status.setText("Clique dentro de uma região fechada entre topografia, base e contatos.")
            return
        for lith in self.lithologies:
            if lith.get("section", active) != active:
                continue
            try:
                if Polygon(lith.get("vertices", [])).symmetric_difference(selected).area < 1e-6:
                    self.status.setText(f"A região já foi cadastrada como {lith.get('name', 'Litologia')}.")
                    return
            except Exception:
                pass
        number = sum(1 for lith in self.lithologies if lith.get("section", active) == active) + 1
        name, ok = QInputDialog.getText(self, "Identificar litologia", f"Nome da litologia {number}:")
        if not ok:
            return
        name = name.strip() or f"Litologia {number}"
        color = QColorDialog.getColor(QColor("#d9e6c3"), self, f"Cor de {name}")
        vertices = [[float(x), float(y)] for x, y in list(selected.exterior.coords)[:-1]]
        self.lithologies.append({"section": active, "name": name,
            "color": color.name() if color.isValid() else "#d9e6c3", "vertices": vertices})
        self.status.setText(f"Litologia {name} cadastrada. Área: {self._polygon_area_m2(vertices):,.2f} m². Clique com o botão direito em outra região ou pressione Esc.")
        self._redraw()

    def draw_dip_line(self):
        if not self.profile:
            self.error("Gere o perfil antes de traçar linhas de mergulho.")
            return
        angle, ok = QInputDialog.getDouble(self, "Mergulho da camada",
            "Ângulo de mergulho aparente (graus):", 30.0, 0.0, 89.9, 1)
        if not ok:
            return
        direction, ok = QInputDialog.getItem(self, "Sentido do mergulho",
            "Sentido no perfil:", ["Para a direita", "Para a esquerda"], 0, False)
        if not ok:
            return
        length, ok = QInputDialog.getDouble(self, "Extensão da linha",
            "Comprimento horizontal da linha (unidade do CRS):", 30.0, 0.1, 100000, 1)
        if not ok:
            return
        self.dip_draw_config = (angle, direction, length)
        self.dip_draw_mode = True
        self.status.setText("Clique no ponto de origem da camada para traçar o mergulho.")
        

    def _pick_lithology_vertex(self, point):
        active = self._active_section_key()
        candidates = []
        for li, lith in enumerate(self.lithologies):
            if lith.get("section", active) != active:
                continue
            for vi, vertex in enumerate(lith.get("vertices", [])):
                dist = (vertex[0]-point[0])**2 + (vertex[1]-point[1])**2
                candidates.append((dist, li, vi))
        if not candidates:
            return
        dist, li, vi = min(candidates)
        xspan = max(self.ax.get_xlim()[1]-self.ax.get_xlim()[0], 1)
        yspan = max(self.ax.get_ylim()[1]-self.ax.get_ylim()[0], 1)
        if dist <= (0.025*xspan)**2 + (0.025*yspan)**2:
            self.selected_lithology, self.selected_lithology_vertex = li, vi
            self.dragging = True

    def toggle_lithology_edit(self):
        if not any(l.get("section", self._active_section_key()) == self._active_section_key()
                   for l in self.lithologies):
            self.error("Não há litologias nesta seção.")
            return
        self.lithology_edit_mode = not self.lithology_edit_mode
        self.feature_edit_mode = self.edit_mode = self.draw_mode = False
        self.selected_lithology = None
        self.status.setText("Edição dos limites ativa: arraste os vértices da litologia. Clique novamente para sair."
                            if self.lithology_edit_mode else "Edição dos limites desativada.")
        self._redraw()

    def edit_boreholes(self):
        active = self._active_section_key()
        indices = [i for i, h in enumerate(self.boreholes) if h.get("section", active) == active]
        if not indices:
            self.error("Não há furos cadastrados nesta seção.")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Editar dados dos furos e trincheiras")
        dialog.resize(760, 560)
        outer = QVBoxLayout(dialog)
        selector = QComboBox()
        for i in indices:
            selector.addItem(self.boreholes[i].get("name", f"Furo {i+1}"), i)
        outer.addWidget(QLabel("Furo:"))
        outer.addWidget(selector)
        form = QFormLayout()
        name_edit, type_edit = QLineEdit(), QLineEdit()
        station_edit, top_edit, width_edit = QLineEdit(), QLineEdit(), QLineEdit()
        for label, widget in [("Identificação", name_edit), ("Tipo", type_edit),
                              ("Estaca/distância no perfil", station_edit),
                              ("Cota do topo (m)", top_edit), ("Largura gráfica", width_edit)]:
            form.addRow(label, widget)
        outer.addLayout(form)
        outer.addWidget(QLabel("Camadas (profundidade acumulada até a base):"))
        layers = QTableWidget(0, 3)
        layers.setHorizontalHeaderLabels(["Litologia/descrição", "Profundidade final (m)", "Cor"])
        outer.addWidget(layers, 1)
        row_buttons = QHBoxLayout()
        add_layer, remove_layer = QPushButton("Adicionar camada"), QPushButton("Remover camada")
        row_buttons.addWidget(add_layer); row_buttons.addWidget(remove_layer)
        outer.addLayout(row_buttons)
        def load_selected():
            hole = self.boreholes[selector.currentData()]
            name_edit.setText(str(hole.get("name", "")))
            type_edit.setText(str(hole.get("type", "Sondagem")))
            station_edit.setText(str(hole.get("station", 0)))
            top_edit.setText(str(hole.get("top_elevation", 0)))
            width_edit.setText(str(hole.get("width", 2)))
            layers.setRowCount(0)
            for layer in hole.get("layers", [])[:6]:
                row = layers.rowCount(); layers.insertRow(row)
                for col, value in enumerate([layer.get("lithology", ""), layer.get("bottom_depth", ""),
                                             layer.get("color", "#d9e6c3")]):
                    layers.setItem(row, col, QTableWidgetItem(str(value)))
        def add_row():
            if layers.rowCount() >= 6:
                QMessageBox.warning(dialog, "Limite", "Cada furo pode conter no máximo seis camadas.")
                return
            row = layers.rowCount(); layers.insertRow(row)
            for col, value in enumerate(["Nova camada", "", "#d9e6c3"]):
                layers.setItem(row, col, QTableWidgetItem(value))
        def remove_row():
            if layers.currentRow() >= 0:
                layers.removeRow(layers.currentRow())
        selector.currentIndexChanged.connect(load_selected)
        add_layer.clicked.connect(add_row); remove_layer.clicked.connect(remove_row)
        load_selected()
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        delete_btn = QPushButton("Excluir este furo")
        buttons.addButton(delete_btn, QDialogButtonBox.ButtonRole.DestructiveRole)
        buttons.accepted.connect(dialog.accept); buttons.rejected.connect(dialog.reject)
        outer.addWidget(buttons)
        def delete_current():
            idx = selector.currentData()
            if QMessageBox.question(dialog, "Confirmar exclusão", "Excluir o furo selecionado?") == QMessageBox.StandardButton.Yes:
                self.boreholes.pop(idx)
                selector.setItemData(selector.currentIndex(), -1)
                dialog.accept()
                self._redraw()
        delete_btn.clicked.connect(delete_current)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            # If deletion already occurred, the selected object no longer exists.
            idx = selector.currentData()
            if idx is not None and idx >= 0 and idx < len(self.boreholes):
                hole = self.boreholes[idx]
                try:
                    station, top, width = float(station_edit.text()), float(top_edit.text()), float(width_edit.text())
                    parsed = []
                    previous = 0.0
                    for row in range(layers.rowCount()):
                        lith = layers.item(row, 0).text().strip() if layers.item(row, 0) else ""
                        depth = float(layers.item(row, 1).text().replace(",", ".")) if layers.item(row, 1) else 0
                        color = layers.item(row, 2).text().strip() if layers.item(row, 2) else "#d9e6c3"
                        if not lith or depth <= previous:
                            raise ValueError("Preencha a litologia e informe profundidades acumuladas crescentes.")
                        parsed.append({"lithology": lith, "bottom_depth": depth, "color": color or "#d9e6c3"})
                        previous = depth
                    if not 0 <= station <= float(self.profile.get("length", station)):
                        raise ValueError("A posição do furo deve estar dentro da extensão do perfil.")
                    hole.update({"name": name_edit.text().strip() or "Furo", "type": type_edit.text().strip() or "Sondagem",
                                 "station": station, "top_elevation": top, "width": width, "layers": parsed})
                except Exception as exc:
                    self.error(f"Dados do furo não foram salvos: {exc}")
            self._redraw()

    def edit_lithologies(self):
        active = self._active_section_key()
        indices = [i for i, l in enumerate(self.lithologies) if l.get("section", active) == active]
        if not indices:
            self.error("Não há litologias cadastradas nesta seção.")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Editar litologias e limites")
        dialog.resize(760, 460)
        outer = QVBoxLayout(dialog)
        table = QTableWidget(len(indices), 4)
        table.setHorizontalHeaderLabels(["Nome", "Cor (hexadecimal)", "Vértices", "Exibir área (m²)"])
        for row, idx in enumerate(indices):
            lith = self.lithologies[idx]
            table.setItem(row, 0, QTableWidgetItem(lith.get("name", "")))
            table.setItem(row, 1, QTableWidgetItem(lith.get("color", "#d9e6c3")))
            table.setItem(row, 2, QTableWidgetItem(str(len(lith.get("vertices", [])))))
            table.item(row, 2).setFlags(table.item(row, 2).flags() & ~Qt.ItemFlag.ItemIsEditable)
            area_item = QTableWidgetItem()
            area_item.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            area_item.setCheckState(Qt.CheckState.Checked if lith.get("show_area", True) else Qt.CheckState.Unchecked)
            table.setItem(row, 3, area_item)
        outer.addWidget(table)
        outer.addWidget(QLabel("Para alterar os limites, feche esta janela e use 'Editar limites das litologias' para arrastar os vértices no perfil."))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        delete_btn = QPushButton("Excluir litologia selecionada")
        buttons.addButton(delete_btn, QDialogButtonBox.ButtonRole.DestructiveRole)
        buttons.accepted.connect(dialog.accept); buttons.rejected.connect(dialog.reject)
        outer.addWidget(buttons)
        def delete_selected():
            row = table.currentRow()
            if row < 0:
                QMessageBox.information(dialog, "Seleção", "Selecione uma linha para excluir.")
                return
            idx = indices[row]
            self.lithologies.pop(idx)
            indices.pop(row)
            table.removeRow(row)
        delete_btn.clicked.connect(delete_selected)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            for row, idx in enumerate(indices):
                if row < table.rowCount() and idx < len(self.lithologies):
                    self.lithologies[idx]["name"] = table.item(row, 0).text().strip() or "Litologia"
                    color = table.item(row, 1).text().strip()
                    if len(color) == 7 and color.startswith("#"):
                        self.lithologies[idx]["color"] = color
                    area_item = table.item(row, 3)
                    self.lithologies[idx]["show_area"] = bool(area_item and area_item.checkState() == Qt.CheckState.Checked)
            self._redraw()

    def _pick_feature_vertex(self, point):
        candidates = []
        active = self._active_section_key()
        for fi, feat in enumerate(self.features):
            if feat.get("section", active) != active:
                continue
            for vi, vertex in enumerate(feat["vertices"]):
                dist = (vertex[0]-point[0])**2 + (vertex[1]-point[1])**2
                candidates.append((dist, fi, vi))
        if not candidates:
            return
        dist, fi, vi = min(candidates)
        xspan = max(self.ax.get_xlim()[1]-self.ax.get_xlim()[0], 1)
        yspan = max(self.ax.get_ylim()[1]-self.ax.get_ylim()[0], 1)
        if dist <= (0.025*xspan)**2 + (0.025*yspan)**2:
            self.selected_feature, self.selected_feature_vertex = fi, vi
            self.dragging = True

    def toggle_feature_edit(self):
        if not self.features:
            self.error("Não há feições lineares para editar.")
            return
        self.feature_edit_mode = not self.feature_edit_mode
        self.edit_mode = False
        self.draw_mode = False
        self.feature_mode = False
        self.status.setText("Edição de feições ativa: arraste os vértices das linhas."
                            if self.feature_edit_mode else "Edição de feições desativada.")
        self._redraw()

    def delete_feature(self):
        if not self.features:
            self.error("Não há feições lineares para excluir.")
            return
        active = self._active_section_key()
        indices = [i for i, f in enumerate(self.features) if f.get("section", active) == active]
        labels = [f'{self.features[i]["type"]}: {self.features[i]["name"]}' for i in indices]
        choice, ok = QInputDialog.getItem(self, "Excluir feição", "Selecione:", labels, 0, False)
        if ok:
            self.features.pop(indices[labels.index(choice)])
            self._redraw()

    def on_key(self, event):
        if event.key == "escape" and self.lithology_region_pick_mode:
            self.lithology_region_pick_mode = False
            self.lithology_pick_regions = []
            self.status.setText("Seleção individual de litologias cancelada.")
            self._redraw()
        if event.key == "escape" and self.feature_edit_mode:
            self.feature_edit_mode = False
            self._redraw()
        if event.key == "escape" and self.feature_mode:
            self.current_feature = []
            self.feature_mode = False
            self._redraw()
            self._refresh_controls()
        if event.key == "escape" and self.draw_mode:
            self.current_polygon = []
            self.draw_mode = False
            self._redraw()
            self._refresh_controls()

    @staticmethod
    def polygon_area(vertices):
        if len(vertices) < 3:
            return 0.0
        # Shoelace formula: planar cross-sectional area in profile units squared.
        return abs(sum(vertices[i][0]*vertices[(i+1) % len(vertices)][1] -
                       vertices[(i+1) % len(vertices)][0]*vertices[i][1]
                       for i in range(len(vertices)))) / 2.0

    def _update_table(self):
        active = self._active_section_key()
        visible = [(d.get("category", "Depósito"), d["name"], d.get("lithology", ""), d["vertices"]) for d in self.deposits if d.get("section", active) == active]
        visible += [("Litologia", l.get("name", "Litologia"), l.get("name", ""), l.get("vertices", [])) for l in self.lithologies if l.get("section", active) == active]
        self.table.setRowCount(len(visible))
        factor = self.profile.get("horizontal_to_m", 1.0) if self.profile else 1.0
        for i, (kind, name, material, vertices) in enumerate(visible):
            area = self.polygon_area(vertices) * factor
            values = [kind, name, material, f"{area:,.2f}"]
            for j, value in enumerate(values):
                self.table.setItem(i, j, QTableWidgetItem(value))

    @staticmethod
    def _find_field(headers, candidates):
        lower = {h.strip().lower(): h for h in headers}
        for candidate in candidates:
            if candidate in lower:
                return lower[candidate]
        return None

    def load_structures(self):
        if self.contours is None or self.sections is None or self.profile is None:
            self.error("Carregue os dados e gere o perfil da seção antes de importar estruturas.")
            return
        path, _ = QFileDialog.getOpenFileName(self, "Importar medidas estruturais", "",
                                               "CSV (*.csv *.txt);;Todos os arquivos (*)")
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8-sig", newline="") as stream:
                sample = stream.read(4096)
                stream.seek(0)
                try:
                    dialect = csv.Sniffer().sniff(sample, delimiters=",;\\t")
                except csv.Error:
                    dialect = csv.excel
                reader = csv.DictReader(stream, dialect=dialect)
                if not reader.fieldnames:
                    raise ValueError("CSV sem cabeçalho.")
                headers = reader.fieldnames
                fx = self._find_field(headers, ["x", "easting", "este", "coord_x"])
                fy = self._find_field(headers, ["y", "northing", "norte", "coord_y"])
                fdip = self._find_field(headers, ["dip", "mergulho", "inclinacao"])
                fdir = self._find_field(headers, ["dip_direction", "dipdir", "direcao_mergulho",
                                                   "azimute_mergulho", "dir_mergulho"])
                if not all([fx, fy, fdip, fdir]):
                    raise ValueError("Campos obrigatórios não identificados. Use X, Y, DIP e DIP_DIRECTION.")
                line = self._selected_line()
                coords = list(line.coords)
                dx, dy = coords[-1][0]-coords[0][0], coords[-1][1]-coords[0][1]
                section_azimuth = (math.degrees(math.atan2(dx, dy)) + 360) % 360
                imported, skipped = [], 0
                tolerance, ok = QInputDialog.getDouble(
                    self, "Tolerância espacial", "Distância máxima do ponto à linha (m):",
                    50.0, 0.1, 10000.0, 1)
                if not ok:
                    return
                for row in reader:
                    try:
                        x, y = float(row[fx]), float(row[fy])
                        dip, dipdir = float(row[fdip]), float(row[fdir]) % 360
                        if not (0 <= dip <= 90):
                            raise ValueError("Mergulho fora do intervalo 0–90°.")
                        point = Point(x, y)
                        dist = line.distance(point)
                        if dist > tolerance:
                            skipped += 1
                            continue
                        station = line.project(point)
                        delta = math.radians(dipdir - section_azimuth)
                        apparent = math.degrees(math.atan(math.tan(math.radians(dip)) * math.cos(delta)))
                        elevation = self._interpolate_profile(station)
                        if elevation is None:
                            skipped += 1
                            continue
                        imported.append({"station": station, "elevation": elevation,
                                         "dip": dip, "dip_direction": dipdir,
                                         "apparent_dip": apparent, "section": self._active_section_key(),
                                         "source_x": x, "source_y": y})
                    except (TypeError, ValueError, KeyError):
                        skipped += 1
                if not imported:
                    raise ValueError("Nenhuma medida válida foi projetada. Verifique coordenadas, CRS e campos.")
                self.structures = imported
                self.structures_path = path
                self._redraw()
                self.status.setText(
                    f"{len(imported)} medidas estruturais projetadas; {skipped} ignoradas. "
                    f"Azimute da seção: {section_azimuth:.1f}°."
                )
        except Exception as exc:
            self.error(f"Falha ao importar estruturas: {exc}")

    def _interpolate_profile(self, station):
        if not self.profile:
            return None
        xs, ys = self.profile["distance"], self.profile["elevation"]
        if station < xs[0] or station > xs[-1]:
            return None
        for i in range(len(xs)-1):
            if xs[i] <= station <= xs[i+1]:
                if abs(xs[i+1]-xs[i]) < 1e-9:
                    return ys[i]
                t = (station-xs[i])/(xs[i+1]-xs[i])
                return ys[i] + t*(ys[i+1]-ys[i])
        return ys[-1] if abs(station-xs[-1]) < 1e-6 else None

    def set_scale(self):
        value, ok = QInputDialog.getDouble(self, "Exagero vertical",
                                           "Fator de exagero vertical (1 = escala natural):",
                                           self.vertical_exaggeration, 0.1, 20.0, 2)
        if ok:
            self.vertical_exaggeration = value
            self._redraw()
            self.status.setText(f"Exagero vertical definido em {value:.2f}×.")

    def toggle_measurement(self):
        self.measurement_mode = not self.measurement_mode
        self.measurement_points = []
        self.status.setText("Clique em dois pontos do perfil para medir." if self.measurement_mode
                            else "Ferramenta de medição desativada.")
        self._redraw()

    def _profile_for_line(self, line):
        if self.dem_path:
            return self._profile_from_dem(line, max(float(line.length) / 500.0, 0.5))
        field = self._elevation_field()
        if field is None:
            raise ValueError("Campo de altitude não encontrado.")
        samples = []
        for _, row in self.contours.iterrows():
            geom = row.geometry
            if geom is None or geom.is_empty:
                continue
            inter = line.intersection(geom)
            if inter.is_empty:
                continue
            if inter.geom_type == "Point":
                pts = [inter]
            elif inter.geom_type == "MultiPoint":
                pts = list(inter.geoms)
            elif inter.geom_type in ("LineString", "MultiLineString"):
                geoms = [inter] if inter.geom_type == "LineString" else list(inter.geoms)
                pts = [g.interpolate(0.5, normalized=True) for g in geoms]
            elif inter.geom_type == "GeometryCollection":
                pts = [g for g in inter.geoms if g.geom_type == "Point"]
            else:
                pts = []
            try:
                z = float(row[field])
            except (TypeError, ValueError):
                continue
            samples.extend((line.project(p), z) for p in pts)
        samples.sort()
        clean = []
        for d, z in samples:
            if not clean or abs(d-clean[-1][0]) > 0.001:
                clean.append((d, z))
        if len(clean) < 2:
            raise ValueError("A seção precisa cruzar pelo menos duas cotas para interpolar o perfil.")
        if not self.contours.crs.is_projected:
            raise ValueError("O CRS das curvas deve ser projetado para gerar perfis métricos.")
        return {"distance": [p[0] for p in clean],
                "elevation": [p[1] for p in clean],
                "length": float(line.length),
                "horizontal_to_m": float(self.contours.crs.axis_info[0].unit_conversion_factor)}

    def export_all_sections(self):
        if self.sections is None or self.contours is None:
            self.error("Carregue os shapefiles de curvas e seções.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Compor prancha com todas as seções",
                                               "prancha_secoes.pdf", "PDF (*.pdf)")
        if not path:
            return
        try:
            from matplotlib.backends.backend_pdf import PdfPages
            count = len(self.sections)
            fig, axes = plt.subplots(count, 1, figsize=(11.7, max(8.3, 3.0*count)), squeeze=False)
            for ax, (idx, row) in zip(axes[:, 0], self.sections.iterrows()):
                line = row.geometry
                if self.sections.crs != self.contours.crs:
                    line = gpd.GeoSeries([line], crs=self.sections.crs).to_crs(self.contours.crs).iloc[0]
                if line.geom_type == "MultiLineString":
                    line = max(line.geoms, key=lambda g: g.length)
                prof = self._profile_for_line(line)
                ax.plot(prof["distance"], prof["elevation"], color="#455a64",
                        linewidth=1.5, label="Topografia")
                section_key = str(idx)
                for dep in self.deposits:
                    if dep.get("section", section_key) == section_key and len(dep.get("vertices", [])) >= 3:
                        ax.add_patch(MplPolygon(dep["vertices"], closed=True,
                            facecolor=dep.get("color", "#d9a441"), edgecolor="#222222",
                            alpha=0.45, linewidth=1.0))
                        cx = sum(p[0] for p in dep["vertices"]) / len(dep["vertices"])
                        cy = sum(p[1] for p in dep["vertices"]) / len(dep["vertices"])
                        if self.layout_config.get("show_deposit_labels", True):
                            ax.text(cx, cy, dep.get("name", "Depósito"), ha="center", fontsize=7)
                        if self.layout_config.get("show_deposit_area", self.layout_config.get("show_area", True)):
                            factor = prof.get("horizontal_to_m", 1.0)
                            area_m2 = self.polygon_area(dep["vertices"]) * factor
                            ax.text(cx, cy - max(max(prof["elevation"])-min(prof["elevation"]), 1)*0.035,
                                    f"Área: {area_m2:,.1f} m² | {area_m2/10000:.4f} ha",
                                    ha="center", va="top", fontsize=6)
                for lith in self.lithologies:
                    if lith.get("section", section_key) == section_key and len(lith.get("vertices", [])) >= 3:
                        ax.add_patch(MplPolygon(lith["vertices"], closed=True,
                            facecolor=lith.get("color", "#d9e6c3"), edgecolor="#444444",
                            alpha=0.48, linewidth=0.9, zorder=1))
                        cx = sum(p[0] for p in lith["vertices"]) / len(lith["vertices"])
                        cy = sum(p[1] for p in lith["vertices"]) / len(lith["vertices"])
                        if self.layout_config.get("show_lithology_labels", True):
                            ax.text(cx, cy, lith.get("name", "Litologia"), ha="center", va="center", fontsize=7)
                        if self.layout_config.get("show_lithology_area", True) and lith.get("show_area", True):
                            area_m2 = self._polygon_area_m2(lith["vertices"])
                            ax.text(cx, cy - max(max(prof["elevation"])-min(prof["elevation"]), 1)*0.035,
                                    f"Área: {area_m2:,.1f} m²", ha="center", va="top", fontsize=6)
                for feat in self.features:
                    if feat.get("section", section_key) == section_key and len(feat.get("vertices", [])) >= 2:
                        style = {"Contato": ("#1f77b4", "-"), "Falha": ("#d62728", "--"),
                                 "Eixo de dobra": ("#9467bd", "-.")}.get(feat["type"], ("#333333", "-"))
                        ax.plot([p[0] for p in feat["vertices"]], [p[1] for p in feat["vertices"]],
                                color=style[0], linestyle=style[1], linewidth=1.2)
                for dip in self.dip_lines:
                    if dip.get("section", section_key) == section_key and len(dip.get("vertices", [])) >= 2:
                        ax.plot([p[0] for p in dip["vertices"]], [p[1] for p in dip["vertices"]],
                                color="#8b1a1a", linestyle="-.", linewidth=1.4, marker=">", markevery=[-1])
                ax.set_title(str(row.get("nome", row.get("NOME", f"Seção {idx}"))))
                ax.set_xlabel(self.layout_config.get("xlabel", "Distância ao longo da seção (m)"))
                ax.set_ylabel(self.layout_config.get("ylabel", "Elevação (m)"))
                if self.layout_config.get("show_grid", True):
                    ax.grid(True, alpha=0.25)
            fig.suptitle(self.layout_config.get("title") or "GeoSection — Prancha de perfis topográficos", fontsize=14)
            fig.tight_layout(rect=[0, 0, 1, 0.97])
            with PdfPages(path) as pdf:
                pdf.savefig(fig, bbox_inches="tight")
            plt.close(fig)
            self.status.setText(f"Prancha PDF exportada: {path}")
        except Exception as exc:
            self.error(f"Falha ao compor prancha: {exc}")

    def export_vector_data(self):
        if not self.deposits and not self.features and not self.lithologies and not self.dip_lines:
            self.error("Não há polígonos, litologias ou feições para exportar.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Exportar dados vetoriais",
                                               "elementos_secao.geojson",
                                               "GeoJSON (*.geojson);;CSV de vértices (*.csv)")
        if not path:
            return
        try:
            if path.lower().endswith(".csv"):
                with open(path, "w", newline="", encoding="utf-8-sig") as stream:
                    writer = csv.writer(stream)
                    writer.writerow(["tipo", "nome", "litologia", "vertice", "distancia", "elevacao"])
                    for dep in self.deposits:
                        for n, (x, z) in enumerate(dep["vertices"], 1):
                            writer.writerow(["Deposito", dep["name"], dep.get("lithology", ""), n, x, z])
                    for lith in self.lithologies:
                        for n, (x, z) in enumerate(lith["vertices"], 1):
                            writer.writerow(["Litologia", lith["name"], lith.get("name", ""), n, x, z])
                    for feat in self.features:
                        for n, (x, z) in enumerate(feat["vertices"], 1):
                            writer.writerow([feat["type"], feat["name"], "", n, x, z])
                    for dip in self.dip_lines:
                        for n, (x, z) in enumerate(dip["vertices"], 1):
                            writer.writerow(["Mergulho de camada", dip["name"],
                                f'{dip.get("angle", 0):.1f} graus', n, x, z])
            else:
                from shapely.geometry import mapping
                features = []
                for dep in self.deposits:
                    ring = dep["vertices"] + [dep["vertices"][0]]
                    features.append({"type": "Feature", "properties": {"tipo": "Deposito",
                        "nome": dep["name"], "litologia": dep.get("lithology", ""),
                        "area_secao": self.polygon_area(dep["vertices"])},
                        "geometry": mapping(Polygon(ring))})
                for lith in self.lithologies:
                    if len(lith.get("vertices", [])) >= 3:
                        ring = lith["vertices"] + [lith["vertices"][0]]
                        features.append({"type": "Feature", "properties": {"tipo": "Litologia",
                            "nome": lith.get("name", ""), "cor": lith.get("color", ""),
                            "secao": lith.get("section", ""),
                            "area_secao": self.polygon_area(lith["vertices"])},
                            "geometry": mapping(Polygon(ring))})
                for feat in self.features:
                    features.append({"type": "Feature", "properties": {"tipo": feat["type"],
                        "nome": feat["name"], "secao": feat.get("section", "")},
                        "geometry": mapping(LineString(feat["vertices"]))})
                for dip in self.dip_lines:
                    features.append({"type": "Feature", "properties": {"tipo": "Mergulho de camada",
                        "nome": dip.get("name", ""), "angulo": dip.get("angle", 0),
                        "sentido": dip.get("direction", ""), "secao": dip.get("section", "")},
                        "geometry": mapping(LineString(dip["vertices"]))})
                Path(path).write_text(json.dumps({"type": "FeatureCollection",
                    "features": features}, ensure_ascii=False, indent=2), encoding="utf-8")
            self.status.setText(f"Dados vetoriais exportados: {path}")
        except Exception as exc:
            self.error(f"Falha ao exportar dados vetoriais: {exc}")

    def _copy_project_asset(self, source_path, project_dir, role):
        if not source_path:
            return None
        source = Path(source_path).expanduser().resolve()
        if not source.exists():
            raise FileNotFoundError(f"Arquivo de origem não encontrado: {source}")
        asset_dir = project_dir.parent / (project_dir.stem + "_dados") / role
        asset_dir.mkdir(parents=True, exist_ok=True)
        if source.suffix.lower() == ".shp":
            # Copia o conjunto completo do shapefile (SHP, SHX, DBF, PRJ, CPG etc.).
            for member in source.parent.glob(source.stem + ".*"):
                if member.is_file():
                    target_member = asset_dir / member.name
                    if member.resolve() != target_member.resolve():
                        shutil.copy2(member, target_member)
            copied = asset_dir / source.name
            if not copied.exists():
                raise FileNotFoundError(f"Não foi possível copiar o shapefile: {source}")
        else:
            copied = asset_dir / source.name
            if source != copied.resolve():
                shutil.copy2(source, copied)
        return str(copied.relative_to(project_dir.parent))

    def _resolve_project_asset(self, stored_path, project_dir):
        if not stored_path:
            return None
        candidate = Path(stored_path)
        if not candidate.is_absolute():
            candidate = project_dir.parent / candidate
        candidate = candidate.resolve()
        if not candidate.exists():
            raise FileNotFoundError(
                f"Arquivo vinculado ao projeto não encontrado: {stored_path}. "
                "Verifique se a pasta de dados do projeto foi mantida junto ao arquivo .geosection."
            )
        return str(candidate)

    def save_project(self):
        if self.contours is None or self.sections is None or not self.contour_path or not self.section_path:
            self.error("Carregue as curvas de nível e as linhas de seção antes de salvar o projeto.")
            return
        if self.project_path and Path(self.project_path).exists():
            path = self.project_path
        else:
            path, _ = QFileDialog.getSaveFileName(
                self, "Salvar projeto GeoSection", "projeto.geosection",
                "Projeto GeoSection (*.geosection)")
        if not path:
            return
        project_file = Path(path).expanduser().resolve()
        if project_file.suffix.lower() != ".geosection":
            project_file = project_file.with_suffix(".geosection")
        try:
            project_file.parent.mkdir(parents=True, exist_ok=True)
            assets = {
                "contours": self._copy_project_asset(self.contour_path, project_file, "curvas"),
                "sections": self._copy_project_asset(self.section_path, project_file, "secoes"),
                "dem": self._copy_project_asset(self.dem_path, project_file, "mde") if self.dem_path else None,
                "structures_path": self._copy_project_asset(self.structures_path, project_file, "estruturas") if self.structures_path else None,
            }
            data = {
                "format_version": 3,
                "assets": assets,
                # Mantém os campos antigos para compatibilidade com projetos v1/v2.
                "contours": assets["contours"], "sections": assets["sections"],
                "dem": assets["dem"], "structures_path": assets["structures_path"],
                "section_index": (self.section_combo.currentData().item() if hasattr(self.section_combo.currentData(), "item") else self.section_combo.currentData()),
                "section_name": self.section_combo.currentText(),
                "profile": self.profile,
                "deposits": self.deposits, "structures": self.structures,
                "features": self.features, "lithologies": self.lithologies,
                "dip_lines": getattr(self, "dip_lines", []), "boreholes": self.boreholes,
                "layout_config": self.layout_config, "profile_base": self.profile_base,
                "vertical_exaggeration": self.vertical_exaggeration,
                "snap_enabled": self.snap_enabled,
                "view_limits": {
                    "x": list(self.ax.get_xlim()), "y": list(self.ax.get_ylim())
                } if self.profile else None,
                "in_progress": {
                    "current_polygon": self.current_polygon,
                    "current_feature": self.current_feature,
                    "current_feature_type": self.current_feature_type,
                    "current_lithology_polygon": self.current_lithology_polygon,
                    "draw_mode": self.draw_mode,
                    "feature_mode": self.feature_mode,
                    "lithology_draw_mode": self.lithology_draw_mode,
                },
            }
            temporary = project_file.with_suffix(project_file.suffix + ".tmp")
            temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            temporary.replace(project_file)
            self.project_path = str(project_file)
            self.contour_path = self._resolve_project_asset(assets["contours"], project_file)
            self.section_path = self._resolve_project_asset(assets["sections"], project_file)
            self.dem_path = self._resolve_project_asset(assets["dem"], project_file) if assets["dem"] else None
            self.structures_path = self._resolve_project_asset(assets["structures_path"], project_file) if assets["structures_path"] else None
            self.setWindowTitle(f"GeoSection — {project_file.name}")
            self.status.setText(f"Projeto salvo com dados vinculados: {project_file}")
        except Exception as exc:
            self.error(f"Falha ao salvar o projeto: {exc}")

    def open_project(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Abrir projeto", "", "Projeto GeoSection (*.geosection)")
        if not path:
            return
        project_file = Path(path).expanduser().resolve()
        try:
            data = json.loads(project_file.read_text(encoding="utf-8"))
            assets = data.get("assets", {})
            contours_path = self._resolve_project_asset(
                assets.get("contours", data.get("contours")), project_file)
            sections_path = self._resolve_project_asset(
                assets.get("sections", data.get("sections")), project_file)
            dem_stored = assets.get("dem", data.get("dem"))
            structures_stored = assets.get("structures_path", data.get("structures_path"))
            dem_path = self._resolve_project_asset(dem_stored, project_file) if dem_stored else None
            structures_path = self._resolve_project_asset(structures_stored, project_file) if structures_stored else None

            # Carrega primeiro em variáveis locais: um erro não destrói o projeto já aberto.
            contours = gpd.read_file(contours_path, engine="pyogrio")
            sections = gpd.read_file(sections_path, engine="pyogrio")
            if contours.empty or sections.empty:
                raise ValueError("O arquivo de curvas ou de seções está vazio.")
            if contours.crs is None or sections.crs is None:
                raise ValueError("As curvas e as linhas de seção precisam possuir CRS definido.")

            self.contours, self.sections = contours, sections
            self.contour_path, self.section_path = contours_path, sections_path
            self.dem_path, self.structures_path = dem_path, structures_path
            self.deposits = data.get("deposits", [])
            self.structures = data.get("structures", [])
            self.features = data.get("features", [])
            self.lithologies = data.get("lithologies", [])
            self.dip_lines = data.get("dip_lines", [])
            self.boreholes = data.get("boreholes", [])
            self.layout_config = data.get("layout_config", self.layout_config)
            self.profile_base = data.get("profile_base")
            self.vertical_exaggeration = float(data.get("vertical_exaggeration", 1.0))
            self.snap_enabled = bool(data.get("snap_enabled", True))
            self.btn_snap.setChecked(self.snap_enabled)
            self.btn_snap.setText("Imã: ativado" if self.snap_enabled else "Imã: desativado")

            legacy_dips = [f for f in self.features
                           if f.get("type") == "Contato" and "dip_angle" in f]
            for feat in legacy_dips:
                self.dip_lines.append({
                    "type": "Mergulho de camada",
                    "section": feat.get("section", "default"),
                    "name": feat.get("name", "Mergulho"),
                    "angle": float(feat.get("dip_angle", 0)),
                    "direction": "Legado", "vertices": feat.get("vertices", [])
                })
            if legacy_dips:
                self.features = [f for f in self.features if f not in legacy_dips]

            self.section_combo.blockSignals(True)
            self.section_combo.clear()
            field = next((f for f in ("nome", "NOME", "name", "NAME", "id", "ID")
                          if f in self.sections.columns), None)
            for pos, (idx, row) in enumerate(self.sections.iterrows()):
                label = str(row[field]) if field else f"Seção {pos+1}"
                self.section_combo.addItem(label, idx)
            target = data.get("section_index")
            selected = self.section_combo.findData(target)
            if selected >= 0:
                self.section_combo.setCurrentIndex(selected)
            self.section_combo.blockSignals(False)

            self.project_path = str(project_file)
            self.profile = data.get("profile")
            if self.profile:
                # O perfil amostrado é restaurado diretamente, sem exigir novo processamento.
                self._redraw()
            else:
                # Compatibilidade com projetos antigos que não armazenavam o perfil.
                self.plot_profile()

            progress = data.get("in_progress", {})
            self.current_polygon = progress.get("current_polygon", [])
            self.current_feature = progress.get("current_feature", [])
            self.current_feature_type = progress.get("current_feature_type", "Contato")
            self.current_lithology_polygon = progress.get("current_lithology_polygon", [])
            self.draw_mode = bool(progress.get("draw_mode", False))
            self.feature_mode = bool(progress.get("feature_mode", False))
            self.lithology_draw_mode = bool(progress.get("lithology_draw_mode", False))
            self.edit_mode = self.feature_edit_mode = self.lithology_edit_mode = False
            self.dragging = False

            self._refresh_controls()
            self._redraw()
            limits = data.get("view_limits")
            if limits and self.profile:
                self.ax.set_xlim(limits.get("x", self.ax.get_xlim()))
                self.ax.set_ylim(limits.get("y", self.ax.get_ylim()))
                self.canvas.draw_idle()
            self.setWindowTitle(f"GeoSection — {project_file.name}")
            self.status.setText(f"Projeto retomado: {project_file}")
        except Exception as exc:
            self.error(f"Não foi possível abrir o projeto: {exc}")

    def export_section(self):
        if not self.profile:
            self.error("Gere um perfil antes de exportar.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Exportar seção", "secao.png",
            "PNG (*.png);;JPEG (*.jpg *.jpeg);;PDF (*.pdf)")
        if not path:
            return
        try:
            self.figure.savefig(path, dpi=300, bbox_inches="tight")
            self.status.setText(f"Seção exportada: {path}")
        except Exception as exc:
            self.error(f"Falha ao exportar: {exc}")


    def export_section_png(self):
        if not self.profile:
            self.error('Gere um perfil antes de exportar.')
            return
        path, _ = QFileDialog.getSaveFileName(self, 'Exportar prancha em PNG', 'prancha_secao.png', 'PNG (*.png)')
        if not path: return
        if not path.lower().endswith('.png'): path += '.png'
        try:
            self.figure.savefig(path, dpi=300, bbox_inches='tight', facecolor='white')
            self.status.setText(f'Prancha PNG exportada: {path}')
        except Exception as exc:
            self.error(f'Falha ao exportar prancha PNG: {exc}')

def main():
    app = QApplication(sys.argv)
    window = GeoSectionWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
