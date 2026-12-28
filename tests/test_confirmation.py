"""Structural checks only. Keep the application and OCR away from this sample."""

import json
from collections import Counter

import pytest
from PIL import Image, ImageChops

from tools.confirmation import confirmation_cases, confirmation_fields, generate
from tools.corpus import DEMOS, cases, fields


def profile(case):
    return (
        case.family,
        case.theme,
        case.language,
        case.width,
        case.size,
        case.compressed,
        case.faint,
        case.negative,
        case.ambiguous,
    )


def test_difficulty_and_independence():
    original = list(cases())
    previous = [c for c in original if c.split == "holdout"]
    fresh = list(confirmation_cases())
    assert len({c.id for c in fresh}) == len(fresh) == 40
    assert Counter(map(profile, fresh)) == Counter(map(profile, previous))
    assert {c.layout for c in fresh}.isdisjoint(c.layout for c in original)
    assert {c.id for c in fresh}.isdisjoint(c.id for c in original)
    assert Counter(row[3] for c in fresh for row in confirmation_fields(c)) == Counter(
        row[3] for c in previous for row in fields(c)
    )
    seen = {row[2] for c in (*DEMOS, *original) for row in fields(c)}
    for case in fresh:
        rows = confirmation_fields(case)
        targets = {value for _, _, value, action in rows if action != "preserve"}
        assert targets.isdisjoint(seen)
        seen.update(targets)
        assert bool(targets) != case.negative
        if case.ambiguous:
            assert len({v for _, k, v, _ in rows if k in {"version", "ipv4"}}) == 1


def test_generated_fixtures_are_complete_and_cannot_be_replaced(tmp_path):
    generate(tmp_path)
    folder = tmp_path / "holdout"
    assert len(list(folder.iterdir())) == 80
    with pytest.raises(FileExistsError):
        generate(tmp_path)
    for case in confirmation_cases():
        data = json.loads((folder / f"{case.id}.json").read_text(encoding="utf-8"))
        assert data["split"] == "holdout"
        assert data["file"] == case.id + (".jpg" if case.compressed else ".png")
        assert len(data["labels"]) == 4
        with Image.open(folder / data["file"]) as image:
            assert (
                image.size == (data["width"], data["height"]) == (case.width, case.width * 9 // 16)
            )
            for label in data["labels"]:
                x, y, w, h = label["rect"]
                assert 0 < x < x + w < image.width and 0 < y < y + h < image.height
                area = image.crop((x - 3, y - 3, x + w + 3, y + h + 3))
                blank = Image.new("RGB", area.size, area.getpixel((0, 0)))
                ink = ImageChops.difference(area, blank).getbbox()
                assert ink
                if not case.compressed:
                    assert ink[0] >= 3 and ink[1] >= 3 and ink[2] <= w + 3 and ink[3] <= h + 3
