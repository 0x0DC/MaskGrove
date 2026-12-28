"""Synthetic import and export cases with an independent Pillow pixel oracle."""

import errno
import io
import os
import struct
import zlib

import pytest
from PIL import Image, ImageCms, ImageOps, PngImagePlugin
from PySide6.QtGui import QImage

from maskgrove import imaging
from maskgrove.imaging import ImageError, Preview, load_image, prepare_export, save_new


def _photo():
    # A non-symmetric, non-square test pattern exposes flips and rotation errors.
    photo = Image.new("RGB", (37, 21))
    photo.putdata([(x * 6, y * 10, 23 + x + y) for y in range(21) for x in range(37)])
    return photo


def _png_chunk(tag, body=b""):
    return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body))


def _canvas():
    image = QImage(37, 21, QImage.Format.Format_RGB32)
    image.fill(0xFF003369)
    return image


@pytest.mark.parametrize("fmt", ["JPEG", "PNG"])
@pytest.mark.parametrize("orientation", range(1, 9))
def test_autotransform_once_and_discard_metadata(tmp_path, fmt, orientation):
    path = tmp_path / "synthetic@2x.bin"  # Choose the decoder from bytes, not extension.
    exif = Image.Exif()
    exif[274] = orientation
    exif[270] = "TEST_METADATA_MARKER"
    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    text = PngImagePlugin.PngInfo()
    text.add_text("private", "TEST_METADATA_MARKER", zip=True)
    _photo().save(path, fmt, exif=exif, icc_profile=profile, pnginfo=text)
    before = path.read_bytes()
    source = load_image(path)
    assert source.textKeys() == []
    assert source.devicePixelRatio() == 1
    assert not source.hasAlphaChannel()
    with Image.open(path) as raw:
        reference = ImageOps.exif_transpose(raw)
    preview = prepare_export(source, [])
    assert b"TEST_METADATA_MARKER" not in preview.data
    with Image.open(io.BytesIO(preview.data)) as actual:
        assert actual.size == reference.size
        assert actual.info == {}
        assert actual.mode == "RGB"
        assert not actual.getexif()
        # JPEG decoder rounding differences can depend on the platform.
        differences = [
            abs(a - b) for a, b in zip(actual.tobytes(), reference.tobytes(), strict=True)
        ]
        assert max(differences) <= (2 if fmt == "JPEG" else 0)
    assert path.read_bytes() == before


def test_transparency_composited_onto_white(tmp_path):
    source = tmp_path / "alpha.png"
    image = Image.new("RGBA", (3, 1))
    image.putdata([(1, 5, 9, 0), (0, 0, 0, 128), (12, 14, 16, 255)])
    image.save(source)
    preview = prepare_export(load_image(source), [])
    with Image.open(io.BytesIO(preview.data)) as clean:
        assert clean.mode == "RGB"
        assert clean.getpixel((0, 0)) == (255, 255, 255)
        assert clean.getpixel((1, 0)) == (127, 127, 127)
        assert clean.getpixel((2, 0)) == (12, 14, 16)


@pytest.mark.parametrize(
    "rects",
    [
        [(0, 0, 1, 1), (36, 20, 1, 1)],
        [(0, 0, 37, 21)],
        [(2, 1, 9, 8), (2, 1, 9, 8), (8, 4, 17, 7), (15, 11, 22, 10)],
    ],
)
def test_pixel_union_and_saved_bytes(tmp_path, rects):
    source = tmp_path / "sample.png"
    reference = _photo()
    reference.save(source)
    before = source.read_bytes()
    normalized = load_image(source)
    same = normalized.copy()
    preview = prepare_export(normalized, rects)
    assert normalized == same
    assert preview.image.format() == QImage.Format.Format_RGB32
    dest = tmp_path / "new.PNG"
    save_new(dest, preview)
    assert set(tmp_path.iterdir()) == {source, dest}
    assert source.read_bytes() == before
    assert dest.read_bytes() == preview.data
    if os.name == "posix":
        assert (dest.stat().st_mode & 0o077) == 0
    with Image.open(dest) as out:
        assert out.mode == "RGB"
        for y in range(out.height):
            for x in range(out.width):
                hidden = any(l <= x < l + w and t <= y < t + h for l, t, w, h in rects)
                expected = (0, 0, 0) if hidden else reference.getpixel((x, y))
                assert out.getpixel((x, y)) == expected
                assert preview.image.pixelColor(x, y).getRgb() == (*expected, 255)


def test_refuse_animation_and_oversized_input(tmp_path):
    path = tmp_path / "demo.png"
    still = _photo()
    still.save(path, save_all=True, append_images=[ImageOps.invert(still)])
    with pytest.raises(ImageError, match="animated"):
        load_image(path)
    for w, h in [(40_000, 8), (18_000, 18_000)]:
        header = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
        path.write_bytes(imaging._PNG + _png_chunk(b"IHDR", header))
        with pytest.raises(ImageError, match="too_large"):
            load_image(path)
    with path.open("wb") as stream:
        stream.truncate(imaging.MAX_BYTES + 1)
    with pytest.raises(ImageError, match="too_large"):
        load_image(path)


