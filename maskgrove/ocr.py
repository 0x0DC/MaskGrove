"""Cancellable OCR over private process pipes, with no source paths or logs."""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, QTimer, Signal
from PySide6.QtGui import QImage

from .detection import Word, detect

TIMEOUT_MS = 60_000
MAX_OUTPUT = 4 * 1024 * 1024


def vision_path() -> Path:
    if getattr(sys, "frozen", False):
        root = Path(sys.executable).parent
        if not (root / "maskgrove-vision").is_file():
            root = Path(sys._MEIPASS)
    else:
        root = Path(__file__).resolve().parents[1] / "build"
    return root / "maskgrove-vision"


def input_bytes(image: QImage) -> bytes:
    """Return a dimension header and packed RGBX. No file or image metadata."""
    normalized = image.convertToFormat(QImage.Format.Format_RGBX8888)
    if normalized.isNull():
        raise ValueError
    return struct.pack("<II", normalized.width(), normalized.height()) + normalized.constBits()


def parse_words(data: bytes, width: int, height: int) -> list[list[Word]]:
    if len(data) > MAX_OUTPUT:
        raise ValueError
    rows = json.loads(data)
    if not isinstance(rows, list):
        raise TypeError
    result = []
    for line in rows:
        if not isinstance(line, list) or not line:
            raise ValueError
        words = []
        for item in line:
            if not isinstance(item, dict):
                raise TypeError
            text = item["text"]
            rect = item["rect"]
            score = item["confidence"]
            if not isinstance(text, str) or not text.strip() or len(text) > 4096:
                raise ValueError
            if not isinstance(rect, list) or not all(type(v) is int for v in rect):
                raise ValueError
            x, y, w, h = rect
            if min(x, y) < 0 or min(w, h) < 1 or x + w > width or y + h > height:
                raise ValueError
            if not isinstance(score, (float, int)) or not 0 <= score <= 1:
                raise ValueError
            words.append(Word(text, (x, y, w, h), score))
        result.append(words)
    return result


class OcrRunner(QObject):
    """Only the currently running job may provide results to the editor."""

    finished = Signal(int, str, object)

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self._process: QProcess | None = None
        self._job = 0

    def start(self, image: QImage, job: int) -> None:
        self.cancel()
        self._width, self._height = image.width(), image.height()
        process = QProcess(self)
        self._process = process
        self._job = job
        process.setStandardErrorFile(QProcess.nullDevice())
        timer = QTimer(process)
        timer.setSingleShot(True)
        # Bound methods avoid a cycle from child callbacks to their QObject parent.
        timer.timeout.connect(self._timeout)
        process.errorOccurred.connect(self._error)
        process.finished.connect(self._read)
        process.readyReadStandardOutput.connect(self._limit)
        try:
            payload = input_bytes(image)
            timer.start(TIMEOUT_MS)
            process.start(str(vision_path()), [])
            if process.write(payload) != len(payload):
                self._complete(process, "error")
                return
            process.closeWriteChannel()
        except (ValueError, TypeError, MemoryError, OSError):
            self._complete(process, "error")

    def _timeout(self):
        self._complete(self.sender().parent(), "error")

    def _error(self, error):
        self._complete(self.sender(), "error")

    def _limit(self):
        process = self.sender()
        if process is self._process and process.bytesAvailable() > MAX_OUTPUT:
            self._complete(process, "error")

    def cancel(self):
        if self._process is not None:
            self._complete(self._process, "cancelled")

    def _read(self, code, status):
        process = self.sender()
        if process is not self._process:
            return
        if code != 0 or status != QProcess.ExitStatus.NormalExit:
            self._complete(process, "error")
            return
        try:
            lines = parse_words(bytes(process.readAllStandardOutput()), self._width, self._height)
            hits = detect(lines, self._width, self._height)
        except (ValueError, TypeError, KeyError, RecursionError, MemoryError):
            self._complete(process, "error")
            return
        self._complete(process, "ok" if lines else "no_text", hits)

    def _complete(self, process, status, hits=None):
        if process is not self._process:
            return
        self._process = None
        if process.state() != QProcess.ProcessState.NotRunning:
            process.kill()
            process.waitForFinished(1000)
        process.deleteLater()
        self.finished.emit(self._job, status, hits or [])
