"""Launch the desktop application without forwarding user content to console logs."""

import sys

from PySide6.QtCore import qInstallMessageHandler
from PySide6.QtWidgets import QApplication, QMessageBox

from maskgrove.window import Window, interface_language


def create_window():
    # Decoder diagnostics can include arbitrary strings from the original file.
    qInstallMessageHandler(lambda *_: None)
    app = QApplication(["MaskGrove"])
    app.setApplicationName("MaskGrove")
    app.setOrganizationName("MaskGrove")
    app.setApplicationVersion("0.1.0-dev3")
    app.setStyle("Fusion")
    window = None

    def report(*_):
        if QApplication.instance():
            language = window.language if window is not None else interface_language()
            message = "Operazione interrotta." if language == "it" else "Operation interrupted."
            QMessageBox.warning(None, "MaskGrove", message)

    sys.excepthook = report
    window = Window(persist=True)
    return app, window


def main():
    app, window = create_window()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
