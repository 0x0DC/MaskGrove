"""In-memory image picker. Qt's standard file dialog records paths in QtProject."""

import os
from pathlib import Path
from string import Template

from PySide6.QtCore import QStandardPaths, Qt
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import QDialog, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QWidget

from . import art
from .samples import SAMPLE_FILES, SAMPLES
from .widgets import button, label, layout, rule, tint

_IMAGES = {".png", ".jpeg", ".jpg"}
_FOLDER = Qt.ItemDataRole.UserRole
_STYLE = Template("""
QLineEdit, QListWidget {
    background:$soft; border:1px solid $line; border-radius:8px;
    selection-background-color:$button; selection-color:white;
}
QLineEdit { padding:8px; }
QListWidget { background:$panel; padding:4px; outline:none; }
QListWidget::item { padding:6px; border-radius:5px; }
QListWidget::item:hover { background:$hover; }
QListWidget::item:selected { background:$tint; color:$accent; }
QLineEdit:focus, QListWidget:focus { border-color:#289FC4; }
QPushButton[role="place"] { text-align:left; }
""")


class SampleChooser(QDialog):
    """Choose one bundled PNG without opening a folder or remembering a path."""

    def __init__(self, parent):
        super().__init__(parent)
        t = parent.t
        self.choice = None
        self.setWindowTitle(t("Scegli un esempio", "Choose a sample"))
        self.setMinimumWidth(390)
        self.setStyleSheet('QPushButton[role="outline"] { text-align:left; padding:12px; }')
        outer = layout(self, padding=22, spacing=10)
        outer.addWidget(label(t("Esempi offline", "Offline samples"), "title"))
        outer.addWidget(label(t("Tutti i dati sono inventati.", "All data is fictional."), "muted"))
        outer.addSpacing(6)
        for name, (glyph, it, en) in SAMPLES.items():
            item = button(name, t(it, en), lambda n=name: self._select(n), glyph, role="outline")
            item.setAutoDefault(True)
            outer.addWidget(item)
        cancel = button("cancel", t("Annulla", "Cancel"), self.reject)
        outer.addWidget(cancel, 0, Qt.AlignmentFlag.AlignRight)
        tint(self, parent.dark)
        self.findChild(QPushButton, SAMPLE_FILES[0]).setFocus()

    def _select(self, name):
        self.choice = name
        self.accept()


def choose_sample(parent) -> str | None:
    dialog = SampleChooser(parent)
    try:
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return dialog.choice
        return None
    finally:
        dialog.deleteLater()


def choose(parent, *, save=False, start=None) -> Path | None:
    """Return a path only. The caller still opens or exclusively creates the file."""
    dialog = _Chooser(parent, save, Path(start) if start is not None else Path.home())
    try:
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return dialog.choice
        return None
    finally:
        dialog.deleteLater()


class _Items(QListWidget):
    def keyPressEvent(self, event):
        # Return can start editing on macOS instead of activating the item.
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            item = self.currentItem()
            if item and item.flags() & Qt.ItemFlag.ItemIsEnabled:
                item.setSelected(True)
                self.itemActivated.emit(item)
            return
        super().keyPressEvent(event)


