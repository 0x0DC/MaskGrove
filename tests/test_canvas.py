"""PL-04/05. Exercise actual Qt input events at both display densities."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtCore import QObject, QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from maskgrove import imaging
from maskgrove.canvas import Canvas
from maskgrove.detection import Hit
from maskgrove.window import Window

ROOT = Path(__file__).resolve().parents[1]
LEFT = Qt.MouseButton.LeftButton
ZOOMS = (0.25, 1, 1.75, 4)


@pytest.mark.parametrize("density", [1, 2])
def test_canvas_at_native_density(tmp_path, density):
    # Qt reads the screen scale when QApplication starts, once per process.
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_SCALE_FACTOR=str(density))
    env.pop("QT_SCREEN_SCALE_FACTORS", None)
    subprocess.run(
        [sys.executable, "-m", "tests.test_canvas", str(density), str(tmp_path)],
        cwd=ROOT,
        env=env,
        check=True,
        timeout=30,
    )


def drag(canvas, start, end):
    QTest.mousePress(canvas, LEFT, pos=start)
    QTest.mouseMove(canvas, end)
    QTest.mouseRelease(canvas, LEFT, pos=end)


def check_corners(app, density, folder):
    # Rotate before encoding so the on-screen grid differs from the stored grid.
    reference = Image.new("RGB", (160, 96), "white")
    corners = [
        (0, 0, "red"),
        (144, 0, "blue"),
        (0, 80, "green"),
        (144, 80, "orange"),
    ]
    for x, y, color in corners:
        reference.paste(color, (x, y, x + 16, y + 16))
    path = folder / "sideways@2x.png"
    exif = Image.Exif()
    exif[274] = 6
    reference.transpose(Image.Transpose.ROTATE_90).save(path, exif=exif)
    source = imaging.load_image(path)
    assert source.devicePixelRatio() == 1
    canvas = Canvas()
    canvas.resize(760, 520)
    canvas.show()
    app.processEvents()
    assert canvas.devicePixelRatioF() == density
    drawn = []
    canvas.drawn.connect(drawn.append)
    for zoom in ZOOMS:
        drawn.clear()
        canvas.set_image(source, reset=True)
        canvas.zoom(zoom)
        canvas.set_mode("pan")
        drag(canvas, QPoint(380, 260), QPoint(392, 252))
        origin = QPointF(392 - 80 * zoom, 252 - 48 * zoom)
        assert canvas.bounds() == QRectF(origin.x(), origin.y(), 160 * zoom, 96 * zoom)
        grab = canvas.grab().toImage()
        canvas.set_mode("draw")
        for x, y, _ in corners:
            center = origin + QPointF(x + 8, y + 8) * zoom
            assert canvas.source(center) == QPointF(x + 8, y + 8)
            rgb = grab.pixelColor((center * density).toPoint()).getRgb()[:3]
            assert rgb == reference.getpixel((x + 8, y + 8))
            # Drag from within the screenshot past the edge in all four directions.
            inward = QPointF(-8 if x else 8, -8 if y else 8)
            drag(
                canvas, (center + inward * zoom).toPoint(), (center - inward * (zoom + 1)).toPoint()
            )
        assert drawn == [(x, y, 16, 16) for x, y, _ in corners]
        result = folder / f"covered-{zoom}.png"
        imaging.save_new(result, imaging.prepare_export(source, drawn))
        expected = reference.copy()
        for x, y, _ in corners:
            expected.paste("black", (x, y, x + 16, y + 16))
        with Image.open(result) as actual:
            assert actual.size == expected.size
            assert actual.tobytes() == expected.tobytes()
    canvas.close()


class DeferredRunner(QObject):
    finished = Signal(int, str, object)

    def start(self, image, job):
        self.job = job

    def cancel(self):
        pass


def check_ticket(app, density):
    examples = ROOT / "examples"
    labels = json.loads((examples / "ticket-light.json").read_text())["labels"]
    [client] = [label for label in labels if label["kind"] == "client"]
    assert client["text"] == "CLI-042"
    x, y, w, h = client["rect"]
    window = Window(DeferredRunner())
    window.resize(1280, 800)
    window.show()
    app.processEvents()
    assert window.open_path(examples / "ticket-light.png")
    window.runner.finished.emit(window.runner.job, "ok", [])
    app.processEvents()
    canvas = window.canvas
    assert canvas.devicePixelRatioF() == density
    # Align source and logical pixel edges for the exact-size first gesture.
    window.resize(window.width() + canvas.width() % 2, window.height() + canvas.height() % 2)
    app.processEvents()
    canvas.fit()
    canvas.zoom(1)
    QTest.mouseClick(window.controls["draw"], LEFT)
    frame = canvas.screen(client["rect"])
    drag(canvas, frame.topLeft().toPoint(), frame.bottomRight().toPoint())
    session = window.session
    key = window.selected

    def current():
        return session.state.get(key).rect

    anchor = frame.center()
    for zoom in ZOOMS:
        canvas.zoom(zoom, anchor)
        assert current() == (x, y, w, h)
        assert canvas.screen(current()).center() == anchor
        assert canvas.screen(current()).width() == w * zoom
    drag(canvas, anchor.toPoint(), anchor.toPoint() - QPoint(16, 12))
    assert current() == (x - 4, y - 3, w, h)
    handle = canvas.screen(current()).bottomRight().toPoint() - QPoint(2, 3)
    drag(canvas, handle, handle + QPoint(32, 24))
    padded = (x - 4, y - 3, w + 8, h + 6)
    assert current() == padded
    QTest.keyClick(canvas, Qt.Key.Key_Left, Qt.KeyboardModifier.ShiftModifier)
    QTest.keyClick(canvas, Qt.Key.Key_Right, Qt.KeyboardModifier.AltModifier)
    assert current() == (x - 14, y - 3, w + 9, h + 6)
    for _ in range(2):
        QTest.mouseClick(window.controls["undo"], LEFT)
    assert current() == padded
    QTest.keyClick(canvas, Qt.Key.Key_Delete)
    assert not session.state.regions
    QTest.mouseClick(window.controls["undo"], LEFT)
    assert current() == padded
    QTest.mouseClick(window.controls["redo"], LEFT)
    assert not session.state.regions
    QTest.mouseClick(window.controls["undo"], LEFT)
    QTest.mouseClick(canvas, LEFT, pos=canvas.screen(padded).center().toPoint())
    assert window.selected == canvas.selected == key
    before = window.image.cacheKey(), session.state, session.revision
    dismissed = []

    def cancel_switch():
        box = app.activeModalWidget()
        if isinstance(box, QMessageBox):
            dismissed.append(True)
            QTest.keyClick(box, Qt.Key.Key_Escape)

    QTimer.singleShot(0, cancel_switch)
    assert session.dirty and not window.open_path(examples / "ticket-dark.png")
    assert dismissed and window.session is session
    assert (window.image.cacheKey(), session.state, session.revision) == before
    assert window.selected == canvas.selected == key
    session.saved = session.state
    check_pending_gestures(app, window)
    check_overlapping_edits(app, window)
    check_keyboard_pan(window)
    window.session.saved = window.session.state
    window.close()


def check_pending_gestures(app, window):
    assert window.open_path(ROOT / "examples" / "ticket-dark.png")
    canvas = window.canvas
    runner = window.runner
    start = canvas.center().toPoint()
    end = start + QPoint(40, 20)
    window.set_mode("draw")
    QTest.mousePress(canvas, LEFT, pos=start)
    QTest.mouseMove(canvas, end)
    hit = Hit("ipv4", "192.0.2.42", (310, 406, 101, 17), False, "ipv4")
    runner.finished.emit(runner.job, "ok", [hit])
    app.processEvents()
    QTest.mouseRelease(canvas, LEFT, pos=end)
    assert [r.kind for r in window.session.state.regions] == ["ipv4", "manual"]

    window.analyze()
    window.set_mode("pan")
    old = canvas.offset
    QTest.mousePress(canvas, LEFT, pos=start)
    QTest.mouseMove(canvas, start + QPoint(10, 5))
    runner.finished.emit(runner.job, "ok", [hit])
    app.processEvents()
    QTest.mouseMove(canvas, end)
    QTest.mouseRelease(canvas, LEFT, pos=end)
    assert canvas.offset == old + QPointF(end - start)

    # A new result changes the region list while the pointer is down. Neither
    # the active manual region nor its geometry has changed under the gesture.
    window.set_mode("select")
    canvas.zoom(1)
    key = window.selected
    hits = [hit]
    for resize in (False, True):
        window.analyze()
        original = window.session.state.get(key).rect
        x, y, w, h = original
        frame = canvas.screen(original)
        start = (frame.bottomRight() if resize else frame.center()).toPoint()
        end = start + QPoint(14, 8)
        QTest.mousePress(canvas, LEFT, pos=start)
        QTest.mouseMove(canvas, start + QPoint(3, 2))
        hits.append(Hit("email", "a@example.com", (120, 55 * len(hits), 140, 20), False, "email"))
        runner.finished.emit(runner.job, "ok", hits)
        app.processEvents()
        QTest.mouseMove(canvas, end)
        QTest.mouseRelease(canvas, LEFT, pos=end)
        expected = (x, y, w + 14, h + 8) if resize else (x + 14, y + 8, w, h)
        assert window.session.state.get(key).rect == expected
        window.undo()
        assert window.session.state.get(key).rect == original
        assert len(window.session.state.regions) == len(hits) + 1
        window.redo()
        assert window.session.state.get(key).rect == expected


def check_overlapping_edits(app, window):
    canvas = window.canvas
    first = window.selected
    rect = window.session.state.get(first).rect
    window.add(rect)
    second = window.selected
    window.select(first, reveal=True)
    app.processEvents()
    start = canvas.screen(rect).center().toPoint()
    drag(canvas, start, start + QPoint(7, 3))
    assert window.selected == first
    x, y, w, h = rect
    assert window.session.state.get(first).rect == (x + 7, y + 3, w, h)
    assert window.session.state.get(second).rect == rect

    # Changing selection or replacing the original box must cancel a stale edit.
    for change_selection in (True, False):
        window.select(first)
        QTest.mousePress(canvas, LEFT, pos=start)
        QTest.mouseMove(canvas, start + QPoint(2, 1))
        assert canvas.draft is not None
        if change_selection:
            window.select(second)
        else:
            window.modify(first, rect)
        revision = window.session.revision
        QTest.mouseRelease(canvas, LEFT, pos=start + QPoint(18, 12))
        assert window.session.revision == revision


def check_keyboard_pan(window):
    canvas = window.canvas
    canvas.zoom(4)
    revision = window.session.revision
    assert window.selected is not None
    for mode in ("pan", "space", "preview"):
        if mode == "preview":
            window.preview()
            assert canvas.preview
        elif mode == "space":
            window.set_mode("select")
            QTest.keyPress(canvas, Qt.Key.Key_Space)
        else:
            window.set_mode("pan")
        start = QPointF(canvas.offset)
        QTest.keyClick(canvas, Qt.Key.Key_Right)
        assert canvas.offset == start - QPointF(32, 0)
        QTest.keyClick(canvas, Qt.Key.Key_Down, Qt.KeyboardModifier.ShiftModifier)
        assert canvas.offset == start - QPointF(32, 160)
        QTest.keyClick(canvas, Qt.Key.Key_Left)
        QTest.keyClick(canvas, Qt.Key.Key_Up, Qt.KeyboardModifier.ShiftModifier)
        assert canvas.offset == start
        assert window.session.revision == revision
        if mode == "space":
            QTest.keyRelease(canvas, Qt.Key.Key_Space)


if __name__ == "__main__":
    app = QApplication([])
    density = int(sys.argv[1])
    check_corners(app, density, Path(sys.argv[2]))
    check_ticket(app, density)
