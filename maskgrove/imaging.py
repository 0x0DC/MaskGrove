"""Static images in memory and checked, exclusive PNG export.

All coordinates are integer (x, y, width, height) in the oriented image.
The application sees only opaque, one-device-pixel-per-pixel RGB32 images.
"""

import os
import struct
import sys
import zlib
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from stat import S_ISREG

from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QColorSpace, QImage, QImageReader, QPainter, QTransform

MAX_BYTES = 64 * 1024 * 1024
MAX_PIXELS = 25_000_000
MAX_EDGE = 32_768
_PNG = b"\x89PNG\r\n\x1a\n"
_RGB = QImage.Format.Format_RGB32
Rect = tuple[int, int, int, int]


class ImageError(Exception):
    """Only a stable code may leave the image pipeline."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True, repr=False)
class Preview:
    image: QImage
    data: bytes


def _check_size(width: int, height: int) -> None:
    if min(width, height) < 1:
        raise ImageError("invalid")
    if max(width, height) > MAX_EDGE or width * height > MAX_PIXELS:
        raise ImageError("too_large")


def _chunks(data: bytes, error: str) -> Iterator[tuple[bytes, memoryview]]:
    """Check framing and CRC, including the end of the last chunk."""
    view = memoryview(data)
    if not data.startswith(_PNG):
        raise ImageError(error)
    offset = len(_PNG)
    while offset + 12 <= len(data):
        size, kind = struct.unpack_from(">I4s", view, offset)
        end = offset + size + 12
        if end > len(data) or (kind == b"IHDR") != (offset == len(_PNG)):
            raise ImageError(error)
        if zlib.crc32(view[offset + 4 : end - 4]) != struct.unpack_from(">I", view, end - 4)[0]:
            raise ImageError(error)
        if kind == b"IEND" and (size or end != len(data)):
            raise ImageError(error)
        yield kind, view[offset:end]
        if kind == b"IEND":
            return
        offset = end
    raise ImageError(error)


def _orientation(exif: memoryview) -> int:
    """PNG eXIf contains a TIFF header. Only consult the orientation of IFD0."""
    order = {b"II*\0": "<", b"MM\0*": ">"}.get(bytes(exif[:4]))
    if order is None or len(exif) < 8:
        return 1
    pos = struct.unpack_from(order + "I", exif, 4)[0]
    if pos + 2 > len(exif):
        return 1
    count = struct.unpack_from(order + "H", exif, pos)[0]
    if pos + 2 + count * 12 > len(exif):
        return 1
    for start in range(pos + 2, pos + 2 + count * 12, 12):
        tag, kind, n, value = struct.unpack_from(order + "HHIH", exif, start)
        if tag == 274 and kind == 3 and n == 1 and 1 <= value <= 8:
            return value
    return 1


def _png_input(data: bytes) -> tuple[bytes, int]:
    # Qt may only decode the first frame of an APNG. Reject the entire file.
    # Avoid passing compressed text and unrelated ancillary data to the decoder.
    chunks = [_PNG]
    orientation = 1
    for kind, chunk in _chunks(data, "invalid"):
        if kind == b"IHDR":
            if len(chunk) != 25:
                raise ImageError("invalid")
            _check_size(*struct.unpack_from(">II", chunk, 8))
        if kind in (b"acTL", b"fcTL", b"fdAT"):
            raise ImageError("animated")
        if kind == b"eXIf":
            orientation = _orientation(chunk[8:-4])
        elif kind in (
            b"IHDR",
            b"PLTE",
            b"IDAT",
            b"IEND",
            b"tRNS",
            b"gAMA",
            b"cHRM",
            b"iCCP",
            b"sRGB",
        ):
            chunks.append(chunk)
        elif not kind[0] & 32:  # Unknown critical chunk
            raise ImageError("invalid")
    return b"".join(chunks), orientation


def _read_source(path: Path) -> bytes:
    try:
        # A special file such as a named pipe can block before the first read.
        if not S_ISREG(path.stat().st_mode):
            raise ImageError("read")
        with path.open("rb") as stream:
            info = os.fstat(stream.fileno())
            if not S_ISREG(info.st_mode):
                raise ImageError("read")
            if info.st_size > MAX_BYTES:
                raise ImageError("too_large")
            data = stream.read(info.st_size + 1)
            if len(data) != info.st_size:
                raise ImageError("read")
            return data
    except OSError:
        raise ImageError("read") from None


def load_image(path: Path) -> QImage:
    """Decode a bounded snapshot. Never hand a file name to a codec."""
    return decode_image(_read_source(path))


def decode_image(data: bytes, *, png_only: bool = False) -> QImage:
    """Apply the same size, integrity and orientation checks to in-memory input."""
    if len(data) > MAX_BYTES:
        raise ImageError("too_large")
    orientation = 1
    if data.startswith(_PNG):
        data, orientation = _png_input(data)
        fmt = b"png"
    elif not png_only and data.startswith(b"\xff\xd8\xff"):
        if not data.endswith(b"\xff\xd9"):
            raise ImageError("invalid")
        if b"\xff\xd9\xff\xd8\xff" in data or b"MPF\0" in data:
            raise ImageError("animated")
        fmt = b"jpeg"
    else:
        raise ImageError("format")

    buffer = QBuffer()
    buffer.setData(data)
    buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buffer, fmt)
    reader.setAutoDetectImageFormat(False)
    reader.setAutoTransform(fmt == b"jpeg")
    size = reader.size()
    _check_size(size.width(), size.height())
    if reader.imageCount() > 1:
        raise ImageError("animated")
    image = reader.read()
    if image.isNull():
        raise ImageError("invalid")
    if orientation in (2, 7):
        image = image.flipped(Qt.Orientation.Horizontal)
    elif orientation in (4, 5):
        image = image.flipped(Qt.Orientation.Vertical)
    if orientation in (3, 5, 6, 7, 8):
        angle = {3: 180, 8: 270}.get(orientation, 90)
        image = image.transformed(QTransform().rotate(angle))

    if image.colorSpace().isValid():
        image = image.convertedToColorSpace(QColorSpace.NamedColorSpace.SRgb)
    if image.isNull():
        raise ImageError("invalid")
    return _render(image, [])


def _render(image: QImage, rects: list[Rect]) -> QImage:
    # Copy pixels into a fresh canvas. QImage.copy() would keep the text tags.
    output = QImage(image.size(), _RGB)
    if output.isNull():
        raise ImageError("too_large")
    output.fill(Qt.GlobalColor.white)
    with QPainter(output) as painter:
        painter.drawImage(output.rect(), image)
        for x, y, width, height in rects:
            painter.fillRect(x, y, width, height, Qt.GlobalColor.black)
    return output


def _encode(image: QImage) -> bytes:
    buf = QBuffer()
    if not buf.open(QIODevice.OpenModeFlag.WriteOnly) or not image.save(buf, "PNG"):
        raise ImageError("verification")
    # Qt adds pHYs even on a newly allocated image. Strip it and allow
    # only a single RGB8 data stream, with no trailing bytes or metadata.
    return _PNG + b"".join(
        chunk for kind, chunk in _chunks(bytes(buf.data()), "verification") if kind != b"pHYs"
    )


def _decode_checked(data: bytes, width: int, height: int) -> QImage:
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    has_pixels = False
    for kind, chunk in _chunks(data, "verification"):
        if kind == b"IHDR" and chunk[8:-4] == header:
            continue
        if kind == b"IDAT":
            has_pixels = True
        elif kind != b"IEND":
            raise ImageError("verification")
    if not has_pixels:
        raise ImageError("verification")
    decoded = QImage.fromData(data, "PNG")
    if decoded.isNull() or (decoded.width(), decoded.height()) != (width, height):
        raise ImageError("verification")
    return decoded.convertToFormat(_RGB)


def prepare_export(image: QImage, rects: list[Rect]) -> Preview:
    """Return a preview of the actual encoded bytes, verified independently."""
    width, height = image.width(), image.height()
    _check_size(width, height)
    if image.format() != _RGB:
        raise ImageError("verification")
    for x, y, w, h in rects:
        if not (0 <= x < x + w <= width and 0 <= y < y + h <= height):
            raise ImageError("verification")

    data = _encode(_render(image, rects))
    decoded = _decode_checked(data, width, height)
    # Independent reference, using byte ranges rather than QPainter's geometry.
    # Native QImage comparison checks every pixel inside AND outside the union.
    expected = image.copy()
    if expected.isNull():
        raise ImageError("too_large")
    bits = expected.bits()
    for x, y, w, h in rects:
        black = (0xFF000000).to_bytes(4, sys.byteorder) * w
        for row in range(y, y + h):
            start = row * expected.bytesPerLine() + 4 * x
            bits[start : start + 4 * w] = black
    if decoded != expected:
        raise ImageError("verification")
    return Preview(decoded, data)


def save_new(path: Path, preview: Preview) -> None:
    """Exclusively create the destination and reread it before reporting success."""
    if path.suffix.lower() != ".png":
        raise ImageError("extension")
    if (
        _decode_checked(preview.data, preview.image.width(), preview.image.height())
        != preview.image
    ):
        raise ImageError("verification")

    def private_file(name, flags):
        return os.open(name, flags, 0o600)

    created = None
    try:
        with open(path, "x+b", opener=private_file) as stream:
            created = os.fstat(stream.fileno())
            if stream.write(preview.data) != len(preview.data):
                raise OSError
            stream.flush()
            os.fsync(stream.fileno())
            stream.seek(0)
            if stream.read(len(preview.data) + 1) != preview.data:
                raise OSError
            if not os.path.samestat(created, path.lstat()):
                raise OSError
    except OSError as exc:
        if created is None:
            code = "exists" if isinstance(exc, FileExistsError) else "write"
            raise ImageError(code) from None
        try:
            if not os.path.samestat(created, path.lstat()):
                raise ImageError("residue") from None
            path.unlink()
        except FileNotFoundError:
            pass
        except OSError:
            raise ImageError("residue") from None
        raise ImageError("write") from None
