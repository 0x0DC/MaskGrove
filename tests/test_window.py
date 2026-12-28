"""Go through the widget signals and the actual image verifier with synthetic data."""

import os
from pathlib import Path
from unittest.mock import patch

import pytest
from PIL import Image
from PySide6.QtCore import QEvent, QMimeData, QObject, QPoint, QSettings, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAccessible, QDragEnterEvent, QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QCheckBox, QLabel, QPushButton, QWidget

from maskgrove import art, chooser, imaging
from maskgrove.detection import Hit
from maskgrove.samples import SAMPLE_FILES, sample_path
from maskgrove.window import Window, interface_language

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
EMAIL = Hit("email", "marta@example.com", (304, 319, 230, 29), False, "email")
IP = Hit("ipv4", "10.1.2.3", (305, 400, 90, 28), False, "ipv4")
BUILD = Hit("ipv4", IP.text, (305, 560, 90, 28), True, "version")


class Pending(QObject):
    finished = Signal(int, str, object)
    job = 0

    def start(self, image, job):
        self.job = job

    def cancel(self):
        if self.job:
            self.finish("cancelled", [])

    def finish(self, status="ok", hits=(EMAIL, IP, BUILD)):
        job, self.job = self.job, 0
        self.finished.emit(job, status, hits)


@pytest.fixture
def window():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    w = Window(Pending())
    w.language = "it"
    w.retranslate()
    w.resize(1010, 604)
    w.errors = []
    w.notify = lambda *args: w.errors.append(args)
    w.ask = lambda *_: False
    w.show()
    app.processEvents()
    yield w
    w.ask = lambda *_: True
    w.close()
    w.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def panel(w, name, typ=QPushButton):
    return w.panel.scroll.widget().findChild(typ, name)


def run_picker(trigger, action):
    """Run a keyboard or mouse action in the real modal dialog."""
    seen = []

    def interact():
        dialog = QApplication.activeModalWidget()
        if not isinstance(dialog, chooser.SampleChooser):
            if dialog:
                dialog.reject()
            return
        try:
            action(dialog)
            seen.append(not dialog.isVisible())
        finally:
            if dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(0, interact)
    trigger()
    assert seen == [True]


@pytest.mark.parametrize("language", ["it", "en"])
def test_choose_samples_with_keyboard(window, language):
    w = window
    w.language = language
    w.retranslate()
    labels = (
        ["Ticket chiaro", "Ticket scuro", "IP o versione?"]
        if language == "it"
        else ["Light ticket", "Dark ticket", "IP or version?"]
    )
    for index, name in enumerate(SAMPLE_FILES):
        source = w.controls["all_samples" if not index else "samples"]
        assert source.isVisible() and source.accessibleName()
        source.setFocus()
        observed = []

        def choose(dialog, index=index, observed=observed):
            for step in range(index + 1):
                if step:
                    QTest.keyClick(dialog.focusWidget(), Qt.Key.Key_Tab)
                focused = dialog.focusWidget()
                observed.append(
                    QAccessible.queryAccessibleInterface(focused).text(QAccessible.Text.Name)
                )
            QTest.keyClick(focused, Qt.Key.Key_Return)

        run_picker(source.click, choose)
        assert observed == labels[: index + 1]
        expected = name if language == "it" else name.replace(".png", "-en.png")
        assert w.image == imaging.load_image(EXAMPLES / expected)
        assert w.status == "busy" and w.focusWidget() is w.canvas
        w.runner.finish("ok", [EMAIL, IP])
        QApplication.processEvents()


@pytest.mark.parametrize(
    ("preferred", "expected"),
    [
        (["en-GB", "it-IT"], "en"),
        (["de-DE", "it_CH", "en-US"], "it"),
        (["fr-FR"], "en"),
        (["C"], "it"),
    ],
)
def test_language_follows_supported_ui_preferences(tmp_path, preferred, expected):
    settings = QSettings(str(tmp_path / "test.ini"), QSettings.Format.IniFormat)
    settings.setValue("AppleLanguages", ["it-IT", "en-US"])
    settings.setValue("language", "unknown")
    with patch("maskgrove.window.QLocale") as locale:
        locale.system.return_value.uiLanguages.return_value = preferred
        assert interface_language(settings) == expected


