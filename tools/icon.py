"""Generate an iconset from the same vector used in the title bar."""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QPainter, QPixmap

from maskgrove.art import LOGO, render


def main():
    app = QGuiApplication([])
    folder = Path("build/MaskGrove.iconset")
    folder.mkdir(parents=True, exist_ok=True)
    for logical in (16, 32, 128, 256, 512):
        for ratio, suffix in [(1, ""), (2, "@2x")]:
            size = logical * ratio
            pad = round(size * 0.095)
            tile = QPixmap(size, size)
            tile.fill(Qt.GlobalColor.transparent)
            with QPainter(tile) as painter:
                painter.drawPixmap(pad, pad, render(LOGO, size - 2 * pad, ratio=1))
            filename = folder / f"icon_{logical}x{logical}{suffix}.png"
            if not tile.save(str(filename)):
                raise RuntimeError("Could not export icon")
    app.quit()


if __name__ == "__main__":
    main()
