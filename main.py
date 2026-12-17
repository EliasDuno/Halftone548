import sys
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QAction, QColor, QPixmap, QImage
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QPushButton, QFileDialog,
    QColorDialog, QComboBox, QSlider, QSpinBox, QDoubleSpinBox, QCheckBox,
    QVBoxLayout, QHBoxLayout, QGridLayout, QGroupBox, QMessageBox, QScrollArea,
    QSplitter, QLineEdit, QFormLayout
)


APP_NAME = "Halftone 548"
APP_VERSION = "0.4.0"
APP_DISPLAY_NAME = f"{APP_NAME} v{APP_VERSION}"


from halftone_engine import hex_to_rgb, make_halftone


def image_to_qpixmap(image):
    image = image.convert("RGBA")
    data = image.tobytes("raw", "RGBA")
    qimg = QImage(data, image.width, image.height, QImage.Format_RGBA8888)
    return QPixmap.fromImage(qimg.copy())


class PreviewLabel(QLabel):
    def __init__(self):
        super().__init__("Carga una imagen para comenzar")
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(420, 320)
        self.setStyleSheet("QLabel { background: #252525; color: #dddddd; border: 1px solid #555; }")
        self.setScaledContents(False)
        self.pixmap_original = None

    def set_image(self, pixmap):
        self.pixmap_original = pixmap
        self._refresh()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._refresh()

    def _refresh(self):
        if self.pixmap_original is None:
            return
        scaled = self.pixmap_original.scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.setPixmap(scaled)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_DISPLAY_NAME)
        self.resize(1180, 760)
        self.source_image = None
        self.result_image = None
        self.source_path = None
        self.preview_background = (25, 25, 25)
        self._build_ui()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)

        header = QHBoxLayout()
        title = QLabel(APP_DISPLAY_NAME)
        title.setStyleSheet("font-size: 24px; font-weight: 700;")
        subtitle = QLabel("Generador de semitonos para estampado DTF")
        subtitle.setStyleSheet("color: #777;")
        header.addWidget(title)
        header.addSpacing(14)
        header.addWidget(subtitle)
        header.addStretch()
        root.addLayout(header)

        splitter = QSplitter(Qt.Horizontal)
        root.addWidget(splitter, 1)

        controls_widget = QWidget()
        controls = QVBoxLayout(controls_widget)

        file_group = QGroupBox("1. Imagen")
        file_layout = QVBoxLayout(file_group)
        self.file_label = QLabel("Ninguna imagen cargada")
        self.file_label.setWordWrap(True)
        load_btn = QPushButton("Cargar imagen PNG / JPG")
        load_btn.clicked.connect(self.load_image)
        file_layout.addWidget(load_btn)
        file_layout.addWidget(self.file_label)
        controls.addWidget(file_group)

        mode_group = QGroupBox("2. Procesamiento")
        mode_form = QFormLayout(mode_group)
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["Integrado", "Eliminar fondo"])
        self.mode_combo.currentIndexChanged.connect(self.invalidate_result)
        mode_form.addRow("Modo:", self.mode_combo)
        self.color_edit = QLineEdit("#111111")
        self.color_edit.setMaxLength(7)
        self.color_edit.editingFinished.connect(self.invalidate_result)
        color_row = QHBoxLayout()
        color_row.addWidget(self.color_edit)
        color_btn = QPushButton("Elegir color")
        color_btn.clicked.connect(self.choose_color)
        color_row.addWidget(color_btn)
        mode_form.addRow("Color de polera:", color_row)
        self.tolerance = QSlider(Qt.Horizontal)
        self.tolerance.setRange(1, 150)
        self.tolerance.setValue(35)
        self.tolerance_label = QLabel("35")
        tol_row = QHBoxLayout()
        tol_row.addWidget(self.tolerance, 1)
        tol_row.addWidget(self.tolerance_label)
        self.tolerance.valueChanged.connect(lambda v: self.tolerance_label.setText(str(v)))
        mode_form.addRow("Tolerancia:", tol_row)
        controls.addWidget(mode_group)

        halftone_group = QGroupBox("3. Semitono")
        hf = QFormLayout(halftone_group)
        self.shape_combo = QComboBox()
        self.shape_combo.addItems(["Circular", "Cuadrado"])
        hf.addRow("Forma de punto:", self.shape_combo)
        self.method_combo = QComboBox()
        self.method_combo.addItems(["Tamaño variable", "Tamaño uniforme (densidad variable)"])
        hf.addRow("Comportamiento:", self.method_combo)
        self.dot_size = QSlider(Qt.Horizontal)
        self.dot_size.setRange(2, 30)
        self.dot_size.setValue(8)
        self.dot_label = QLabel("8")
        ds_row = QHBoxLayout()
        ds_row.addWidget(self.dot_size, 1)
        ds_row.addWidget(self.dot_label)
        self.dot_size.valueChanged.connect(lambda v: self.dot_label.setText(str(v)))
        hf.addRow("Tamaño:", ds_row)
        self.contrast = QSlider(Qt.Horizontal)
        self.contrast.setRange(10, 150)
        self.contrast.setValue(60)
        self.contrast_label = QLabel("60")
        co_row = QHBoxLayout()
        co_row.addWidget(self.contrast, 1)
        co_row.addWidget(self.contrast_label)
        self.contrast.valueChanged.connect(lambda v: self.contrast_label.setText(str(v)))
        hf.addRow("Contraste:", co_row)
        self.angle = QSpinBox()
        self.angle.setRange(0, 180)
        self.angle.setValue(45)
        hf.addRow("Ángulo:", self.angle)
        self.profile_combo = QComboBox()
        self.profile_combo.addItems(["Estándar", "Serigrafía DTF"])
        self.profile_combo.setToolTip(
            "Serigrafía DTF: trama más limpia, puntos definidos y separación entre puntos."
        )
        hf.addRow("Perfil de impresión:", self.profile_combo)
        self.profile_combo.currentIndexChanged.connect(self.invalidate_result)
        self.shape_combo.currentIndexChanged.connect(self.invalidate_result)
        self.method_combo.currentIndexChanged.connect(self.invalidate_result)
        self.dot_size.valueChanged.connect(self.invalidate_result)
        self.contrast.valueChanged.connect(self.invalidate_result)
        self.angle.valueChanged.connect(self.invalidate_result)
        self.tolerance.valueChanged.connect(self.invalidate_result)
        controls.addWidget(halftone_group)

        preview_group = QGroupBox("4. Previsualización")
        pf = QFormLayout(preview_group)
        self.preview_combo = QComboBox()
        self.preview_combo.addItems(["Color de polera", "Blanco", "Gris", "Negro", "Transparencia"])
        self.preview_combo.currentIndexChanged.connect(self.update_preview)
        pf.addRow("Fondo de vista:", self.preview_combo)
        self.compare_check = QCheckBox("Mostrar original / resultado")
        self.compare_check.setChecked(False)
        self.compare_check.stateChanged.connect(self.update_preview)
        pf.addRow(self.compare_check)
        controls.addWidget(preview_group)

        action_row = QHBoxLayout()
        self.generate_btn = QPushButton("Generar previsualización")
        self.generate_btn.setStyleSheet("font-weight: 700; padding: 9px;")
        self.generate_btn.clicked.connect(self.generate_preview)
        action_row.addWidget(self.generate_btn)
        self.export_btn = QPushButton("Exportar PNG")
        self.export_btn.setEnabled(False)
        self.export_btn.clicked.connect(self.export_png)
        action_row.addWidget(self.export_btn)
        controls.addLayout(action_row)
        controls.addStretch()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(controls_widget)
        scroll.setMinimumWidth(390)
        splitter.addWidget(scroll)

        preview_widget = QWidget()
        pv = QVBoxLayout(preview_widget)
        pv_header = QHBoxLayout()
        pv_header.addWidget(QLabel("VISTA PREVIA"))
        pv_header.addStretch()
        self.status_label = QLabel("Esperando imagen")
        self.status_label.setStyleSheet("color: #777;")
        pv_header.addWidget(self.status_label)
        pv.addLayout(pv_header)
        self.preview = PreviewLabel()
        pv.addWidget(self.preview, 1)
        self.dimensions_label = QLabel("La previsualización aparecerá aquí.")
        self.dimensions_label.setStyleSheet("color: #777;")
        pv.addWidget(self.dimensions_label)
        splitter.addWidget(preview_widget)
        splitter.setSizes([420, 760])

        self.statusBar().showMessage("Listo")

    def invalidate_result(self, *_):
        # Evita exportar accidentalmente un resultado calculado con parámetros antiguos.
        self.result_image = None
        self.export_btn.setEnabled(False)
        if self.source_image is not None:
            self.preview.set_image(image_to_qpixmap(self.source_image))
            self.status_label.setText("Parámetros modificados; genera una nueva previsualización")

    def load_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar imagen", "",
            "Imágenes (*.png *.jpg *.jpeg *.bmp *.tif *.tiff)"
        )
        if not path:
            return
        try:
            im = Image.open(path).convert("RGBA")
            self.source_image = im
            self.source_path = path
            self.result_image = None
            self.file_label.setText(f"{Path(path).name}\n{im.width} × {im.height} px")
            self.export_btn.setEnabled(False)
            self.preview.set_image(image_to_qpixmap(im))
            self.status_label.setText("Imagen original")
            self.dimensions_label.setText(f"Original: {im.width} × {im.height} px")
            self.statusBar().showMessage("Imagen cargada correctamente")
        except Exception as e:
            QMessageBox.critical(self, "No se pudo abrir la imagen", str(e))

    def choose_color(self):
        try:
            initial = QColor(self.color_edit.text())
            if not initial.isValid():
                initial = QColor("#111111")
        except Exception:
            initial = QColor("#111111")
        color = QColorDialog.getColor(initial, self, "Color de la polera")
        if color.isValid():
            self.color_edit.setText(color.name())
            self.invalidate_result()

    def get_preview_background(self):
        choice = self.preview_combo.currentText()
        if choice == "Blanco":
            return (255, 255, 255)
        if choice == "Gris":
            return (128, 128, 128)
        if choice == "Negro":
            return (0, 0, 0)
        if choice == "Transparencia":
            return None
        try:
            return hex_to_rgb(self.color_edit.text())
        except Exception:
            return (17, 17, 17)

    def composite_preview(self, image):
        bg = self.get_preview_background()
        if bg is None:
            # Fondo ajedrezado para visualizar transparencia.
            checker = Image.new("RGBA", image.size, (230, 230, 230, 255))
            d = ImageDraw.Draw(checker)
            step = 24
            for y in range(0, image.height, step):
                for x in range(0, image.width, step):
                    if (x//step + y//step) % 2:
                        d.rectangle((x, y, x+step-1, y+step-1), fill=(190, 190, 190, 255))
            checker.alpha_composite(image)
            return checker
        background = Image.new("RGBA", image.size, (*bg, 255))
        background.alpha_composite(image)
        return background

    def update_preview(self, *_):
        if self.result_image is None:
            if self.source_image is not None:
                self.preview.set_image(image_to_qpixmap(self.source_image))
            return
        shown = self.result_image
        if self.compare_check.isChecked() and self.source_image is not None:
            # Comparación lado a lado en una sola imagen.
            left = self.composite_preview(self.source_image)
            right = self.composite_preview(self.result_image)
            h = max(left.height, right.height)
            canvas = Image.new("RGBA", (left.width + right.width, h), (70, 70, 70, 255))
            canvas.alpha_composite(left, (0, 0))
            canvas.alpha_composite(right, (left.width, 0))
            shown = canvas
        else:
            shown = self.composite_preview(shown)
        self.preview.set_image(image_to_qpixmap(shown))
        self.status_label.setText("Resultado generado")
        self.dimensions_label.setText(
            f"Resultado: {self.result_image.width} × {self.result_image.height} px | PNG con transparencia"
        )

    def generate_preview(self):
        if self.source_image is None:
            QMessageBox.information(self, "Falta una imagen", "Primero carga una imagen PNG o JPG.")
            return
        try:
            shirt = hex_to_rgb(self.color_edit.text())
            self.status_label.setText("Procesando…")
            QApplication.setOverrideCursor(Qt.WaitCursor)
            QApplication.processEvents()
            mode = "integrado" if self.mode_combo.currentText() == "Integrado" else "eliminar"
            self.result_image = make_halftone(
                self.source_image,
                shirt_rgb=shirt,
                shape=self.shape_combo.currentText(),
                size=self.dot_size.value(),
                method="Tamaño variable" if self.method_combo.currentIndex() == 0 else "Tamaño uniforme",
                contrast=self.contrast.value(),
                angle=self.angle.value(),
                tolerance=self.tolerance.value(),
                mode=mode,
                profile=self.profile_combo.currentText()
            )
            QApplication.restoreOverrideCursor()
            self.export_btn.setEnabled(True)
            self.update_preview()
            self.statusBar().showMessage("Previsualización generada. Revisa el resultado antes de exportar.")
        except Exception as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Error al generar semitono", str(e))
            self.status_label.setText("Error de procesamiento")

    def export_png(self):
        if self.result_image is None:
            return
        suggested = "Halftone_548_resultado.png"
        if self.source_path:
            suggested = Path(self.source_path).stem + "_halftone548.png"
        path, _ = QFileDialog.getSaveFileName(self, "Exportar PNG transparente", suggested, "PNG (*.png)")
        if not path:
            return
        if not path.lower().endswith(".png"):
            path += ".png"
        try:
            self.result_image.save(path, format="PNG", dpi=(300, 300), optimize=True)
            QMessageBox.information(
                self, "Exportación completada",
                f"Se guardó el PNG con transparencia y metadatos de 300 DPI:\n{path}\n\n"
                "Importante: los 300 DPI son metadatos de impresión; el tamaño físico depende de los píxeles de la imagen."
            )
            self.statusBar().showMessage("PNG exportado correctamente")
        except Exception as e:
            QMessageBox.critical(self, "Error al exportar", str(e))


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_DISPLAY_NAME)
    app.setStyle("Fusion")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