def test_language_button_persists_only_the_choice(window, tmp_path, monkeypatch):
    def settings(*_):
        return QSettings(str(tmp_path / "prefs.ini"), QSettings.Format.IniFormat)

    monkeypatch.setattr("maskgrove.window.QSettings", settings)
    window.settings = settings()
    for caption, tip, language in [
        ("English", "Passa all’inglese", "en"),
        ("Italiano", "Switch to Italian", "it"),
    ]:
        button = window.controls["language"]
        assert button.text() == button.accessibleName() == caption
        assert button.toolTip() == button.accessibleDescription() == tip
        button.setFocus()
        QTest.keyClick(button, Qt.Key.Key_Space)
        assert window.language == language and window.focusWidget() is button
        window.settings.sync()
        restarted = Window(Pending(), persist=True)
        try:
            assert restarted.language == language
            assert restarted.hero.text() == window.hero.text()
            assert restarted.settings.allKeys() == ["language"]
        finally:
            restarted.close()
            restarted.deleteLater()


def test_switch_translates_current_work_without_replacing_pixels_or_restart(window):
    w = window
    change = w.controls["language"].click
    change()
    assert w.controls["choose"].text() == "Open image"
    w.controls["example"].click()
    assert w.image == imaging.load_image(EXAMPLES / "ticket-light-en.png")
    w.add_center()
    session, image, job, key = w.session, w.image, w.job, w.selected
    change()
    assert w.controls["scan"].text() == "Interrompi"
    assert w.image is image and w.job == w.runner.job == job
    w.runner.finish("ok", [EMAIL, IP])
    assert w.session is session and w.session.state.get(key).kind == "manual"
    email = next(r for r in session.state.regions if r.kind == "email")
    panel(w, f"reveal{email.key}").click()
    assert w.panel.open_text
    change()
    assert w.panel.open_text is None and w.selected == email.key
    assert panel(w, "analysis", QLabel).text() == "Local analysis complete"
    w.preview()
    proof = w.proof
    panel(w, "confirm", QCheckBox).click()
    assert w.may_export()
    change()
    assert w.proof is proof and w.image is image and w.job == job
    assert not w.may_export() and not panel(w, "confirm", QCheckBox).isChecked()
    assert panel(w, "confirm", QCheckBox).text() == "Ho controllato l’anteprima"
    w.ask = lambda *_: True
    assert w.example() and w.image == imaging.load_image(EXAMPLES / "ticket-light.png")


def test_english_help_errors_and_category_prompt(window):
    w = window
    w.switch_language()
    w.help()
    title, help_text = w.errors.pop()
    assert title == "Controls and privacy" and "reopen it from Samples" in help_text
    w.error("read")
    assert w.errors.pop() == ("MaskGrove", "Could not read the file.")
    w.example()
    w.runner.finish("ok", [IP])
    prompts = []
    w.ask = lambda *args: prompts.append(args)
    panel(w, "category_ipv4", QCheckBox).click()
    assert prompts.pop() == ("Exclude 1 region in this category?", "Exclude")
    w.analyze()
    w.runner.finish("ok", [IP, BUILD])
    panel(w, "toggle1").click()
    panel(w, "category_ipv4", QCheckBox).click()
    assert prompts.pop() == (
        "Exclude 1 region in this category?\nAt least one region still needs review.",
        "Exclude",
    )


def test_quick_sample_cancel_and_decline_discard(window):
    w = window
    w.controls["example"].click()
    assert w.image == imaging.load_image(EXAMPLES / "ticket-light.png")
    w.runner.finish("ok", [EMAIL, IP])
    w.add_center()
    w.preview()
    w.confirm(True)
    assert w.may_export() and w.session.dirty
    session, proof, job = w.session, w.proof, w.job
    opener = w.controls["samples"]
    for action in [
        lambda dialog: QTest.keyClick(dialog, Qt.Key.Key_Escape),
        lambda dialog: dialog.findChild(QPushButton, "cancel").click(),
        lambda dialog: dialog.findChild(QPushButton, "ticket-dark.png").click(),
    ]:
        w.controls["help"].setFocus()
        run_picker(opener.click, action)
        QApplication.processEvents()
        assert w.focusWidget() is opener
        assert w.session is session and w.proof is proof and w.job == job and w.may_export()
    w.ask = lambda *_: True
    run_picker(opener.click, lambda d: d.findChild(QPushButton, "ticket-dark.png").click())
    assert w.session is not session and w.proof is None and not w.may_export()
    assert w.image == imaging.load_image(EXAMPLES / "ticket-dark.png")


