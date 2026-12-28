"""Entry point for the optional macOS Chrome prototype, never the default build."""

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication, QMessageBox

from maskgrove import imaging
from maskgrove.__main__ import create_window
from tools.chrome_bridge import Bridge


def open_capture(window, png, connected):
    """Retain the current document on failure, cancellation or a lost sender."""
    if QApplication.activeModalWidget() or QApplication.activePopupWidget():
        return "busy"
    try:
        image = imaging.decode_image(png, png_only=True)
    except imaging.ImageError as error:
        return "too_large" if error.code == "too_large" else "invalid"

    if not connected():
        return "cancelled"
    if window.isMinimized():
        window.showNormal()
    window.raise_()
    window.activateWindow()
    if not window.can_discard(connected) or not connected():
        return "cancelled"
    window.install_image(image)
    return "opened"


def main():
    app, window = create_window()
    app.setApplicationVersion("0.1.0-dev4-chrome")
    window.setWindowTitle("MaskGrove · Chrome")
    try:
        bridge = Bridge(
            Path(sys.executable).resolve(),
            lambda png, connected: open_capture(window, png, connected),
        )
    except OSError:
        QMessageBox.warning(
            window,
            "MaskGrove · Chrome",
            window.t(
                "Collegamento non disponibile. Controlla se il prototipo è già aperto.",
                "Connection unavailable. Check if this prototype is already open.",
            ),
        )
        return 1
    window.show()
    try:
        return app.exec()
    finally:
        bridge.close()


if __name__ == "__main__":
    sys.exit(main())
