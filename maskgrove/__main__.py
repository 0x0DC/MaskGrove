"""Launch the desktop application without forwarding user content to console logs."""

import sys

from PySide6.QtCore import qInstallMessageHandler
from PySide6.QtWidgets import QApplication, QMessageBox

from maskgrove.window import Window


def create_window():
    # Decoder diagnostics can include arbitrary strings from the original file.
    qInstallMessageHandler(lambda *_: None)
    app = QApplication(["MaskGrove"])
    app.setApplicationName("MaskGrove")
    app.setOrganizationName("MaskGrove")
    app.setApplicationVersion("0.1.0-dev")
    app.setStyle("Fusion")

    def report(*_):
        if QApplication.instance():
            QMessageBox.warning(
                None, "MaskGrove", "Operazione interrotta. / Operation interrupted."
            )

    sys.excepthook = report
    return app, Window(persist=True)


def main():
    app, window = create_window()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
