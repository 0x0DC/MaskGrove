"""Check the fixtures without running any recognition on held-out examples."""

import json
from collections import Counter
from pathlib import Path

import pytest
from PIL import Image, ImageChops

from tools.corpus import DEMOS, Screen, cases, fields

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def read_fixture(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    assert path.stem == data["id"] == Path(data["file"]).stem
    with Image.open(path.parent / data["file"]) as image:
        assert image.mode == "RGB"
        assert image.size == (data["width"], data["height"])
        assert len(data["labels"]) == 4
        for label in data["labels"]:
            x, y, w, h = label["rect"]
            assert 0 <= x < x + w <= image.width
            assert 0 <= y < y + h <= image.height
            region = image.crop((x - 3, y - 3, x + w + 3, y + h + 3))
            background = Image.new("RGB", region.size, region.getpixel((0, 0)))
            ink = ImageChops.difference(region, background).getbbox()
            assert ink  # JPEG compression can spread ink beyond the pre-encoding rectangle.
            if data["split"] == "example":
                assert image.format == "PNG"
                assert ink == (3, 3, w + 3, h + 3)
    return data


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_reference_ticket(theme):
    data = read_fixture(EXAMPLES / f"ticket-{theme}.json")
    assert data["theme"] == theme
    assert data["split"] == "example"
    assert {(label["kind"], label["action"], label["text"]) for label in data["labels"]} == {
        ("email", "auto", "marta@example.com"),
        ("ipv4", "auto", "192.0.2.42"),
        ("client", "manual", "CLI-042"),
        ("version", "preserve", "2.4.1"),
    }


def test_same_value_requires_two_independent_decisions():
    data = read_fixture(EXAMPLES / "build-vs-ip.json")
    assert data["split"] == "example"
    ip, build = [label for label in data["labels"] if label["text"] == "10.1.2.3"]
    assert (ip["kind"], ip["action"]) == ("ipv4", "auto")
    assert (build["kind"], build["action"]) == ("version", "review")
    assert ip["rect"][1] + ip["rect"][3] < build["rect"][1]


@pytest.mark.parametrize("name", ["ticket-light", "ticket-dark", "build-vs-ip"])
def test_english_sample_keeps_the_same_exercise(name):
    base = read_fixture(EXAMPLES / f"{name}.json")
    english = read_fixture(EXAMPLES / f"{name}-en.json")
    assert base["language"] == ("mixed" if name == "build-vs-ip" else "it")
    assert english["language"] == "en"
    assert any(c.id == english["id"] and c.language == "en" for c in DEMOS)
    assert english["theme"] == base["theme"]
    assert english["split"] == "example"
    assert english["labels"] == base["labels"]
    with Image.open(EXAMPLES / base["file"]) as a, Image.open(EXAMPLES / english["file"]) as b:
        assert ImageChops.difference(a, b).getbbox()
        for field in base["labels"]:
            x, y, w, h = field["rect"]
            box = (x, y, x + w, y + h)
            assert a.crop(box).tobytes() == b.crop(box).tobytes()


def test_templates_and_sensitive_values_do_not_cross_splits():
    dataset = list(cases())
    assert len({c.id for c in dataset}) == len(dataset) == 60
    assert Counter(c.family for c in dataset) == {"ticket": 20, "customer": 20, "dashboard": 20}
    assert Counter(c.split for c in dataset) == {"calibration": 20, "holdout": 40}
    seen_layouts, seen_values = set(), set()
    for split in ("calibration", "holdout"):
        group = [c for c in dataset if c.split == split]
        assert {c.language for c in group} == {"it", "en", "mixed"}
        assert {c.theme for c in group} == {"light", "dark"}
        assert {c.width for c in group} == {1920, 3840}
        assert {c.compressed for c in group} == {True, False}
        assert any(c.size == 11 for c in group)
        assert any(c.faint for c in group)
        assert any(c.ambiguous for c in group)
        assert sum(c.negative for c in group) == 3
        layouts = {c.layout for c in group}
        assert layouts.isdisjoint(seen_layouts)
        seen_layouts.update(layouts)
        values = set()
        for case in group:
            actions = Counter(action for *_, action in fields(case))
            if case.negative:
                assert actions == {"preserve": 4}
            else:
                assert actions == {
                    "auto": 2,
                    "manual": 1,
                    "review" if case.ambiguous else "preserve": 1,
                }
            values.update(text for _, _, text, action in fields(case) if action != "preserve")
        assert values.isdisjoint(seen_values)
        seen_values.update(values)


@pytest.mark.parametrize("layout", ["rows", "tiles", "split"])
@pytest.mark.parametrize("compressed", [False, True])
def test_generate_fixture(tmp_path, layout, compressed):
    case = next(c for c in cases() if c.layout == layout and c.compressed == compressed)
    Screen(case).save(tmp_path)
    data = read_fixture(tmp_path / f"{case.id}.json")
    assert data["split"] == case.split
    assert data["file"] == case.id + (".jpg" if compressed else ".png")
    assert data["height"] == (2160 if case.width == 3840 else 1080)
    assert [label["text"] for label in data["labels"]] == [row[2] for row in fields(case)]
