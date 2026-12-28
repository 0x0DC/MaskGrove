"""Verify the worker protocol, job isolation, failure paths and native integration."""

import json
import os
import struct
import subprocess
from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from maskgrove import ocr
from maskgrove.imaging import load_image
from tools.benchmark import covers, overlaps

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
NATIVE = pytest.mark.skipif(not ocr.vision_path().is_file(), reason="Build the Vision helper first")


@pytest.fixture(scope="module")
def app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    return QApplication.instance() or QApplication([])


@pytest.fixture
def image():
    result = QImage(30, 20, QImage.Format.Format_RGB32)
    result.fill(0xFF123456)
    result.setText("marker", "SYNTHETIC_METADATA")
    return result


@pytest.fixture
def worker(monkeypatch, tmp_path):
    """Use a tiny stand-in for the command, with the same private pipes."""
    path = tmp_path / "fake-worker"
    monkeypatch.setattr(ocr, "vision_path", lambda: path)

    def write(command):
        path.write_text("#!/bin/sh\ncat >/dev/null\n" + command + "\n")
        path.chmod(0o700)

    return write


def run_job(runner, image, job=1, timeout=3000):
    loop = QEventLoop()
    result = []

    def done(number, status, hits):
        result.append((number, status, hits))
        if number == job:
            loop.quit()

    runner.finished.connect(done)
    timer = QTimer()
    timer.setSingleShot(True)
    timer.timeout.connect(loop.quit)
    timer.start(timeout)
    runner.start(image, job)
    if not result or result[-1][0] != job:
        loop.exec()
    runner.finished.disconnect(done)
    assert result and result[-1][0] == job
    return result


def test_only_dimensions_and_pixels_enter_the_pipe(image):
    data = ocr.input_bytes(image)
    assert data == struct.pack("<II", 30, 20) + bytes.fromhex("123456ff") * 600
    assert b"SYNTHETIC_METADATA" not in data


@pytest.mark.parametrize(
    "reply",
    [
        b"{}",
        b"[[]]",
        b"[[null]]",
        b'[[{"text":"x","rect":[0,0,9,10],"confidence":1.1}]]',
        b'[[{"text":"x","rect":[0,1,1,10],"confidence":1}]]',
        b'[[{"text":"x","rect":[0,0,true,9],"confidence":1}]]',
        b'[[{"text":"x","rect":[0,0,0,9],"confidence":1}]]',
        b'[[{"text":"x","rect":[-1,0,5,9],"confidence":1}]]',
    ],
)
def test_invalid_worker_protocol_is_rejected(reply):
    with pytest.raises((ValueError, TypeError)):
        ocr.parse_words(reply, 10, 10)


def test_overlong_reply(monkeypatch):
    monkeypatch.setattr(ocr, "MAX_OUTPUT", 4)
    with pytest.raises(ValueError):
        ocr.parse_words(b"[]   ", 10, 10)


@pytest.mark.parametrize(
    ("command", "status"),
    [
        ("echo '[]'", "no_text"),
        ("""echo '[[{"text":"Menu","rect":[0,0,25,10],"confidence":0.95}]]'""", "ok"),
        ("echo 'captured-diagnostic' >&2; exit 1", "error"),
        ("echo 'malformed'", "error"),
        ("echo '[[{}]]'", "error"),
    ],
)
def test_status_is_distinct_and_diagnostics_are_private(app, worker, image, command, status, capfd):
    worker(command)
    assert run_job(ocr.OcrRunner(), image) == [(1, status, [])]
    streams = capfd.readouterr()
    assert "captured-diagnostic" not in streams.out + streams.err


def test_missing_executable(app, worker, image):
    assert run_job(ocr.OcrRunner(), image) == [(1, "error", [])]


def test_timeout_stops_unresponsive_child(app, monkeypatch, worker, image):
    worker("exec /bin/sleep 10")
    monkeypatch.setattr(ocr, "TIMEOUT_MS", 60)
    runner = ocr.OcrRunner()
    assert run_job(runner, image) == [(1, "error", [])]
    runner.cancel()


def test_superseded_job_cannot_return_results(app, worker, image):
    worker("echo '[]'")
    runner = ocr.OcrRunner()
    runner.start(image, 10)
    assert run_job(runner, image, 11) == [(10, "cancelled", []), (11, "no_text", [])]


def test_interrupted_job_completes_only_once(app, worker, image):
    worker("exec /bin/sleep 10")
    runner = ocr.OcrRunner()
    QTimer.singleShot(60, runner.cancel)
    assert run_job(runner, image) == [(1, "cancelled", [])]
    runner.cancel()


@NATIVE
def test_worker_rejects_bad_dimensions_and_short_buffers():
    for data in [b"", struct.pack("<II", 0, 0), struct.pack("<II", 1, 2) + b"bad"]:
        result = subprocess.run(
            [str(ocr.vision_path())], check=False, input=data, capture_output=True, timeout=5
        )
        assert result.returncode != 0
        assert result.stdout == b"" and result.stderr == b""


@NATIVE
@pytest.mark.parametrize("suffix", ["", "-en"])
@pytest.mark.parametrize("name", ["ticket-light", "ticket-dark", "build-vs-ip"])
def test_real_vision_on_oriented_demo(app, tmp_path, name, suffix):
    sample = json.loads((EXAMPLES / f"{name}{suffix}.json").read_text())
    path = tmp_path / "synthetic@2x.png"
    exif = Image.Exif()
    exif[274] = 6
    with Image.open(EXAMPLES / sample["file"]) as source:
        source.transpose(Image.Transpose.ROTATE_90).save(path, exif=exif)
    image = load_image(path)
    assert (image.width(), image.height()) == (sample["width"], sample["height"])
    assert image.devicePixelRatio() == 1
    [(number, status, hits)] = run_job(ocr.OcrRunner(), image, timeout=ocr.TIMEOUT_MS + 2000)
    assert (number, status) == (1, "ok")
    for label in sample["labels"]:
        if label["action"] in {"manual", "preserve"}:
            assert not any(overlaps(hit.rect, label["rect"]) for hit in hits)
            continue
        [matched] = [hit for hit in hits if covers(hit.rect, label["rect"])]
        assert matched.kind == ("ipv4" if label["action"] == "review" else label["kind"])
        assert matched.uncertain == (label["action"] == "review")
