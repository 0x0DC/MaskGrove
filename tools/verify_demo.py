"""Independently verify both language sets of synthetic PNGs written by --qa-demo."""

from __future__ import annotations

import argparse
import json
import struct
import zlib
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageChops

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
SIZE = (1280, 720)

# Half-open pixel boxes for email and IP, checked against standalone Vision
# revision 3 on macOS 27.3. Review any geometry changes against the *sources*
# when changing OCR versions. Never infer expected masks from exported pixels.
AUTO = {
    "ticket-light": ((301, 313, 540, 354), (296, 392, 424, 440)),
    "ticket-dark": ((300, 314, 541, 351), (295, 390, 426, 439)),
    "build-vs-ip": ((301, 313, 540, 354), (294, 392, 400, 440)),
    "ticket-light-en": ((302, 314, 539, 351), (297, 392, 424, 439)),
    "ticket-dark-en": ((297, 313, 542, 354), (294, 392, 425, 439)),
    "build-vs-ip-en": ((302, 314, 539, 351), (294, 392, 400, 440)),
}
MANUAL = (307, 482, 393, 507)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def decode(data: bytes) -> Image.Image:
    """Require one complete RGB8 stream with no ancillary chunks or trailing data."""
    require(data.startswith(b"\x89PNG\r\n\x1a\n"), "invalid signature")
    header = struct.pack(">IIBBBBB", *SIZE, 8, 2, 0, 0, 0)
    offset = 8
    compressed = bytearray()
    while True:
        require(offset + 12 <= len(data), "truncated PNG")
        size, tag = struct.unpack_from(">I4s", data, offset)
        end = offset + 8 + size
        require(end + 4 <= len(data), "truncated chunk")
        payload = data[offset + 8 : end]
        crc = struct.unpack_from(">I", data, end)[0]
        require(crc == zlib.crc32(tag + payload), "bad checksum")
        if offset == 8:
            require(tag == b"IHDR" and payload == header, "unexpected PNG header")
        elif tag == b"IDAT":
            compressed.extend(payload)
        else:
            require(tag == b"IEND" and size == 0, "metadata or unexpected chunk")
            require(end + 4 == len(data), "trailing bytes")
            break
        offset = end + 4

    stream = zlib.decompressobj()
    length = SIZE[1] * (1 + 3 * SIZE[0])
    rows = stream.decompress(compressed, length + 1)
    require(len(rows) == length and stream.eof and not stream.unused_data, "bad image stream")
    out = Image.open(BytesIO(data), formats=["PNG"])
    out.load()
    require(out.mode == "RGB" and out.n_frames == 1 and not out.info, "unexpected image data")
    return out


def verify(key: str, data: bytes):
    with Image.open(EXAMPLES / f"{key}.png") as source:
        original = source.convert("RGB")
    require(original.size == SIZE, "unexpected source dimensions")
    annotations = json.loads((EXAMPLES / f"{key}.json").read_text(encoding="utf-8"))
    labels = {item["kind"]: item for item in annotations["labels"]}
    require(set(labels) == {"email", "ipv4", "client", "version"}, "missing annotation")
    if key.removesuffix("-en") == "build-vs-ip":
        require(labels["ipv4"]["text"] == labels["version"]["text"], "ambiguous fixture changed")

    out = decode(data)
    expected = original.copy()
    for box in (*AUTO[key], MANUAL):
        expected.paste((0, 0, 0), box)
    for kind, label in labels.items():
        x, y, w, h = label["rect"]
        area = (x, y, x + w, y + h)
        before = original.crop(area)
        after = out.crop(area)
        require(before.getcolors(1) is None, f"empty source label for {kind}")
        if kind == "version":
            require(before.tobytes() == after.tobytes(), "version changed")
        else:
            require(after.getbbox() is None, f"incomplete coverage for {kind}")
    require(ImageChops.difference(expected, out).getbbox() is None, "unexpected pixel change")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="directory printed or created by --qa-demo")
    folder = parser.parse_args().directory
    try:
        # The race test leaves its pre-existing destination intact.
        sentinel = folder / "fault.png"
        if sentinel.exists() or sentinel.is_symlink():
            require(
                not sentinel.is_symlink() and sentinel.read_bytes() == b"already taken",
                "collision sentinel changed",
            )
        for key in AUTO:
            path = folder / f"{key}.png"
            require(path.is_file() and not path.is_symlink(), f"missing regular file for {key}")
            verify(key, path.read_bytes())
            print(f"{key} passed")
    except (OSError, ValueError, zlib.error) as error:
        parser.exit(1, f"Demo verification failed. {error}\n")


if __name__ == "__main__":
    main()