def test_import_errors_are_safe_to_report(tmp_path, capfd):
    path = tmp_path / "MASKGROVE_TEST_PRIVATE.png"
    with pytest.raises(ImageError, match="^read$"):
        load_image(path)
    for fmt in ["PNG", "JPEG"]:
        _photo().save(path, fmt)
        data = path.read_bytes()
        path.write_bytes(data[:-2])
        with pytest.raises(ImageError, match="^invalid$"):
            load_image(path)
        path.write_bytes(data + data)
        with pytest.raises(ImageError):
            load_image(path)
    path.write_bytes(b"MASKGROVE_TEST_PRIVATE")
    with pytest.raises(ImageError, match="^format$"):
        load_image(path)
    result = capfd.readouterr()
    assert "MASKGROVE_TEST_PRIVATE" not in result.err + result.out


@pytest.mark.parametrize("rect", [(-1, 0, 1, 1), (3, 4, 0, 1), (1, 20, 1, 2), (36, 0, 2, 1)])
def test_invalid_mask_does_not_export(rect):
    with pytest.raises(ImageError, match="verification"):
        prepare_export(_canvas(), [rect])


def test_defective_rendering_is_detected(monkeypatch):
    # Modifier effectively fails to paint. Verification must catch missing pixels.
    monkeypatch.setattr(imaging, "_render", lambda image, rects: image.copy())
    with pytest.raises(ImageError, match="verification"):
        prepare_export(_canvas(), [(31, 7, 1, 1)])
    other = _canvas()
    other.setPixel(4, 7, 0)
    monkeypatch.setattr(imaging, "_render", lambda image, rects: other)
    with pytest.raises(ImageError, match="verification"):
        prepare_export(_canvas(), [])


def test_tampering_fails_before_destination_is_created(tmp_path):
    original = prepare_export(_canvas(), [])
    output = tmp_path / "new.png"
    data = original.data
    for tampered in [
        data + b"hidden",
        data[:-12] + _png_chunk(b"tEXt", b"secret\0hidden") + data[-12:],
        data[:-12] + _png_chunk(b"acTL", b"1234") + data[-12:],
        data[:-4] + b"oops",
        data[:-12],
        prepare_export(_canvas(), [(1, 1, 2, 1)]).data,
    ]:
        with pytest.raises(ImageError, match="verification"):
            save_new(output, Preview(original.image, tampered))
        assert not output.exists()


def test_never_overwrite_an_original_or_alias(tmp_path):
    src = tmp_path / "source.png"
    _photo().save(src)
    before = src.read_bytes()
    preview = prepare_export(load_image(src), [(0, 0, 1, 1)])
    existing = tmp_path / "existing.png"
    existing.write_bytes(b"do not replace")
    for path in [src, existing]:
        with pytest.raises(ImageError, match="exists"):
            save_new(path, preview)
    with pytest.raises(ImageError, match="extension"):
        save_new(tmp_path / "new.jpg", preview)
    assert src.read_bytes() == before
    assert existing.read_bytes() == b"do not replace"
    if os.name == "posix":
        link = tmp_path / "alias.png"
        link.symlink_to(src)
        hard = tmp_path / "hard.png"
        hard.hardlink_to(src)
        dangling = tmp_path / "dangling.png"
        dangling.symlink_to(tmp_path / "missing.png")
        for path in [link, hard, dangling]:
            with pytest.raises(ImageError, match="exists"):
                save_new(path, preview)
        assert src.read_bytes() == before
        assert not (tmp_path / "missing.png").exists()


@pytest.mark.parametrize("fault", ["disk_full", "readback", "replacement"])
def test_error_cleanup_is_confined_to_the_created_file(tmp_path, monkeypatch, fault):
    if fault == "replacement" and os.name != "posix":
        pytest.skip("Only replace an open file on POSIX")
    path = tmp_path / "new.png"
    preview = prepare_export(_canvas(), [(6, 4, 15, 12)])

    def fail(_fd):
        if fault == "disk_full":
            raise OSError(errno.ENOSPC, "disk full")
        if fault == "readback":
            path.write_bytes(b"modified")
        if fault == "replacement":
            path.unlink()
            path.write_bytes(b"belongs to someone else")

    monkeypatch.setattr(os, "fsync", fail)
    with pytest.raises(ImageError, match="residue" if fault == "replacement" else "write"):
        save_new(path, preview)
    if fault == "replacement":
        assert path.read_bytes() == b"belongs to someone else"
    else:
        assert not path.exists()
