"""Render assets/localflow.svg to PNG + multi-size ICO (run with the project venv)."""
import sys
from pathlib import Path
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer
from PIL import Image

here = Path(__file__).parent
app = QGuiApplication(sys.argv)
r = QSvgRenderer(str(here / "localflow.svg"))
img = QImage(QSize(512, 512), QImage.Format_ARGB32)
img.fill(Qt.transparent)
p = QPainter(img); p.setRenderHint(QPainter.Antialiasing); r.render(p); p.end()
img.save(str(here / "localflow.png"))
Image.open(here / "localflow.png").save(here / "localflow.ico",
    sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("ok")