def test_missing_bundled_sample_keeps_current_document(window, tmp_path, monkeypatch):
    window.example()
    original = window.image
    job = window.job
    monkeypatch.setattr("sys.frozen", True, raising=False)
    monkeypatch.setattr("sys._MEIPASS", str(tmp_path), raising=False)
    assert not window.example("ticket-dark.png")
    assert window.image is original and window.job == job
    assert window.errors and str(tmp_path) not in repr(window.errors)
    with pytest.raises(ValueError):
        sample_path("../other.png")


def test_cancel_after_scan_rebuilds_review_panel(window):
    w = window
    w.example()
    w.runner.finish("ok", [EMAIL])
    w.analyze()
    panel(w, "select1").setFocus()
    assert w.focusWidget() is panel(w, "select1")

    def finish_and_cancel(dialog):
        w.runner.finish("ok", [EMAIL, IP])
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        dialog.reject()

    run_picker(w.choose_sample, finish_and_cancel)
    assert w.focusWidget() is w.controls["samples"]
    assert w.status == "ok" and len(w.session.state.regions) == 2


def test_cancel_sample_shortcut_restores_keyboard_focus(window):
    w = window
    w.example()
    w.runner.finish("ok", [EMAIL])
    QApplication.processEvents()
    w.windowHandle().requestActivate()
    w.canvas.setFocus()
    if not QTest.qWaitForWindowActive(w, 500):
        with pytest.warns(DeprecationWarning, match="QApplication.setActiveWindow"):
            QApplication.setActiveWindow(w)
    run_picker(
        lambda: QTest.keyClick(
            w.canvas,
            Qt.Key.Key_O,
            Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier,
        ),
        lambda dialog: QTest.keyClick(dialog, Qt.Key.Key_Escape),
    )
    assert w.focusWidget() is w.canvas


def test_review_and_confirmation_are_enforced(window, tmp_path, monkeypatch):
    w = window
    original = EXAMPLES / "build-vs-ip.png"
    before = original.read_bytes()
    assert w.open_path(original)
    assert not w.controls["preview"].isEnabled()
    w.add((307, 482, 86, 25))
    w.runner.finish()
    assert len(w.session.state.regions) == 4 and not w.may_preview()
    key = w.session.state.group("review")[0].key
    w.preview()
    assert not w.proof
    panel(w, f"reject{key}").click()
    assert w.may_preview() and len(w.session.state.group("cover")) == 3
    w.controls["preview"].click()
    target = tmp_path / "out.png"
    assert w.proof and not w.may_export() and not w.save_to(target)
    assert not target.exists()
    panel(w, "confirm", QCheckBox).click()
    assert w.controls["export"].isEnabled()
    monkeypatch.setattr(chooser, "choose", lambda *a, **k: None)
    w.controls["export"].click()
    assert w.session.dirty and w.message.isHidden()
    assert w.save_to(target)
    assert not w.session.dirty and target.read_bytes() == w.proof.data
    with Image.open(target) as copy, Image.open(original) as base:
        assert copy.mode == "RGB" and not copy.info
        for rect in [EMAIL.rect, IP.rect, (307, 482, 86, 25)]:
            x, y, width, height = rect
            assert copy.crop((x, y, x + width, y + height)).getbbox() is None
        box = (305, 560, 395, 588)
        assert copy.crop(box).tobytes() == base.convert("RGB").crop(box).tobytes()
    assert original.read_bytes() == before
    w.preview()
    w.add_center()
    w.preview()
    assert not w.may_export()
    panel(w, "confirm", QCheckBox).click()
    assert not w.save_to(target) and w.errors
    w.switch_language()
    assert not w.may_export()
    assert w.controls["export"].text() == "Export PNG"


def test_reveal_and_accessibility(window):
    w = window
    w.example()
    w.runner.finish()
    host = w.panel.scroll.widget()

    def labels():
        for widget in host.findChildren(QWidget):
            interface = QAccessible.queryAccessibleInterface(widget)
            if interface:
                for kind in (
                    QAccessible.Text.Name,
                    QAccessible.Text.Description,
                    QAccessible.Text.Value,
                ):
                    yield interface.text(kind)
            if isinstance(widget, QLabel):
                yield widget.text()

    assert all(EMAIL.text not in value for value in labels())
    panel(w, "reveal1").click()
    assert w.selected == 1 and w.canvas.selected == 1
    assert EMAIL.text in list(labels())
    panel(w, "select2").click()
    assert w.selected == 2
    assert all(EMAIL.text not in value for value in labels())
    w.select(1)
    assert w.panel.rows[1].property("selected")
    for lang in ("it", "en"):
        assert w.language == lang
        for b in w.findChildren(QPushButton):
            if b.isVisible():
                assert b.accessibleName()
        w.controls["language"].click()


