"""Exercise the picker with synthetic paths and a temporary Qt home."""

import os
import subprocess
import sys
from pathlib import Path


def test_private_picker(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    cwd = home / "work"
    cwd.mkdir()
    env = dict(
        os.environ,
        HOME=str(home),
        CFFIXED_USER_HOME=str(home),
        TMPDIR=str(tmp_path),
        XDG_CONFIG_HOME=str(home / ".config"),
        XDG_CACHE_HOME=str(home / ".cache"),
        XDG_DATA_HOME=str(home / ".data"),
        QT_QPA_PLATFORM="offscreen",
    )
    subprocess.run(
        [sys.executable, "-IB", str(Path(__file__).resolve()), str(home)],
        cwd=cwd,
        env=env,
        timeout=15,
        check=True,
    )


def exercise(home):
    from PySide6.QtCore import QDir, Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QWidget

    from maskgrove import art
    from maskgrove.chooser import _Chooser, choose

    assert Path.home() == home == Path(QDir.homePath())
    start = home / "MG_PICK_TEST"
    folder = start / "Test images"
    folder.mkdir(parents=True)
    (folder / "test.JpG").write_bytes(b"synthetic")
    (folder / "ignore.txt").touch()
    (folder / ".secret.png").touch()
    if hasattr(os, "mkfifo"):
        os.mkfifo(folder / "pipe.png")
    link = folder / "link.png"
    link.symlink_to(folder / "missing.png")

    class Host(QWidget):
        dark = False

        def t(self, it, en):
            return it if self.dark else en

    app = QApplication([])
    parent = Host()
    parent.setStyleSheet(art.style(False))
    parent.show()
    opened = _Chooser(parent, False, start)
    opened.show()
    app.processEvents()
    assert opened.windowTitle() == "Open image"
    opened.files.setCurrentRow(0)
    QTest.keyClick(opened.files, Qt.Key.Key_Return)
    assert opened.folder == folder
    assert opened.files.count() == 1
    assert opened.files.item(0).text() == "test.JpG"
    opened.up.click()
    assert opened.folder == start
    opened.location.setText("missing")
    QTest.keyClick(opened.location, Qt.Key.Key_Return)
    assert opened.warning.isVisible() and opened.folder == start
    opened.location.setText(folder.name)
    QTest.keyClick(opened.location, Qt.Key.Key_Return)
    assert opened.folder == folder
    opened.files.setCurrentRow(0)
    QTest.keyClick(opened.files, Qt.Key.Key_Return)
    assert opened.choice == folder / "test.JpG"

    parent.dark = True
    parent.setStyleSheet(art.style(True))
    saved = _Chooser(parent, True, folder)
    saved.show()
    app.processEvents()
    assert saved.windowTitle() == "Esporta una nuova copia"
    assert saved.filename.text() == "redacted-001.png"
    for blocked in ("test.JpG", "../outside.png", "link.png", "", "a/b"):
        saved.filename.setText(blocked)
        QTest.keyClick(saved.filename, Qt.Key.Key_Return)
        assert saved.warning.isVisible() and saved.choice is None
    existing = folder / "existing.png"
    existing.write_bytes(b"keep")
    saved.filename.setText("existing")
    QTest.keyClick(saved.filename, Qt.Key.Key_Return)
    assert saved.choice is None and existing.read_bytes() == b"keep"
    saved.filename.setText("new")
    QTest.keyClick(saved.filename, Qt.Key.Key_Return)
    assert saved.choice == folder / "new.png"
    assert not saved.choice.exists()

    def open_double_click():
        dialog = app.activeModalWidget()
        view = dialog.files
        item = view.findItems("test.JpG", Qt.MatchFlag.MatchExactly)[0]
        point = view.visualItemRect(item).center()
        QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=point)
        QTest.mouseDClick(view.viewport(), Qt.MouseButton.LeftButton, pos=point)

    QTimer.singleShot(0, open_double_click)
    assert choose(parent, start=folder) == folder / "test.JpG"

    def cancel():
        dialog = app.activeModalWidget()
        assert dialog.folder == start
        QTest.keyClick(dialog, Qt.Key.Key_Escape)

    QTimer.singleShot(0, cancel)
    assert choose(parent, start=start) is None
    parent.close()


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    exercise(Path(sys.argv[1]))
