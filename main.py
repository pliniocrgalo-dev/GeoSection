import json
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("QtAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QLabel, QMainWindow,
    QMessageBox, QPushButton, QHBoxLayout, QVBoxLayout, QWidget
)


class GeoSectionWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("GeoSection — Perfis Geológicos")
        self.resize(1150, 760)
        self.contours = None
        self.sections = None
        self.contour_path = None
        self.section_path = None

        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        toolbar = QHBoxLayout()

        self.btn_contours = QPushButton("Abrir curvas de nível (SHP)")
        self.btn_sections = QPushButton("Abrir linhas de seção (SHP)")
        self.section_combo = QComboBox()
        self.section_combo.setMinimumWidth(160)
        self.btn_plot = QPushButton("Gerar perfil")
        self.btn_export = QPushButton("Exportar perfil")
        self.btn_project = QPushButton("Salvar projeto")

        for widget in (self.btn_contours, self.btn_sections, QLabel("Seção:"),
                       self.section_combo, self.btn_plot, self.btn_export,
                       self.btn_project):
            toolbar.addWidget(widget)
        layout.addLayout(toolbar)

        self.status = QLabel("Carregue os shapefiles de curvas de nível e linhas de seção.")
        layout.addWidget(self.status)
        self.figure, self.ax = plt.subplots(figsize=(11, 6))
        self.canvas = FigureCanvas(self.figure)
        layout.addWidget(self.canvas, 1)

        self.btn_contours.clicked.connect(self.load_contours)
        self.btn_sections.clicked.connect(self.load_sections)
        self.btn_plot.clicked.connect(self.plot_profile)
        self.btn_export.clicked.connect(self.export_profile)
        self.btn_project.clicked.connect(self.save_project)
        self.section_combo.currentIndexChanged.connect(self.plot_profile)

    def inform_error(self, message):
        QMessageBox.critical(self, "GeoSection", message)

    def load_contours(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Selecionar curvas de nível", "", "Shapefile (*.shp)"
        )
        if not path:
            return
        try:
            data = gpd.read_file(path)
            if data.empty or data.crs is None:
                raise ValueError("O arquivo está vazio ou não possui sistema de referência (CRS).")
            self.contours = data
            self.contour_path = path
            fields = ", ".join(map(str, data.columns))
            self.status.setText(
                f"Curvas carregadas: {len(data)} feições | CRS: {data.crs} | Campos: {fields}"
            )
            self.try_enable_plot()
        except Exception as exc:
            self.inform_error(f"Não foi possível abrir as curvas de nível.\n{exc}")

    def load_sections(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Selecionar linhas de seção", "", "Shapefile (*.shp)"
        )
        if not path:
            return
        try:
            data = gpd.read_file(path)
            if data.empty or data.crs is None:
                raise ValueError("O arquivo está vazio ou não possui CRS.")
            self.sections = data
            self.section_path = path
            self.section_combo.clear()
            name_field = next((f for f in ("nome", "NOME", "name", "NAME", "id", "ID")
                               if f in data.columns), None)
            self.section_names = []
            for idx, row in data.iterrows():
                name = str(row[name_field]) if name_field else f"Seção {idx + 1}"
                self.section_names.append((idx, name))
                self.section_combo.addItem(name, idx)
            self.status.setText(
                f"Seções carregadas: {len(data)} feições | CRS: {data.crs}"
            )
            self.try_enable_plot()
        except Exception as exc:
            self.inform_error(f"Não foi possível abrir as linhas de seção.\n{exc}")

    def try_enable_plot(self):
        ready = self.contours is not None and self.sections is not None
        self.btn_plot.setEnabled(ready)
        if ready and self.contours.crs != self.sections.crs:
            self.status.setText(
                "Atenção: os CRS são diferentes. As linhas de seção serão reprojetadas "
                "para o CRS das curvas antes do cálculo."
            )

    def selected_section(self):
        if self.sections is None or self.section_combo.currentIndex() < 0:
            return None
        idx = self.section_combo.currentData()
        row = self.sections.loc[idx]
        geom = row.geometry
        if self.sections.crs != self.contours.crs:
            one = gpd.GeoSeries([geom], crs=self.sections.crs).to_crs(self.contours.crs)
            geom = one.iloc[0]
        return geom

    def plot_profile(self):
        if self.contours is None or self.sections is None:
            return
        try:
            section = self.selected_section()
            if section is None or section.is_empty:
                return
            if section.geom_type == "MultiLineString":
                section = max(section.geoms, key=lambda g: g.length)
            if section.geom_type != "LineString":
                raise ValueError("A feição selecionada não é uma linha.")
            elev_field = next((f for f in ("ELEV", "elev", "ELEVATION", "elevation",
                                           "COTA", "cota", "Z") if f in self.contours.columns), None)
            if elev_field is None:
                raise ValueError(
                    "Não encontrei o campo de altitude. Campos disponíveis: "
                    + ", ".join(map(str, self.contours.columns))
                )

            distances, elevations = [], []
            for _, row in self.contours.iterrows():
                geom = row.geometry
                if geom is None or geom.is_empty:
                    continue
                if self.contours.crs != self.sections.crs and self.sections.crs is not None:
                    pass
                intersection = section.intersection(geom)
                points = []
                if intersection.is_empty:
                    continue
                if intersection.geom_type == "Point":
                    points = [intersection]
                elif intersection.geom_type == "MultiPoint":
                    points = list(intersection.geoms)
                elif intersection.geom_type == "GeometryCollection":
                    points = [g for g in intersection.geoms if g.geom_type == "Point"]
                elif intersection.geom_type == "LineString":
                    points = [intersection.interpolate(0.5, normalized=True)]
                elif intersection.geom_type == "MultiLineString":
                    points = [g.interpolate(0.5, normalized=True) for g in intersection.geoms]
                try:
                    z = float(row[elev_field])
                except (TypeError, ValueError):
                    continue
                for point in points:
                    distances.append(section.project(point))
                    elevations.append(z)

            if not distances:
                raise ValueError("A seção não intersectou nenhuma curva de nível.")

            pairs = sorted(zip(distances, elevations))
            # Remove duplicate distances while preserving the first elevation.
            clean = []
            for d, z in pairs:
                if not clean or abs(d - clean[-1][0]) > 0.001:
                    clean.append((d, z))
            x = [p[0] for p in clean]
            y = [p[1] for p in clean]

            self.ax.clear()
            self.ax.plot(x, y, marker="o", linewidth=1.8, label="Superfície topográfica")
            self.ax.set_title(self.section_combo.currentText())
            self.ax.set_xlabel("Distância ao longo da seção (m, conforme unidade do CRS)")
            self.ax.set_ylabel("Elevação (m)")
            self.ax.grid(True, alpha=0.3)
            self.ax.legend()
            self.figure.tight_layout()
            self.canvas.draw()
            self.status.setText(
                f"Perfil calculado: {len(clean)} pontos de interseção | "
                f"extensão da seção: {section.length:.2f} unidades do CRS"
            )
            self.last_profile = {"distance": x, "elevation": y}
        except Exception as exc:
            self.inform_error(str(exc))

    def export_profile(self):
        if not hasattr(self, "last_profile"):
            self.inform_error("Gere um perfil antes de exportar.")
            return
        path, selected = QFileDialog.getSaveFileName(
            self, "Exportar perfil", "perfil.png",
            "PNG (*.png);;JPEG (*.jpg);;PDF (*.pdf)"
        )
        if not path:
            return
        try:
            self.figure.savefig(path, dpi=300, bbox_inches="tight")
            self.status.setText(f"Perfil exportado: {path}")
        except Exception as exc:
            self.inform_error(f"Falha ao exportar: {exc}")

    def save_project(self):
        if not self.contour_path or not self.section_path:
            self.inform_error("Carregue os dois shapefiles antes de salvar o projeto.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Salvar projeto GeoSection", "projeto.geosection",
            "Projeto GeoSection (*.geosection)"
        )
        if not path:
            return
        data = {"contours": self.contour_path, "sections": self.section_path}
        try:
            Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2),
                                  encoding="utf-8")
            self.status.setText(f"Projeto salvo: {path}")
        except Exception as exc:
            self.inform_error(f"Falha ao salvar projeto: {exc}")


def main():
    app = QApplication(sys.argv)
    window = GeoSectionWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
