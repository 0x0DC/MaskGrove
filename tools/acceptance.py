"""PL-20/21 test harness. Only the instrumented build imports this module."""

from __future__ import annotations

import json
import math
import resource
import statistics
import sys
import time
from collections import Counter
from itertools import cycle, islice
from pathlib import Path

from PySide6.QtCore import QEvent, QEventLoop, Qt, QTimer
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication, QMessageBox

from maskgrove import imaging
from maskgrove.detection import Hit
from maskgrove.ocr import TIMEOUT_MS
from maskgrove.window import Window
from tools.benchmark import score

READY = {"ok", "none"}  # Readable text with zero suggestions is a completed scan.


def _fixtures(root: Path, split: str, expected: int):
    samples = []
    for path in sorted((root / split).glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        image = path.with_suffix(Path(data["file"]).suffix)
        if (
            data["split"] != split
            or image.name != data["file"]
            or image.suffix not in {".jpg", ".png"}
            or not image.is_file()
            or (data["width"], data["height"]) not in {(1920, 1080), (3840, 2160)}
        ):
            raise ValueError
        samples.append((image, data))
    if len(samples) != expected:
        raise ValueError
    return samples


def _scan(app: QApplication, window: Window, sample):
    """Include decode, display, analysis and the final Qt update in elapsed time."""
    path, data = sample
    loop = QEventLoop()
    guard = QTimer()
    guard.setSingleShot(True)
    guard.setTimerType(Qt.TimerType.PreciseTimer)
    status = None

    def finish(result):
        nonlocal status
        if status is None:
            status = result if result in READY | {"no_text", "cancelled", "timeout"} else "error"
        loop.quit()

    def expired():
        finish("timeout")
        # A failed decode can have opened a modal message before open_path returned.
        dialog = app.activeModalWidget()
        if isinstance(dialog, QMessageBox):
            dialog.reject()

    guard.timeout.connect(expired)
    window.analyzed.connect(finish)
    guard.start(TIMEOUT_MS)
    start = time.perf_counter()
    try:
        if not window.open_path(path):
            finish("error")
        elif status is None:
            loop.exec()
        app.processEvents()
        elapsed = time.perf_counter() - start
    finally:
        guard.stop()
        window.analyzed.disconnect(finish)
        window.session.saved = window.session.state
    if not status or status == "timeout":
        window.runner.cancel()
        status = "timeout"
    # This loop may run before app.exec(). Drain objects deferred by prior scans.
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    if (window.image.width(), window.image.height()) != (data["width"], data["height"]):
        status = "error"
    return status, elapsed


def _timings(app, window, samples):
    statuses = Counter()
    durations = []
    timely = 0
    for sample in samples:
        status, elapsed = _scan(app, window, sample)
        statuses[status] += 1
        durations.append(elapsed)
        timely += status in READY and elapsed <= 3
    durations.sort()
    return {
        "attempts": len(durations),
        "status": statuses,
        "ready_within_3s": timely,
        "median_s": round(statistics.median(durations), 4),
        "p95_s": round(durations[math.ceil(0.95 * len(durations)) - 1], 4),
        "max_s": round(durations[-1], 4),
    }


def _peak_rss():
    # ru_maxrss is cumulative and reports the largest child separately.
    unit = 1024**2 if sys.platform == "darwin" else 1024
    return {
        "app_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / unit, 1),
        "child_mib": round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / unit, 1),
    }


def _ratios(counts):
    # The window exposes suggestions, not the underlying OCR word stream.
    # No attempt to attribute missed suggestions to the OCR or the matcher.
    tp = counts["found"]
    expected = counts["expected"]
    proposed = tp + counts["extra"]
    return {
        "tp": tp,
        "fp": counts["extra"],
        "fn": counts["miss"],
        "complete_boxes": tp - counts["partial"],
        "partial_boxes": counts["partial"],
        "transcription_errors": counts["transcription"],
        "precision": tp / proposed if proposed else None,
        "recall": tp / expected if expected else None,
    }


def _export(image, regions, labels, totals):
    # Simulate accepting covers, dismissing reviews and manually covering the ID.
    boxes = [r.rect for r in regions if r.decision == "cover"]
    boxes.extend(tuple(label["rect"]) for label in labels if label["action"] == "manual")
    try:
        # Reopens the actual bytes and verifies the chunks and every output pixel.
        preview = imaging.prepare_export(image, boxes)
    except imaging.ImageError:
        totals["verification_failures"] += 1
        return
    totals["verified"] += 1
    for label in labels:
        rect = label["rect"]
        actual = preview.image.copy(*rect)
        if label["action"] in {"auto", "manual"}:
            expected = QImage(actual.size(), actual.format())
            expected.fill(Qt.GlobalColor.black)
            check = label["kind"] + "_covered"
        else:
            expected = image.copy(*rect)
            check = label["kind"] + "_preserved"
        if actual == expected:
            totals[check] += 1
        else:
            totals["field_failures"] += 1


def _holdout(app, window, samples):
    categories = {key: Counter() for key in ("email", "ipv4", "review")}
    statuses = Counter()
    png = Counter(verified=0, verification_failures=0, field_failures=0, skipped=0)
    for sample in samples:
        labels = sample[1]["labels"]
        status, _ = _scan(app, window, sample)
        statuses[status] += 1
        regions = window.session.state.regions if status in READY else ()
        hits = [Hit(r.kind, r.text, r.rect, r.decision == "review", r.reason) for r in regions]
        for key, counts in score(labels, (), hits).items():
            categories[key].update(counts)
        if status in READY:
            _export(window.image, regions, labels, png)
        else:
            png["skipped"] += 1
    return {
        "attempts": len(samples),
        "status": statuses,
        "categories": {key: _ratios(counts) for key, counts in categories.items()},
        "png": png,
        "rss_peak_to_date": _peak_rss(),
    }


def run(
    app: QApplication,
    window: Window,
    root: Path,
    *,
    include_holdout: bool = True,
    holdout_only: bool = False,
) -> int:
    """Use a fresh window. Write only aggregate statistics for this invocation."""
    report = {"packaged": bool(getattr(sys, "frozen", False))}
    code = 0
    try:
        window.show()
        app.processEvents()
        if not holdout_only:
            samples = _fixtures(root, "calibration", 20)
            hd = [sample for sample in samples if sample[1]["width"] == 1920]
            uhd = [sample for sample in samples if sample[1]["width"] == 3840]
            report["first_1080p"] = _timings(app, window, hd[:1])
            report["warm_1080p"] = warm = _timings(app, window, islice(cycle(hd), 1, 101))
            report["4k"] = _timings(app, window, uhd)
            report["calibration_rss_peak"] = _peak_rss()
            report["pl20_passed"] = warm["ready_within_3s"] >= 95
            if not report["pl20_passed"]:
                code = 1
        if code == 0 and (holdout_only or include_holdout):
            reserved = _fixtures(root, "holdout", 40)
            report["holdout"] = result = _holdout(app, window, reserved)
            png = result["png"]
            if png["verified"] != len(reserved) or png["field_failures"]:
                code = 1
    except (OSError, ValueError, LookupError, TypeError, RuntimeError, MemoryError):
        report["runner_error"] = True
        code = 2
    try:
        output = root.parent / "acceptance.json"
        output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    except OSError:
        return 2
    return code


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("build/corpus"))
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--include-holdout", action="store_true")
    modes.add_argument("--holdout-only", action="store_true")
    args = parser.parse_args()
    app = QApplication([])
    sys.exit(
        run(
            app,
            Window(),
            args.root,
            include_holdout=args.include_holdout,
            holdout_only=args.holdout_only,
        )
    )
