"""Measure one OCR backend per invocation on synthetic calibration fixtures only."""

from __future__ import annotations

import argparse
import json
import statistics
import struct
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEPS = ROOT / ".local" / "benchmark"
CALIBRATION = ROOT / "build" / "corpus" / "calibration"


def tesseract_worker() -> None:
    """Benchmark-only adapter with the same stdin and stdout format as Vision."""
    sys.path.insert(0, str(DEPS))
    import tesserocr

    pixels = sys.stdin.buffer.read()
    width, height = struct.unpack_from("<II", pixels)
    if len(pixels) != 8 + width * height * 4:
        raise ValueError
    with tesserocr.PyTessBaseAPI(
        path=str(DEPS / "tessdata"), lang="eng+ita", psm=tesserocr.PSM.SPARSE_TEXT
    ) as api:
        if not {"eng", "ita"}.issubset(api.GetLoadedLanguages()):
            raise RuntimeError
        api.SetImageBytes(pixels[8:], width, height, 4, width * 4)
        api.Recognize()
        iterator = api.GetIterator()
        rows = []
        level = tesserocr.RIL.WORD
        if iterator:
            for word in tesserocr.iterate_level(iterator, level):
                if not word.BoundingBox(level):
                    continue
                text = word.GetUTF8Text(level).strip()
                if not text:
                    continue
                if not rows or word.IsAtBeginningOf(tesserocr.RIL.TEXTLINE):
                    rows.append([])
                x, y, right, bottom = word.BoundingBox(level)
                rows[-1].append(
                    {
                        "text": text,
                        "rect": [x, y, right - x, bottom - y],
                        "confidence": word.Confidence(level) / 100,
                    }
                )
        json.dump(rows, sys.stdout)


def overlaps(a, b) -> bool:
    x, y, w, h = a
    u, v, s, t = b
    return x < u + s and u < x + w and y < v + t and v < y + h


def covers(a, b) -> bool:
    x, y, w, h = a
    u, v, s, t = b
    return x <= u and y <= v and x + w >= u + s and y + h >= v + t


def score(labels, lines, hits) -> dict[str, Counter]:
    """Pair each suggestion with at most one annotated occurrence."""
    totals = {kind: Counter() for kind in ("email", "ipv4", "review")}
    remaining = list(hits)
    for label in labels:
        if label["action"] not in {"auto", "review"}:
            continue
        rect = label["rect"]
        category = "review" if label["action"] == "review" else label["kind"]
        tally = totals[category]
        tally["expected"] += 1
        nearby = [hit for hit in remaining if overlaps(hit.rect, rect)]
        matched = next(
            (hit for hit in nearby if ("review" if hit.uncertain else hit.kind) == category), None
        )
        if matched is None:
            tally["miss"] += 1
            words = sorted(
                (word for row in lines for word in row if overlaps(word.rect, rect)),
                key=lambda word: word.rect[0],
            )
            read = label["text"] in "".join(w.text for w in words)
            tally["rule_miss" if read else "read_miss"] += 1
            continue
        remaining.remove(matched)
        tally["found"] += 1
        if matched.text != label["text"]:
            tally["transcription"] += 1
        if not covers(matched.rect, rect):
            tally["partial"] += 1
    for hit in remaining:
        totals["review" if hit.uncertain else hit.kind]["extra"] += 1
    return totals


def benchmark(engine: str, verbose: bool) -> None:
    import resource

    from maskgrove.detection import detect
    from maskgrove.imaging import load_image
    from maskgrove.ocr import input_bytes, parse_words, vision_path

    samples = sorted(CALIBRATION.glob("*.json"))
    if len(samples) != 20:
        raise SystemExit("Expected 20 calibration cases. Run the synthetic generator first.")
    command = (
        [str(vision_path())]
        if engine == "vision"
        else [sys.executable, "-I", str(Path(__file__).resolve()), "--worker"]
    )
    totals = {kind: Counter() for kind in ("email", "ipv4", "review")}
    timings = {1920: [], 3840: []}
    for path in samples:
        sample = json.loads(path.read_text())
        if sample["split"] != "calibration":
            raise ValueError
        image = load_image(path.with_name(sample["file"]))
        start = time.perf_counter()
        result = subprocess.run(
            command, check=False, input=input_bytes(image), capture_output=True, timeout=60
        )
        if result.returncode:
            raise SystemExit(f"{engine} worker failed on {sample['id']}.")
        lines = parse_words(result.stdout, image.width(), image.height())
        hits = detect(lines, image.width(), image.height())
        timings[image.width()].append(time.perf_counter() - start)
        case = score(sample["labels"], lines, hits)
        for key, counts in case.items():
            totals[key].update(counts)
            if verbose and counts.keys() - {"expected", "found"}:
                print(sample["id"], key, dict(counts))
    print(engine, len(samples), "cases")
    for key, counts in totals.items():
        print(key, dict(counts))
    for width, durations in timings.items():
        print(
            width,
            "px",
            len(durations),
            "cases, median/max seconds",
            round(statistics.median(durations), 3),
            round(max(durations), 3),
        )
    unit = 1024**2 if sys.platform == "darwin" else 1024
    print(
        "Maximum worker RSS MiB",
        round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / unit, 1),
    )


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        tesseract_worker()
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("engine", choices=["vision", "tesseract"])
        parser.add_argument("--verbose", action="store_true", help="Include synthetic case IDs")
        args = parser.parse_args()
        benchmark(args.engine, args.verbose)
