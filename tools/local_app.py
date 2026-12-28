"""Test-only entry for the explicitly instrumented local bundle."""

import errno
import json
import os
import sys
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import QEventLoop, QSettings, Qt, QTimer
from PySide6.QtWidgets import QCheckBox, QLineEdit, QListWidget, QPushButton

from maskgrove import chooser, ocr
from maskgrove.__main__ import create_window, main
from maskgrove.samples import SAMPLE_FILES, sample_path
from tools.acceptance import run


def scan(window, name=None, mode="ok"):
    wait = QEventLoop()
    timer = QTimer(singleShot=True)
    timer.timeout.connect(wait.quit)
    if mode == "error":
        ocr.vision_path = lambda: Path("/nonexistent/maskgrove-vision")
    window.analyzed.connect(wait.quit)
    timer.start(65000)
    if mode == "clean":
        window.pick()
    elif name is None:
        window.example()
    elif not window.example(name):
        return False
    if mode == "cancel":
        window.analyze()
    if window.status == "busy":
        wait.exec()
    timer.stop()
    window.analyzed.disconnect(wait.quit)
    expected = {"error": "error", "cancel": "cancelled"}.get(mode, "ok")
    if window.status != expected:
        return False
    if mode in ("error", "cancel"):
        if window.may_preview():
            return False
        window.manual()
    else:
        if sorted(r.kind for r in window.session.state.group("cover")) != ["email", "ipv4"]:
            return False
        doubts = window.session.state.group("review")
        if name == "build-vs-ip.png":
            if len(doubts) != 1 or window.may_preview():
                return False
            window.decide(doubts[0].key, "exclude")
        elif doubts:
            return False
    window.add((307, 482, 86, 25))
    window.undo()
    if any(r.kind == "manual" for r in window.session.state.regions):
        return False
    window.redo()
    window.preview()
    if not window.proof or window.may_export():
        return False
    window.panel.scroll.widget().findChild(QCheckBox, "confirm").click()
    return window.may_export() and window.proof.image.pixelColor(320, 496).name() == "#000000"


def write_faults(window, root):
    sync, choose = os.fsync, chooser.choose
    destination = root / "fault.png"
    events = []
    window.exported.connect(lambda: events.append(1))

    def full(_fd):
        raise OSError(errno.ENOSPC, "disk full")

    def racing_writer(*_, **kwargs):
        destination.write_bytes(b"already taken")
        return destination

    try:
        chooser.choose = lambda *a, **k: None
        window.save()
        os.fsync = full
        if window.save_to(destination) or destination.exists():
            return False
        os.fsync = sync
        chooser.choose = racing_writer
        window.save()
        return not events and destination.read_bytes() == b"already taken"
    finally:
        os.fsync, chooser.choose = sync, choose


def clean_test(app, window):
    home = Path.cwd()
    if (
        str(home) != os.getenv("CFFIXED_USER_HOME")
        or home != Path.home()
        or not str(home).startswith("/private/tmp/maskgrove-")
    ):
        return 2
    number = int(os.environ["MG_TEST_RUN"])
    before = time.monotonic()
    report = {"run": number, "startup_s": round(before - float(os.environ["MG_TEST_START"]), 3)}
    target = f"redacted-{number:03}.png"
    markers = ("MG_INPUT_9274", "MG_OUTPUT_5716")

    def navigate(save):
        dialog = app.activeModalWidget()
        if not dialog:
            return
        dialog.findChild(QLineEdit, "location").setText(str(home / markers[int(save)]))
        dialog.findChild(QPushButton, "go").click()
        if save:
            dialog.findChild(QLineEdit, "filename").setText(target)
        else:
            files = dialog.findChild(QListWidget, "files")
            files.setCurrentItem(files.findItems("ticket-light.png", Qt.MatchFlag.MatchExactly)[0])
        dialog.findChild(QPushButton, "confirm").click()
        if dialog.isVisible():
            dialog.reject()

    prefs = QSettings("QtProject")

    # macOS CFPreferences can expose inherited keys even with an empty HOME.
    # Check only these test markers. Never export or clear a global domain.
    def retained():
        return any(
            mark in str(prefs.value(k, ""))
            for k in ("FileDialog/history", "FileDialog/lastVisited")
            for mark in markers
        )

    if retained():
        return 3
    QTimer.singleShot(0, lambda: navigate(False))
    if not scan(window, mode="clean"):
        return 4
    report["open_to_confirmation_s"] = round(time.monotonic() - before, 3)
    QTimer.singleShot(0, lambda: navigate(True))
    window.save()
    app.processEvents()
    if window.session.dirty or not (home / markers[1] / target).is_file():
        return 5
    prefs.sync()
    if retained():
        return 6
    with Path(f"timing-{number}.json").open("x") as stream:
        json.dump(report, stream)
    return 0


def test_bundle(args):
    app, window = create_window()
    window.show()
    app.processEvents()
    window.notify = lambda *_: None
    if args == ["--qa-clean"]:
        return clean_test(app, window)
    if args in (["--qa-speed"], ["--qa-holdout"], ["--qa-confirm"]):
        holdout = args != ["--qa-speed"]
        folder = "build/confirmation" if args == ["--qa-confirm"] else "build/corpus"
        return run(app, window, Path(folder), include_holdout=holdout, holdout_only=holdout)
    if args == ["--qa-demo"]:
        root = Path(tempfile.mkdtemp(prefix="demo-", dir="build"))
        for language in ("it", "en"):
            window.language = language
            window.retranslate()
            for name in SAMPLE_FILES:
                source = sample_path(name, language)
                original = source.read_bytes()
                if not scan(window, name):
                    return 1
                if source.name == "ticket-light.png" and not write_faults(window, root):
                    return 1
                new = root / source.name
                link = root / "alias.png"
                link.symlink_to(source.absolute())
                if (
                    not window.save_to(new)
                    or window.save_to(new)
                    or window.save_to(source)
                    or window.save_to(link)
                    or original != source.read_bytes()
                    or new.read_bytes() != window.proof.data
                ):
                    return 1
                link.unlink()
        return 0
    if len(args) == 2 and args[0] == "--qa-smoke" and args[1] in ("ok", "cancel", "error", "crash"):
        ok = scan(window, mode=args[1])
        app.processEvents()
        if ok and args[1] == "crash":
            os._exit(73)
        return 0 if ok else 1
    return 2


if __name__ == "__main__":
    if sys.argv[1:2] and sys.argv[1].startswith("--qa-"):
        sys.exit(test_bundle(sys.argv[1:]))
    sys.exit(main())