def test_category_exceptions_and_manual_region_survive_rescan(window):
    w = window
    w.example()
    w.runner.finish()
    panel(w, "toggle2").click()
    panel(w, "category_ipv4", QCheckBox).click()
    assert not w.session.state.disabled
    w.ask = lambda *_: True
    panel(w, "category_ipv4", QCheckBox).click()
    assert w.may_preview() and len(w.session.state.group("exclude")) == 2
    panel(w, "category_ipv4", QCheckBox).click()
    assert not w.may_preview() and [r.key for r in w.session.state.group("exclude")] == [2]
    panel(w, "accept3").click()
    w.add_center()
    key = w.selected
    w.analyze()
    w.runner.finish()
    assert w.session.state.get(key).kind == "manual"
    assert w.session.state.get(3).decision == "cover"
    assert w.session.state.get(2).decision == "exclude"


@pytest.mark.parametrize("outcome", ["error", "cancelled", "no_text", "none"])
def test_empty_manual_review_needs_two_actions(window, outcome):
    w = window
    w.example()
    if outcome == "cancelled":
        w.controls["scan"].click()
    else:
        w.runner.finish("ok" if outcome == "none" else outcome, [])
    assert w.status == outcome and not w.may_preview()
    panel(w, "manual").click()
    w.preview()
    assert any("Nessuna copertura" in x.text() for x in w.panel.findChildren(QLabel))
    assert not w.may_export()
    panel(w, "confirm", QCheckBox).click()
    assert w.may_export()
    w.preview()
    w.analyze()
    assert not w.manual_approved and not w.may_preview()


