"""Probe the native accessibility tree with test data, leaving VoiceOver untouched."""

import ctypes
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PySide6.QtGui import QAccessible
from PySide6.QtWidgets import QApplication, QPushButton

from maskgrove.chooser import SampleChooser
from maskgrove.window import Window
from tests.test_window import EMAIL, IP, Pending

SAMPLE, EXPORT, EMAIL_VALUE, IP_VALUE, CONFIRMATION, CATEGORY = (1, 2, 4, 8, 16, 32)
LIGHT, DARK, VERSION, LANGUAGE = (64, 128, 256, 512)


def check(language, app, library):
    window = Window(Pending())
    window.language = language
    window.retranslate()
    window.show()

    def expect(flags, lang=language):
        app.processEvents()
        if library.maskgrove_accessibility(int(lang == "en")) != flags:
            raise RuntimeError("Unexpected AppKit accessibility state")

    try:
        expect(SAMPLE | LIGHT | LANGUAGE)
        window.controls["language"].click()
        expect(SAMPLE | LIGHT | LANGUAGE, "it" if language == "en" else "en")
        window.controls["language"].click()
        expect(SAMPLE | LIGHT | LANGUAGE)
        picker = SampleChooser(window)
        picker.show()
        expect(LIGHT | DARK | VERSION)
        picker.reject()
        window.example()
        window.runner.finish("ok", [EMAIL, IP])
        expect(EXPORT | CATEGORY | LANGUAGE)
        panel = window.panel.scroll.widget()
        panel.findChild(QPushButton, "reveal1").click()
        expect(EXPORT | CATEGORY | EMAIL_VALUE | LANGUAGE)
        panel.findChild(QPushButton, "reveal2").click()
        expect(EXPORT | CATEGORY | IP_VALUE | LANGUAGE)
        window.add((307, 482, 86, 25))
        window.preview()
        expect(EXPORT | CONFIRMATION | LANGUAGE)
        window.canvas.zoom(4)
        expect(EXPORT | CONFIRMATION | LANGUAGE)
    finally:
        window.session.saved = window.session.state
        window.close()


def main():
    if sys.platform != "darwin":
        raise SystemExit("Use a Mac with a graphical session.")
    os.environ["QT_QPA_PLATFORM"] = "cocoa"
    app = QApplication([])
    app.setStyle("Fusion")
    QAccessible.setActive(True)
    with tempfile.TemporaryDirectory() as folder:
        library_path = Path(folder) / "probe.dylib"
        subprocess.run(
            [
                "xcrun",
                "swiftc",
                "-emit-library",
                "-o",
                library_path,
                Path(__file__).with_suffix(".swift"),
            ],
            check=True,
        )
        library = ctypes.CDLL(str(library_path))
        for lang in ("it", "en"):
            check(lang, app, library)
            print(f"{lang} AppKit checks passed")


if __name__ == "__main__":
    main()