class _Chooser(QDialog):
    def __init__(self, parent, save, start):
        super().__init__(parent)
        self.t = t = parent.t
        self.save = save
        self.choice = None
        self.folder = start.absolute()
        self.setWindowTitle(
            t("Esporta una nuova copia", "Export a new copy")
            if save
            else t("Apri immagine", "Open image")
        )
        self.resize(728, 490)
        colors = art.colors(parent.dark)
        self.setStyleSheet(_STYLE.substitute(colors))
        self.folder_icon = art.icon("open", colors["accent"])
        self.file_icon = art.icon("sample", colors["muted"])

        outer = layout(self, padding=20, spacing=12)
        top = QWidget()
        heading = layout(top, True)
        heading.addWidget(label(self.windowTitle(), "title"))
        heading.addStretch()
        heading.addWidget(label("PNG" if save else "PNG   ·   JPEG", "tag"))
        outer.addWidget(top)

        bar = QWidget()
        path = layout(bar, True)
        self.up = button(
            "up",
            t("Su", "Up"),
            self._up,
            role="outline",
            tip=t("Cartella superiore", "Parent folder"),
        )
        path.addWidget(self.up)
        self.location = QLineEdit()
        self.location.setObjectName("location")
        self.location.setAccessibleName(t("Percorso cartella", "Folder path"))
        self.location.returnPressed.connect(self._go)
        path.addWidget(self.location, 1)
        path.addWidget(button("go", t("Vai", "Go"), self._go, role="outline"))
        outer.addWidget(bar)

        browser = QWidget()
        row = layout(browser, True, spacing=14)
        places = QWidget()
        places.setMinimumWidth(140)
        shortcuts = layout(places, spacing=4)
        shortcuts.addWidget(label(t("POSIZIONI", "PLACES"), "section"))
        where = QStandardPaths.StandardLocation
        for key, title, place in (
            ("home", "Home", where.HomeLocation),
            ("desktop", t("Scrivania", "Desktop"), where.DesktopLocation),
            ("downloads", t("Download", "Downloads"), where.DownloadLocation),
            ("documents", t("Documenti", "Documents"), where.DocumentsLocation),
            ("pictures", t("Immagini", "Pictures"), where.PicturesLocation),
        ):
            shortcuts.addWidget(
                button(key, title, lambda p=place: self._place(p), "open", role="place")
            )
        shortcuts.addStretch()
        row.addWidget(places)
        self.files = _Items()
        self.files.setObjectName("files")
        self.files.setAccessibleName(t("Cartelle e immagini", "Folders and images"))
        self.files.setUniformItemSizes(True)
        self.files.itemActivated.connect(self._activate)
        row.addWidget(self.files, 1)
        outer.addWidget(browser, 1)
        if save:
            field = QWidget()
            line = layout(field, True)
            title = t("Nome file", "File name")
            line.addWidget(label(title, "heading"))
            self.filename = QLineEdit("redacted-001.png")
            self.filename.setObjectName("filename")
            self.filename.setAccessibleName(title)
            self.filename.returnPressed.connect(self._submit)
            line.addWidget(self.filename, 1)
            outer.addWidget(field)
        self.warning = label("", "warn", True)
        self.warning.hide()
        outer.addWidget(self.warning)
        outer.addWidget(rule())
        footer = QWidget()
        actions = layout(footer, True)
        actions.addStretch()
        actions.addWidget(button("cancel", t("Annulla", "Cancel"), self.reject, role="outline"))
        action = t("Esporta", "Export") if save else t("Apri", "Open")
        actions.addWidget(button("confirm", action, self._submit, role="primary"))
        outer.addWidget(footer)
        for control in self.findChildren(QPushButton):
            control.setAutoDefault(False)
        QShortcut("Ctrl+L", self, activated=self._edit_path)
        QShortcut("Alt+Up", self, activated=self._up)
        tint(self, parent.dark)
        self._visit(self.folder)
        if save:
            self.filename.setFocus()
            self.filename.setSelection(0, len("redacted-001"))

    def _warn(self, message):
        self.warning.setText(message)
        self.warning.show()

    def _edit_path(self):
        self.location.setFocus()
        self.location.selectAll()

    def _up(self):
        self._visit(self.folder.parent)

    def _place(self, place):
        location = QStandardPaths.writableLocation(place)
        if location:
            self._visit(Path(location))
        else:
            self._warn(self.t("Posizione non disponibile.", "Location unavailable."))

    def _go(self):
        try:
            self._visit(self.folder / Path(self.location.text()).expanduser())
        except RuntimeError:
            self._warn(self.t("Percorso non valido.", "Invalid path."))

    def _visit(self, directory):
        # List names only. Avoid system icons, thumbnails and opening special files.
        entries = []
        try:
            directory = directory.resolve(strict=True)
            with os.scandir(directory) as items:
                for entry in items:
                    if entry.name.startswith("."):
                        continue
                    folder = entry.is_dir(follow_symlinks=False)
                    if folder or (
                        Path(entry.name).suffix.lower() in _IMAGES
                        and entry.is_file(follow_symlinks=False)
                    ):
                        entries.append((folder, entry.name))
        except (OSError, ValueError, RuntimeError):
            self.location.setText(str(self.folder))
            self._warn(self.t("Cartella non accessibile.", "Cannot access that folder."))
            return
        self.warning.hide()
        self.folder = directory
        self.location.setText(str(directory))
        self.up.setEnabled(directory != directory.parent)
        self.files.clear()
        for folder, name in sorted(entries, key=lambda row: (not row[0], row[1].casefold())):
            item = QListWidgetItem(self.folder_icon if folder else self.file_icon, name)
            item.setData(_FOLDER, folder)
            if self.save and not folder:
                item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.files.addItem(item)
        if not entries:
            empty = QListWidgetItem(self.t("Nessuna cartella o immagine", "No folders or images"))
            empty.setFlags(Qt.ItemFlag.NoItemFlags)
            self.files.addItem(empty)
        self.files.setFocus()

    def _activate(self, item):
        if item.data(_FOLDER):
            self._visit(self.folder / item.text())
        elif not self.save and item.flags() & Qt.ItemFlag.ItemIsEnabled:
            self._submit()

    def _submit(self):
        t = self.t
        if self.location.text() != str(self.folder):
            self._go()
            return
        if self.save:
            name = self.filename.text().strip()
            if not name or Path(name).name != name or name in (".", "..") or "\0" in name:
                self._warn(t("Inserisci un nome file.", "Enter a file name."))
                return
            path = self.folder / name
            if not path.suffix:
                path = path.with_suffix(".png")
            if path.suffix.lower() != ".png":
                self._warn(t("Usa l’estensione .png.", "Use the .png extension."))
                return
            try:
                path.lstat()  # Includes dangling links. Never offer to replace any entry.
            except FileNotFoundError:
                pass
            except OSError:
                self._warn(t("Nome o cartella non validi.", "Invalid name or folder."))
                return
            else:
                self._warn(t("Nome già in uso. Scegline un altro.", "Name taken. Choose another."))
                self.filename.setFocus()
                return
        else:
            item = self.files.currentItem()
            if not item or not item.isSelected():
                self._warn(t("Seleziona un’immagine.", "Select an image."))
                return
            path = self.folder / item.text()
            if item.data(_FOLDER):
                self._visit(path)
                return
            if not path.is_file():
                self._warn(t("Immagine non disponibile.", "Image unavailable."))
                return
        self.choice = path
        self.accept()