def test_switch_ignores_stale_jobs_and_failed_load_preserves_document(window, tmp_path):
    w = window
    w.example()
    old = w.job
    image = tmp_path / "rotated.jpg"
    Image.new("RGB", (380, 240), "blue").save(image)
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(image))])
    args = (
        QPoint(5, 5),
        Qt.DropAction.CopyAction,
        mime,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    enter = QDragEnterEvent(*args)
    drop = QDropEvent(*args)
    w.dragEnterEvent(enter)
    w.dropEvent(drop)
    assert enter.isAccepted() and drop.isAccepted() and w.image.width() == 380
    w.runner.finished.emit(old, "ok", [EMAIL])
    assert not w.session.state.regions and w.status == "busy"
    w.add_center()
    selected, revision = w.selected, w.session.revision
    assert not w.open_path(tmp_path / "missing.png")
    assert w.selected == selected and w.session.revision == revision and w.errors
    assert "missing" not in repr(w.errors)
    assert not w.open_path(EXAMPLES / "ticket-light.png")
    assert w.selected == selected and w.image.width() == 380


def test_keyboard_preview_does_not_allow_edits(window, monkeypatch):
    w = window
    w.example()
    w.runner.finish("ok", [EMAIL])
    # Global shortcuts require Cocoa to finish activating this new test window.
    QApplication.processEvents()
    w.windowHandle().requestActivate()
    w.canvas.setFocus()
    if not QTest.qWaitForWindowActive(w, 500):
        # A background test runner cannot always take system focus. Route
        # shortcuts through the test app without sending keys to another app.
        with pytest.warns(DeprecationWarning, match="QApplication.setActiveWindow"):
            QApplication.setActiveWindow(w)
    assert w.isActiveWindow()
    QTest.keyClick(w.canvas, Qt.Key.Key_N)
    key = w.selected
    assert key and w.session.state.get(key).kind == "manual"
    QTest.keyClick(w.canvas, Qt.Key.Key_P)
    panel(w, "confirm", QCheckBox).click()
    revision = w.session.revision
    for cmd in (Qt.Key.Key_N, Qt.Key.Key_Delete, Qt.Key.Key_Right):
        QTest.keyClick(w.canvas, cmd)
    assert w.session.revision == revision and w.may_export()
    QTest.keyClick(w.canvas, Qt.Key.Key_Escape)
    assert not w.may_export() and not w.proof
    monkeypatch.setattr(imaging, "_render", lambda img, _: img.copy())
    w.preview()
    assert w.errors and not w.proof and not w.may_export()


@pytest.mark.parametrize("dark", [False, True])
def test_text_contrast(dark):
    def luminance(rgb):
        channels = (int(rgb[i : i + 2], 16) / 255 for i in (1, 3, 5))
        linear = (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels)
        return sum(a * b for a, b in zip(linear, (0.2126, 0.7152, 0.0722), strict=True))

    c = art.colors(dark)
    c["white"] = "#FFFFFF"
    for text, background in [
        ("text", "panel"),
        ("muted", "soft"),
        ("muted", "bg"),
        ("accent", "tint"),
        ("warn", "warnbg"),
        ("white", "button"),
    ]:
        high, low = sorted([luminance(c[text]), luminance(c[background])], reverse=True)
        assert (high + 0.05) / (low + 0.05) >= 4.5


def test_category_exclusion_cannot_consume_new_scan_results(window):
    w = window
    w.example()
    w.runner.finish("ok", [IP])
    w.analyze()
    checkbox = panel(w, "category_ipv4", QCheckBox)
    assert not checkbox.isEnabled()
    checkbox.click()
    w.runner.finish("ok", [IP, BUILD])
    assert not w.may_preview() and not w.session.state.disabled
    QApplication.processEvents()
    panel(w, "category_ipv4", QCheckBox).click()
    QApplication.processEvents()
    focus = panel(w, "category_ipv4", QCheckBox)
    assert w.focusWidget() is focus and focus.isChecked()
    assert "IPv4" in panel(w, "accept2").accessibleName()


def test_chrome_screenshot_uses_existing_review_and_discard_rules(window, tmp_path):
    from tools.chrome_app import open_capture

    w = window
    png = (EXAMPLES / "build-vs-ip.png").read_bytes()
    with patch.object(imaging, "_read_source", side_effect=AssertionError):
        assert open_capture(w, png, lambda: True) == "opened"
    w.runner.finish("ok", [EMAIL, IP, BUILD])
    w.decide(w.session.state.group("review")[0].key, "exclude")
    w.preview()
    w.confirm(True)
    session, proof, image, job = w.session, w.proof, w.image, w.job
    assert w.may_export() and session.dirty

    incoming = (EXAMPLES / "ticket-dark.png").read_bytes()
    assert open_capture(w, incoming, lambda: True) == "cancelled"
    w.ask = lambda *_: True
    live = iter([True, False])
    assert open_capture(w, incoming, lambda: next(live)) == "cancelled"
    jpg = tmp_path / "input.jpg"
    Image.new("RGB", (380, 240), "blue").save(jpg)
    for data in (b"", jpg.read_bytes(), png[:-1], png[:-25] + b"\0\1" + png[-23:]):
        assert open_capture(w, data, lambda: True) == "invalid"
    with patch.object(imaging, "MAX_BYTES", len(png) - 1):
        assert open_capture(w, png, lambda: True) == "too_large"
    with patch.object(QApplication, "activeModalWidget", return_value=w):
        assert open_capture(w, incoming, lambda: True) == "busy"
    assert w.session is session and w.proof is proof and w.may_export()
    assert w.image is image and w.job == job and not w.errors
    assert open_capture(w, incoming, lambda: True) == "opened"
    assert w.session is not session and w.proof is None and not w.may_export()
    assert w.status == "busy" and w.image == imaging.load_image(EXAMPLES / "ticket-dark.png")


def test_chrome_replaces_pending_scan_and_ignores_late_results(window):
    from tools.chrome_app import open_capture

    assert window.example()
    previous = window.job
    incoming = (EXAMPLES / "ticket-dark-en.png").read_bytes()
    assert open_capture(window, incoming, lambda: True) == "opened"
    window.runner.finished.emit(previous, "ok", [EMAIL, IP, BUILD])
    assert window.status == "busy" and window.job != previous
    assert not window.session.state.regions
    window.runner.finish("ok", [EMAIL, IP])
    assert window.status == "ok" and len(window.session.state.regions) == 2


def test_chrome_dismisses_discard_prompt_when_sender_disappears(window):
    from tools.chrome_app import open_capture

    w = window
    assert w.example()
    w.runner.finish("ok", [EMAIL, IP])
    w.add_center()
    session, job = w.session, w.job
    seen = []

    def connected():
        present = QApplication.activeModalWidget() is not None
        seen.append(present)
        return not present

    # Restore the real prompt for this test. Fail safely if the watchdog breaks.
    fallback = QTimer(singleShot=True, interval=2000)
    fallback.timeout.connect(lambda: QApplication.activeModalWidget().reject())
    fallback.start()
    with patch.object(w, "ask", Window.ask.__get__(w)):
        png = (EXAMPLES / "ticket-dark.png").read_bytes()
        assert open_capture(w, png, connected) == "cancelled"
    assert fallback.isActive() and seen == [False, True]
    fallback.stop()
    assert QApplication.activeModalWidget() is None
    assert w.session is session and w.session.dirty and w.job == job
