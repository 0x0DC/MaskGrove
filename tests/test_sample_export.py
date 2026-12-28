"""Export each built-in ticket through native Vision from an unrelated directory."""

import json

import pytest
from PIL import Image, ImageChops
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication

from maskgrove import ocr
from maskgrove.window import Window
from tools.verify_demo import EXAMPLES, decode


@pytest.mark.skipif(not ocr.vision_path().is_file(), reason="Build the Vision helper first")
@pytest.mark.parametrize("language", ["it", "en"])
@pytest.mark.parametrize("name", ["ticket-light.png", "ticket-dark.png", "build-vs-ip.png"])
def test_sample_export(name, language, tmp_path, monkeypatch):
    from tools.local_app import scan

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    window = Window()
    window.language = language
    window.retranslate()
    window.notify = lambda *_: pytest.fail("Unexpected sample error")
    window.ask = lambda *_: True
    source = EXAMPLES / (name if language == "it" else name.replace(".png", "-en.png"))
    before = source.read_bytes()
    target = tmp_path / source.name
    try:
        assert scan(window, name)
        regions = window.session.state.group("cover")
        assert sorted(r.kind for r in regions) == ["email", "ipv4", "manual"]
        assert window.save_to(target)
        assert source.read_bytes() == before
        data = target.read_bytes()
        assert data == window.proof.data
    finally:
        window.close()
        window.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    # Check annotated fields independently of the precise box margins chosen by Vision.
    actual = decode(data)
    labels = json.loads(source.with_suffix(".json").read_text(encoding="utf-8"))["labels"]
    with Image.open(source) as original:
        expected = original.convert("RGB")
    for label in labels:
        x, y, width, height = label["rect"]
        box = (x, y, x + width, y + height)
        if label["kind"] == "version":
            assert actual.crop(box).tobytes() == expected.crop(box).tobytes()
        else:
            assert actual.crop(box).getbbox() is None
    for region in regions:
        x, y, width, height = region.rect
        expected.paste((0, 0, 0), (x, y, x + width, y + height))
    assert ImageChops.difference(expected, actual).getbbox() is None
